<p align="center">
  <img src="docs/assets/rankmemory-logo.svg" alt="RankMemory stacked-layer logo" width="96">
</p>

# RankMemory

SEO intelligence and evidence-grounded optimization that remembers previous experiments.

<p align="center">
  <a href="https://rankmemory-frontend.vercel.app">Live dashboard</a> ·
  <a href="https://rankmemory-frontend.vercel.app/comparison">Comparison Lab</a> ·
  <a href="https://rankmemory-api.onrender.com/health/ready">API readiness</a> ·
  <a href="https://github.com/vectorize-io/hindsight">Hindsight</a>
</p>

RankMemory connects real website observations, AI recommendations, human approval and historical outcomes. A conventional SEO audit identifies problems at one point in time. An agent encountering the same finding later can benefit from knowing what was attempted, which evidence was recorded, and whether a repeated tactic deserves further review.

The project began at **Hack with Hyderabad 4.0**, under the theme **AI Agents That Learn Using Hindsight**. Vectorize Hindsight retrieves past outcomes, and Band AI Desktop provides conversational access through MCP. The original ambition was a complete optimization loop. Today, public crawling and selected-provider inference are implemented. Execution uses an isolated adapter, and historical outcome measurements are synthetic.

| Verified milestone | Evidence |
| --- | --- |
| Real three-page audit | Vintage Vibe Events, score 95/100, 12 sitemap URLs discovered, 18 December 2026 |
| Historical learning loop | Actual Hindsight retention and recall supplied a negative synthetic outcome, and policy paused the tactic |
| Regression suite | 149 backend tests passed on application commit `06b2978` |
| Hosted service | Render revision `06b2978` verified Live; Vercel accessible |

> **Public test workspace:** the current browser creates a shared restricted identity. Use public websites and non-sensitive synthetic observations. Approved execution changes isolated state only.

## Table of contents

