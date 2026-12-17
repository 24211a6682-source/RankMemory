# Phase 3 | Persistent application state and identity

17 December 2026. Baseline 27be46c. Backend foundation only. **Phase 3 closed.** See the [final hosted verification report](phase-3-final-verification.md). Phase 4 remains on hold. See [Member 2's supplementary notes](RankMemory_Member2_Handoff.md) if provided locally. The repository schema and fixtures take precedence.

## Relational model

```mermaid
erDiagram
    PROFILES ||--o{ WORKSPACES : owns
    PROFILES ||--o{ MEMBERSHIPS : joins
    WORKSPACES ||--o{ MEMBERSHIPS : delegates
    WORKSPACES ||--o{ WEBSITES : registers
    WEBSITES ||--|| AUTHORITIES : requires
    PROFILES o|--o{ AUTHORITIES : grants
    WEBSITES ||--o{ ANALYSES : records
    ANALYSES ||--o{ ISSUES : identifies
    ISSUES ||--o{ RECOMMENDATIONS : motivates
    RECOMMENDATIONS ||--o{ EXPERIMENTS : tests
    EXPERIMENTS ||--o{ MEASUREMENTS : observes
    WEBSITES ||--o{ BANKS : isolates
    ANALYSES ||--o| OUTBOX : queues
    BANKS ||--o{ OUTBOX : routes
    WORKSPACES ||--o{ ACTIVITY : records
    PROFILES ||--o{ ACTIVITY : acts
```

All application entities have UUIDs and timestamps. The profile primary key is the Supabase subject. Owner is a single workspace FK. Delegated roles cannot create another owner. Membership includes a composite FK for the true workspace owner, enabling nonrecursive RLS. Host uniqueness is per workspace. Each registration creates an authority and two local mappings atomically. Site ancestry is constrained through composite foreign keys, including environment for outbox events. An analysis is an immutable accepted snapshot. Raw report, source availability, warnings, UTC observation time, declared data mode, internal score and digest are retained. Each issue has a unique analysis, code and affected page. No internal score becomes a search metric. Performance records allow position, integer clicks and citation rate, with range, origin and verification constraints. Synthetic and unavailable records cannot be verified. Runtime has no measurement write grant. Future trusted measurement code must enforce live experiment lineage, snapshot comparability and evidence before any verification. No verification writer exists.

## Code map (backend)

- state/models.py defines 13 SQLAlchemy 2 tables. state/database.py loads server-only settings and creates TLS PostgreSQL engines. state/auth.py verifies hosted Supabase asymmetric JWTs. state/dependencies.py shares the verified application boundary. state/repository.py centralizes active profile, site and role checks. state/service.py owns transactions, idempotent ingestion and activity. state/outbox.py provides internal lease and completion primitives.
- services/memory_router.py and memory/memory_service.py preserve existing legacy routing while allowing explicit tenant scopes. alembic.ini and migrations/env.py use a separate migration URL for online operations. migrations/versions/0001_state.py creates the relational schema and indexes. 0002_security.py installs Postgres-only grants and policies. The version table also lives in rankmemory. Alembic needs that schema and runtime role precreated.
- tests/test_auth.py and tests/test_state.py add 20 offline tests. scripts/check_rls.cjs runs the rendered SQL in disposable PGlite. requirements.in and requirements.txt pin direct and full dependencies. .env.example lists names and defaults. Keep all local values private.

## Authentication and authorization

Future HTTP routes inject Depends(application). A trusted Band adapter can resolve application_for_token using a user-bound Supabase access token held server-side. No model or client may pass a subject UUID, role, raw bank ID, trust flag or grant. Do not send tokens through prompts or tool arguments. The service constructor is an internal boundary. Resume with synchronous dependencies or a threadpool for blocking DB operations.

1. HTTPBearer or a trusted adapter supplies the token. Verifier uses the configured HTTPS project origin, exact /auth/v1 issuer, JWKS key ID, matching ES256 or RS256, signature, authenticated audience and role, iat, exp, nbf when present and a nonzero UUID subject. Anonymous and service-role tokens are rejected. User metadata is ignored. No passwords or signing secrets stored. Hosted custom domains and HS256 are intentionally unsupported. A cached public key can validate an unexpired token after logout. Use short access lifetimes and a revocation check for future sensitive actions.
2. Resolve the profile from sub, insert once on conflict and reject disabled users. Application.workspaces returns only owned or joined workspaces. Each operation uses a fresh session and transaction-local actor and workspace settings. Short workspace transactions take a PostgreSQL advisory lock to serialize membership changes and avoid concurrent duplicate imports. This coarse lock trades throughput for consistency.
3. Owners alone add existing profile UUIDs, change roles or remove members. Admins and owners register public sites. Analysts additionally have test ingestion alongside admins and owners. Viewers can read site records and history. Public registration describes the target's accessibility, never write authorization. This foundation requires authenticated workspace users even for public targets. Any future guest scan must be isolated from workspace state.
4. The runtime cannot grant ownership or promote a website. Only an independent future verification process may transition public → verified → authorized or revoked. require_modification_access checks active site, management role, owner grant, proof and validity interval. Even authorized status is only a prerequisite. Recheck immediately inside a future execution transaction with human approval bound to the exact version, connector scope and rollback plan. No execution is implemented.

### PostgreSQL security boundary

Postgres migration 0002 enables and forces RLS on all 13 application tables. Runtime rankmemory_app must be an independent NOSUPERUSER NOBYPASSRLS login with no inherited privileges or ownership. Connections reject a privileged role, schema-create rights or fewer than 13 active forced RLS tables. The migration role is privileged and can bypass RLS. Never use it at runtime. The staging runtime role passed the connection checks. Runtime only gets selected table/column grants. Activity is append-only for that role. No runtime writes to recommendation, experiment or measurement tables. No direct access through anon, authenticated or service_role grants. Keep the schema off PostgREST's exposed list.

Policies use transaction-local rm.actor and rm.workspace, set from verified identity and server authorization through bound SQL parameters. No tenant data is visible without context except the actor's own profile and workspace directory with actor set. RLS protects against missed filters. Anyone possessing the backend DB credentials can set these custom settings. Keep them server-only, never expose arbitrary SQL, and enforce membership in application services as well. The local embedded policy tests cannot prove actual hosted grants or network TLS behavior.

## Transactional workflow

```python
# Internal example after token verification, using already validated server inputs
client = application_for_token(access_token)
workspace = client.create_workspace("Editorial")
site = client.register(workspace, "https://acmecloud.io/")
key = client.ingest(workspace, site, report)
stored = client.analysis(workspace, site, key)
scope = client.memory_scope(workspace, site, test=True)
```

SQLAlchemy binds all user values. Only fixed migration table names are interpolated. Same site, environment and analysis ID with identical canonical JSON returns the existing UUID. A content mismatch raises Conflict. Issues, snapshot, activity and one outbox row commit together. No remote call occurs in these transactions.

Tenant bank keys use rm-v2-{test|live}- plus 40 SHA-256 hex characters of workspace UUID, website UUID and canonical domain joined with pipes. memory_scope compares the expected key with the persisted mapping before use. Keep legacy domain-only banks separate and unassigned. No cloning or migration. Member 2's domain, issue and URL identity now sits inside workspace and site scope.

For future synchronization use a trusted admin transaction with bind, claim one due scoped row under FOR UPDATE SKIP LOCKED, save the lease UUID and commit before any external work. Fetch the immutable snapshot and validated mapping, apply existing deterministic document IDs, verify acknowledgments, then finish in a fresh authorized transaction with the same lease. Five-minute expired leases can be reclaimed. Explicit failures retry exponentially, invalid records or five reported attempts go dead. Stale receipts are rejected. Use UTC timestamps. No worker or automatic dead-letter replay is provided. Delivery is at least once, never a distributed exactly-once guarantee. Live delivery must also explicitly enable live writes.

## Setup on Windows

**Do not apply remote changes until the owner explicitly approves the project and migration.** No remote setup is necessary for offline development.

1. Install Python 3.15.2 matching the local environment, Git and optionally Node for embedded testing. From the repository root, use the existing environment or create it on a fresh checkout.

```powershell
Set-Location D:\RankMemory\backend
if (-not (Test-Path .venv)) { py -3.15 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -m pip check
.\.venv\Scripts\python.exe -B -m unittest discover
.\.venv\Scripts\python.exe -B -m alembic heads
.\.venv\Scripts\python.exe -B -m alembic upgrade head --sql
```

The last command prints SQL only. Avoid logging an online connection string. These migrations assume a fresh private schema. Do not run downgrade on retained data. First test on disposable staging with backups.

2. In the [Supabase dashboard](https://supabase.com/dashboard) create a new project in the intended organization, select a region, generate a strong DB password and store it privately. Wait for provisioning. Copy the project URL from Connect or API settings, in the form https://PROJECT_REF.supabase.co without a trailing slash. Set SUPABASE_URL in backend/.env without replacing any existing values.
3. In Authentication enable the intended provider, configure email confirmation, Site URL and exact redirect allowlist for the future UI. Disable anonymous sign-ins. Under JWT signing keys select an active asymmetric P-256/ES256 or RSA/RS256 key. Verify the public JWKS endpoint from the project URL plus /auth/v1/.well-known/jwks.json. Existing legacy projects should follow the [official rotation procedure](https://supabase.com/docs/guides/auth/signing-keys). No anon, publishable, service_role, private signing key or shared secret is required by this backend. The future sign-in client will need the project's publishable key. Create two test identities and obtain their access tokens through normal Supabase sign-in only for approved staging tests.
4. In database settings enforce SSL, download the trusted CA certificate for the chosen connection and place it outside Git. Set DATABASE_CA_FILE to the absolute local CA path. Choose the dashboard's direct PostgreSQL connection or session-mode pooler when IPv4 requires it. Avoid transaction pooling with the current session search path. Use the exact host, port, database and username suffix shown by Connect. See [connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres).
5. Only after approval, in a fresh staging project's privileged SQL editor provision the private schema and login below. Generate a unique random password through a secure administrator session, for example psql's interactive password command. Do not paste passwords into scripts, chats or Git. Never grant membership in elevated roles to this login.

```sql
CREATE SCHEMA rankmemory;
REVOKE ALL ON SCHEMA rankmemory FROM PUBLIC;
CREATE ROLE rankmemory_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
```

```text
\password rankmemory_app
```

6. Configure DATABASE_URL for the runtime login. Use postgresql+psycopg://USER:PERCENT_ENCODED_PASSWORD@HOST:PORT/postgres with the dashboard connection values. Session pooler usernames typically use rankmemory_app.PROJECT_REF. No URL query parameters. The backend sets sslmode=verify-full, the CA file and a connection timeout. Use a separate protected process secret MIGRATION_DATABASE_URL with schema owner credentials only in the migration shell. Do not save a privileged URL in the runtime .env. Do not use DATABASE_URL for migrations.
7. **Online commands only after explicit migration approval** from backend, using that isolated privileged migration environment.

```powershell
.\.venv\Scripts\python.exe -B -m alembic upgrade head
.\.venv\Scripts\python.exe -B -m alembic current
Remove-Item Env:MIGRATION_DATABASE_URL
```

8. Confirm head 0002_security. Verify rankmemory_app has rolsuper=false and rolbypassrls=false, no schema creation privilege or privileged memberships. Test both Supabase identities with membership addition, revocation, same domain in unrelated workspaces, denied cross-reads and public write refusal. Verify connection reuse clears transaction context. Run service smoke tests with backend secrets only. No public FastAPI endpoints exist yet.

### Disposable embedded PostgreSQL policy test

Optional Node test dependency installed in a temporary directory only. No remote DB connection or credentials.

```powershell
npm.cmd install --prefix "$env:TEMP\rankmemory-pg-check-27be46c" --ignore-scripts --no-audit --no-fund @electric-sql/pglite@0.3.14
$env:NODE_PATH="$env:TEMP\rankmemory-pg-check-27be46c\node_modules"
.\.venv\Scripts\python.exe -B -m alembic upgrade head --sql | node scripts/check_rls.cjs
```

Local evidence includes 66 prior tests plus 12 SQLite service/migration tests and eight JWT/configuration tests using ephemeral keys and mocked key lookup. PGlite executed generated Postgres SQL with simulated Supabase roles, 13 active forced policies, viewer denial, membership revocation, attempted self-promotion, anonymous denial, workspace isolation and outbox leasing. Staging verification covered live JWKS, authenticated subjects, pooled Psycopg transactions, isolation and cleanup. The project owner manually confirmed the single `0002_security` row through Supabase SQL Editor. Resolve privileged CLI authentication before future migrations. Persistent Windows time synchronization remains unverified. Concurrent workers, upgrades against existing data and deployment remain outside this evidence.

## Phase 4 boundary

Member 2's proposed GET /api/audit?url=... and seo_citation_engine.py are unverified. No replacement crawler was added. Pass actual website JSON into the existing v1.1.0 validator. Preserve original report, page IDs, editorial evidence, methodology and availability. Retain null performance, current_rank, competitor data and unavailable citation metrics. A key being configured is never evidence of a successful call. The producer must label fallback data by actual origin, remove hardcoded competitor and brand examples, derive viewport and duplicate-title findings, disclose partial link coverage and reconcile the penalty cap. The unchanged fixture still warns about title length and scoring. Reject mislabeled source combinations. trusted_live must only come from trusted backend producer attestation. A plausible but falsely labeled report cannot be automatically detected from JSON. Until producer verification, use test storage.

Before arbitrary URL fetching, enforce http/https and allowed ports, reject credentials and ambiguous hosts, validate every resolved A and AAAA address, block loopback, private, link-local, reserved, multicast, metadata and internal networks, including IPv4-mapped IPv6. Bind connections to validated IPs with hostname/TLS validation to resist DNS rebinding. Disable automatic redirects or revalidate every hop. Apply equivalent restrictions to robots, sitemaps, links, browser subresources and Playwright, with an isolated egress firewall. Limit bytes, decompression, time, redirects, crawling scope and request rates. Disable local file access and ambient credentials. Redact query secrets and avoid retaining sensitive page contents. Follow [OWASP SSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

Provisional models remain NVIDIA Ultra primary, explicitly authorized Groq GPT-OSS 120B fallback/interactive, Kimi research only. Do not script guaranteed SEO improvements or memory-off failures in the demo. Require observed evidence.
