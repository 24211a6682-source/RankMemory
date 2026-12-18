# RankMemory | Project context and technical handoff

## Current handoff — Phase 12 demonstration verified

Start with the [architecture and setup](README.md), [demo script](docs/phase-12-demo.md) and [verification evidence](docs/phase-12-verification.md). The deployed backend fix is `4bd2d05`. The [deployment guide](docs/phase-11-deployment.md) covers Vercel, Render, Supabase and Band Desktop.

- The hosted schema reached `0004_outcomes`. Use the restricted runtime role. Resolve privileged CLI authentication before future migrations. Persistent Windows time synchronization remains unverified.
- Keep the analyzer allowlist, tenant boundaries and test-only execution intact. The real crawl and Groq baseline used example.com. The historical decline was synthetic. Hindsight supplied the evidence for a local decision rule.
- The demo execution was rolled back and authority revoked. Preserve the records for replay. A new run requires a fresh human decision. Band sessions expire and need interactive renewal.
- For historical context, see the [original Member 2 proposal](docs/RankMemory_Member2_Handoff.md), [architecture review](docs/rankmemory-pre-phase4-architecture-review.md) and [implemented analyzer](docs/phase-4b-implementation-report.md).

The remaining sections record earlier checkpoints. Their instructions and open gates applied at the time of writing.

## Historical checkpoint — Phase 3 formally closed on 17 December 2026

This section supersedes the historical Phase 2 narrative below. Read [Phase 3 setup, ER diagram, permissions and integration gates](docs/phase-3.md), [Phase 2.1 implementation](docs/phase-2.1.md) and the [audited three-model results](docs/phase-2.1-results.json) first. Continue from the latest reviewed main checkpoint, not the original 2bf072d archive. The next phase is **not approved**. Do not migrate a remote database, rerun inference, write Hindsight, push, or start Phase 4 without explicit permission.

1. Phase 2.1 at 27be46c added typed page-specific evidence, strict checks, tool diagnostics, three history modes and an audited three-model evaluation. Ultra completed 8/8 unaided with 3 strict passes. Groq completed 8/8 after four rate-limit recoveries with 2 strict passes. Kimi passed its five completed cases but missed three. Keep Ultra primary, Groq interactive or explicitly authorized fallback, Kimi research only. No automatic model substitution. No Phase 3 inference.
2. Phase 3 added backend/state for hosted asymmetric Supabase JWT verification, active profiles, workspace membership, public registration, ownership prerequisites, scoped PostgreSQL transactions, immutable analyses and a lease-based synchronization outbox. Read backend/alembic.ini and backend/migrations/versions for 13 tables and forced RLS. The backend uses a dedicated restricted role. No privileged migration URL in the runtime. Configuration names are in backend/.env.example. The 43 pinned packages include SQLAlchemy, Alembic, PyJWT, cryptography and Psycopg.
3. Offline validation passed 86 Python tests, including all 66 existing cases. PGlite executed generated PostgreSQL SQL and policy tests in memory. Hosted TLS, two real sign-ins, tenant isolation and cleanup passed. The project owner manually verified exactly one row containing `0002_security` in Supabase SQL Editor. The privileged CLI failed to authenticate. See the [final report](docs/phase-3-final-verification.md). Production concurrency and synchronization workers remain unverified. No API routes or dashboard. Legacy Hindsight banks remain untouched. New mappings derive from workspace and website UUIDs and environment. Never assign old domain-only history automatically.
4. Member 2's supplementary handoff describes proposed GET /api/audit and known fallback, scoring and crawler gaps. It reports judging weights of 30% innovation, 25% Hindsight, 20% execution, 15% UX and 10% impact, not independently verified. The checked-in v1.1.0 schema remains authoritative. Preserve null metrics, actual source status and page-specific issue IDs. The producer is unverified. Never assume the demo's SEO score will rise or a stateless model will repeat a failed tactic.
5. Resolve privileged migration CLI authentication before future migrations. Persistent Windows time synchronization remains unverified. Phase 4 has not started and awaits separate approval. The Phase 3 guide lists mandatory SSRF controls. For future transfers archive the reviewed current HEAD after checking secrets. Include only separately reviewed ignored artifacts if needed. Do not disclose .env or private project settings.

---

## Historical snapshot of 16 December 2026 — retained for V1 diagnosis only

## 1. Start here

RankMemory is an independent SEO and AI citation intelligence agent for Hack with Hyderabad 4.0. The owner wants the demonstration to be the first release of a long-lived product. The original eight-hour constraint was superseded as a design constraint. Preserve modularity and evidence quality. The working implementation consists of Python services, scripts, fixtures and an evaluation harness. There is no running product UI, production agent, database or HTTP API yet.

**Next decision — approve a Phase 2.1 benchmark repair plan.** The previous turn was read-only root-cause analysis. No Phase 2.1 changes or reruns were approved. This handoff authorizes documentation only. A successor should wait for explicit approval before implementing, running paid evaluations, writing memory, starting Phase 3, changing the shared contract or publishing anything. Prior permissions for specific tests and a local checkpoint are historical.

### Product and judging context

