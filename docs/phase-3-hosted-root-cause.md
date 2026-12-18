# RankMemory Phase 3 hosted verification failure analysis

> Historical troubleshooting record. The [final Phase 3 report](phase-3-final-verification.md) supersedes this assessment. The reproduction commands below were specific to that staging run.

17 December 2026 · staging · **Phase 3 remains incomplete.** Phase 4 is on hold.

## Findings from the supplied output

- The privileged revision check reported `OperationalError`. Its variable was present in that terminal. The original check progressed past the owner username, project suffix, host, port and database comparison. It never established a revision match. The final Boolean was initialized to false, so it does not demonstrate a missing migration.
- Both create operations returned IDs and passed the disposable ownership check. The first sign-in, ES256 validation and subject mapping succeeded. The second reached a combined stage spanning HTTPS, header parsing, verification and mapping. The output does not independently prove the second password grant returned a token. An HTTP non-success normally prints a status and raises RuntimeError. A mapping mismatch normally raises AssertionError. The observed PermissionError most strongly implicates the application verifier, although an OS-level permission failure inside the same stage is possible.
- The tenant function starts only after two verified subjects. It was never entered. No application rows were attempted by that function. Both cleanup messages indicate that the original script verified absence through admin lookups. They cannot distinguish successful deletion from an identity already being absent.
- The [original report and script](phase-3-hosted-verification.md) discard the exception detail in both paths. This loss of diagnostic information is confirmed. Neither original underlying exception can be recovered from the summary alone.

## Token rejection analysis

[Verifier.subject](../backend/state/auth.py) catches JWT, key, type, value, overflow and OS errors and emits the same PermissionError. This is appropriate for the public authentication boundary. A generic CLI catch removes the ability to tell which check rejected a token.

**Leading hypothesis — a future issued-at claim.** Windows Time reported leap indicator 3 (unsynchronized), stratum 0 and no last successful synchronization. Five read-only TLS queries bracketed the staging PostgreSQL clock between 486 and 661 ms ahead of the local clock across the samples. The public JWKS endpoint returned HTTP 200. Its HTTP Date was about 630 ms ahead of the local request midpoint with a 1.12 s round trip. HTTP Date has coarse precision. Neither measurement establishes the Auth issuer clock or the exact historical skew.

The installed PyJWT 2.15.1 compares integer iat to the local UTC timestamp with zero leeway. A future iat or nbf raises ImmatureSignatureError. An expired token raises ExpiredSignatureError. The local time zone does not change Unix epoch comparisons. With an issuer 550 ms ahead, local verification at second N + 0.10 can see iat N, while verification at N + 0.70 can see iat N + 1. The latter is 300 ms early. This was reproduced offline with locally signed ES256 tokens and a controlled test clock. It demonstrates a mechanism, not the historic cause. Request timing, second boundaries and key retrieval time can change the outcome.

**Other possibilities and discriminators**

| Area | Interpretation |
|---|---|
| Signing keys | The cached verifier shares the project issuer and JWKS client. The initial signing-key check warms the set before either login. PyJWT caches the set for 300 seconds, with a 30-second refresh cooldown on missing keys. A changed kid, unavailable JWKS or bad signature is possible. The original run did not record whether the kids matched. |
| Authentication state | Each HTTP call opens a new HTTPS connection without cookies. The verifier caches no user or sign-in session. The subjects list only checks uniqueness. There is no observed first-user binding in the application. |
| Claims | Exact issuer, strict scalar authenticated audience, required exp/iat/iss/aud/sub/role, role authenticated, anonymous flag absent or exactly false, integer times and exp greater than iat are enforced. A noncanonical, zero or malformed UUID is rejected. The script then separately compares the verified UUID to both admin and login responses and rejects repeats. |
| Credentials and project | The first pass and both creates make a universally wrong Auth key or issuer less likely. A second transport or per-token failure remains possible. There is no evidence that RLS, membership or website permissions caused this failure. |

**Recommended next step.** Check `w32tm /query /status` and restore normal Windows time synchronization through the approved system time source before another hosted run. No time settings were changed here. If a future claim is reported, compare the printed millisecond offset with clock sync status. Do not disable timestamp checks, add arbitrary sleeps or accept a token on a retry. For a changed kid inspect the project's signing key rotation and JWKS publication. For claim failures inspect issuer settings or custom access-token hooks without sharing token contents.

## Privileged connection analysis

[The database factory](../backend/state/database.py) uses separate runtime and migration URLs with the same CA, verify-full TLS and ten-second connect timeout. Runtime preflight succeeded after the privileged error. This lowers the likelihood of a persistent shared endpoint or CA problem. A stale owner password, use of the rotated runtime password for the owner, incorrect URL encoding, pooler routing, transient DNS/TLS/network failure, capacity or session initialization remain hypotheses. The new investigation process lacks the migration variable, so no privileged connection was retried. No evidence establishes a bad password or Supabase outage.

