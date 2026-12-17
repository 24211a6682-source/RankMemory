// Disposable PostgreSQL/WASM Phase 10 policy test (0001_state -> 0004_outcomes).
const { PGlite } = require('@electric-sql/pglite')
const { readFileSync } = require('node:fs')
const { randomUUID } = require('node:crypto')
const assert = require('node:assert/strict')

async function main() {
  const db = new PGlite()
  const sql = readFileSync(0, 'utf8').replace(/^\uFEFF/, '')
  const [owner, admin, analyst, viewer, outsider, workspace, site] = Array.from({ length: 7 }, randomUUID)
  const [analysisId, issueId, recId, aprId, expId, exeId, outcomeId, boxId] = Array.from({ length: 8 }, randomUUID)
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
    await denied('SELECT * FROM rankmemory.outcomes')
    await denied('SELECT * FROM rankmemory.outcome_outbox')

    await db.exec('RESET ROLE; SET ROLE rankmemory_app; SET search_path=rankmemory,pg_catalog')
    for (const actor of [owner, admin, analyst, viewer, outsider]) {
      await db.exec(`SET rm.actor='${actor}'; INSERT INTO profiles(id,active) VALUES ('${actor}',true) ON CONFLICT DO NOTHING`)
    }

    await db.exec(`SET rm.actor='${owner}'; SET rm.workspace='${workspace}';
      INSERT INTO workspaces(id,name,owner_id,active) VALUES ('${workspace}','P10','${owner}',true);
      INSERT INTO memberships(id,workspace_id,owner_id,user_id,role) VALUES
        (gen_random_uuid(),'${workspace}','${owner}','${admin}','admin'),
        (gen_random_uuid(),'${workspace}','${owner}','${analyst}','analyst'),
        (gen_random_uuid(),'${workspace}','${owner}','${viewer}','viewer');
      INSERT INTO websites(id,workspace_id,domain,active) VALUES ('${site}','${workspace}','example.org',true);
      INSERT INTO banks(id,workspace_id,website_id,environment,bank_id) VALUES (gen_random_uuid(),'${workspace}','${site}','test','rm-v2-test-p10');
      INSERT INTO analyses(id,workspace_id,website_id,external_id,version,mode,environment,observed_at,audit_score,report,sources,warnings,digest)
      VALUES('${analysisId}','${workspace}','${site}','anl-1','1.1.0','synthetic','test',now(),71,'{}','[]','[]','${hash}');
      INSERT INTO issues(id,workspace_id,website_id,analysis_id,code,page,detail)
      VALUES('${issueId}','${workspace}','${site}','${analysisId}','SEO-META-MISSING-DESC','https://example.org/','{}');`)

    assert.equal(Number((await db.query(
      "SELECT count(*) AS n FROM pg_class WHERE relnamespace='rankmemory'::regnamespace AND relkind='r' AND relrowsecurity AND relforcerowsecurity AND row_security_active(oid)"
    )).rows[0].n), 17)

    await db.exec(`SET rm.actor='${admin}';
      INSERT INTO recommendations(id,workspace_id,website_id,issue_id,analysis_id,plan_id,change_hash,proposal,status)
      VALUES('${recId}','${workspace}','${site}','${issueId}','${analysisId}',gen_random_uuid(),'${hash}','{}','proposed');
      UPDATE recommendations SET status='approved' WHERE id='${recId}';
      INSERT INTO approvals(id,workspace_id,website_id,recommendation_id,actor_id,decision,change_hash,reason,expires_at)
      VALUES('${aprId}','${workspace}','${site}','${recId}','${admin}','approved','${hash}','ok',now() + interval '1 day');
      INSERT INTO experiments(id,workspace_id,website_id,recommendation_id,status)
      VALUES('${expId}','${workspace}','${site}','${recId}','applied');
      INSERT INTO executions(id,workspace_id,website_id,recommendation_id,approval_id,experiment_id,actor_id,idempotency_key,connector,environment,change_hash,status,before_state,after_state,receipt)
      VALUES('${exeId}','${workspace}','${site}','${recId}','${aprId}','${expId}','${admin}','idem-1','isolated_test','test','${hash}','applied','{}','{}','{}');`)

    // Verified measurements and self-verified/live outcomes are denied by RLS.
    await denied(`INSERT INTO measurements(id,workspace_id,website_id,experiment_id,metric,value,source,origin,verified,observed_at)
      VALUES(gen_random_uuid(),'${workspace}','${site}','${expId}','organic_clicks',5,'src','live',true,now())`)
    await denied(`INSERT INTO outcomes(id,workspace_id,website_id,experiment_id,execution_id,actor_id,classification,hindsight_outcome,implemented_at,evaluated_at,metrics_before,metrics_after,evidence,source,data_mode,measurement_verified,causality_verified,document_id)
      VALUES('${outcomeId}','${workspace}','${site}','${expId}','${exeId}','${admin}','improved','positive',now(),now(),'{}','{}','ev','src','live',false,false,'${hash}')`)
    await denied(`INSERT INTO outcomes(id,workspace_id,website_id,experiment_id,execution_id,actor_id,classification,hindsight_outcome,implemented_at,evaluated_at,metrics_before,metrics_after,evidence,source,data_mode,measurement_verified,causality_verified,document_id)
      VALUES('${outcomeId}','${workspace}','${site}','${expId}','${exeId}','${owner}','improved','positive',now(),now(),'{}','{}','ev','src','synthetic',false,false,'${hash}')`)

    // Valid isolated test outcome + measurements + outbox lease/send succeed for admin.
    await db.exec(`INSERT INTO measurements(id,workspace_id,website_id,experiment_id,metric,value,source,origin,verified,observed_at)
      VALUES(gen_random_uuid(),'${workspace}','${site}','${expId}','organic_clicks',5,'src','synthetic',false,now());
      INSERT INTO outcomes(id,workspace_id,website_id,experiment_id,execution_id,actor_id,classification,hindsight_outcome,implemented_at,evaluated_at,metrics_before,metrics_after,evidence,source,data_mode,measurement_verified,causality_verified,document_id)
      VALUES('${outcomeId}','${workspace}','${site}','${expId}','${exeId}','${admin}','improved','positive',now(),now(),'{}','{}','ev','src','synthetic',false,false,'${hash}');
      INSERT INTO outcome_outbox(id,workspace_id,website_id,environment,outcome_id,idempotency_key,status,attempts)
      VALUES('${boxId}','${workspace}','${site}','test','${outcomeId}','out-1','pending',0);
      UPDATE outcome_outbox SET status='sent', attempts=1, receipt='{}' WHERE id='${boxId}';`)

    // Outcomes are immutable (no UPDATE/DELETE); analyst/viewer cannot write outcomes.
    await denied(`UPDATE outcomes SET classification='degraded' WHERE id='${outcomeId}'`)
    await db.exec(`SET rm.actor='${analyst}';`)
    await denied(`INSERT INTO outcome_outbox(id,workspace_id,website_id,environment,outcome_id,idempotency_key,status,attempts)
      VALUES(gen_random_uuid(),'${workspace}','${site}','test','${outcomeId}','out-2','pending',0)`)
    await db.exec(`SET rm.actor='${viewer}';`)
    await count('outcomes', 1)
    await count('outcome_outbox', 1)
    await db.exec(`SET rm.actor='${outsider}';`)
    await count('outcomes', 0)
    await count('outcome_outbox', 0)

    console.log('Embedded PG Phase 10 migration and RLS policy tests passed (17 forced RLS tables verified)')
  } finally {
    await db.close()
  }
}

main().catch(error => { console.error(error.stack || error.message, error.code); process.exitCode = 1 })
