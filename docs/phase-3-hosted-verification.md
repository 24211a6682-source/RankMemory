# RankMemory Phase 3 hosted verification

> Archived initial attempt. See the [diagnosis](phase-3-hosted-root-cause.md) and [final closure evidence](phase-3-final-verification.md). The commands below target an older schema and include disposable account cleanup. Do not run them against the current deployment.

17 December 2026 IST · staging · local commit `dab22bd`

**Verdict — INCOMPLETE.** The rotated runtime connection and regression suite passed. The hosted revision and real authenticated tenant flow still need evidence. Phase 4 remains on hold.

## Results from this run

| Check | Observed result |
|---|---|
| Saved configuration | One runtime URL, login `rankmemory_app` with matching project suffix, session pooler port 5432, no process override. The CA file exists and parsed. |
| Rotated password | The saved credential authenticated on PostgreSQL 17.12. Its Git match count dropped from the previous positive finding to zero. The old credential was not tested. |
| TLS | Psycopg connected using `verify-full` with the configured CA and hostname. SSL was active. |
| Runtime role | Current and session identities matched. LOGIN enabled. No superuser, database creation, role creation, inheritance, replication, RLS bypass or additional memberships. |
| Schema | Runtime has USAGE without CREATE. The three Supabase API roles checked had neither permission. Forced RLS active on 13 application tables. Hosted catalog checks ran read-only. |
| Revision | Local Alembic head is `0002_security`. Runtime SELECT on the version table is denied. The privileged variable was unavailable. The hosted version row was not read. |
| Signing keys | The existing verifier fetched one ES256 signing key from staging. This checks key discovery only. |
| Regression | `.\.venv\Scripts\python.exe -B -m unittest discover` from backend passed 86/86 in 1.700 seconds. Previous baseline 86/86. Zero regressions. |
| Real Auth | Both temporary Auth variables were unavailable. No accounts created, password sign-ins performed or real tokens received. |
| Authenticated tenant flow | Pending for both subjects. No new authenticated workspace, membership, cross-tenant, bank mapping or public modification result. |
| Cleanup | Zero Auth identities and zero hosted application records created this run. No deletion or rollback needed. No Hindsight calls, migrations, application edits or Git commits. |

## Credential review

Scanned the Git index and all three commits reachable through local refs, covering 82 distinct blobs. The raw and URL-encoded current runtime password matched zero blobs. Recognizable Supabase key, JWT and hosted PostgreSQL credential patterns also matched zero blobs. The backend environment file is ignored. Neither Auth key nor the migration URL was present in that file or available through process, user or machine environment variables checked.

This scan covers the inspected Git objects and patterns. It cannot exclude unknown credential formats, external copies or secrets in other terminals. The unavailable keys could not be compared byte for byte. Keep the database login server-side because the backend supplies the transaction-local tenant context.

## Prior evidence and remaining acceptance criteria

The earlier staging run matched 110 columns, 65 constraints, 35 indexes and 26 policies. Two generated UUID subjects passed hosted tenant separation, role changes, revocation, public modification denial and four distinct workspace/environment bank mappings. The prior transaction was rolled back. These results used generated subjects and do not establish hosted password sign-in or token-to-profile mapping.

Closure requires an exact hosted revision match, two distinct ES256-verified sign-ins, the authenticated tenant checks below, successful outer rollback with both profiles absent and verified absence of both disposable Auth identities. A failed or incomplete cleanup blocks sign-off.

## Run in the configured PowerShell session

Use the same terminal that has the temporary keys. The command below is a verification procedure, not evidence of a completed run. Its Python syntax and missing-variable stop were checked locally. Its hosted Auth path has not run. It uses the existing virtual environment, sends keys only to the pinned staging origin, and expects the same session pooler for the privileged connection. It reads the version row in a read-only transaction. It never runs an Alembic upgrade.

If the migration variable is missing, the command reports the revision separately and can still perform Auth checks. To supply any missing values privately, use this optional setup in a dedicated PowerShell window. Use the staging owner session-pooler URL with a percent-encoded password and no query parameters. Do not type credentials into the command line or save them in this document.

```powershell
foreach ($name in 'SUPABASE_PUBLISHABLE_KEY','SUPABASE_SECRET_KEY','MIGRATION_DATABASE_URL') {
    if (-not [Environment]::GetEnvironmentVariable($name, 'Process')) {
        $value = Read-Host "Enter $name privately" -AsSecureString
        try {
            [Environment]::SetEnvironmentVariable($name,
                [System.Net.NetworkCredential]::new('', $value).Password, 'Process')
        } finally {
            $value.Dispose()
            Remove-Variable value
        }
    }
}
```

Copy the entire next block. Keep the terminal open until cleanup finishes. The script creates two randomly named, confirmed test users without sending invitations. It uses a per-run admin metadata marker and exact email matching before deletion. After an ambiguous creation response it searches for that marker. Network failures or forced termination may prevent cleanup. If cleanup is unconfirmed, inspect only the matching disposable users in staging before retrying. Never delete an unrelated account. The test creates mapping and outbox rows only inside the rollback transaction. No memory worker runs.

