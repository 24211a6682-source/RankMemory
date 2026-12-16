# Phase 1 implementation report

## Integration boundary

The shared schema and sample are byte-locked by SHA-256 regression tests. The validation service loads the original schema and checks every audit before creating a bank. It registers application-specific HTTP(S) and timezone-aware date-time checks on its own validator. Other consumers of bare jsonschema FormatChecker still need their own format support.

Use `services.analysis_validator.validate_analysis(report)` to obtain the canonical host and warnings. Invalid input raises ValueError. No input fields are rewritten. The sample produces warnings about its homepage title length and overall SEO score. The formula check applies only to the exact documented sample formula. No arbitrary formula is evaluated.

Phase 1 site identity means a fully qualified DNS host, lowercased and IDNA encoded. One trailing DNS dot is removed. Subdomains remain distinct. The scheme and port do not define separate banks. Credentials, non-web schemes, bare hosts and IP literals are rejected. URL checks do not establish site ownership or provide network request security. No crawl is performed.

Target and page hosts must match. Issues and score rows must reference analyzed page URLs exactly. Repeated issue ID and URL pairs are rejected because their existing document keys would collide. The declared source origins must match the report mode. At least one source must be usable. Unavailable metrics remain unknown. Metadata, query counts, rates, scores and crawl totals are checked where the contract supplies enough context. A declared origin is still a producer assertion. Authenticating the producer and binding individual measurements to signed or independently collected snapshots are future work.

## Memory policy

Create one MemoryService per authorized site and environment. Do not expose bank IDs or allow clients to choose scope, test mode or write permissions. These are internal application decisions. For an existing test bank a read-only call pattern is shown below. It makes no create or retain call.

```python
from memory.memory_service import MemoryService
from services.memory_router import MemoryScope

scope = MemoryScope("acmecloud.io")
service = MemoryService(scope)
try:
    result = service.recall_structured(scope.bank_id, "Previous optimization outcomes")
finally:
    service.close()
```

- The no-argument constructor is for existing single-site scripts. Its first successful site selection binds a test scope. Unbound reads and live writes are denied.
- Synthetic and hybrid reports always route to test. Live inputs default to test in scripts. A live scope rejects synthetic and hybrid writes. Live writes require an explicit live scope and a separate boolean capability, disabled by default.
- Free-form retain is restricted to unverified test notes. Audit and outcome paths validate records before the SDK is called. Bank and synchronous retention acknowledgments must match. Multiple issue writes are not a transaction. A transport failure may leave a partial audit. Future orchestration should maintain an outbox and reconcile acknowledgments.
- Existing canonical bank IDs and audit and experiment document key formulas are unchanged. A historical spelling such as a trailing-dot host can be selected explicitly with the read-only legacy_domain option on MemoryScope. It must normalize to the same website. The old generic smoke bank is untouched. Future smoke writes use a domain-specific example.com test bank.
- Structured recall preserves IDs, document references, timestamps, metadata, tags, source fact links and truncation state when available. Conflicting site or environment metadata fails closed. Older records without metadata remain readable with unknown provenance. Neither retrieved text nor reflection certifies evidence.
- Domain routing is not tenant authorization. Before onboarding multiple customers, bind scopes to authenticated tenant/site memberships. Assign legacy banks to verified owners explicitly. Different tenants monitoring the same domain need distinct bank assignments, with no automatic access to the legacy namespace.

## Outcome rules

Nonblank identities, evidence and sources are required. Only aware times are accepted and normalized to UTC. Nonfinite values, unsupported fields and mismatched hosts are rejected. Classified outcomes need at least one comparable metric. Lower search positions are favorable, higher scores, clicks and citation rates are favorable. Neutral requires exact equality across measured pairs. Mixed directions require inconclusive until a predeclared primary metric and tolerance policy exists. Missing evidence cannot be converted into a fabricated measurement.

External outcome input cannot assert measurement or causal verification, even when marked live. Build independent verification from immutable before/after snapshots in a later phase. Keep observational classification separate from causality.

## External capability checks

- NVIDIA GET /v1/models returned HTTP 200 without authentication. Among the three exact requested IDs only nvidia/nemotron-3-ultra-550b-a55b appeared. NVIDIA marks the [Super](https://build.nvidia.com/nvidia/nemotron-3-super-120b-a12b) and [GPT-OSS](https://build.nvidia.com/openai/gpt-oss-120b) endpoints deprecated. [Ultra API example](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b).
- Groq GET /openai/v1/models returned HTTP 401 without authentication. [Groq documents strict output](https://console.groq.com/docs/structured-outputs) for openai/gpt-oss-120b. Neither provider had a local key. No inference, quota, JSON quality or latency claim was tested.
- [Band Desktop installation](https://docs.band.ai/band-desktop/install) and [agent MCP configuration](https://docs.band.ai/band-desktop/agents) were checked. No local CLI or daemon was detected. Install and sign in to Desktop, verify the CLI and daemon under Settings > General, then run band daemon status and band doctor locally. Use an agent with a Band ID, open Agent actions > MCP > Add server, configure the future RankMemory MCP server and restart the session if requested. Validate discovery, a scoped read and a denied cross-site call. The exact custom transport and handshake still require live verification. The Band-provided MCP server exposes Band tools in the opposite direction.
- No remote Hindsight operations were executed. The offline suite uses the installed SDK signatures and response models with a mock client.

## Product architecture decisions pending approval

Use PostgreSQL for transactional tenant membership, analyses, approvals, execution history, experiments and a durable outbox. Keep Hindsight as the primary experience and learning store. Supabase managed Postgres and Auth are candidates if hosting, identity, residency and pricing requirements fit. Validate token issuer and audience and check membership for every site operation. Use least-privileged database roles and tenant row policies. Avoid privileged service credentials in clients. See [Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security).

Use SQLAlchemy and reviewed Alembic migrations when adding durable application state. Choose one migration authority. Start scheduled work with durable job records, leases, bounded retries and idempotency. Add a broker and dedicated queue framework when measured concurrency or delivery guarantees warrant it. No persistence, authentication or worker dependencies were added in this phase.