The replacement emits the failing step, an allowlisted error category and SQLSTATE when supplied. Check owner credentials and encode the raw password once for 28P01 or password_rejected. Check session-pooler routing for pooler_routing. Check the trusted CA and hostname for TLS errors. Investigate network or pool availability for timeouts. For 42501 verify the migration identity and grants. For 42P01 verify the target project and version table. Do not grant version access to the runtime role. A successful SELECT returning anything other than the single expected row is a separate revision mismatch.

## Verification of this investigation

Eight existing authentication tests passed. Offline diagnostic probes distinguished future iat, future nbf, expiry, issuer, strict audience, role, anonymous flag, timestamp type, UUID parsing, UUID canonical form and missing signing key. Mock cleanup exercised the GET/DELETE/GET sequence and refused deletion on an email mismatch. Synthetic password and TLS errors produced distinct categories. No real user creation, password grant, token replay, migration, Hindsight call or application edit occurred. The complete hosted replacement remains unexecuted.

## Replacement verification command

Run from a dedicated PowerShell session **only when ready for another hosted test**. The default below performs the privileged read-only revision check only. It requires the existing staging session-pooler owner URL in the process variable MIGRATION_DATABASE_URL. Change the first line to `$runAuth = $true` only for a separately authorized disposable run with SUPABASE_PUBLISHABLE_KEY and SUPABASE_SECRET_KEY already set. Keep credentials out of commands, files and chat. Close the dedicated shell afterwards.

When enabled, Auth testing can proceed independently if the migration login is unavailable. A confirmed wrong revision stops the run. Only the full mode can establish authenticated tenant results. The original project fingerprint, TLS settings, strict verifier, permission assertions and rollback boundary remain in force. The CLI briefly observes exception events in the original verifier on its own thread. It never retries validation or uses unverified claims to authorize. Run without a debugger. The observer depends on the inspected verifier and PyJWT version. Unknown conditions fail closed.

The script keeps both Auth IDs in memory, checks the exact email, per-run admin marker and UUID before deletion, and verifies absence afterwards. For an ambiguous create response it attempts recovery through bounded admin listing. Cleanup runs on ordinary exceptions. Forced termination or network failures can still require manual review. If cleanup is unconfirmed, use the locally printed disposable email only to locate that identity in staging. Never delete unrelated accounts. Do not share raw terminal dumps.

