// Disposable PostgreSQL/WASM Phase 9 policy test (0001_state -> 0003_execution).
const { PGlite } = require('@electric-sql/pglite')
const { readFileSync } = require('node:fs')
const { randomUUID } = require('node:crypto')
const assert = require('node:assert/strict')

async function main() {
  const db = new PGlite()
  const sql = readFileSync(0, 'utf8').replace(/^\uFEFF/, '')
  const [owner, admin, analyst, viewer, outsider, workspace, site, otherWs, otherSite] = Array.from({ length: 9 }, randomUUID)
  const [analysisId, otherAnalysisId, issueId, recId, aprId, expId, exeId] = Array.from({ length: 7 }, randomUUID)
  const hash = 'a'.repeat(64)

  async function denied(statement, code = '42501') {
    await assert.rejects(db.exec(statement), error => error.code === code, statement)
  }
  async function count(table, expected) {
    const result = await db.query('SELECT count(*) AS n FROM ' + table)
    assert.equal(Number(result.rows[0].n), expected, table)
  }

  try {
    await db.exec('CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role; ' +
      'CREATE ROLE rankmemory_app NOSUPERUSER NOBYPASSRLS; CREATE SCHEMA rankmemory;')
    await db.exec(sql)

    await db.exec('SET ROLE anon')
    await denied('SELECT * FROM rankmemory.approvals')
    await denied('SELECT * FROM rankmemory.executions')

    await db.exec('RESET ROLE; SET ROLE rankmemory_app; SET search_path=rankmemory,pg_catalog')
    for (const actor of [owner, admin, analyst, viewer, outsider]) {
      await db.exec(`SET rm.actor='${actor}'; INSERT INTO profiles(id,active) VALUES ('${actor}',true) ON CONFLICT DO NOTHING`)
    }

    await db.exec(`SET rm.actor='${owner}'; SET rm.workspace='${workspace}';
      INSERT INTO workspaces(id,name,owner_id,active) VALUES ('${workspace}','OwnerWS','${owner}',true);
      INSERT INTO memberships(id,workspace_id,owner_id,user_id,role) VALUES
        (gen_random_uuid(),'${workspace}','${owner}','${admin}','admin'),
        (gen_random_uuid(),'${workspace}','${owner}','${analyst}','analyst'),
        (gen_random_uuid(),'${workspace}','${owner}','${viewer}','viewer');
      INSERT INTO websites(id,workspace_id,domain,active) VALUES ('${site}','${workspace}','example.org',true);
      INSERT INTO authorities(id,workspace_id,website_id,status) VALUES (gen_random_uuid(),'${workspace}','${site}','public');
      INSERT INTO analyses(id,workspace_id,website_id,external_id,version,mode,environment,observed_at,audit_score,report,sources,warnings,digest)
      VALUES('${analysisId}','${workspace}','${site}','anl-1','1.1.0','synthetic','test',now(),71,'{}','[]','[]','${hash}');
      INSERT INTO issues(id,workspace_id,website_id,analysis_id,code,page,detail)
      VALUES('${issueId}','${workspace}','${site}','${analysisId}','SEO-META-MISSING-DESC','https://example.org/','{}');`)

    // Second workspace/site for cross-site composite FK denial check.
    await db.exec(`SET rm.workspace='${otherWs}';
      INSERT INTO workspaces(id,name,owner_id,active) VALUES ('${otherWs}','OtherWS','${owner}',true);
      INSERT INTO websites(id,workspace_id,domain,active) VALUES ('${otherSite}','${otherWs}','other.org',true);
      INSERT INTO analyses(id,workspace_id,website_id,external_id,version,mode,environment,observed_at,audit_score,report,sources,warnings,digest)
      VALUES('${otherAnalysisId}','${otherWs}','${otherSite}','anl-2','1.1.0','synthetic','test',now(),80,'{}','[]','[]','${hash}');`)

    assert.equal(Number((await db.query(
      "SELECT count(*) AS n FROM pg_class WHERE relnamespace='rankmemory'::regnamespace AND relkind='r' AND relrowsecurity AND relforcerowsecurity AND row_security_active(oid)"
    )).rows[0].n), 15)

    // Analyst can propose and expire, but cannot approve, decide, execute or update authorities.
    await db.exec(`SET rm.actor='${analyst}'; SET rm.workspace='${workspace}';
      INSERT INTO recommendations(id,workspace_id,website_id,issue_id,analysis_id,plan_id,change_hash,proposal,status)
      VALUES('${recId}','${workspace}','${site}','${issueId}','${analysisId}',gen_random_uuid(),'${hash}','{}','proposed');`)
    await denied(`UPDATE recommendations SET status='approved' WHERE id='${recId}'`)
    await db.exec(`UPDATE recommendations SET status='expired' WHERE id='${recId}'`)
    await denied(`INSERT INTO recommendations(id,workspace_id,website_id,issue_id,analysis_id,plan_id,change_hash,proposal,status)
      VALUES(gen_random_uuid(),'${workspace}','${site}','${issueId}','${analysisId}',gen_random_uuid(),'${hash}','{}','approved')`)
    await denied(`INSERT INTO approvals(id,workspace_id,website_id,recommendation_id,actor_id,decision,change_hash,reason,expires_at)
      VALUES(gen_random_uuid(),'${workspace}','${site}','${recId}','${analyst}','approved','${hash}','',now() + interval '1 day')`)
    await db.exec(`UPDATE authorities SET status='authorized', proof_ref='x', verified_at=now(), expires_at=now()+interval '1 day', granted_by='${analyst}'`)
    assert.equal((await db.query('SELECT status FROM authorities')).rows[0].status, 'public')

    // Cross-site composite FK rejects referencing another site's analysis.
    await denied(`INSERT INTO recommendations(id,workspace_id,website_id,issue_id,analysis_id,plan_id,change_hash,proposal,status)
      VALUES(gen_random_uuid(),'${workspace}','${site}','${issueId}','${otherAnalysisId}',gen_random_uuid(),'${hash}','{}','proposed')`, '23503')

    // Admin can approve, execute, and rollback, cannot spoof actor, cannot mutate/delete approvals, cannot update authorities.
    const rec2 = randomUUID()
    await db.exec(`SET rm.actor='${admin}';
      INSERT INTO recommendations(id,workspace_id,website_id,issue_id,analysis_id,plan_id,change_hash,proposal,status)
      VALUES('${rec2}','${workspace}','${site}','${issueId}','${analysisId}',gen_random_uuid(),'${hash}','{}','proposed');
      UPDATE recommendations SET status='approved' WHERE id='${rec2}';`)
    await denied(`INSERT INTO approvals(id,workspace_id,website_id,recommendation_id,actor_id,decision,change_hash,reason,expires_at)
      VALUES('${aprId}','${workspace}','${site}','${rec2}','${owner}','approved','${hash}','spoof',now() + interval '1 day')`)
    await db.exec(`INSERT INTO approvals(id,workspace_id,website_id,recommendation_id,actor_id,decision,change_hash,reason,expires_at)
      VALUES('${aprId}','${workspace}','${site}','${rec2}','${admin}','approved','${hash}','ok',now() + interval '1 day')`)
    await denied(`UPDATE approvals SET decision='rejected' WHERE id='${aprId}'`)
    await denied(`DELETE FROM approvals WHERE id='${aprId}'`)
    await db.exec(`UPDATE authorities SET status='authorized', proof_ref='x', verified_at=now(), expires_at=now()+interval '1 day', granted_by='${admin}'`)
    assert.equal((await db.query('SELECT status FROM authorities')).rows[0].status, 'public')

    await db.exec(`INSERT INTO experiments(id,workspace_id,website_id,recommendation_id,status)
      VALUES('${expId}','${workspace}','${site}','${rec2}','applied');
      INSERT INTO executions(id,workspace_id,website_id,recommendation_id,approval_id,experiment_id,actor_id,idempotency_key,connector,environment,change_hash,status,before_state,after_state,receipt)
      VALUES('${exeId}','${workspace}','${site}','${rec2}','${aprId}','${expId}','${admin}','idem-1','isolated_test','test','${hash}','applied','{}','{}','{}');
      UPDATE executions SET status='rolled_back', rolled_back_by='${admin}', rolled_back_at=now(), rollback_receipt='{}' WHERE id='${exeId}';
      UPDATE experiments SET status='rolled_back' WHERE id='${expId}';`)

    // Owner can authorize (with actor match) and revoke, cannot set verified or spoof granted_by.
    await db.exec(`SET rm.actor='${owner}';`)
    await denied(`UPDATE authorities SET status='verified', proof_ref='x', verified_at=now(), expires_at=now()+interval '1 day', granted_by='${owner}'`)
    await denied(`UPDATE authorities SET status='authorized', proof_ref='x', verified_at=now(), expires_at=now()+interval '1 day', granted_by='${admin}'`)
    await db.exec(`UPDATE authorities SET status='authorized', proof_ref='isolated-test', verified_at=now(), expires_at=now()+interval '1 day', granted_by='${owner}'`)
    await db.exec(`UPDATE authorities SET status='revoked'`)

    // Viewer can read, cannot insert or update Phase 9 tables.
    await db.exec(`SET rm.actor='${viewer}';`)
    await count('recommendations', 2)
    await count('approvals', 1)
    await count('executions', 1)
    await denied(`INSERT INTO recommendations(id,workspace_id,website_id,issue_id,analysis_id,plan_id,change_hash,proposal,status)
      VALUES(gen_random_uuid(),'${workspace}','${site}','${issueId}','${analysisId}',gen_random_uuid(),'${hash}','{}','proposed')`)

    // Outsider sees zero rows across all tables.
    await db.exec(`SET rm.actor='${outsider}';`)
    for (const table of ['workspaces', 'memberships', 'websites', 'authorities', 'analyses', 'recommendations', 'approvals', 'experiments', 'executions', 'activity']) {
      await count(table, 0)
    }

    console.log('Embedded PG Phase 9 migration and RLS policy tests passed (15 forced RLS tables verified)')
  } finally {
    await db.close()
  }
}

main().catch(error => { console.error(error.stack || error.message, error.code); process.exitCode = 1 })