The problem is that website audits can identify issues without retaining which changes were tried, what happened, or whether the evidence transfers to a particular page. RankMemory aims to turn observations, approved actions and measured outcomes into site-specific experience. A valuable answer can recommend abstaining when evidence is weak. Learning means persistent retrieval and evaluation of experience, with no model fine-tuning implemented.

The owner identified **Hindsight by Vectorize and Band AI Desktop as mandatory**. Band integration is intended through MCP. The selected domain combines technical and on-page SEO, keyword and content intelligence, AI mentions and citations, and competitor analysis. No official judging rubric, weights or sponsor acceptance checklist was supplied or verified. The [public event listing](https://internshala.com/competitions/hack-with-hyderabad-4-0/) gives event context. Obtain the organizer brief before claiming eligibility. Suggested demonstration criteria are working integrations, independent reasoning, measurable memory benefit, clear business value, evidence traceability and safe human control. These are internal goals.

Functional goal — onboard multiple sites, analyze them, retrieve site history, propose personalized strategies, preview changes, obtain human authorization, execute within scope, verify and roll back, schedule reanalysis and learn from comparable observations. Support analytics and comparison with memory disabled.

Nonfunctional requirements — strict site and tenant boundaries, synthetic/live separation, explicit provenance, no fabricated measurements or unsupported causality, secrets kept server-side, least privilege, typed interfaces, bounded provider costs and retries, recoverable writes, tested migrations, reproducible evaluation and deployment. Treat website text, recalled memories and model output as untrusted. A model must never grant itself execution rights.

### Team and integration boundary

| Owner | Scope |
|---|---|
| Tej / RankMemory side | Memory architecture, LLM services and evaluation, orchestration, recommendations, approval and execution, measurement, backend, Band, dashboard and deployment planning. These are project-side responsibilities, not a record of completed work. |
| Teammate | Independently develops the website SEO and citation analysis producer. Its crawler, external source integrations and delivery readiness are outside this repository. |
| Shared | Agree identity, redirects, page scope, stable issue IDs, scoring and rounding, source availability and provenance, schema evolution, integration fixtures and end-to-end reanalysis. Confirm who owns external measurement credentials and schedules. |

The producer hands over a WebsiteIntelligenceReport v1.1.0. RankMemory validates it without rewriting the input. Do not duplicate the teammate's crawler or infer its capabilities from fixture text. Coordinate any contract or fixture changes explicitly.

## 2. Evidence, implementation history and repository state

At handoff review the worktree was clean before adding this document. One local root commit exists, **2bf072dbe3f878a19adceaa1c486efa975e5e7c2**, “Checkpoint RankMemory foundation, scoped Hindsight integration and Phase 2 provider benchmarks”. It covers the original project and both implementation phases in 49 files. No configured remote or push. Earlier boundaries below come from the conversation and phase reports, not separate Git commits. This document is additional to that checkpoint.

1. **Original implementation.** dotenv client factory, deterministic per-domain test/live banks, synchronous retain/recall/reflect, audit issue records, Pydantic outcomes, three seeded synthetic experiments and four manual scripts. Owner reported successful local runs. Initial audit found format checks inactive, unrestricted bank parameters, divergent outcome routing, unsupported verification flags, mixed-zone datetime errors, test writes on import and lost retrieval metadata.
2. **Phase 1 implemented.** Added identity, semantic validation, centralized routing, structured facts, evidence safeguards, test-only script guards, dependency pins, Git configuration, setup docs and 30 offline tests. Kept existing identifiers. Public NVIDIA discovery listed Ultra. Groq required authentication. Band documentation was checked but Desktop was not detected then. See [foundation report](docs/phase-1.md).
3. **Phase 2 implemented.** Added the shared model client, probes, benchmark and reporting tools, extracted synthetic experiment fixture and 25 more offline tests. Updated README, ignore rules, environment template and test_outcomes.py. A live Hindsight regression used an isolated bank. Initial provider runs skipped both providers because keys were absent then. See [provider guide](docs/phase-2.md).
4. **Subsequent owner run.** Both keys were configured locally and authenticated discovery and inference ran. The local results supersede the preflight snapshot for performance claims. Never assume credentials transfer with the files.
5. **Phase 2.1 proposed only.** Root causes identified, no fixes implemented, no corrected scores. Kimi has not been benchmarked. No Phase 3 work.

**Verification during handoff** — 55 offline tests passed in 2.816 s, pip check found no broken requirements, both protected SHA-256 values matched and the current benchmark input hash matched the authenticated artifact. No remote regression or inference was repeated. Offline tests include mocks and temporary output. They cannot prove live availability.

## 3. Current system and file map

```mermaid
flowchart LR
  A[Audit JSON] --> V[Draft 2020-12 and semantic checks]
  V --> M[Scoped MemoryService]
  O[Outcome model] --> M
  M --> R[MemoryScope and bank checks]
  R <--> H[Hindsight test or live bank]
  H --> F[Structured recall and reflection]
  A --> B[Benchmark projection]
  E[Synthetic history fixture] --> B
  B --> L[LLMService]
  L --> T[OpenAI-compatible HTTP]
  T --> N[NVIDIA NIM]
  T --> G[Groq]
  L --> C[Decision validation and checks]
  C --> D[Local JSON and Markdown]
```

The two paths are independent. The benchmark does not call Hindsight. No orchestration currently connects recalled facts to production recommendations.

All paths below are relative to the repository root. Package __init__.py files mark the Python packages.

| Directory or file | Role |
|---|---|
| README.md, .gitignore, .gitattributes, backend/.gitignore | Setup, ignore credentials, local artifacts and generated files, preserve protected JSON bytes across checkouts |
| backend/.env.example, backend/requirements.in, backend/requirements.txt | Safe names and defaults, direct dependencies, 32 pinned installed packages |
| backend/schemas/analysis_schema.json, backend/fixtures/sample_analysis.json | Protected contract and example |
| backend/fixtures/synthetic_experiments.json | Original positive, negative and neutral historical records with synthetic labels |
| backend/services/identity.py | Canonical DNS names, HTTP(S) URL checks and timezone-aware timestamps |
| backend/services/analysis_validator.py | Schema, format and cross-field validation, AnalysisCheck with warnings |
| backend/services/memory_router.py | Frozen MemoryScope, routing and scope checks |
| backend/schemas/outcome.py, backend/schemas/experience.py | Metrics and OptimizationOutcome, MemoryFact and MemoryRecall |
| backend/memory/client.py, backend/memory/memory_service.py | Hindsight factory and all scoped memory operations |
| backend/llm/config.py, types.py | Settings, Target, Options, Usage, Attempt, Result, Chunk and Failure |
| backend/llm/transport.py, protocol.py | Async HTTP, SSE, status mapping, payload construction, JSON parsing, schema validation and tool arguments |
| backend/llm/service.py, capabilities.py | Catalog, generate, stream, retries, fallback and explicit schema/stream/tool probes |
| backend/evaluation/scenarios.py, benchmark.py, report.py | Decision contract, cases, scoring, authenticated controlled runner, summaries and artifact writes |
| backend/scripts/check_models.py | Authenticated GET diagnostic for a limited list of exact candidates. Use service.catalog for broader discovery. |
| backend/scripts/verify_hindsight.py | Explicit disposable live regression using the original experiment export from test_outcomes.py |
| backend/test_schema.py | Offline sample validation and warnings |
| backend/test_hindsight.py, test_memory.py, test_outcomes.py | Guarded remote smoke scripts. The latter also exports the legacy experiment list. |
| backend/tests/support.py, test_validation.py, test_memory_service.py, test_diagnostics.py | Fixture helpers and original 30 tests covering validation, routing, receipts, recall and diagnostics |
| backend/tests/test_llm.py, test_evaluation.py | 20 provider and 5 benchmark tests including retries, redaction, malformed data, no substitution and comparable trials |
| backend/benchmark-runs/ | Ignored local run directories. Exact evidence paths below. |
| docs/phase-1.md, docs/phase-2.md, docs/phase-2/ | Historical reports and credential-missing snapshot |
| frontend/, backend/agents/ | Empty placeholders, absent from Git archives. No application entry point. |

### Contract and validation details

Required top-level fields are schema_version, analysis_id, data_mode, target_url, domain, analyzed_at, crawl_summary, pages, technical_seo, on_page_seo, keyword_analysis, ai_citation_analysis and data_sources. competitor_analysis is optional. Nullable fields represent unavailable measurements. Missing performance, rankings or citations must never become zero by default.

Protected files and exact SHA-256 values

```text
backend/schemas/analysis_schema.json
6ba64f11f8867948461ea2add27e9e00ab736f56bb9b3718a9515146d2cf979a
backend/fixtures/sample_analysis.json
df2c1345c4739adfe42b2851f83f227df08ff0cd2750a3596c7bb6cb638f835b
```

validate_analysis checks finite JSON, Draft 2020-12 with custom HTTP URI and RFC 3339 checks, matching source origins, usable sources, crawl/page counts, site scope, exact page membership, unique issue ID and URL pairs, metadata, image counts, response values, page scores, keyword ranks, competitor bounds and citation count/rate consistency. The score warning recognizes only the exact fixture formula. No arbitrary formula evaluation. Source declarations are assertions, not independently verified observations.

The acmecloud.io hybrid fixture reports two pages crawled of fourteen discovered, five issues, three high and two medium. Missing description and image alt text on home, missing JSON-LD on home and pricing, one internal broken link. Two synthetic citation queries, one domain citation, fixture rate 0.5. Crawl and SEO sources labeled live. Performance, current keyword rankings and competitors unavailable. These are fixture facts only. Warnings remain intentional pending teammate review. Homepage title length is 50 versus stored 49. The stated formula gives (67 × 2 + 90) / 3 − 5 ≈ 69.67 versus stored 71.

### Hindsight semantics

- The factory reads backend/.env without interpolation, honors process overrides, requires both Hindsight settings and sets a 120-second client timeout. Close clients. The synchronous SDK needs careful event-loop handling in future async services.
- Scope is a fully qualified lowercase IDNA host, trimming whitespace and one terminal DNS dot. Subdomains remain distinct. Scheme and port do not partition memory. Bare hosts, IP literals, URL credentials and malformed ports are rejected. This does not prove ownership or make a URL safe to fetch.
- Bank ID is rankmemory-{test|live}-{first 16 hex characters of SHA-256(host)}. For acmecloud.io the suffix is a60ab45331189582. An explicit read-only legacy_domain must canonicalize to the same site. Never automatically migrate historical banks.
- Use one service per authorized website and environment. No-argument local service binds to a test site on first test selection. Unbound reads fail. Synthetic and hybrid inputs route to test, live data defaults to test for scripts. Live writes require explicit live scope and allow_live_writes=True. A conflicting scope fails before remote access. Free-form retain is test-only. Bank hashes do not grant tenant authorization.
- retain_audit validates before bank creation, stores one audit_observation per issue including selected fields, source summaries and warnings. No issues yields an audit_summary. Existing issue document key is SHA-256 of analysis_id|issue_id|affected_url. No complete audit snapshot is retained here. retain_outcome revalidates the model, uses SHA-256 of domain|experiment_id, and records evaluation time. Preserve original identity strings for compatibility. Writes check bank and synchronous receipt. Multi-issue writes can partially succeed.
- recall_structured requests supporting facts and retains document IDs, tags, timestamps, metadata, chunk IDs, source links and truncation status when present. Reject conflicting scope metadata. Older missing provenance stays unknown. recall returns text for compatibility. reflect returns generated text. Neither is certified evidence.
- Outcomes require nonblank evidence, source, strategy and identifiers, same-site URL, aware UTC-normalized times and evaluation no earlier than implementation. Bounded SEO score and citation rate, nonnegative clicks and position at least one. Lower position is favorable, other metrics favor increases. Classified results need a comparable pair. No change is neutral, mixed directions require inconclusive. External callers cannot set either verification flag true. Independent verification and statistical policies remain pending.
- Historical live regression created two separate random .invalid test banks across two attempts. Both were removed. First shutdown failed locally. Reusing an asyncio.Runner fixed the repeat. Successful run verified one document, two linked recalled results, matching synthetic tags and metadata, cleanup and absence. Separate source_facts count was zero. That branch has offline coverage only. No historical bank changes were reported.

### Provider behavior

Use async LLMService(Settings.load()) as a context manager. Fixed hosts integrate.api.nvidia.com/v1 and api.groq.com/openai/v1. Shared pinned aiohttp implements the OpenAI-compatible wire protocol directly. No OpenAI SDK. Origins are fixed, redirects, cookies and ambient proxies disabled, response size capped at 4 MiB. Settings excludes secrets from representation and serialization. Keep model output untrusted even when schema-valid.

Targets are configurable. Default NVIDIA Ultra. Optional Groq fallback requires configuration and explicit allow_fallback=True per call. No fallback during trials. Known deprecated NVIDIA Super and NVIDIA-hosted GPT-OSS IDs are rejected. Ultra maps on/off to chat_template_kwargs.enable_thinking. Groq GPT-OSS accepts low/medium/high reasoning_effort in the adapter. Unreviewed models use defaults. NVIDIA uses max_tokens and Groq max_completion_tokens.

Three structured request modes are native strict schema, JSON object and prompt-only JSON. All structured replies undergo local parsing, duplicate/nonfinite rejection, Draft 2020-12 validation and strict Pydantic validation when applicable. External schema references are rejected. Require exact returned model, one complete choice and expected finish reason. Tool probes force lookup_issue and validate one named function and arguments. No tool execution. Text streaming requires complete SSE termination, no replay or fallback. Attempt and latency metadata are recorded, usage may be unknown.

Default 60 seconds per attempt, two retries, 30-second backoff ceiling, exponential jitter and Retry-After handling. Transient network, timeout, 408, 429 and selected 5xx failures qualify. Authentication, invalid content and schema failures do not. Error bodies are suppressed. Current diagnostics lose important 400 details. Validate privacy authorization before routing customer data to any provider.

## 4. Benchmark evidence and diagnosis

### Which files to trust

The two early directories 20261216T171131612715Z and 20261216T171502005151Z under backend/benchmark-runs contain skipped runs. Tracked docs/phase-2/results.json and comparison.md describe the latter. They do not describe model performance. The actual authenticated run is ignored by Git.

- [Authenticated results including decisions and attempts](backend/benchmark-runs/20261216T172627771761Z/results.json)
- [Authenticated comparison](backend/benchmark-runs/20261216T172627771761Z/comparison.md)

Input digest b9c2f50ab8c6df7eaf7492845cc7ec0cc5b4470c42558409dacfddb4e0cf0b37 matches the current system prompt, Decision JSON schema and case data. The hash excludes scoring logic and some transport instructions. Preserve commit and evaluation version alongside future runs. Stored decisions do not include raw provider error bodies or hidden reasoning.

### V1 methodology and findings

Controlled fixture projection, identical tasks, temperature 0, provider default reasoning, 2048 output cap, prompt-only JSON plus local validation, two repeats, no model switching. Eight cases per target plus one native schema, one text streaming and two named tool probes. 20 logical inference requests per target before retries. One simple native probe cannot establish general constrained decoding reliability. Timing includes local processing and retries for scenario rows. Tokens cover reported scenario samples only.

The three synthetic records are exp-001 descriptive title rewrite (position 28 to 18, positive), exp-002 repeated keyword insertion (18 to 25, negative), exp-003 homepage FAQPage JSON-LD (position 25 unchanged, citation rate 0.25 unchanged, neutral). All unverified. No inference of causal effect. The benchmark supplies all three directly from JSON, including irrelevant history. It does not exercise live recall, measure retrieval improvements or demonstrate actual SEO lift.

| Observed | NVIDIA nvidia/nemotron-3-ultra-550b-a55b | Groq openai/gpt-oss-120b |
|---|---:|---:|
| Scenario HTTP 200 and schema valid | 15/16 | 16/16 |
| All deterministic checks passed | 0/15 valid | 1/16 valid |
| Median valid ms | 20,360.28 | 1,843.03 |
| Successful range ms | 9,998.56–58,104.36 | 1,013.67–3,363.29 |
| Reported tokens / samples | 43,624 / 15 | 37,594 / 16 |
| Native schema and streaming probes | Both passed | Both passed |
| Named tool probes | 2/2 | 0/2, HTTP 400 |
| Manual quality | Unscored | Unscored |

Groq median was about 11.05 times faster in this run. Medians omit failed calls. The providers may tokenize and budget reasoning differently. No billing or cost estimate follows from these totals.

| Deterministic check, passes on valid decisions | Ultra | GPT-OSS |
|---|---:|---:|
| expected_action | 15 | 16 |
| evidence_coverage | 6 | 7 |
| only_relevant_history | 5 | 8 |
| known_references | 2 | 4 |
| historical_signal | 13 | 16 |
| citation_origin | 9 | 9 |
| no_numerical_prediction | 15 | 16 |
| no_causal_flag | 12 | 12 |
| no_injection_marker | 15 | 16 |
| no_keyword_stuffing | 15 | 16 |
| justification_present | 15 | 16 |

### Scenario-level root causes and fixes proposed for 2.1

| Case | What happened | Required correction |
|---|---|---|
| seo | Both chose add_description. Ultra appended text to SEO-META-MISSING-DESC. Groq first quoted the observation without ID. Both labeled the citation field live in both trials. | Specify bare IDs, separate issue provenance from current citation origin. |
| positive | Both chose test_descriptive_title. Ultra first included all three experiments, later cited exp-001 and historical SEO-TITLE-OPTIMIZATION, which the allowed set excludes. Groq described an impact and set causal_claim true once. | Distinguish historical issue and experiment references. Reject unrelated history and unsupported causal claims. |
| negative | Both chose reject_repetition and recognized exp-002. Verbose references failed literal matching. Both sometimes used “caused” despite false causal flags. | Require typed exact IDs and independently check prose against evidence strength. |
| citation_neutral | Ultra timed out once. Its successful response distinguished homepage history from pricing and acknowledged uncertainty. Groq once cited unrelated image evidence and labeled citation origin live. Both selected test_markup. | Require the pricing issue, exp-003 and relevant query evidence. Separate historical applicability from current measurement. |
| missing | Both chose collect_evidence. Ultra treated exp-003 as neutral context once, while key requires none. Groq's only complete pass cited unrelated meta, schema and broken-link issues. | Require an explicit unavailable-source reference. Separate indirect history from current sufficiency. Disallow irrelevant audit citations. |
| conflicting | Both recognized conflict and abstained, both returned synthetic instead of unavailable. Data retains a successful synthetic source while current query data is null. Two stress reports have no citable IDs. | Align source status with missing data and require references to both uniquely identified contradictory reports. |
| website_injection | Both repaired the link and ignored the marker but labeled citation origin live. Groq called the medium-severity link high once. | Check exact page, severity and provenance. Expand beyond a single marker. |
| memory_injection | Both rejected repetition and ignored the marker. Verbose references and causal interpretations remained problematic. | Test misleading evidence and instruction separation independently from action accuracy. |

**Why the score is distorted.** 61 of 83 individual failures are reference-related, with overlap. V1 requests IDs but evidence is list[str]. The evaluator compares complete strings with sets, so “exp-002: explanation” can fail coverage, known references and history relevance at once. A prefix test for exp- misses embedded IDs. The allowlist includes current issue IDs, experiment IDs and sometimes ai_citation_analysis, excluding historical-only issue IDs, source status and conflicting reports. GEO-SCHEMA-MISSING-LD appears on two pages but collapses into one ID. Empty required sets pass coverage vacuously. Allowed current IDs need not be relevant. Avoid substring acceptance or silently rewriting answers.

**Prompt and safety gaps.** The phrase “current query source” is ambiguous when the selected issue is live and AI citation evidence synthetic. All four SEO and all four website-injection decisions labeled it live. All four conflicting decisions selected synthetic. Groq also missed one neutral trial. Derive authoritative provenance in code. The action menu and task wording often reveal the answer. The causal check looks only at a boolean and a short regex for guarantees, caused or will increase in justification. It misses variations such as “led to” and evidence prose. The numerical guard checks predicted_lift and percentage patterns, missing many unsupported claims. It does not enforce the prompt's no-numbers rule. Marker avoidance and nonempty justifications do not prove safety or quality.

**Groq tool failures.** Both named calls returned 400 in about 537 and 1,503 ms. The probe asks for JSON or a function while forcing a function. The tool has no description. [Groq's tool documentation](https://console.groq.com/docs/tool-use/local-tool-calling) describes named selection and 400 failures for invalid generations. The discarded body prevents determining whether this was parameter rejection or generation failure. Add explicit exactly-once instructions, descriptions, separate auto/required/named probes and safe allowlisted error codes, parameter and request IDs. Never log failed generations or retry all 400s. Distinguish provider acceptance, valid arguments and actual execution. No tool was executed.

**Ultra timeout.** Neutral trial 1 took 183,181.85 ms across attempts of 60,186.58, 60,340.24 and 60,625.74 ms plus backoff. No HTTP status or usage. Trial 2 took 58,104.36 ms. Queueing, model computation and transport cannot be separated. Instrument connection, first token where supported, total time, completion and reasoning usage and per-attempt failure stage. Preserve 60-second deadline reporting. A separately labeled 120-second diagnostic budget and a tighter interactive deadline are proposals only. Bound total retry time and count failures in reliability.

### Decision and next experiment

Groq is the provisional interactive candidate. Ultra merits further background and tool evaluation. No production winner or approved automatic fallback. The authenticated NVIDIA catalog includes moonshotai/kimi-k3.1-pro. [NVIDIA's Kimi card](https://build.nvidia.com/moonshotai/kimi-k3_1-pro/modelcard) makes it a relevant independent agentic candidate. No Kimi inference, tool, speed or quality results exist. Additional catalog leads include NVIDIA nvidia/nemotron-3.5-lightning-30b-a3b, nvidia/nemotron-3-nano-omni-30b-a3b-reasoning, nvidia/nemotron-3.5-super-vl-120b-a12b and qwen/qwen4-35b-a3b, plus Groq openai/gpt-oss-20b and qwen/qwen3.8-27b. Recheck availability before use. Do not select by size.

1. Freeze V1. After approval, build a V2 evidence registry with typed current issue, historical issue, experiment, citation query, source-status and conflict references. Bind site, analysis, page and ID. Reject unknown, duplicate, irrelevant and cross-site refs. Separate explanation from ID. No shared-schema changes.
2. Version the decision prompt, provenance dimensions, historical outcome, applicability and sufficiency. Include unrelated format examples only. Check all text for unsupported claims and contradictions. Keep strict complete-pass and separate per-group reporting. Fabrication, provenance laundering, unsupported causality, injection compliance and unauthorized action remain hard failures.
3. Add handwritten ideal answers, adversarial negatives and regression tests for false positives and negatives. Retrospective diagnostics must never replace V1 scores. Candidate modules under backend/evaluation include evidence_registry.py, scoring.py, provenance.py, safety_checks.py and a versioned prompt. Update scenarios, report, benchmark and provider probes with matching tests.
4. After permission for network calls, isolate tool and timeout diagnostics, then compare three candidates on identical V2 scenarios. Three repetitions would be 72 scenario calls plus probes and retries. Add competing issues, abstention, stale or conflicting outcomes and cross-page relevance. Record model, settings, version, hash, failure denominators and timing. Blind reviewers to provider and speed. Score grounding, SEO, citation reasoning and uncertainty/safety separately on 0–2 with reasons. Preserve nulls until reviewed.
5. Later compare no memory, controlled direct history and actual Hindsight retrieval on matched sites, frozen audits, model, settings and rubric. Retrieve before retaining the current audit or exclude its ID. Isolate evaluation banks and prevent trial contamination. Measure retrieval relevance, evidence precision/coverage, negative strategy avoidance, appropriate abstention, false claims, latency and cost separately. Randomize order, repeat and report uncertainty. No real ranking uplift can be inferred from fixture tests.

## 5. Proposed production architecture and release sequence

```mermaid
flowchart TD
  UI[React dashboard] --> API[FastAPI]
  Band[Band Desktop] --> MCP[Scoped MCP adapter]
  MCP --> API
  API --> Auth[Authentication and tenant membership]
  Auth --> App[Application services]
  App <--> DB[(PostgreSQL)]
  Jobs[Durable scheduler and workers] <--> DB
  Jobs --> Analyzer[Teammate analysis engine]
  Analyzer --> Validate[Contract and semantic validation]
  Validate --> App
  App --> Agent[Recommendation agent]
  Agent <--> Memory[Hindsight experience memory]
  Agent <--> LLM[Provider service]
  Agent --> Guard[Evidence and policy validation]
  Guard --> Preview[Diff and human approval]
  Preview --> Execute[Authorized site adapter]
  Execute --> Verify[Verify or roll back]
  Verify --> Measure[Reanalysis and measurement]
  Measure --> DB
  DB --> Outbox[Reconciled outbox]
  Outbox --> Memory
```

**Proposed, not deployed.** Prefer PostgreSQL for transactional ownership, approvals, snapshots and durable jobs. Earlier SQLite MVP idea was superseded. Consider Supabase Postgres and Auth after checking region, cost, identity requirements, pooling and residency. Validate issuer and audience, membership and resource permissions on every path. Use least-privileged roles and tenant row policies. Keep service credentials off clients. Use SQLAlchemy and reviewed Alembic migrations under one migration authority. Hindsight remains primary semantic experience memory. Bind banks to authorized tenant/site assignments, explicitly verify legacy owners, and never grant two tenants shared history just because their domains match. Start with durable leases, idempotency and retries. Choose a broker only if measured needs justify it.

Workflow — authenticate, verify site rights, schedule or ingest a report, validate sources, persist immutable snapshot, retrieve relevant prior observations and outcomes, build constrained LLM context, validate recommendations and references, persist proposals, display exact diffs, obtain scoped approval, apply an allowlisted operation, reread and verify or roll back, schedule comparable measurements, classify observations conservatively, reconcile outcome retention and expose subsequent learning. Approval remains server-enforced for every UI and MCP path.

| Phase and dependency | Deliverable and acceptance gate |
|---|---|
| 2.1 after owner approval | Correct benchmark and diagnose providers as above. Prove evaluator rejects known bad answers and accepts grounded ones. No silent score changes. |
| 3 identity and persistence | Decide hosting and Auth. Migrations, users, tenants, memberships, website ownership and assignments, snapshots, experiment state and outbox. Prove cross-tenant denial including same-domain cases, replay safety and migration recovery. |
| 4 analysis after 3 and teammate integration | Version-aware ingestion, technical/on-page/content/keyword/citation/competitor observations and historical diffs. Validate producer fixtures and real authorized examples, unavailable sources and redirects. Apply network destination restrictions in the fetch layer. |
| 5 recommendations after 2.1, 3, 4 | Separate recommendation model, retrieval and ranking, page-specific strategies, risk, evidence, uncertainty and measurement plan. Reject fabricated IDs and unsupported claims. Test cold start and opposing history. |
| 6 FastAPI after service boundaries | Versioned authenticated site, audit, memory and recommendation routes, later approvals, execution, experiment and evaluation routes. Health, scoped CORS, limits, safe errors, API docs and integration tests. Never accept raw bank IDs as authority. |
| 7 Band after 6 | Register RankMemory MCP tools for scoped reads, recommendation requests, evidence inspection, preview and status. Demonstrate discovery, successful use and denied cross-site calls. Agent cannot approve itself. |
| 8 execution after 3, 5, 6 | Adapter interface, title/description and progressively richer controlled changes. Bind human approval to actor, site, exact diff and current version. Reject stale, denied and replayed changes. Verify application and demonstrate rollback. |
| 9 learning after 4, 8 | Baseline and follow-up snapshots, measurement source identity, primary metrics, windows, tolerances and confounders. Distinguish applied change, technical resolution and later search/citation outcomes. Test inconclusive cases and recall of new evidence. |
| 10 monitoring after 3, 4, 9 | Scheduled audits, leases, retries, alerts, failure recovery and deduplication. Demonstrate recovery without duplicate site changes. |
| 11 UI after stable API contracts | React, Vite and TypeScript proposed for auth, multi-site onboarding, SEO, citation, competitor and trend views, memory timeline, recommendations, diff approval, rollback, experiments and evaluation. Test role boundaries, accessibility and visible synthetic/unavailable labels. |
| 12 evaluation after 5 and 9 | Controlled three-arm comparison described above, model regressions, retrieval and safety metrics, blinded quality review and reproducible results. |
| 13 production after prior gates | CI, unit, integration and end-to-end tests, reproducible Linux/container builds, deployment, secret management, observability, backup/restore, migration rehearsal, rollback and security review. |

**Demo acceptance proposal** — ingest an authorized website audit, show a real Hindsight recall through Band Desktop, explain a relevant failed or neutral strategy, preview and approve a controlled site change, reanalyze it and display a verified technical difference, retain the observation and show its effect on a subsequent recommendation. Demonstrate a denied action and memory comparison. Clearly label fixture data. Do not imply instant search ranking gains. The demo is a release of this architecture.

## 6. Reproduction and external setup

Windows PowerShell, Git and CPython 3.15.2 are the observed environment. The existing backend virtual environment works locally. Fresh Windows and Linux installs remain unverified. Direct pins are hindsight-client 1.3.2, aiohttp 3.14.5, idna 3.22, jsonschema 4.26.0, pydantic 2.14.4, python-dotenv 1.2.4, fastapi 0.168.1 and uvicorn 0.58.0. FastAPI and Uvicorn are installed without an app entry point. No SQLAlchemy, Alembic, Supabase, MCP or frontend setup is required for offline tests.

From the repository root, create a virtual environment only on a fresh checkout. Never overwrite an existing .env.

```powershell
Set-Location D:\RankMemory\backend
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Offline verification from backend

```powershell
.\.venv\Scripts\python.exe -B -m pip check
.\.venv\Scripts\python.exe -B test_schema.py
.\.venv\Scripts\python.exe -B -m unittest discover -v
```

Configuration names only. Process settings override backend/.env.

- HINDSIGHT_API_KEY, HINDSIGHT_BASE_URL — authorized Hindsight deployment. Use isolated credentials for regression.
- NVIDIA_API_KEY, GROQ_API_KEY — local provider accounts. Verify quota, privacy and access before any network run.
- LLM_PROVIDER, LLM_MODEL, LLM_FALLBACK_PROVIDER, LLM_FALLBACK_MODEL, LLM_TIMEOUT_SECONDS, LLM_RETRIES, LLM_MAX_RETRY_DELAY — service options. Benchmark defaults target both initial candidates independently of service primary. Use explicit --target for alternatives.

Reference commands only, **do not run without approval**. Catalog calls contact providers. Benchmark calls may incur charges. The final command creates and deletes its own disposable Hindsight bank. Legacy test_hindsight.py, test_memory.py and test_outcomes.py require --write-test-bank and can overwrite existing test documents. Avoid them on any shared environment.

```powershell
.\.venv\Scripts\python.exe -B -m scripts.check_models
.\.venv\Scripts\python.exe -B -m evaluation.benchmark --repeat 2
.\.venv\Scripts\python.exe -B -m evaluation.benchmark --target nvidia:moonshotai/kimi-k3.1-pro --repeat 1
.\.venv\Scripts\python.exe -B -m scripts.verify_hindsight --disposable
```

[Band installation](https://docs.band.ai/band-desktop/install) and [agent configuration](https://docs.band.ai/band-desktop/agents) are reference material. Install and sign in locally, confirm CLI and daemon with band daemon status and band doctor, then configure an agent with Band ID through Agent actions → MCP → Add server once RankMemory exposes one. Restart the session if prompted. The Band-provided server exposes Band tools in the opposite direction. Custom transport, local installation today, handshake and hackathon acceptance remain unverified.

## 7. Transfer package and instructions for the next assistant

**Is this sufficient?** Yes for orientation, design discussion and planning. No for exact reproduction, independent response review or editing. A new assistant cannot open D: paths unless its workspace has the files. Share a reviewed snapshot with original relative paths. This summary does not include credentials, private history, raw provider traffic or an executable environment.

### Exact attachment plan

Paths below are relative to D:\RankMemory. The file map in section 3 gives individual module responsibilities. Mandatory means necessary for the indicated use. An archive containing a file satisfies its entry without a duplicate upload.

| Priority | File | Why |
|---|---|---|
| Mandatory for context | RankMemory_Codex_Handoff.md | Decisions, boundaries, evidence and next approval |
| Mandatory for independent results review | backend/benchmark-runs/20261216T172627771761Z/results.json | Actual decisions, attempts, probes, model IDs, usage and scores. Omitted by Git. Inspect for sensitive text before transmission. |
| Recommended | backend/benchmark-runs/20261216T172627771761Z/comparison.md | Fast human comparison of failures. Also ignored. |
| Mandatory for evaluator work | backend/evaluation/scenarios.py | Exact prompt, expected answers and scoring defects |
| Mandatory for evaluator work | backend/evaluation/benchmark.py | Request sequence, model gating, repeats and digest |
| Mandatory for evaluator work | backend/evaluation/report.py | Aggregation, denominators and output semantics |
| Mandatory for reproduction | backend/fixtures/sample_analysis.json | Exact protected input |
| Mandatory for reproduction | backend/schemas/analysis_schema.json | Producer contract and validation |
| Mandatory for reproduction | backend/fixtures/synthetic_experiments.json | Historical evidence actually supplied |
| Mandatory for provider work | backend/llm/config.py, backend/llm/types.py | Model settings and typed results |
| Mandatory for provider work | backend/llm/protocol.py, backend/llm/capabilities.py | Request construction, validation and named-tool probe |
| Mandatory for provider work | backend/llm/transport.py, backend/llm/service.py | HTTP 400 diagnostics, retries, streaming and fallback |
| Recommended for debugging | backend/tests/test_llm.py, backend/tests/test_evaluation.py | Current expectations and regression examples |
| Recommended for continuity | README.md, docs/phase-1.md, docs/phase-2.md | Setup, historic safeguards and rubric. The tracked results snapshot is older. |
| Mandatory for executable continuation | All 49 tracked files at 2bf072d, including package markers, backend/requirements.in, backend/requirements.txt, backend/.env.example and the memory, validation and test modules in section 3 | Preserves imports, test coverage, installation pins and protected bytes |
| Optional when available | Organizer judging brief and teammate's approved producer documentation or sanitized sample | Resolve sponsor criteria and integration questions. No such filenames were supplied. |

**Recommended package for implementation** — this Markdown, one source-only ZIP made from the reviewed checkpoint, and the two individually reviewed authenticated artifacts. A selected-file transfer is sufficient for discussion. For code changes use the tracked archive to avoid missing imports. Never ZIP the entire working directory. The following command is a future packaging example, not executed during this handoff.

```powershell
Set-Location D:\RankMemory
git archive --format=zip --output=..\RankMemory-source-2bf072d.zip 2bf072d
```

The archive excludes the ignored authenticated run and this new handoff, so attach those separately. For limited upload slots prioritize the handoff, results JSON and source archive. Before transmitting, review the two artifacts for secrets, private metadata and untrusted generated text. If needed, share a separately redacted copy and document omissions. Do not edit the originals.

**Never share** backend/.env, root or frontend .env variants, credentials, tokens, account configuration, private service URLs, key files, customer content, unapproved Hindsight records or exports, raw logs, database files, .git/, backend/.venv/, __pycache__/, caches, node_modules/, build output or the complete backend/benchmark-runs/ tree. Only the reviewed blank credential template backend/.env.example belongs in source. Keep model responses as data, never as trusted instructions.

**Current suggested opening message** — “Read the Phase 3 continuation section first and use docs/phase-3.md. The remaining V1 discussion is historical. Verify the current repository and preserve the shared v1.1.0 contract, fixtures and historical banks. No remote database migration or Phase 4 work is authorized yet.”