```powershell
$runAuth = $false
Set-Location -LiteralPath D:\RankMemory\backend -ErrorAction Stop
$env:RM_VERIFY_AUTH = if ($runAuth) { 'YES' } else { 'NO' }
try {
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
 try:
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
 finally:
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

def checked_subject(v,token):
 # Observe the original failure in this CLI process only. No second decode.
 from state.auth import Verifier
 from jwt import exceptions as je
 if sys.gettrace() is not None:raise RuntimeError()
 result=[]
 def trace(frame,event,arg):
  if frame.f_code is not Verifier.subject.__code__:return None
  if event!='exception' or result:return trace
  err=arg[1]
  if isinstance(err,PermissionError) and arg[2].tb_next is None:return trace
  local=frame.f_locals
  h=local.get('header',{})
  kid=local.get('kid')
  k=local.get('key')
  p=local.get('claims')
  reason='decode_or_header_invalid'
  if isinstance(err,je.ImmatureSignatureError):
   reason='future_iat' if '(iat)' in str(err) else 'future_nbf'
   tb=arg[2]
   while tb:
    f=tb.tb_frame
    if f.f_code.co_name in ('_validate_iat','_validate_nbf'):
     name=f.f_code.co_name[10:]
     delta=f.f_locals.get(name)
     if type(delta)==int and abs(delta)<10**11:
      reason+=' ahead_ms='+str(round((delta-f.f_locals['now'])*1000))
    tb=tb.tb_next
  elif isinstance(err,je.MissingRequiredClaimError):
   reason='missing_'+(err.claim if err.claim in ('iat','exp','aud','iss','role','sub') else 'required')
  elif isinstance(err,je.PyJWKClientConnectionError):reason='jwks_transport'
  elif isinstance(err,je.PyJWKClientError):
   reason='kid_not_found' if 'Unable to find a signing key' in str(err) else 'jwks_lookup'
  elif isinstance(err,je.PyJWTError):
   reason=type(err).__name__
  elif len(token)>16384:reason='token_length'
  elif not isinstance(kid,str) or not 1<=len(kid)<=128:reason='kid_missing_or_invalid'
  elif 'crit' in h:reason='critical_header'
  elif k is None:reason='key_lookup_or_transport'
  elif k.algorithm_name!=h.get('alg'):reason='key_algorithm_mismatch'
  elif p is not None:
   if p['role']!='authenticated':reason='wrong_role'
   elif p.get('is_anonymous',False) is not False:reason='anonymous_or_invalid_flag'
   elif type(p['exp']) is not int:reason='exp_type'
   elif type(p['iat']) is not int:reason='iat_type'
   elif p['exp']<=p['iat']:reason='exp_not_after_iat'
   elif not isinstance(p['sub'],str):reason='subject_type'
   elif 'user' not in local:reason='subject_uuid_parse'
   elif not local['user'].int:reason='zero_subject'
   else:reason='noncanonical_subject'
  result.append(reason)
  return trace
 sys.settrace(trace)
 try:return v.subject(token)
 except PermissionError:
  print('JWT rejected',result[0] if result else 'unclassified')
  raise
 finally:sys.settrace(None)

def db_reason(error):
 e=getattr(error,'orig',error)
 state=getattr(e,'sqlstate',None)
 import re
 code=state if isinstance(state,str) and re.fullmatch('[0-9A-Z]{5}',state) else 'none'
 msg=str(e).lower()
 labels={'28P01':'password_rejected','28000':'authorization','42501':'privilege','42P01':'missing_table','3D000':'database_missing','53300':'capacity'}
 for fragment,label in [('password authentication failed','password_rejected'),('tenant or user not found','pooler_routing'),('hostname mismatch','tls_hostname'),('does not match host','tls_hostname'),('certificate verify failed','tls_chain_or_hostname'),('root certificate','tls_ca'),('timeout','timeout'),('timed out','timeout'),('resolve','dns'),('translate host','dns'),('refused','connection_refused'),('max client','pool_capacity'),('too many','capacity'),('sasl','sasl'),('ssl','tls'),('connection closed','disconnected')]:
  if fragment in msg:return code,label
 return code,labels.get(code,'unclassified')

def revision_check(u,ref):
 if not os.getenv('MIGRATION_DATABASE_URL'):
  print('Revision missing process variable')
  return False
 step='URL parsing'
 try:
  m=make_url(os.environ['MIGRATION_DATABASE_URL'])
  for name,ok in [('driver',m.drivername in ('postgresql','postgresql+psycopg')),('host',m.host==u.host),('port',m.port==u.port),('database',m.database==u.database),('owner login',m.username=='postgres.'+ref),('password present',bool(m.password)),('query absent',not m.query)]:
   if not ok:
    print('Migration URL check failed',name)
    return False
  if m.password==u.password:print('Warning owner and runtime password match')
  step='engine initialization'
  privileged=engine(migration=True)
  try:
   step='connect and session initialization'
   with privileged.connect() as c:
    step='read-only transaction'
    c.exec_driver_sql('SET TRANSACTION READ ONLY')
    step='owner identity'
    if not c.exec_driver_sql("SELECT current_user='postgres'").scalar():
     print('Unexpected migration identity')
     return False
    step='version SELECT'
    rows=c.exec_driver_sql('SELECT version_num FROM rankmemory.alembic_version').scalars().all()
    c.rollback()
  finally:privileged.dispose()
 except Exception as e:
  print('Revision unavailable',step,type(e).__name__,*db_reason(e))
  return False
 if rows!=['0002_security']:
  print('Revision mismatch, row count',len(rows))
  raise RuntimeError()
 print('Hosted 0002_security verified')
 return True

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
 revision=revision_check(u,ref)
 if os.getenv('RM_VERIFY_AUTH')!='YES':
  print('Read-only mode. Auth tests skipped.')
  sys.exit(0 if revision else 1)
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
 previous=None
 for i in range(2):
  stage='create disposable identity '+str(i+1)
  email='rm-'+uuid4().hex+'@example.com'
  password=secrets.token_urlsafe(36)+'aA9!'
  pending[email]=None
  user=request('POST','/admin/users',dict(email=email,password=password,email_confirm=True,app_metadata={'rm_probe':marker}))
  uid=UUID(user['id'])
  pending[email]=uid
  assert owned(user,email)
  stage='password grant '+str(i+1)
  auth=request('POST','/token?grant_type=password',dict(email=email,password=password),True)
  print('Password grant response received',i+1)
  token=auth['access_token']
  stage='ES256 header '+str(i+1)
  header=jwt.get_unverified_header(token)
  assert header.get('alg')=='ES256'
  if i:print('Same key ID as first token',previous==header.get('kid'))
  previous=header.get('kid')
  stage='application verifier '+str(i+1)
  subject=checked_subject(verify,token)
  stage='subject vs created account'
  assert subject==uid
  stage='subject vs sign-in account'
  assert subject==UUID(auth['user']['id'])
  stage='subject uniqueness'
  assert subject not in subjects
  subjects.append(subject)
  del auth,token,password
  print('Sign-in, ES256 and subject checks PASS',i+1)
 stage='tenant checks and rollback'
 tenant(db,*subjects)
 passed=True
except SystemExit:raise
except BaseException as e:
 if isinstance(e,DBAPIError):print('Database',*db_reason(e))
 import traceback
 lines=[f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename=='<stdin>']
 print('Verification stopped',stage,type(e).__name__,'script lines',lines)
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
} finally {
    Remove-Item Env:RM_VERIFY_AUTH -ErrorAction SilentlyContinue
}
```

Read-only exit zero confirms the revision only. Full mode requires the expected revision, two validated subjects, the hosted tenant assertions, rollback and confirmed account absence. A failed test still fails the run even if cleanup succeeds. Report only the sanitized stage, reason, status, offset and cleanup results.