- [Quick start](#quick-start)
- [Original vision and commitments](#original-vision-and-commitments)
- [Feature implementation status](#feature-implementation-status)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Intelligence engine](#intelligence-engine)
- [Hindsight integration and learning methodology](#hindsight-integration-and-learning-methodology)
- [Real-world website testing](#real-world-website-testing)
- [Band AI Desktop and MCP](#band-ai-desktop-and-mcp)
- [Quick SEO scan and Fix Packs](#quick-seo-scan-and-fix-packs)
- [Development journey](#development-journey)
- [Failures, Limitations and Lessons Learned](#failures-limitations-and-lessons-learned)
- [Security and ethical safeguards](#security-and-ethical-safeguards)
- [Install and local development](#install-and-local-development)
- [Deployment](#deployment)
- [Testing and verification](#testing-and-verification)
- [Future roadmap](#future-roadmap)
- [Contributors and acknowledgments](#contributors-and-acknowledgments)
- [Contributing](#contributing)
- [License](#license)

## Quick start

1. Open the [live dashboard](https://rankmemory-frontend.vercel.app), create a test workspace, and register a public HTTPS website.
2. Select **Run audit** and inspect metadata, findings, keywords and source availability.
3. Under **Recommendations**, choose a model and memory strategy. Generate a plan or run a read-only comparison.
4. Review a reversible preview, approve and authorize isolated execution. Record a labeled synthetic outcome, sync to Hindsight and inspect recall from the memory timeline.

To check the hosted deployment without credentials, run this example from PowerShell.

```powershell
$api = 'https://rankmemory-api.onrender.com'
$ready = Invoke-RestMethod "$api/health/ready" -TimeoutSec 120
$info = Invoke-RestMethod "$api/health" -TimeoutSec 120
$recordings = Invoke-RestMethod "$api/preview/learning" -TimeoutSec 120
$ready.status
$info.audit_mode
$info.preview_mode
$recordings.Count
```

Verified output (18 December 2026):

```text
ready
real
groq
2
```

The public comparisons replay two recorded experiments. New comparisons use provider calls. See [local install](#install-and-local-development), [deployment settings](docs/phase-11-deployment.md) and [historical handoff](RankMemory_Codex_Handoff.md).

## Original vision and commitments

The [original handoff](RankMemory_Codex_Handoff.md) and [Member 2 proposal](docs/RankMemory_Member2_Handoff.md) describe a split between website intelligence and a memory-based decision agent. The original producer was to supply evidence-backed JSON covering technical SEO, content and keywords, rankings, AI citations, competitors and performance. The agent would recall previous successes and failures, reason over changes, require authorization, execute, remeasure and retain outcomes, with rollback available.

The longer-term product envisioned independent measurement sources, scheduled or repeated reanalysis, controlled comparison with stateless/direct-history baselines, tenant-scoped identity and persistence, a dashboard, Band MCP tools and hosted deployment. The initial event time constraint influenced scope. External measurement modules and production write connectors remain unfinished.

## Feature implementation status

Status categories reflect verified production or local implementation, partial implementation, implementation without independent verification, experimental work, failed or discontinued work, deferred work, and work not implemented.

Earlier hosted tests are explicitly historical evidence. They cannot establish independent verification of every subsequent revision.

| Feature | Original objective | Current status | Implementation details | Limitations / evidence |
| --- | --- | --- | --- | --- |
| Real website analyzer | Public crawling | Implemented and verified in production | Authenticated aiohttp/BeautifulSoup service, v1.1.1 | Earlier hosted Vintage Vibe audit scored 97 on two pages |
| SEO scoring | Explainable score | Implemented and verified in production | Static-rule weighted page scoring | Heuristic, no measured rankings or traffic effect |
| Metadata extraction | Titles, descriptions, headings, canonical, Open Graph | Implemented and verified locally | Static HTML extraction | Current three-page evidence below; no JS rendering |
| Keywords and content | Keyword intelligence and gaps | Partially implemented | Word counts, excerpts, frequency and intent heuristic | No search volumes, ranks or real gaps |
| Technical SEO | Indexing and technical checks | Partially implemented | HTTPS, viewport, robots, JSON-LD, H1, titles and links | Core Web Vitals unmeasured |
| Sitemap and robots.txt | Discovery and respectful crawling | Implemented and verified locally | Parsed robots and bounded sitemap discovery | 12 URLs discovered; three analyzed |
| Broken links | Detect faulty internal URLs | Implemented and verified locally | Sampled 404/410 responses, capped deduction | Full-site link graph unavailable |
| Search rankings | Track keyword positions | Deferred | Nullable contract fields | No SERP provider |
| Organic traffic | Track clicks/impressions | Deferred | Outcome schema can represent comparable metrics | No Search Console or analytics connector |
| AI citations / GEO | Measure AI mentions and citations | Partially implemented | Citation contract and JSON-LD findings | Real query results and citation rates unavailable |
| Competitor intelligence | Compare external sites | Not implemented | Contract supports competitor data | Real analyzer returns null |
| Workspace management | Tenant project CRUD | Implemented and verified locally | Create/list/rename, soft delete and counts | Hosted create/list verified; latest rename/delete not retested hosted |
| Website management | Register/edit/remove | Implemented and verified locally | Name/domain validation, edit/remove and test-bank cleanup | Hosted registration verified; latest edit/remove not retested hosted |
| Authentication | JWT sign-in and scoped access | Implemented and verified in production | Earlier Supabase JWT login; current session endpoint tested | Browser now has shared test identity; per-user dashboard deferred |
| Tenant isolation | Prevent cross-tenant access | Implemented and verified in production | Scoped app checks, restricted runtime, forced RLS | Historical two-user test; shared identity exposes its own data to visitors |
| Model selection | Three selectable targets | Implemented and verified locally | GPT-OSS, Nemotron and Kimi | All three called locally; hosted NVIDIA availability not independently verified |
| Memory strategy selection | None, direct, Hindsight | Implemented and verified locally | Three inference arms | Earlier hosted loop used recalled evidence and deterministic rules |
| Model comparisons | Compare providers on fixed evidence | Implemented and verified locally | Three-model endpoint, explicit failed arms | Small experiment, no superiority claim |
| Memory comparisons | Hold model fixed | Implemented and verified locally | Live endpoint and recorded public lab | Results include ties and evidence-only changes |
| Learning quality / superiority | Improve decisions from retrieved history | Experimental | Controlled comparisons report action changes and evidence references | Small synthetic corpus; direct and Hindsight tied in recorded runs |
| Hindsight retain and recall | Durable relevant history | Implemented and verified in production | Test-bank retain, source facts, provenance checks | Historical Phase 12 loop and isolated retry test; no customer live-bank learning |
| Live memory namespace | Separate real measurements from test data | Implemented but not independently verified | Router and schema distinguish live and test | The current application uses test banks; live-bank writes remain unverified |
| Recommendation evidence validation | Ground issue/page/action and citation | Implemented and verified locally | Strict schema and locally reconstructed evidence | Invalid responses rejected; no external causality verification |
| Recommendations | Actionable plans | Implemented and verified in production | Base Groq plan observed on live audit | Three-model historical inference verified locally |
| Human approval | Immutable controlled review | Implemented and verified in production | Hash-bound approval, expiry and authorization | Historical explicitly approved isolated execution |
| Website authority | Verify authorization | Partially implemented | Owner grants/revokes scoped test authority with expiry | Real ownership proof connector absent |
| Change previews | Explain before/after | Implemented and verified locally | Escaped HTML, structured changes and advisory-only operations | Title preview validated locally; proposal only |
| Isolated execution | Reversible safe application | Implemented and verified in production | Offline test adapter and idempotency | No public website write |
| Production website modification | Authorized CMS/site edits | Not implemented | No general-purpose write connector | Ownership, scoped credentials, publication and rollback verification needed |
| Outcome measurement | Before/after metrics | Partially implemented | Synthetic input, classification and durable outcomes | Independent longitudinal measurements absent |
| Rollback | Restore previous change | Implemented and verified in production | Restore prior isolated state, recorded history | No live CMS rollback |
| Band MCP tools | Conversational agent access | Implemented and verified locally | Eleven tools on integration branch; nine existing plus two ephemeral scan tools | Historical actual Band chat checked two tools; new tools not manually invoked in Band |
| Quick SEO scan and Fix Pack | Read-only homepage checks and downloadable HTML proposal | Implemented on integration branch | Protected static crawl, eleven-rule score, offline ZIP | Static HTML only; local score simulation, no website changes |
| Frontend and responsiveness | Usable dashboard | Implemented and verified locally | Joulo-inspired bento UI, charts, dialogs, motion | Latest DOM and build checked; complete visual/mobile acceptance unverified |
| Separate Member 2 service | External website producer | Failed or discontinued | Initial contract client replaced by own crawler | Endpoint unavailable; deeper delivery failure cause unknown |
| Deployment | Hosted web/API/database | Implemented and verified in production | Vercel, Render, Supabase, Hindsight | Exact Render revision confirmed, Vercel commit not independently established |

## Architecture

```mermaid
flowchart LR
    U["Browser"] --> FE["Vercel: React / Vite"]
    B["Band AI Desktop"] --> MCP["Local stdio MCP"]
    FE -->|"HTTPS, shared test bearer"| API
    MCP -->|"HTTPS, user JWT"| API
    subgraph R["Render: Docker"]
        API["FastAPI: auth, workspace, audits, plans"]
        C["Private aiohttp + BeautifulSoup analyzer"]
        API -->|"private bearer / loopback"| C
    end
    C --> W["Public HTTPS sites"]
    API --> Auth["Supabase Auth / JWKS"]
    API <-->|"scoped transactions"| DB[("Supabase PostgreSQL / RLS")]
    API --> G["Groq"]
    API --> N["NVIDIA inference"]
    API <-->|"scoped retain / recall"| H["Vectorize Hindsight"]
```

The browser obtains a server-issued shared test session by default, while API clients can use Supabase JWTs. The backend authorizes workspace/site access before dispatch, validates reports and stores audit digests with source availability. Inference consumes indexed findings with optional scoped history. The server validates choices, applies safety rules and constructs previews.

```mermaid
flowchart TD
    A["Register site / audit snapshot"] --> I["Select model and memory strategy"]
    DB[("Scoped outcome records")] --> I
    H["Hindsight source facts"] --> V["Verify document ID, scope, provenance"]
    V --> I
    I --> M["Model choices"]
    M --> P["Validate and apply safety policy"]
    P --> Q["Persist plan / review preview"]
    Q --> R{"Human decision"}
    R -->|"Reject"| J["Record rejection"]
    R -->|"Approve + owner authority"| E["Isolated execution"]
    E --> RB["Rollback available"]
    E --> O["Synthetic before/after observations"]
    O --> T["Outcome + outbox in one transaction"]
    T --> L["Lease pending work"]
    L --> H
    L --> S{"Receipt / acknowledgement"}
    S -->|"Failure"| X["Retry with same document identity"]
    X --> L
    S -->|"Success"| Z["Sent"]
```

Independent search analytics, live modification connectors, scheduled experiments and longitudinal measurement are future components. See [architecture review](docs/rankmemory-pre-phase4-architecture-review.md) for the earlier proposal.

| Path | Responsibility |
| --- | --- |
| [frontend/src/](frontend/src/) | Dashboard, charts, comparisons, workspace/site UI |
| [backend/api.py](backend/api.py) | HTTP routes, audit, readiness and replay |
| [analyzer/](analyzer/) | Private crawler, extraction and score |
| [backend/services/](backend/services/) | Evidence validation, plans, execution and outcomes |
| [backend/state/](backend/state/) | Scoped persistence, authority, idempotency and outbox |
| [backend/memory/](backend/memory/) | Hindsight SDK wrapper and provenance |
| [backend/llm/](backend/llm/) | Provider configuration and schema checks |
| [backend/band_mcp.py](backend/band_mcp.py) | Eleven tools (integration branch) |
| [backend/migrations/](backend/migrations/) | Database and RLS history |

## Technology stack

Versions use the repository manifests or resolved lockfile used by the current local build.

| Layer | Technology |
| --- | --- |
| Web | React 19.3.1, Vite 7.3.8, TypeScript 5.9.3, Tailwind CSS 4.3.5, React Query 5.108.7 |
| UI | Motion 15.0.3, Lucide React 0.575.0, local React Bits-inspired Stepper, SpotlightCard, CountUp and AnimatedList; Joulo-inspired layout |
| API | Python 3.15, FastAPI 0.168.1, Uvicorn 0.58.0, Pydantic 2.14.4, HTTPX 0.29.0 |
| Crawler | aiohttp 3.14.5, BeautifulSoup 4.15.0, Protego 0.7.0 |
| Storage | PostgreSQL via Supabase, SQLAlchemy 2.0.59, Alembic 1.20.1, Psycopg 3.3.10 |
| Inference | Groq and NVIDIA OpenAI-compatible APIs |
| Memory | Vectorize Hindsight SDK 1.3.2 |
| Agent interface | Band AI Desktop, MCP SDK 1.30.0, keyring 25.7.0 |
| Hosting | Vercel Hobby, Render Free, Docker Python 3.15-slim, Supabase |
| Tests | Python unittest, SQLite/ASGI, Node DOM interactions, jsdom and axe-core |

Sources: [frontend manifest](frontend/package.json), [frontend lockfile](frontend/package-lock.json), [backend requirements](backend/requirements.txt), [crawler requirements](analyzer/requirements.txt), [MCP requirements](backend/requirements-mcp.txt). React Bits patterns were adapted locally, rather than installed as a runtime package.

## Intelligence engine

| Model | Provider | Exact configured identifier | Selector |
| --- | --- | --- | --- |
| GPT-OSS 120B | Groq | `openai/gpt-oss-120b` | `gpt-oss` |
| Nemotron 3 Ultra 550B A55B | NVIDIA | `nvidia/nemotron-3-ultra-550b-a55b` | `nemotron` |
| Kimi K3.1 Pro | NVIDIA | `moonshotai/kimi-k3.1-pro` | `kimi` |

The model allowlist lives in [intelligence_plans.py](backend/services/intelligence_plans.py). The selected-model path uses `RM_PREVIEW_MODE=groq` even for NVIDIA targets when credentials are configured. Inference receives ordered finding indexes, severity, permitted fix codes and synthetic outcome labels. Exact page and issue matching happens locally. Returned choices must satisfy the strict schema, allowed action and expected citation (the first matching historical reference, or the literal none). Local rules pause a negative, mixed or inconclusive historical tactic. Unsupported changes remain advisory.

Model comparisons hold audit, history, prompt, temperature 0, schema and 2,048-token cap constant across targets; provider default reasoning may differ. Memory comparison holds model and settings constant. Both perform three read-only inferences. A separate validated inference creates a persisted plan. Failed arms remain visible. The selected path uses zero retries and no automatic model substitution; the general transport has configurable retries/fallback for other explicit workflows.

### Three-model benchmark (17 December 2026)

The [Phase 2.1 report](docs/phase-2.1.md) and [portable results](docs/phase-2.1-results.json) document eight frozen scenarios, direct fixture history and separate recovery attempts. Median valid-call times exclude failures and waiting.

| Model | First valid / strict pass | Final valid / strict pass | Expected action matches | Median valid seconds |
| --- | ---: | ---: | ---: | ---: |
| Nemotron Ultra | 8 / 3 | 8 / 3 | 8/8 | 20.22 |
| GPT-OSS | 4 / 1 | 8 / 2 | 7/8 | 1.99 |
| Kimi | 1 / 1 | 5 / 5 | 5/5 answered | 65.46 |

Groq rate limits, Kimi HTTP 503s and a shared NVIDIA account confounded comparison. Recovery allowed one additional request for eligible rejections. There was no blinded human evaluation or proof of model superiority.

### Integrated model verification (18 December 2026)

| Model with actual Hindsight recall | Validated actions | Observed inference |
| --- | ---: | ---: |
| GPT-OSS | 5/5 | 1,186 ms |
| Nemotron | 5/5 | 8,534 ms |
| Kimi | Provider unavailable initially; 5/5 on separate retry | 41,362 ms on retry |

An initial GPT-OSS response failed citation validation. Nested per-finding references passed on the revised run without relaxing validation. All successful revised arms used the frozen AcmeCloud audit and three retrieved synthetic experiments and chose the same five actions. See [intelligence workflow evidence](docs/intelligence-workflow.md). Individual timings do not establish relative decision quality or current hosted NVIDIA availability.

## Hindsight integration and learning methodology

[Hindsight](https://hindsight.vectorize.io/) complements relational storage as the retrieval service. The [memory router](backend/services/memory_router.py) derives v2 bank IDs from a hash of workspace, website and domain, with separate test/live namespaces. Current learning writes scoped test-bank outcomes. Legacy domain-only bank identifiers are not automatically assigned across tenants.

- **Retention:** an outcome includes experiment and page identity, prior and updated values, comparable metrics, time, evidence and provenance. Recording queues delivery in the same DB transaction. Sync leases a due item, releases the lock, calls synchronous retain with a stable SHA-256 of domain and experiment ID and checks the receipt/lease. Failed deliveries retry with backoff or enter a dead state. A remote-success/local-ack-failure case was verified with one retained document and the same fact IDs.
- **Recall:** the SDK requests structured source facts. Document ID, bank, domain, environment, data mode, type and experiment metadata must match scoped local outcomes. Only exact issue/page matches enter inference. A verified missing-bank response can return empty history; unrelated errors fail closed.
- **Classification:** only metrics present before and after are compared. Higher scores, clicks and citation rates or lower average search positions are favorable. Mixed directions or absent comparable measurements are inconclusive. Neutral means unchanged. Unsupported measurement or causal-verification claims are rejected.
- **Decision adaptation:** historical context may change an action, add a reference or produce a tie. The model's weights stay unchanged. Deterministic policy can pause a tactic even if the model selected a fix.

| Memory strategy | Input |
| --- | --- |
| No memory | Audit findings alone |
| Direct history | Up to 50 most recent scoped candidate outcomes, matched by issue and page |
| Hindsight retrieval | Candidate records selected using actual provenance-verified recall |

### Controlled learning results

| Run | No history | Direct history | Hindsight | Observed outcome |
| --- | --- | --- | --- | --- |
| Phase 5B, 17 December | 5 actions / 2.232 s | 5 / 1.229 s | 5 / 1.328 s | Actions tied, one evidence-only change |
| Phase 6, 17 December | Gather / avoid / test | Test / avoid / gather | Test / avoid / gather | Two changed vs baseline, history arms tied |
| Repeat, 18 December 09:26 UTC | 5 / 2.154 s | 5 / 3.652 s | 5 / 1.775 s | All tied, one evidence-only change |
| Revised GPT-OSS, 18 December | 5 / 1.220 s | 5 / 1.729 s | 5 / 1.186 s | All tied, one matching evidence reference |

All examples use synthetic histories. Phase 5's initial direct/retrieved arms failed recommendation validation; the corrected comparison is listed. Phase 6's initial no-memory response failed reason validation; the complete repeat is shown. Sources: [Phase 5](docs/phase-5-implementation-report.md), [Phase 6](docs/phase-6-implementation-report.md), [initial replay](frontend/learning-initial.json), [successful replay](frontend/learning.json), [controlled comparison JSON](docs/controlled-comparison.json), [revised integration](docs/intelligence-workflow.md).

In a separate historical hosted loop on 18 December, example.com had a missing meta description. Groq recommended drafting one; an explicit approval authorized one isolated change. A synthetic decline from 67 to 60 was classified degraded. Actual retain and recall returned two facts tied to that outcome. The next plan's deterministic policy advised pausing the tactic and collecting independent evidence. Rollback and authority revocation completed. [Phase 12 verification](docs/phase-12-verification.md).

Direct history and Hindsight performed equally in these small comparisons. Hindsight superiority and genuine SEO uplift remain unestablished.

## Real-world website testing

### Vintage Vibe Events

The deployed audit during rollout of `de72c55` returned 97/100 across two pages and persisted successfully. A fresh local read-only crawl of [vintagevibeevents.in](https://vintagevibeevents.in) at **2026-12-18 15:59:48 UTC** on application commit `06b2978` discovered 12 URLs, analyzed three and scored 95/100. The [sanitized evidence artifact](docs/assets/vintage-vibe-audit.json) records observations and deterministic previews.

| Page | Title length | Description length | Words | Missing alt |
| --- | ---: | ---: | ---: | ---: |
| Homepage | 46 | 208 | 913 | 0/13 |
| /events | 78 | 180 | 698 | 0/13 |
| /work | 39 | 139 | 109 | 0/0 |

- The bare domain redirects to `www`. The crawler follows the validated canonical counterpart with independent DNS and robots checks.
- Robots returned HTTP 200 and permitted the root. The sitemap listed 12 URLs. All three sampled canonical tags reference the non-www host while the fetched origin uses `www`. This inconsistency deserves review; ranking impact was unmeasured.
- The events page's 78-character title repeats the brand suffix. The actual title-length finding produced a reversible preview, “Event Categories & Add-On Services — Vintage Vibe Events”.
- Homepage and events descriptions were present but long (208 and 180 characters). The current missing-description rule did not flag these lengths.
- The portfolio page had 109 words, triggering a short-content finding and advisory-only preview. Its Open Graph title and description were present while its Open Graph image was absent; the analyzer extracts these tags but has no dedicated Open Graph scoring rule.
- All HTML images sampled had an alt attribute. Presence alone does not establish useful alt text.

**Separate 12-page scan:** a full 12-page scan was mentioned in project discussion. Its report is absent from the repository and has not been independently verified. Sitemap discovery is distinct from a full 12-page audit. The evidence artifact was generated using the current crawler and local preview builder, without provider inference, hosted database writes or site modifications. RankMemory has not deployed proposed optimizations to this live website. Actual SEO uplift is unmeasured.

### Earlier public crawler benchmarks

| Target | Pages analyzed | Internal score | Findings |
| --- | ---: | ---: | ---: |
| `www.python.org` | 2 | 92 | 2 |
| `example.com` | 1 | 47 | 5 |
| `example.org` | 1 | 47 | 5 |

Historical [Phase 4B verification](docs/phase-4b-implementation-report.md) used locally signed ES256 tokens and isolated SQLite snapshots. Example.com produced five validated GPT-OSS recommendations in 943 ms with no supplied history.

## Band AI Desktop and MCP

Band offers conversational access to existing API routes via the [local MCP adapter](backend/band_mcp.py). The eleven tools on the integration branch use authenticated requests, returning `{ok, status, data}` or sanitized `{ok, status, error}` envelopes. Workspace and site IDs are UUIDs discovered from permitted responses.

| Tool | Inputs | Output / behavior |
| --- | --- | --- |
| `list_workspaces` | None | Permitted workspace IDs and names |
| `list_websites` | workspace_id | Sites, role and configuration |
| `create_audit` | workspace_id, website_id, max_pages (1–3, default 3), include_citations, include_performance | Persisted snapshot; may contact a public site |
| `list_audits` | workspace_id, website_id | Snapshot history |
| `get_audit` | workspace_id, website_id, audit_id | Scorecard and provenance |
| `recall_memory` | workspace_id, website_id | Filtered test-bank facts |
| `generate_recommendations` | workspace_id, website_id, audit_id, history, optional model | Validated preview, supported history depends on mode |
| `compare_memory` | workspace_id, website_id, audit_id, optional model | Three scoped memory arms with model specified; legacy fixture comparison otherwise |
| `compare_models` | workspace_id, website_id, audit_id, history (default hindsight) | Three model arms on same history |
| `quick_scan` | url | Ephemeral eleven-rule public HTTPS homepage scan |
| `generate_fix_pack` | url | Offline HTML simulation summary; download the ZIP from the dashboard |

Band uses the Supabase user token, verified against JWKS. Windows Credential Manager entries are scoped to the API and Supabase project origins. Token renewal requires another private interactive login, and credentials never enter tool arguments or results. Backend role/site checks remain authoritative. Band exposes no approval or execution tool.

Example prompt: “List my workspaces, ask which to use, list websites, retrieve my chosen site's latest audit and recall related outcomes. Ask before running an inference comparison.”

Phase 11 discovery and `list_audits` succeeded using a separate stdio client against deployed HTTPS. Phase 12 verified actual Band chat invocations of `recall_memory` (two facts for one synthetic experiment) and `generate_recommendations` (five Groq actions). Automated current tests exercise eleven tool registrations, routing, discovery, invalid responses and tenant denial. Manual chat invocation of the two new tools remains unverified. Follow [Band setup](#band-mcp-setup) below.

## Quick SEO scan and Fix Packs

Open **Quick scan** in the existing dashboard, enter a public HTTPS homepage and run the scan. A real protected analyzer is required. The eleven weighted checks cover metadata, headings, image alt attributes, parsed JSON-LD, sitemap, social metadata, canonical, viewport, language and robots. Their score is distinct from the multi-page audit score. Unknown sitemap availability is shown explicitly.

Generate a Fix Pack to download a fresh, inert HTML snapshot, its local proposed edits, a changes document and a reparse report. The ZIP contains `index.before.html`, `index.patched.html`, `CHANGES.md` and `rescan-report.json`. Browser scripts, active resources and forms are removed; retain the original site as the reference for any manual editing. Local before/after scores are heuristic measurements only. No site changes, SEO uplift, memory retention or persisted audit are implied. Continue in Overview for the authorized workspace audit and intelligence workflow.

See the [integration review](docs/friend-integration-report.md) for source comparison, local verification and limitations. The integration branch is pending review and has not been deployed.

## Development journey

<details>
<summary><strong>Original twelve development phases and verification history</strong></summary>

| Phase / commit | Objective and implementation | Historical verification / problems / limitations |
| --- | --- | --- |
| 1 – `2bf072d` | Schema validation, outcome model, Hindsight scope/provenance | 30 offline tests; original domain routing lacked tenant authorization; provider credentials initially absent. [Foundation](docs/phase-1.md) |
| 2 – `27be46c` with Phase 2.1 | Shared model client, benchmark, typed evidence and probes | Missing keys/deprecated models, later rate limits and validation gaps. [Phase 2](docs/phase-2.md), [2.1](docs/phase-2.1.md) |
| 3 – `dab22bd`, `03a01fb` | Supabase identity, 13 scoped tables, RLS and outbox | Hosted auth/role and rollback cleanup passed. Privileged CLI auth failed; owner manually checked 0002_security. Persistent clock synchronization unverified. [Report](docs/phase-3-final-verification.md) |
| 4 – `d03e2d9`, `e015688` | Contract intake then standalone real crawler | Gate A offline passed across runs; unavailable Member 2 endpoint replaced. Three public sites and 106 tests; potential orphan profile after first verifier isolation issue. [4A](docs/phase-4-implementation-report.md), [4B](docs/phase-4b-implementation-report.md) |
| 5 – `fa56a1b`, `b285a07` | Groq previews and real Hindsight retrieval | Invalid references corrected with strict literal none. Five valid actions per arm; tied recommendations. [Report](docs/phase-5-implementation-report.md) |
| 6 – `cb5e0d4` | Positive/negative/neutral synthetic learning comparisons | Initial no-memory reason failed; repeat changed two decisions vs baseline, history arms tied; 109 tests. [Report](docs/phase-6-implementation-report.md) |
| 7 – `b69493e`, `b31439f` | React UI, Supabase login, workspace/site and memory API | Local browser verification, hosted disposable confirmation/login; first link expired, recovery rate-limited. Later shared-session UI superseded initial login. [Report](docs/phase-7-implementation-report.md) |
| 8 – `2dba267`, `aeeb897` | Six-tool authenticated Band MCP | Missing bank handling added, later narrowed to exact bank errors. [Report](docs/phase-8-implementation-report.md) |
| 9 – `3c33d42`, `c147992`, `8cc2202` | Authority, immutable hash approvals, isolated execution and rollback | RLS and row locking corrected; actual website connectors remain absent. [Migration](docs/phase-9-migration.sql) |
| 10 – `6447bd0` | Synthetic outcome, durable outbox and feedback loop | Classified outcome, sync and recall exercised; independent SEO measurement remains absent. [Migration](docs/phase-10-migration.sql) |
| 11 – `1aafa92`, `0200a5d` | HTTPS deployment and Band connectivity | HTTPS, CORS, readiness and stdio verified; free cold starts, manual renewal. [Report](docs/phase-11-verification.md) |
| 12 – `4bd2d05`, `d5e6f04` | Production learning loop, rollback, tenant isolation and reliability | Duplicate fallback fixed; actual Hindsight retain/recall of synthetic outcome and Band chat passed. 134 tests historically. [Report](docs/phase-12-verification.md) |

</details>

<details>
<summary><strong>Post-phase refinements</strong></summary>

| Commit(s) | Implemented | Verification or limit |
| --- | --- | --- |
| `a064639`, `386df27`, `860f1f6`, `19a0407` | Scope drafts per execution, whole-word meta draft, public replay, progress and accessibility | Historic DOM/CSS checks; visual coverage partial |
| `0bfc5cc`, `3d968fe` | Band discovery, controlled Groq comparison | Actual Hindsight read-only recall; five tied decisions, one evidence-only change |
| `7a994cc` | Three selectable models, memory/model comparisons and ninth MCP tool | Three actual local providers, Kimi retry, strict citation fix and safety policy tested |
| `db4e578`, `c853f35`, `51bc1eb` | Isolated title preview, public HTTPS targets, canonical www redirects | Vintage Vibe running two-page audit; private IP and unrelated-host rejection |
| `bdde83e` | Crawler content negotiation, sitemap checks, title/preview and SaaS UI | Fresh three-page crawl showed 95; historical error details beyond commit/test history unavailable |
| `13eecf9`, `de72c55` | Shared test session and workspace/site management, missing HTTPX startup dependency | Render failure fixed; owner applied 0005_management; hosted session/create/list/audit/readiness verified |
| `06b2978` | Joulo-inspired bento redesign, charts, Motion and management UI | Render deployed, new interaction checks/build passed; latest complete visual/mobile acceptance unverified |

Evidence: [refinement report](docs/refinement.md), [intelligence verification](docs/intelligence-workflow.md) and the Git history.

</details>

## Failures, Limitations and Lessons Learned

| Attempt or failure | Resolution and current impact |
| --- | --- |
| Fixture-only audit and unavailable Member 2 microservice | The offline contract passed but the real endpoint was unavailable. Own standalone secured crawler replaced that dependency. |
| Restrictive domain allowlists and redirects | Static allowlists blocked Vintage Vibe. Removed fixed list and validated www counterparts. DNS/robots constraints and unrelated-host redirect restrictions remain. |
| Content negotiation and sitemap gaps | Later code supplies per-resource Accept headers, validates XML/text and discovers bounded sitemap URLs. Current crawl works; precise original remote failure beyond recorded changes is unverified. |
| Invalid LLM references | Missing/incorrect references initially failed validation. Strict none and revised nested references corrected successful runs. Other bad outputs still fail closed. |
| Provider availability | Groq rate limits and Kimi 503s/slow calls affected earlier runs. Explicit recovery cases recorded; larger repeated evaluation needed. |
| Missing bank and retry failures | Generic 404 once looked like empty memory. Exact missing-bank matching and stable document retry were added. Remote-success/local-ack retry observed once; wider fault coverage remains. |
| Verifier isolation incident | First analyzer verifier may have created an orphan staging profile before access denial; UUID was not retained. Subsequent SQLite injection corrected isolation; cleanup of the unknown profile remains unverified. |
| Authentication and migration tooling | Disposable confirmation link expired, recovery rate limited; clock correction was one-time. Hosted privileged CLI auth failed; owner manually checked and later applied migration. Persistent clock sync and CLI credentials remain unverified. Band token needs private renewal. |
| Deployment synchronization | Duplicate Groq fallback caused HTTP 500; missing HTTPX after management rewrite prevented Render startup. Both fixes verified; Render manual deployments still required. |
| UI design iterations | Earlier dark dashboard evolved into Joulo-inspired bento layout. Redesign is confirmed by the commit and local tests. No objective earlier design failure rubric; current cross-device visual acceptance unverified. |
| Synthetic measurement and ties | Actual retention/retrieval used synthetic outcomes. Direct history and Hindsight tied in recorded comparisons. No causal ranking/traffic/citation improvement established. |
| Deferred work | General-purpose live editing, longitudinal independent SEO measurement, traffic/ranking/citation/competitor providers and full crawl coverage remain unfinished. Completion requires secure connectors, reliable measurements, approvals, recovery and stronger evaluation. |

## Security and ethical safeguards

- The crawler validates public HTTPS addresses, rejects private/mixed DNS answers, pins resolution, restricts redirects, obeys robots.txt and bounds body size, attempts, time and concurrency. A crawl permits up to three analyzed pages, 18 fetch attempts per Crawl instance, 1 MiB HTML and 512,000-byte robots/sitemap bodies. The analyzer allows two concurrent jobs with a 12-second budget, and the HTTP adapter caps responses at 2 MiB. Cookies, automatic redirects and ambient proxies are disabled.
- API checks enforce roles and tenant scopes. PostgreSQL uses forced RLS and a dedicated runtime role that cannot bypass policies or create schema objects. Database TLS verifies certificates. Migration credentials remain separate.
- The browser currently uses a shared restricted test identity. Keep private data out of that identity. A separate authenticated API client can use a verified Supabase JWT. The server-signed test session has a 30-minute lifetime; shared session access is not private-user separation. Never configure a public session with a private account.
- Explicit owner authority and immutable hash-bound approval precede isolated execution. Idempotency protects repeated execution requests; rollback validates target and before/after state.
- Only validated model choices and evidence references produce plans. Hindsight banks and provenance distinguish test/live data, and missing metrics remain unavailable.
- Public auditing inspects permitted HTTP responses. Genuine site writes would require ownership verification, least-privileged connector credentials, explicit approval, publication confirmation and rollback. These connectors are deferred.


## Install and local development

### Prerequisites and dependencies

Use Python 3.15, Node.js 24+ for the DOM test harness, npm, Git and a configured test Supabase database. Actual inference or memory requests need the corresponding provider credentials. Native Band credential storage targets Windows.

```powershell
git clone https://github.com/24211a6682-source/RankMemory.git
Set-Location RankMemory
py -3.15 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-mcp.txt -r analyzer\requirements.txt
npm --prefix frontend ci
```

Create local config files without overwriting existing credentials.

```powershell
if (!(Test-Path backend\.env)) {
    Copy-Item backend\.env.example backend\.env
}
if (!(Test-Path frontend\.env.local)) {
    Copy-Item frontend\.env.example frontend\.env.local
}
```

### Configuration

Use ignored private backend configuration and process/deployment environment variables. Runtime flags such as `RM_AUDIT_MODE` are read from the process environment. `RM_AUDIT_TARGET` and `RM_ANALYZER_HOSTS` are legacy template entries; the current crawler no longer requires a fixed domain allowlist.

| Variable | Purpose or example |
| --- | --- |
| `SUPABASE_URL` | `https://YOUR-PROJECT.supabase.co` |
| `DATABASE_URL` | Restricted PostgreSQL runtime connection, supplied privately |
| `DATABASE_CA_FILE` or `DATABASE_CA_PEM` | Trusted CA path or deployment PEM |
| `MIGRATION_DATABASE_URL` | Separate privileged URL in migration process only |
| `HINDSIGHT_BASE_URL`, `HINDSIGHT_API_KEY` | HTTPS Hindsight endpoint and private key |
| `GROQ_API_KEY`, `NVIDIA_API_KEY` | Server-side provider credentials |
| `LLM_PROVIDER`, `LLM_MODEL` | E.g. groq, openai/gpt-oss-120b |
| `LLM_FALLBACK_PROVIDER`, `LLM_FALLBACK_MODEL` | Optional distinct fallback; leave both blank unless configured |
| `LLM_TIMEOUT_SECONDS`, `LLM_RETRIES`, `LLM_MAX_RETRY_DELAY` | General service limits |
| `RM_ENV`, `RM_AUDIT_MODE`, `RM_PREVIEW_MODE` | development or production; real; groq |
| `RM_COLOCATE_ANALYZER`, `RM_AUDIT_ORIGIN`, `RM_AUDIT_TOKEN`, `RM_DEV_LOOPBACK` | Private analyzer and explicit loopback support |
| `RM_CORS_ORIGINS`, `RM_DEV_CORS` | Explicit frontend origins and local-dev switch |
| `RM_DEMO_ENABLED`, `RM_DEMO_PRIVATE_KEY` | Shared test-session switch and optional signing key |
| `RM_DEMO_USER_ID`, `RM_DEMO_EMAIL`, `RM_DEMO_PASSWORD`, `SUPABASE_PUBLISHABLE_KEY` | Optional demo identity; dedicate a disposable account |
| `VITE_API_BASE_URL` | Empty for local proxy; deployed HTTPS API origin for Vercel |

### Database and migrations

Follow [database setup](docs/phase-3.md). Provision the rankmemory schema and restricted runtime database role, then apply pending migrations under a separate privileged connection. The current schema head is `0005_management`, manually verified by the owner through Supabase SQL Editor on 18 December. For your own isolated database, after confirming its migration URL and target:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -B -m alembic current
.\.venv\Scripts\python.exe -B -m alembic upgrade head
.\.venv\Scripts\python.exe -B -m alembic current
```

These commands need a valid privileged migration URL and provisioned role/schema. They were not rerun during documentation verification. Hosted privileged CLI access remains unverified, and the authorized hosted upgrade was performed through SQL Editor.

### Run analyzer, backend and frontend

From the repo root in PowerShell, start the colocated analyzer/API on loopback.

```powershell
Set-Location backend
$env:RM_ENV = 'development'
$env:RM_BIND_HOST = '127.0.0.1'
$env:PORT = '8000'
$env:RM_AUDIT_MODE = 'real'
$env:RM_PREVIEW_MODE = 'groq'
$env:RM_COLOCATE_ANALYZER = '1'
.\.venv\Scripts\python.exe -B start.py
```

The entrypoint generates a private analyzer token if absent, starts the analyzer at 127.0.0.1:8001 and launches the API. For separate startup, configure the same private bearer token in both processes, set `RM_AUDIT_ORIGIN=http://127.0.0.1:8001` and `RM_DEV_LOOPBACK=1` in the API environment, and use `backend\.venv\Scripts\python.exe -m uvicorn analyzer.api:app --app-dir backend --host 127.0.0.1 --port 8001` from the root. Keep local services private.

From another PowerShell window at the repository root:

```powershell
npm --prefix frontend run dev
```

Open Vite's local URL. With `VITE_API_BASE_URL` empty, dev proxying sends /api/ and /preview/learning to port 8000.

### Band MCP setup

From the root after installing the dependencies, run the adapter's private interactive login using your own project origin.

```powershell
backend\.venv\Scripts\python.exe backend\band_mcp.py --api https://rankmemory-api.onrender.com --project https://YOUR-PROJECT.supabase.co --login
```

Enter a fresh user token in the hidden prompt. Configure Band Agent Options → MCP with this stdio server, substituting the checkout/project values as appropriate.

```json
{
  "command": "D:\\RankMemory\\backend\\.venv\\Scripts\\python.exe",
  "args": [
    "D:\\RankMemory\\backend\\band_mcp.py",
    "--api", "https://rankmemory-api.onrender.com",
    "--project", "https://YOUR-PROJECT.supabase.co"
  ]
}
```

Restart the agent and confirm eleven tools on the integration branch (nine on the previous deployed version). See [original Band setup](docs/phase-8-implementation-report.md), [HTTPS configuration](docs/phase-11-deployment.md) and [current tool arguments](docs/intelligence-workflow.md). Keep the token out of the configuration.

## Deployment

| Service | Verified status, 18 December 2026 |
| --- | --- |
| Frontend | [Vercel Hobby](https://rankmemory-frontend.vercel.app), HTTP 200 |
| Backend | [Render Free](https://rankmemory-api.onrender.com/health), Docker, commit `06b2978` marked Live in Render dashboard |
| Database and identity | Existing Supabase project, restricted runtime role, owner-verified revision 0005_management |
| Memory | Existing HTTPS Vectorize Hindsight service, scoped test-bank learning |
| Application source | `06b2978` during verification; documentation-only commits may follow |

The current Vercel bundle and /comparison route return HTTP 200. No independently verified current dashboard screenshot is tracked, so the diagrams and live links provide the visual reference. Its exact deployed commit was not independently established. Backend health reported real audits and Groq preview mode, and readiness returned 200. These are availability observations from the time of inspection.

[render.yaml](render.yaml) defines Docker deployment, explicit CORS, secret names, colocated analyzer and /health/ready. Render auto-deploy is disabled. Use **Manual Deploy → Deploy latest commit** when application changes are approved and the hosted schema is compatible. [frontend/vercel.json](frontend/vercel.json) configures the static build and SPA routes. Set the Vercel API base to the backend HTTPS origin and constrain backend CORS to the frontend origin. Preserve the Supabase JWT issuer/project configuration. Render Free can take 50 seconds or longer to wake.

Historical [Phase 11 verification](docs/phase-11-verification.md) includes HTTPS, CORS and Supabase redirect checks. Management migration and subsequent deployments were performed separately. The documentation change requests no application redeployment.

## Testing and verification

Historical local verification on 18 December 2026, application commit `06b2978`. See [integration verification](docs/friend-integration-report.md) for newer branch results.

| Check | Actual result |
| --- | --- |
| Backend regression | **149 tests passed**, 8.205 seconds |
| Crawler security | Eight methods in full suite include public/mixed DNS, pinning, redirects, robots and size bounds |
| Authorization and RLS | Scoped endpoint tests and isolated database tests passed; historical hosted two-user denial and rollback cleanup verified |
| Approval, rollback and learning | Full local suite passed; historical hosted isolated loop and actual Hindsight retry case |
| MCP | Ten test methods exercised all nine tool registrations, routing, discovery, invalid responses, token/tenant denial and stdio |
| Frontend interaction | Model/memory selectors, ties and failures, workflow/recall, scoped execution drafts, public replay and responsive CSS passed |
| Accessibility | Public DOM axe check passed with contrast disabled. CSS breakpoints checked, rendered pixels not measured |
| TypeScript / Vite | Passed, main chunk 427.52 kB minified / 139.16 kB gzip |
| Real crawling | Three-page Vintage Vibe sample scored 95; 12 sitemap URLs, two findings; [observations](docs/assets/vintage-vibe-audit.json) |
| AI providers and Hindsight | Historical actual API and isolated bank runs documented above; inference and retention were not repeated in README verification |
| Production endpoints | Frontend, /comparison, health, readiness and replay returned HTTP 200; Render source `06b2978` confirmed |
| Browser UX | Historical hosted signed-in Phase 12 flow. Fresh final redesigned visual/mobile acceptance remains unverified |
| Dependencies | Existing environment verified; fresh clone install not rerun. No additional migration during this documentation pass |

Reproduce local tests and production build:

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -B -m unittest discover
Pop-Location
npm --prefix frontend test
npm --prefix frontend run build
```

Use the explicit external checks in [Phase 4B](docs/phase-4b-implementation-report.md) and [refinement](docs/refinement.md) only with configured test providers and authorization. Historical documentation describing a fixed analyzer domain list predates the current crawler.

## Future roadmap

### Before private or live customer use

1. Restore a dedicated private-user dashboard flow, isolate shared demo identities, harden membership/rate limits and migration operations, and rerun hosted tenant and cross-device acceptance.
2. Implement website ownership verification and scoped WordPress/CMS or deployment connectors with approval, verified publication and provider-specific rollback.
3. Establish independent longitudinal SEO outcomes with Google Search Console, analytics observations and real search ranking tracking.
4. Integrate measured AI citation queries, performance metrics and competitor data with explicit availability and provenance.
5. Expand crawl coverage while preserving public-address, robots, concurrency and response limits.

### Further research and reliability

- Repeat more varied model and memory experiments with independent outcome measures and report failures and ties.
- Add real-world optimization case studies with website-owner permission and measured before/after observations.
- Improve retention/retrieval reconciliation, quotas, cold starts, background scheduling, operational telemetry and Band session renewal.
- Improve visual acceptance, keyboard accessibility, mobile behavior and larger-site workflows.

## Contributors and acknowledgments

Git history records contributor handle `tej2509`. The original handoff documents Member 1 (agent/backend) and Member 2 (website intelligence); further contributor names are unverified in the repository.

Thanks to [Maniteja8883](https://github.com/Maniteja8883/RankMemory) for proposing the quick audit, Fix Pack and conversational workflow improvements adapted on the integration branch.

RankMemory was created for Hack with Hyderabad 4.0 and the AI Agents That Learn Using Hindsight theme. Thanks to [Vectorize Hindsight](https://github.com/vectorize-io/hindsight), Band AI Desktop, Code.in, and the open-source libraries and hosting services used by the project. No organizer awards or acceptance claims are made.

## Contributing

Follow [AGENTS.md](AGENTS.md), relevant implementation files and [GitHub Issues](https://github.com/24211a6682-source/RankMemory/issues). Run regression and build checks before proposing changes. Report sensitive issues privately to the owner and keep credentials outside Git.

## License

No license file is included. Contact the project owner for permission to reuse or redistribute the source.