```powershell
Set-Location D:\RankMemory\backend
@'
import sys, os, json, secrets, hashlib, time, http.client, jwt, logging
from uuid import UUID, uuid4
from urllib.parse import urlsplit
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from state.database import setting, make_url, engine
from state.auth import verifier
from state.service import Application
from tests.support import sample

logging.disable(logging.CRITICAL)
if not __debug__: sys.exit("Disable Python optimization before verification")
def tenant(db,x,y):
 with db.connect() as c:
  tx=c.begin()
  def run(q,**p):return c.execute(text(q),p)
  def context(actor,w):
   run("select set_config('rm.actor',:a,true),set_config('rm.workspace',:w,true)",a=str(actor),w=str(w))
  def deny(f,*args):
   with c.begin_nested():
    try:f(*args)
    except PermissionError:return
    raise AssertionError()
  def reject(sql,**p):
   try:
    with c.begin_nested():run(sql,**p)
   except DBAPIError as e:
    assert e.orig.sqlstate=='42501'
    return
   raise AssertionError()
  try:
   run("set local lock_timeout='4s'")
   run("set local statement_timeout='8s'")
   assert not run("select 1 from pg_trigger t join pg_class r on r.oid=t.tgrelid where relnamespace='rankmemory'::regnamespace and not tgisinternal").first()
   a,b=Application(c,x),Application(c,y)
   assert a.resolve()==x and b.resolve()==y
   w=a.create_workspace('rollback A');v=b.create_workspace('rollback B')
   s=a.register(w,'https://acmecloud.io');t=b.register(v,'https://acmecloud.io')
   print('owners registration ok')
   assert len({app.memory_scope(k,site,test=m).bank_id for app,k,site in [(a,w,s),(b,v,t)] for m in (True,False)})==4
   deny(a.require_modification_access,w,s)
   deny(b.sites,w);deny(a.sites,v)
   context(y,w)
   assert not run("select 1 from websites where id=:s",s=s).first()
   reject("insert into websites(id,workspace_id,domain,active) values(:id,:w,'denied.example',true)",id=uuid4(),w=w)
   print('distinct mappings, public guard, outsiders denied')
   a.set_member(w,y,'viewer')
   assert b.sites(w)==[(s,'acmecloud.io')]
   deny(b.ingest,w,s,sample())
   context(y,w)
   reject("insert into websites(id,workspace_id,domain,active) values(:id,:w,'denied.example',true)",id=uuid4(),w=w)
   assert run("update memberships set role='admin' where workspace_id=:w and user_id=:y",w=w,y=y).rowcount==0
   print('viewer ok')
   a.set_member(w,y,'analyst')
   deny(b.register,w,'https://example.com')
   key=b.ingest(w,s,sample())
   assert a.analysis(w,s,key)['environment']=='test'
   print('analyst ok')
   a.set_member(w,y,'admin')
   b.register(w,'https://example.com')
   deny(b.set_member,w,uuid4(),'viewer')
   deny(b.require_modification_access,w,s)
   deny(b.memory_scope,w,t)
   context(y,w)
   reject("update authorities set status='authorized' where website_id=:s",s=s)
   a.set_member(w,y,None)
   deny(b.sites,w)
   context(y,w)
   assert not run("select 1 from analyses where id=:k",k=key).first()
   print('admin, authority update denial, revocation ok')
   assert tx.is_active
  finally:
   tx.rollback()
   print('outer rollback')
 with db.connect() as c:
  for i in (x,y):
   context(i,'')
   assert not run('select 1 from profiles where id=:i',i=i).first()
  print('both profiles absent after rollback')
  c.rollback()

def request(method,path,body=None,public=False):
 key=publish if public else admin
 h={'apikey':key,'Content-Type':'application/json'}
 conn=http.client.HTTPSConnection(urlsplit(origin).hostname,timeout=15)
 try:
  conn.request(method,'/auth/v1'+path,json.dumps(body) if body else None,h)
  r=conn.getresponse()
  data=r.read()
  if r.status==404 and method=='GET' and path.startswith('/admin/users/'):
   err=json.loads(data)
   if err.get('error_code')=='user_not_found' or 'user not found' in str(err.get('msg','')).lower():return None
  if not 200<=r.status<300:
   print('HTTP failure',method,r.status)
   raise RuntimeError()
  return json.loads(data) if data else {}
 finally:conn.close()

def owned(user,email):
 return user.get('email')==email and user.get('app_metadata',{}).get('rm_probe')==marker

def cleanup(email,uid):
 for attempt in range(3):
  try:
   if uid is None:
    # Ambiguous POST response. Recover only an exact random email and admin marker.
    for page in range(1,101):
     users=request('GET',f'/admin/users?page={page}&per_page=100')['users']
     matches=[u for u in users if owned(u,email)]
     if len(matches)==1:
      uid=UUID(matches[0]['id'])
      break
     if not users:break
    if uid is None:raise RuntimeError()
   path='/admin/users/'+str(uid)
   user=request('GET',path)
   if user is None:return True
   assert owned(user,email) and UUID(user['id'])==uid
   request('DELETE',path)
   if request('GET',path) is None:return True
  except Exception:pass
  time.sleep(1+attempt)
 return False

pending={}
marker=uuid4().hex
db=None
passed=False
revision=False
stage='configuration'
try:
 origin=setting('SUPABASE_URL')
 assert hashlib.sha256(origin.encode()).hexdigest()=='617c1e822b9a37b7d6aa8068f201937bff9df680681c65305df84ee067728a5a'
 ref=urlsplit(origin).hostname.split('.')[0]
 u=make_url(setting('DATABASE_URL'))
 assert u.username=='rankmemory_app.'+ref and u.host.endswith('.pooler.supabase.com') and u.port==5432 and u.database=='postgres'
 if os.getenv('MIGRATION_DATABASE_URL'):
  try:
   m=make_url(os.environ['MIGRATION_DATABASE_URL'])
   assert (m.host,m.port,m.database,m.username)==(u.host,u.port,u.database,'postgres.'+ref)
   privileged=engine(migration=True)
   try:
    with privileged.connect() as c:
     c.exec_driver_sql('SET TRANSACTION READ ONLY')
     revision=c.exec_driver_sql('SELECT version_num FROM rankmemory.alembic_version').scalars().all()==['0002_security']
     c.rollback()
   finally:privileged.dispose()
   print('Hosted head matches',revision)
   if not revision:sys.exit('STOP revision mismatch')
  except Exception as e: print('Revision unavailable',type(e).__name__)
 else:print('Revision unavailable: missing migration variable')
 publish=os.environ['SUPABASE_PUBLISHABLE_KEY']
 admin=os.environ['SUPABASE_SECRET_KEY']
 assert publish.startswith('sb_publishable_') and admin.startswith('sb_secret_')
 stage='runtime preflight'
 db=engine()
 with db.connect() as c:
  assert c.exec_driver_sql("SELECT current_user='rankmemory_app'").scalar()
  c.rollback()
 stage='JWKS'
 verify=verifier()
 assert any(k.algorithm_name=='ES256' for k in verify.keys.get_signing_keys())
 subjects=[]
 for i in range(2):
  stage='create disposable identity '+str(i+1)
  email='rm-'+uuid4().hex+'@example.com'
  password=secrets.token_urlsafe(36)+'aA9!'
  pending[email]=None
  user=request('POST','/admin/users',dict(email=email,password=password,email_confirm=True,app_metadata={'rm_probe':marker}))
  uid=UUID(user['id'])
  pending[email]=uid
  assert owned(user,email)
  stage='password sign-in and ES256 validation '+str(i+1)
  auth=request('POST','/token?grant_type=password',dict(email=email,password=password),True)
  token=auth['access_token']
  assert jwt.get_unverified_header(token)['alg']=='ES256'
  subject=verify.subject(token)
  assert subject==uid==UUID(auth['user']['id']) and subject not in subjects
  subjects.append(subject)
  del auth,token,password
  print(stage,'PASS')
 stage='tenant checks and rollback'
 tenant(db,*subjects)
 passed=True
except BaseException as e:
 print('Verification stopped',stage,type(e).__name__)
finally:
 for email,uid in pending.items():
  if cleanup(email,uid):print('Disposable identity verified absent')
  else:
   passed=False
   print('CLEANUP UNCONFIRMED. Inspect staging Auth by disposable email',email)
 if db is not None:db.dispose()
print('Auth and tenant run including cleanup',passed,'Hosted revision',revision)
sys.exit(0 if passed and revision else 1)
'@ | .\.venv\Scripts\python.exe -B -
$verificationExit = $LASTEXITCODE
Write-Output "Verification exit code $verificationExit"
```

An exit code of zero requires both the hosted head and the complete authenticated run including cleanup. A missing key, unmatched revision, failed assertion or incomplete cleanup prevents sign-off. Share only sanitized pass/fail lines. Keep keys, passwords, tokens and full URLs private.

Remove temporary process variables when finished and close the dedicated shell.

```powershell
Remove-Item Env:SUPABASE_PUBLISHABLE_KEY,Env:SUPABASE_SECRET_KEY,Env:MIGRATION_DATABASE_URL -ErrorAction SilentlyContinue
```

The Auth procedure uses Supabase's [server-side user creation](https://supabase.com/docs/reference/javascript/auth-admin-createuser), [admin deletion](https://supabase.com/docs/reference/javascript/auth-admin-deleteuser) and [API key separation](https://supabase.com/docs/guides/api/api-keys).
