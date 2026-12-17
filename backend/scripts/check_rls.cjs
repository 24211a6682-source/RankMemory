// Disposable PostgreSQL/WASM policy test. No connection string or external service.
const { PGlite } = require('@electric-sql/pglite')
const { readFileSync } = require('node:fs')
const assert = require('node:assert/strict')

async function main() {
  const db = new PGlite()
  const sql = readFileSync(0, 'utf8').replace(/^\uFEFF/, '')
  const [owner, viewer, outsider, workspace, site] = Array.from({length: 5}, () => require('node:crypto').randomUUID())
  async function denied(statement) {
    await assert.rejects(db.exec(statement), error => error.code === '42501')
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
    await denied('SELECT * FROM rankmemory.websites')
    await db.exec('RESET ROLE; SET ROLE rankmemory_app; SET search_path=rankmemory,pg_catalog')
    for (const actor of [owner,viewer,outsider]) {
      await db.exec(`SET rm.actor='${actor}'; INSERT INTO profiles(id,active) VALUES ('${actor}',true) ON CONFLICT DO NOTHING`)
    }
    await db.exec(`SET rm.actor='${owner}'; SET rm.workspace='${workspace}';
      INSERT INTO workspaces(id,name,owner_id,active) VALUES ('${workspace}','Sample','${owner}',true);
      INSERT INTO memberships(id,workspace_id,owner_id,user_id,role) VALUES
        (gen_random_uuid(),'${workspace}','${owner}','${viewer}','viewer');
      INSERT INTO websites(id,workspace_id,domain,active) VALUES ('${site}','${workspace}','example.org',true);
      INSERT INTO authorities(id,workspace_id,website_id,status) VALUES
        (gen_random_uuid(),'${workspace}','${site}','public');`)
    await count('websites',1)
    await count('memberships',1)
    assert.equal(Number((await db.query("SELECT count(*) AS n FROM pg_class WHERE relnamespace='rankmemory'::regnamespace AND relkind='r' AND relrowsecurity AND relforcerowsecurity AND row_security_active(oid)")).rows[0].n),13)
    const analysis = require('node:crypto').randomUUID()
    await db.exec(`INSERT INTO banks(id,workspace_id,website_id,environment,bank_id)
      VALUES(gen_random_uuid(),'${workspace}','${site}','test','fixture');
      INSERT INTO analyses(id,workspace_id,website_id,external_id,version,mode,environment,observed_at,audit_score,report,sources,warnings,digest)
      VALUES('${analysis}','${workspace}','${site}','sample-id','1.1.0','synthetic','test',now(),71,'{}','[]','[]','fixture');
      INSERT INTO outbox(id,workspace_id,website_id,analysis_id,environment,status,attempts)
      VALUES(gen_random_uuid(),'${workspace}','${site}','${analysis}','test','pending',0);
      UPDATE outbox SET status='leased', lease=gen_random_uuid(), attempts=1;`)
    assert.equal((await db.query('SELECT status FROM outbox')).rows[0].status,'leased')
    await denied('DELETE FROM activity')
    await denied("UPDATE authorities SET status='authorized'")
    await denied("UPDATE workspaces SET active=false")
    await db.exec(`SET rm.actor='${viewer}'`)
    await db.exec("SET rm.workspace=''")
    await count('workspaces',1)
    await count('websites',0)
    await db.exec(`SET rm.workspace='${workspace}'`)
    await count('websites',1)
    await denied(`INSERT INTO websites(id,workspace_id,domain,active) VALUES
        (gen_random_uuid(),'${workspace}','other.org',true)`)
    await db.exec("UPDATE memberships SET role='admin'")
    assert.equal((await db.query('SELECT role FROM memberships')).rows[0].role, 'viewer')
    await db.exec(`SET rm.actor='${outsider}'`)
    for (const table of ['workspaces','memberships','websites','authorities','analyses','outbox','banks']) await count(table,0)
    await db.exec(`SET rm.actor='${owner}'; DELETE FROM memberships; SET rm.actor='${viewer}'`)
    await count('websites',0)
    console.log('Embedded PG migration and RLS policy tests passed')
  } finally {
    await db.close()
  }
}
main().catch(error => {console.error(error.message, error.code); process.exitCode = 1})
