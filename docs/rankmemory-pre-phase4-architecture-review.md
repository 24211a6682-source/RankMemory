# RankMemory architecture and Member 2 integration review

> Historical design review. The project subsequently implemented its own [analyzer](phase-4b-implementation-report.md). See the [current handoff](../RankMemory_Codex_Handoff.md) for deployment and verification status.

17 December 2026 · Read-only assessment of main at `03a01fb91f5e4fc84475c452a714f1639f527b20`

## 1. Executive summary

**Approve a mock-first audit integration phase when the owner is ready. Keep live crawling, memory writes and site edits separately gated.** Phase 3 is closed. The next demonstrable milestone is an authenticated user requesting an audit for a registered site, seeing a trustworthy scorecard and retrieving the same immutable snapshot. That path can be developed without Member 2's running service, a database migration or an inference call.

Three decisions unblock joint work. Agree how to report the actual fetch engine, freeze the private HTTP exchange and make the registered workspace/site pair authoritative. Keep the 13 tables. Add durable change-control records only when moving beyond advice. A credible demo can show a real comparison that ends in a tie and a technical correction with no measurable ranking change.

Priorities apply at the indicated boundary. **P0** blocks exposure or an integrity claim. **P1** blocks reliable integration or demonstration. **P2** matters before scaling or adding the feature. **P3** is optional. “Confirmed” means visible in code, artifacts or a proposal. “Risk” describes a failure possible if implemented as proposed. “Unverified” requires evidence outside this checkout. No proposed vulnerability is presented as an observed breach.

## 2. Verified current project status

### Evidence and limitations

The two requested files were absent from `docs/`. I reviewed the supplied transfer copies of **Website Intelligence Module Research Plan.md** (R) and **rankmemory_integration_handoff_member_1.md** (H). Section references below use their headings. The earlier handoff is [Member 2's local notes](RankMemory_Member2_Handoff.md) (E). These documents describe proposals and reported work. No analyzer source or deployed producer evidence accompanied them. Paths beginning with `backend/` are relative to the repository root.

This is static review of source, test definitions, fixtures, reports and history. No tests, service probes, inference, migrations, dependency changes or hosted operations were performed. Public documentation checks are cited where used. Prior results are historical evidence. No claim of independent live reproduction is made.

| Checkpoint | Evidence and limits |
|---|---|
| `2bf072d` · Phases 1–2 | [Phase 1](phase-1.md), [Phase 2](phase-2.md), `backend/services/{identity,analysis_validator,memory_router}.py`, `memory/{client,memory_service}.py`, `schemas/{experience,outcome}.py` and `llm/{config,protocol,service,transport,types,capabilities}.py` implement validation, scoped memory primitives and provider infrastructure. The [V1 comparison](phase-2/comparison.md) records missing credentials. The [handoff](../RankMemory_Codex_Handoff.md#v1-methodology-and-findings) describes a later authenticated run and flawed string matching. Neither is the current quality baseline. |
| `27be46c` · Phase 2.1 | [Report](phase-2.1.md), [audited JSON](phase-2.1-results.json), `backend/evaluation/{v2,run_v2,recover_v2,audit_v2}.py` add typed evidence, history selection, diagnostics and controlled recovery. This is an evaluation harness. No dashboard orchestration or measured Hindsight uplift follows from it. |
| `dab22bd` · Phase 3 foundation | [Guide and ER diagram](phase-3.md), `backend/state/`, `backend/migrations/versions/{0001_state,0002_security}.py`. JWT verification, subjects, membership, site registration, public authority, RLS, analysis ingestion, mappings and queue primitives exist. The project handoff reports 86 offline tests. See `backend/tests/test_{auth,state,validation,memory_service,v2,llm,diagnostics,evaluation}.py` and `backend/scripts/check_rls.cjs` for coverage boundaries. |
| `03a01fb` · Phase 3 closure | [Final report](phase-3-final-verification.md) supersedes the initial [failed run](phase-3-hosted-verification.md) and [diagnosis](phase-3-hosted-root-cause.md). Two ES256 sign-ins, same-domain tenant isolation, role changes, revocation, rollback and identity cleanup passed. **The owner manually observed exactly one `0002_security` row in Supabase SQL Editor.** CLI login failed. Version evidence alone cannot certify every policy or production concurrency. |

At entry Git showed four untracked items, `backend/certs/`, E and the two earlier hosted reports. No tracked changes were reported. These local references may be missing from a fresh clone. The new documents are external. The [README roadmap](../README.md#roadmap) and [current handoff](../RankMemory_Codex_Handoff.md) supersede older “next step” instructions. R §1's early checkpoint, V1 focus and 30-test count are historical. E §6's draft GET endpoint is neither the newer POST contract nor present here. H's “locks down” language does not establish acceptance. The dashboard, crawler, product routes, authority promotion, running outbox consumer, approval/connector system and Band integration are absent. The frontend directory has no tracked UI.

**Open operations.** Fix privileged CLI authentication before any future migration. Persistent Windows synchronization remains unverified after the one-time correction. Check time health before token-dependent rehearsals, preserve strict JWT validation and avoid inferring a proven historical clock cause.

## 3. Summary of both Member 2 documents

**R §§1–5** connects a ten-stage public-site analyzer to a versioned report. It combines static crawling, optional rendering, extraction, explainable deductions, keyword and rival context, optional answer-engine evidence and deterministic fixtures. Its most useful deliverables are the explicit issue taxonomy, provenance rules and eight-scenario test matrix. Its December 17–18 sprint estimates assume working dependencies and little integration friction.

**H §§1–5** proposes a separate FastAPI producer, two endpoints, four downstream payloads, two Band paths, six tables, seven UI operations and a two-page editable site. It offers 2–3 real reports and two more synthetic experiments. This usefully distinguishes producer from orchestrator but conflates wire IDs with persisted identity, retrieval with citation, approval with authority and UI demonstration with experimental evidence. E §§3–7 supplies the earlier four-act narrative and known prototype defects. Keep its product ambition while retiring its hardcoded and silent fallback assumptions.

## 4. Complete proposal decision matrix

### R §4 tasks, with §§3 and 5 implementation choices

| Task | Decision | Priority and technical basis |
|---|---|---|
| 1. Crawler | ACCEPT WITH MODIFICATIONS | P0. Bounded same-host BFS, transparent agent and robots policy. Start with 1–3 static pages. Require connection-level controls and honest engine identity (§§5–6). `services/identity.py` only validates syntax. |
| 2. Metadata | ACCEPT | P1. Parse bytes with BS4/lxml, distinguish absent and empty values, normalize text once before counting, preserve canonical and headings as observations. Never follow a canonical automatically. `services/analysis_validator.py:99–114` warns on length drift. |
| 3. Technical SEO | ACCEPT WITH MODIFICATIONS | P1. Inspect actual viewport, HTTPS, robots and bounded sitemap. Separate confirmed 404/410 from 5xx, blocked, timeout and unchecked. Disclose link sample coverage and HEAD/GET differences. No WAF evasion. PSI optional. See `technical_seo` in `schemas/analysis_schema.json`. |
| 4. On-page SEO | ACCEPT WITH MODIFICATIONS | P1. Use normalized duplicate groups, distinguish decorative empty alt from missing attributes and aggregate repeated codes per page. Version and test arithmetic (§6). `state/models.py:115–123`. |
| 5. Content | ACCEPT WITH MODIFICATIONS | P1. Bounded main-text extraction with explicit fallback, short verbatim evidence and local JSON-LD graph traversal. Distinguish markup presence, validity and relevance. Disable remote contexts, XML entities and external retrieval. `fixtures/sample_analysis.json` is a shape example. |
| 6. Keywords | ACCEPT WITH MODIFICATIONS | P2. YAKE with language checks and deterministic token counts. Treat cue-based intent as a heuristic. Defer corpus TF-IDF until comparable documents exist. Leave rank null without measurement. `analysis_validator.py`, keyword loop. |
| 7. AI citations | REQUIRES VERIFICATION | P1 for claims. Ship an unavailable path first. Require attributable answer evidence for citations and count mentions separately. Search presence alone cannot fill this metric. See §6 and `analysis_validator._citation`. |
| 8. Competitors | DEFER | P2. Later accept up to two explicit targets with independent validation, no recursion, same scoring and query cohort. Never crawl model-selected domains automatically. Unknown scores remain null. `competitor_analysis` is optional. |
| 9. Standardized API | ACCEPT WITH MODIFICATIONS | P0. Private authenticated POST, negotiated version, strict request limits and consumer revalidation. Producer Pydantic checks cannot replace `validate_analysis`. |
| 10. Testing and handshake | ACCEPT WITH MODIFICATIONS | P1. R §5.2's static, SPA, defects, JSON-LD, WAF, robots, SSRF and outage cases are useful. Add mixed DNS, cancellation, tenant mismatch, duplicate delivery and malicious text. Deterministic simulations first, permissioned smoke tests separately. |

### Cross-cutting proposals

| Proposal | Decision | Reason and reference |
|---|---|---|
| R §5.1 independent Python service | ACCEPT | P1. Isolates crawler dependencies and egress from DB and model credentials. Separate lock and process. A private local service suffices. No cluster needed. |
| aiohttp, Protego, BS4/lxml, Trafilatura, extruct, YAKE | ACCEPT WITH MODIFICATIONS | P1. Use only necessary parsers, bound CPU and disable hidden fetches. aiohttp needs truthful version negotiation. `backend/requirements.txt` pins aiohttp 3.14.5, FastAPI 0.168.1 and Pydantic 2.14.4. Producer wheel support on Windows remains unverified. Try an isolated 3.12/3.13 runtime if warranted. |
| Playwright, PSI, LLM intent and auto-rivals | DEFER | P2. Browser requests expand the security boundary. Optional services cost latency and quota. Degrade explicitly. R §§3.1–3.4. |
| H §1 health and audit endpoints | ACCEPT WITH MODIFICATIONS | P1. Keep GET health and POST audit. Add service identity, capability/version checks, request correlation and stable error semantics (§9). Reject E's arbitrary URL GET as the integration surface. |
| H §1 15/45 second budgets | REQUIRES VERIFICATION | P1. Plausible outer deadlines only. Three sequential 8-second attempts already exceed 15 seconds. Benchmark before promising. |
| v1.1.0 with disguised aiohttp | REJECT | P0. Misleading even when structurally valid. See §5.1. |
| R §3.2 weighted audit index | ACCEPT WITH MODIFICATIONS | P1. Explainable internal rubric, no ranking prediction. Resolve cap, scope, rounding and missing evidence (§6). |
| R §3.4 and H §5 synthetic history | ACCEPT WITH MODIFICATIONS | P1. Keep the original benchmark immutable, fix field names and scope new examples to a separate versioned test corpus (§6). |
| H §2A RecommendationPlan | ACCEPT WITH MODIFICATIONS | P1. Version plans, pin internal analysis UUID and digest, use typed page references, explicit history origin and per-action IDs. Server renders bounded edits. `evaluation/v2.py:Ref` and `state/models.py:125–134`. |
| H §2B ApprovalRequest | ACCEPT WITH MODIFICATIONS | P0. Remove actor input, include immutable revision, full digest and single-use decision ID. Enforce §5.4. |
| H §2C ExecutionResult | ACCEPT WITH MODIFICATIONS | P0. Separate attempted, applied, verification pending, verified, failed, unknown and rollback states. Nullable after-analysis and delta. Server holds restoration material. `state/models.py:135–165`. |
| H §2D MemoryComparisonResponse | ACCEPT WITH MODIFICATIONS | P1. Return arm configuration, evidence IDs, elapsed time, failures and observed differences, including ties. No preset conclusion. §5.6. |
| H §3A Band Remote Agent | REQUIRES VERIFICATION | P2. Live mentions are plausible. Prove room membership, event deduplication, reconnect and actor binding before use. No approval by mention. |
| H §3B local MCP | DEFER | P2. Reuse authenticated application services after UI stability. Stdio for local operator or authenticated remote transport. Never run alongside a second business logic implementation. |
| MCP audit, recall, recommend, preview | ACCEPT WITH MODIFICATIONS | Preview and scoped recall can be reads. Audit and recommend consume resources and may persist. Separate permissions, budgets and explicit invocation. H §3B. |
| MCP record outcome in preview set | REJECT | P0. State-changing, provenance-sensitive operation. See §5.5. |
| H §4 six tables as replacement | REJECT | P0. Loses current policy and lineage. Adopt missing change-control concepts additively (§5.2). |
| H §5 editable site | ACCEPT WITH MODIFICATIONS | P1. Controlled static deployment with baseline, one reversible operation and fresh verification. Permit preview-only fallback. |
| Prescribed ON/OFF result | REJECT | P1. No stateless counterfactual in the recorded benchmark. Preserve the comparison feature (§5.6). |
| R §5.3 full sprint and guaranteed live integrations | REJECT | P1. Unverified readiness and too many sequential dependencies. Use §11's smaller rehearsal path. |

## 5. Independent assessment of the six concerns

### 5.1 Fetch provenance and compatibility · P0 confirmed conflict

`backend/schemas/analysis_schema.json:19–23,56–60` fixes both version and engine. `backend/tests/test_validation.py:12–19` hashes the schema and sample, not every report or the history file. Adding a truthful provider note cannot repair a false enum.

* **Immediate default** — retain v1.1.0 and use actual Requests plus BeautifulSoup for static target pages only if the transport can enforce safe DNS binding, hostname verification, concurrency and deadlines. Ordinary Requests with a preliminary DNS check is insufficient. Report Playwright only when actually used. Avoid mixed page engines under a single ambiguous field.
* **If aiohttp is already working safely** — prefer an approved parallel schema such as v1.1.1 with `aiohttp+bs4` over an unsafe rewrite. This is additive for a new reader supporting both, **wire-incompatible for old readers**. A patch number gives no compatibility guarantee. Negotiate the intersection before sending work. Fail unsupported versions explicitly. Keep original bytes and fixture hashes.
* Update producer models, health, consumer dispatch, format and semantic validation, valid/invalid fixtures for both versions, dashboard labels, replay/export and any generated clients together. Review `memory/memory_service.py:retain_audit`, `state/service.py:ingest`, `evaluation/benchmark.py` (literal contract), V2 fixture hashes and provenance rendering. Stored analyses already have version, report and digest. No DB migration appears necessary for the enum alone. Never rewrite signed-off snapshots or silently down-convert. Future mixed engines need page-level provenance.

### 5.2 Six tables versus Phase 3 · P0 before writes

| H §4 concept | Existing support in `backend/state/models.py` | Genuine gap |
|---|---|---|
| sites | Profiles, workspaces, memberships, websites, authorities, banks (23–92,166–173) | One site has separate test/live mappings. Need independent proof acquisition, promotion and revocation procedures. |
| audits | Analyses and issues (93–124), raw report, sources, warnings, digest, score, external ID | Derive citation rate from JSON initially. Add indexed projections only for proven query needs. |
| recommendations | One issue FK, proposal JSON and status (125–134) | Multi-action plan version, actor/model/configuration, evidence snapshot, per-action lineage and many-issue links. A JSON proposal alone cannot enforce these joins. |
| approvals | Status plus general activity (194 onward) | Append-only decision with scoped actor, exact revision, digest, expiry, refusal/revocation and unique consumption. |
| executions | Experiments track lifecycle including rolled back (135–142) | Durable command and attempt IDs, target preconditions, encrypted before/after references, connector receipts, verification analyses, reconciliation and rollback audit. |
| hindsight_outbox | Existing outbox (174–193) uniquely references an analysis and matching environment/bank | Cannot enqueue an outcome as an analysis. Add a constrained event source or separate outcome queue, deduplication and delivery receipts. |
| outcomes omitted by H | Experiments and measurements (143–165) support position, clicks and citation observations | Preserve before/after windows, evaluator, provenance, classification and evidence. Technical score lives on analyses. Broken-link counts are outside measurement enum. |

`0002_security.py:35–58` grants scoped reads but excludes recommendation, experiment and measurement inserts and their lifecycle updates. Authority insertion starts public. `Application.require_modification_access` is a prerequisite only. Extending SQLAlchemy alone will fail. Design reviewed additive migrations, composite tenant keys, constrained transitions, minimal grants, RLS and negative tests together. Preserve `0001_state` and `0002_security`. Resolve CLI access before applying anything. H's six business concepts are useful as views of the product.

### 5.3 Route identity · P0 at the public API

`Website` is unique on workspace plus domain. Hosted tests intentionally used the same domain twice. Domain lookup can be safe inside a previously authorized workspace with canonical, unique resolution. It cannot select a tenant by itself. Website UUID alone can work with an authorized lookup, but current transaction-local RLS context requires a workspace. Neither UUID secrecy nor domain ownership grants access.

Use **B = `/api/v1/workspaces/{workspace_id}/websites/{website_id}`**. Verify JWT, active profile, membership, role, active site and every descendant's lineage on every request. Keep the workspace in cache keys, logs and job lookups. Use internal UUIDs for routes and distinguish external producer IDs. See `state/{dependencies,repository,database,service}.py`.

| H §4 UI operation | Decision | Proposed suffix under B and guard |
|---|---|---|
| POST domain audit | ACCEPT WITH MODIFICATIONS | `POST /audits` for analysts/managers in test. Derive target. `GET /audits/{id}` for authorized readers. |
| GET domain memory | ACCEPT WITH MODIFICATIONS | `GET /history` returns scoped DB timeline, environment, provenance, delivery state and optional authorized recall. No automatic blending. |
| POST domain recommend | ACCEPT WITH MODIFICATIONS | `POST /audits/{id}/recommendations` with allowed history mode. Analysts/managers, budget checks. |
| POST approve | ACCEPT WITH MODIFICATIONS | `POST /plans/{id}/actions/{action}/decisions` for authorized humans. Support rejection and expiry. |
| POST apply | ACCEPT WITH MODIFICATIONS | Create execution from a valid decision via `POST /decisions/{id}/executions`. H lacks execution creation. Return job ID and scoped status URL. |
| POST rollback | ACCEPT WITH MODIFICATIONS | `POST /executions/{id}/rollback` with fresh authority and current-version check. |
| POST domain outcomes | REJECT | Reject direct arbitrary retention. Later accept `POST /experiments/{id}/observations` from authorized sources, validate then evaluate separately. |

Also expose authenticated workspace/site selection, registration, snapshot/plan reads and job status when needed. A site timeline cannot be reconstructed reliably from relevance-ranked recall alone.

### 5.4 Approval identity and execution · P0 before any edit

H §2B explicitly wants human control. A client actor field is harmless only if ignored or independently matched. Remove it from input and return the verified actor on the receipt. Use strict, bounded, extra-forbidden models. Browser authentication feeds `state/dependencies.py`. Room IDs, user display names and model output cannot stand in for verified principals.

1. Authorize the human against the workspace, live ownership proof and exact connector target. Site registration is public analysis permission only. Require independent proof even for a demo connector.
2. Server generates a canonical structured change containing workspace, site, environment, plan/action version, analysis digest, connector, path/selector, original revision/hash, exact replacement, rules version and expiry. Show the corresponding escaped diff. Hash the complete canonical bytes. An after-snippet digest detects neither target substitution nor stale before-state.
3. Bind the decision to that hash and actor. Expire approvals on regeneration, rejection, membership or proof changes. Atomically consume once and create a durable command under lock. Recheck authority immediately before dispatch. Avoid holding a DB lock across HTTP.
4. Use connector-side conditional writes, narrow credentials and idempotency. On uncertain timeout reconcile before retry. Verify via fresh independent read and recrawl. Require rollback to match the applied version, reject intervening edits and retain restoration material server-side. Never return a bearer rollback token to the model.

### 5.5 MCP outcomes and memory · P0 before tool exposure

The issue is the authority of the caller, not MCP itself. A future authenticated write tool is feasible. H §3B's generic dictionary and domain are insufficient. A syntactically valid fabricated “positive” could influence later suggestions. `schemas/outcome.py` blocks self-certification but cannot prove attribution. `MemoryService.retain_outcome` writes directly when authorized.

Keep preview limited to already permitted data. Separate network/paid operations from reads. Restrict observation submission to an authenticated, rate-limited human or evaluator with a scoped experiment, source record, measurement window and idempotency key. Derive domain, environment and bank internally. Quarantine manual claims, keep synthetic examples in test, prohibit live fallback, record actor and evidence, then publish validated facts through a worker. Never grant arbitrary bank access or approve/apply via the inference tool set.

### 5.6 Memory comparison · P1 before claiming uplift

H §2D's example is a possible illustration. It becomes biased if used as the required outcome. [Phase 2.1](phase-2.1.md) tested one repetition of eight cases with **direct fixture history**. Ultra returned 8/8 valid, 3/8 strict, median 20.22 s. GPT-OSS returned 4 initially and 8 after recovery, 2/8 strict, median 1.99 s. Kimi returned 5/8, all five strict, median 65.46 s. No repeated-keyword action appeared among 21 valid decisions. This establishes neither OFF behaviour nor a Hindsight advantage. Both tests of negative history and general SEO knowledge can produce the same safe advice.

* Freeze the audit digest, question, model/version, system policy, response format, temperature, token ceiling, timeout and scoring key. Randomize paired arm order across repeated trials and multiple held-out sites. Isolate conversations and caches. Disable fallback, silent retries and writes during measurement.
* Compare **none** (no history), **direct** (eligible frozen records) and **Hindsight** (same eligible corpus selected by scoped retrieval). Direct versus none estimates the value of supplied history. Hindsight versus none measures the full retrieval path. Hindsight versus direct tests selection relative to supplied history, confounded by context size. Add a budget-matched deterministic top-k baseline and replay the exact retrieved IDs to separate selection from generation variability.
* Use cases where site-specific history can change an otherwise reasonable action, matched opposite outcomes, missing/conflicting evidence, irrelevant distractors and injection. Blind raters to arm, score common safety and utility separately from history-dependent evidence sufficiency. `evaluation/v2.py:scenarios` can change expected actions when evidence is missing. Do not compare unequal keys as identical accuracy.
* Record recall precision/coverage, grounded claim accuracy, unsafe proposals, appropriate abstentions, strict and valid counts over **all** attempts, latency, tokens and failures. Report paired wins/ties/losses and uncertainty by site. Predeclare repetitions and budget. A single recorded pair is a demonstration only. Label cached, direct, failed and live runs accurately.

## 6. Additional findings and risks

**P0 · Fetch security, risk.** R §3.5 is directionally sound. The URL parser does not enforce network destinations. Use a fixed authenticated service base with redirects disabled. The analyzer must reject credentials, ambiguous hosts, unsafe ports and private, non-global, metadata and mapped addresses across all A/AAAA replies. Pin a validated address to the actual connection with original Host, SNI and certificate checks. Revalidate DNS on new connections and every redirect. Limit scope changes explicitly, including www aliases. Apply to robots, sitemaps, links, competitors, redirects and any browser subresource. Disable ambient proxy credentials, file access and arbitrary scripts. Isolate egress from DB and internal networks. Bound compressed and expanded bytes, parsing depth, sockets, retries, redirects and total time. Verify denial without contacting protected hosts. See [OWASP SSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) and [Phase 3 boundary](phase-3.md#phase-4-boundary).

**P0 · Trust and prompt injection, risk.** Keep DB, Supabase secrets, Hindsight and LLM keys out of the crawler. Authenticate service-to-service calls over verified TLS or an equivalently isolated channel. Bind response to request, authorized target and producer version. Never forward end-user bearer tokens to crawled hosts. Treat HTML, schema markup, snippets, model text and recalled facts as untrusted content. Remove executable markup, cap excerpts, redact secrets before persistence, escape previews and allowlist structured actions. Verify every cited ID, page and factual claim against stored evidence. No network destination, approval, bank or command may be selected by page text. V2 injection cases are useful regressions, not a general defense.

**P1 · Scoring, confirmed ambiguity.** R §3.2 starts at 100 with page penalties for description 15, title 10, duplicate 10, H1 8, thin content 10, alt 8, schema 10, noindex 20 and viewport 8. Treat these as versioned heuristics. Exempt intentional noindex, decorative images and inapplicable markup by policy. Use one allowed severity, not “medium–high”. Publish thresholds and treatment of unavailable checks. Proposed reproducible rule:

- Clamp each page once, weight the actual homepage 2 and others 1. Apply HTTPS deduction 15 once at site level if applicable. Deduct 5 per distinct confirmed broken internal destination capped at 15 site-wide. Attribute one issue per source page without double charging. Clamp and round once with specified half-up rounding. Version this formula separately from the uncapped fixture string.
- Fixture arithmetic is `(2×67 + 90)/3 − 5 = 69.67`, rounding to 70 versus stored 71. Preserve both existing warnings, including title length. `analysis_validator.py` warns only for an exact formula match and does not enforce every deduction or page coverage. Require independent producer arithmetic tests. Fixing a 15-point homepage issue in that two-page weighting implies 10 aggregate points before clipping, not a guaranteed 15. Compare the same pages, scoring version and coverage.

**P1 · Citation validity, confirmed limits.** `analysis_validator.py:42–72` checks counts, rates within 0.005 and URL shape. It cannot prove a cited URL supported an answer. Use fixed unbranded queries, locale, engine/model, timestamp, provider request evidence, per-query answer attribution and brand aliases. Count each successful comparable query once, report attempted/usable counts and exclude failed or unverifiable responses. A valid uncited answer can count zero. Missing evidence is unavailable. Distinguish exact host (default) from explicitly declared subdomain rollups. Never use substring matches or infer destination from opaque redirect links. Keep unavailable rate null and query results empty or null. Avoid mixing retrieval and answer rates.

**P1 · External evidence.** [Tavily Search](https://docs.tavily.com/documentation/api-reference/endpoint/search) separates results from optional generated answers. Its retrieval hits alone are a search visibility proxy. Verify response attribution, empty grounding handling and display terms against [Google grounding documentation](https://ai.google.dev/gemini-api/docs/google-search) before enabling Gemini. R's Perplexity endpoint retirement, request format, credits, quotas, outage chronology, benchmark throughput, citation volatility and claimed lift percentages remain unverified here. Require a dated official contract and redacted successful and failed responses for the chosen provider. [Google Search changes](https://developers.google.com/search/updates?version=published) support avoiding FAQ rich-result promises. [PSI guidance](https://developers.google.com/speed/docs/insights/faq) distinguishes real-user and lab observations. Keep missing field metrics null. [RFC 9309 §2.3](https://www.rfc-editor.org/rfc/rfc9309.html#section-2.3) distinguishes unavailable and unreachable robots files. Stopping on 401/403 is a conservative product choice. AI bot directives and llms.txt do not demonstrate indexing.

**P1 · Dataset incompatibility, confirmed.** H §5 spells the flags `verified_measurement`, `verified_causality` and uses `origin`. `backend/schemas/outcome.py:16–78` requires `data_mode: synthetic` and uses `measurement_verified` and `causality_verified`, both false. Extras are forbidden. Existing `fixtures/synthetic_experiments.json` has exp-001 title 28→18, exp-002 repetition 18→25, exp-003 FAQ neutral. New exp-004 can use score 70→75 with 404 evidence in text, since broken-link count is not a Metrics field. Exp-005 position 19→17 and citation 0.50→0.25 must be inconclusive. Keep exact affected URLs, timestamps, source and synthetic labels. Version separately because V2 loads all records and hashes inputs. Never reassign acmecloud.io history to an unrelated demo host.

**P1 · Memory routing and delivery, confirmed.** `services/memory_router.py` derives tenant banks from both UUIDs and domain with separate environment prefixes. `Application.memory_scope` verifies persisted mapping. `memory/memory_service.py:43–74` supports bound tenant creation. In contrast `evaluation/v2.py:select_history` computes a legacy domain test bank and filters by document metadata. Keep that benchmark isolated. Do not reuse its bank selection for product traffic. `state/outbox.py` has five-minute leases, backoff and stale lease rejection. No running dispatcher exists. Before enabling it define a least-privileged worker identity under RLS, idempotent replay after partial issue delivery, dead-letter review and tenancy checks. Ingest already enqueues even test audits. Prevent accidental backlog publication on later startup.

**P2 · Band and reliability.** [Band's integration guide](https://docs.band.ai/connect/choose-integration-path) supports WebSocket mentions versus platform MCP operations without a live connection. “Send-only” is too narrow a description of platform management. Actual Desktop configuration, SDK compatibility and event access need rehearsal. Map room and participant to authorized tenant access, avoid exposing private recall to a shared room and use a dashboard deep link for human decisions. Do not depend on websocket continuity, vendor free tiers or the earlier handoff's unverified judging weights.

## 7. Recommended final architecture

1. **Dashboard and optional Band/MCP adapters** authenticate through a single Member 1 application boundary. The dashboard is the authoritative review surface. Give adapters explicit capabilities.
2. **Member 1 API** resolves subject, workspace, site and limits in a short transaction. Release the lock before calling the private analyzer. Send only the approved target and options. Validate response and reauthorize in a new transaction before ingestion. Never hold workspace advisory locks during provider waits.
3. **Member 2 analyzer** owns network safety, extraction, deterministic scores, citations and source disclosure. It returns observations without DB writes, model actions or tenant secrets. Keep independent deployments with versioned HTTP and shared contract fixtures.
4. **PostgreSQL** owns immutable evidence, site permissions, approvals, executions and delivery state. **Hindsight** provides scoped semantic retrieval. Join recalled identities to authoritative evidence before model use. Distinguish pending synchronization from no history.
5. **Reasoner** receives a bounded evidence registry and produces typed proposals. A separate policy layer verifies references, renders changes and enforces human approval. A narrowly scoped connector executes only authorized revisions. Re-crawl establishes technical state. Later observation windows support outcomes, with causality separately assessed.

This preserves the product loop from audit through recommendation, intervention, measurement and recall without coupling page load to every downstream service.

## 8. Member 1 and Member 2 responsibility matrix

| Boundary | Member 1 | Member 2 | Joint acceptance |
|---|---|---|---|
| Contract | Maintains canonical reader, fixtures and negative tests | Owns truthful serializer and capabilities | Version, engine, examples, status and error table |
| Fetch | Validates requested registered site, service policy and budget | Owns all destinations, robots, transport, parsing, score and provenance | Security evidence and bounded latency |
| Data | Auth, RLS, snapshots, bank resolution, evaluator and delivery | Supplies report and separate proposed synthetic examples | Evidence IDs, timestamps, metric meaning and consent |
| Demo | UI, model, comparison, approval and connector policy | Operates controlled static origin, baseline and recrawl | Determine allowed change, deploy version, restore and rehearse |
| Operations | DB, auth, model, memory and optional Band credentials | Isolated crawler and optional provider credentials | Separate secrets, rotation owners, health and failure playbook |

Member 1 can independently build the mock transport, route guards, read model, fake evidence selector and UI against the locked sample. Member 2 can concurrently produce a static audit, golden outputs, network denial evidence and demo site. Neither should implement a second canonical validator, separate approval system or independent memory router. Producer validation and consumer revalidation serve different trust boundaries.

## 9. Required integration contract decisions

Before coding the adapter, sign off the following proposed defaults. H §1 is a starting point.

| Area | Recommended agreement |
|---|---|
| Service | Fixed allowlisted base, authenticated requests, no redirects. `GET /health` returns status and supported report version, optionally capabilities/build. Health confirms compatibility only. `POST /api/v1/audit` is private. No browser access or wildcard CORS. |
| Inputs | Derive HTTPS root from registered canonical host for the first slice. Registration retains domain, not path, scheme or port. A path-specific audit needs a separately validated target policy. `max_pages` integer 1–3, default 2. Empty `competitor_urls`, citations, performance and Playwright false by default. Reject unsupported true flags, unknown fields and coercion. Later allow up to two explicit rivals with their own budgets. |
| Timing | Proposed 15 s basic / 45 s enriched **client totals**. Analyzer stops by 12/40 s with reserve for transit and parsing. Propagate remaining deadline, cap per-hop time by remaining budget, cancel child work, limit per-host concurrency and total bytes. No blind POST retry. If measured tails exceed budget, split optional enrichment into jobs. |
| Response | 200 finite bounded JSON with at least one usable in-scope page for this product path. Match request, target, version and expected coverage. Require fresh, stable producer IDs for new runs and identical replay for an idempotency key. Check timestamp plausibility, per-module source labels and report size before storage. |
| Provenance | Preserve exact parsed report, including warnings and nulls. Data-source origins live/synthetic must yield matching live/synthetic/hybrid mode. Status success/unavailable/fallback is independent. No silent example substitution. Mark synthetic substitution and keep it in test. Reject contradictory module evidence even when a different source succeeds. |
| Failure | H's 400 blocked/invalid, 422 no usable source and 504 deadline are reasonable. Distinguish request validation 422 by stable code. Add 401/403 service auth, 409 conflicting replay, 429 with retry guidance and 502/503 malformed/unavailable upstream. Return sanitized codes and correlation ID. Optional provider failure may yield 200 with explicit unavailability if core crawl succeeded. |
| Replay | Distinguish caller request ID, producer `analysis_id` and internal UUID. Scope replay keys by workspace/site/environment and normalized request hash. `Application.ingest` deduplicates by external ID and digest only. Cross-process exactly-once requests require producer support or a later durable job record. |
| Delivery | Member 2 supplies versioned URL, two or three sanitized reports, blocked/timeout examples, documented scoring vectors and network controls. Member 1 publishes acceptance results against the actual reader. No secret in samples, tracebacks or headers copied to clients. |

## 10. Revised remaining development roadmap

Keep Phase 3 closed. Use the following proposed sequence because the README stops at the Phase 4 hold. H's schema numbering does not constitute an approved schedule.

- **4 — Audit intake.** Establish authenticated mock-to-snapshot flow. Integrate the real producer only after evidence review.
- **5 — Evidence and recommendation preview.** Build test-only history selection and grounded plan generation. Start the minimal scorecard and paired comparison here. Bring comparison ahead of editing because it tests the core memory claim independently.
- **6 — Human review.** Finalize scoped plan storage, proof workflow, versioned preview and immutable decisions. Mock the connector. Resolve migration access before database extensions.
- **7 — Controlled intervention.** One reversible metadata change on an owned static site, verification and rollback. No general-purpose HTML writer.
- **8 — Outcomes and delivery.** Ingest comparable observations, publish approved outcome events, surface delivery status and run the repeatable comparison. Start test-bank retrieval earlier in Phase 5 under separate authorization.
- **9 — Optional channels and hardening.** Band, MCP, browser isolation, more providers, broader competitors, deployment, retention and load tests. Instrument security and failure handling from Phase 4 onward.

**Critical path for a real read-only demo** is contract → producer plus consumer in parallel → passing report → scoped snapshot → evidence selection → validated preview → rehearsal. An actual Hindsight claim adds authorized test-bank preparation and confirmed retrieval. An actual edit adds ownership proof, migration readiness, durable decisions, reversible connector and independent verification. No dependency on Band for either path.

## 11. Phase-wise time estimates and dependencies

Planning estimates in focused person-hours for two developers familiar with the stack. Include ordinary tests and integration, exclude elapsed provider approvals, credential recovery, waiting for real SEO outcomes and major deployment incidents. Work can overlap across columns. These are estimates, not measured throughput.

| Phase | M1 hours | M2 hours | Dependency and exit |
|---|---:|---:|---|
| 4 | 6–10 | 10–18 | Contract decisions. Mock stage independently usable. Safe static service and real samples required for connected exit. |
| 5 | 8–14 | 2–4 | Frozen report, authorized test history or clearly labeled direct fixtures. Dashboard preview and comparison. |
| 6 | 8–14 | 2–4 | Plan and proof design, approved migration path. Decision ledger and denial tests. |
| 7 | 10–18 | 4–8 | Controlled deployment, connector credentials and Phase 6. Conditional apply, recrawl, restore. |
| 8 | 10–18 | 4–8 | Evaluator policy, scoped worker and approved test bank. Reconciled delivery and evaluation. |
| 9 | 16–32+ | 12–24+ | Stable core. Separate time boxes for optional integrations. Production assurance requires further review. |

Phases 4–8 total **42–74 M1 hours and 22–42 M2 hours**. A two-person eight-hour event cannot reliably deliver all of them from this checkout. R §5.3 assumes a much more mature producer.

**If only eight hours remain**, budget the first 30 minutes for contract and go/no-go. Spend hours 0.5–3 on the smallest mock read path in parallel with a static report and demo origin. Hours 3–5 connect a minimal scorecard and one evidence-backed preview using prepared artifacts if required. Hours 5–6 try only a verified producer or previously authorized retrieval. Reserve the last two hours for failure rehearsal and reset. This is a reduced demonstration, not Phase 4–8 acceptance. If the UI is unavailable use an authenticated API walkthrough. If the site or provider fails, display dated replay with provenance. Never represent a prepared diff as applied, a fixture as a live audit or direct history as Hindsight.

## 12. Phase 4 readiness verdict

**Technically ready for a mock-first start after owner approval and the §9 minimum decisions. Not cleared for arbitrary public crawling or trusted-live storage.** No real service, migration login, live LLM, Hindsight call or new database schema is needed to develop the basic adapter. New application code and tests will be needed after approval. The existing analysis schema can remain unchanged for truthful v1.1.0 reports. A real aiohttp-only producer requires negotiated reader support before connected acceptance.

Minimum decisions now are engine/version, site-derived target and options, endpoint and trust model, deadline/error envelope, test-only ingestion and replay semantics. Detailed connector, Band and outcome storage choices can wait. The current user instruction withholds implementation approval.

## 13. Recommended Phase 4 implementation plan

1. **Freeze the exchange.** Agree a small request specification and producer capability response. Use the unchanged sample as a **hybrid test** input and isolated in-memory mutations for rejection paths. Keep producer and consumer errors distinct.
2. **Build a private client seam.** Inject mock HTTP transport, fixed configuration, strict parsing, bounded deadlines and sanitized errors. Add a real transport behind an explicit configuration gate. No automatic fallback from a failed real audit into a success fixture.
3. **Expose the minimum authenticated routes.** Use `state/dependencies.py:application`, workspace/site discovery as needed, audit POST and scoped GET. Add a preflight permission check equivalent to ANALYZE before network cost. A read-only site listing is insufficient. Recheck in `Application.ingest` after I/O. Keep `trusted_live` inaccessible and false.
4. **Project a scorecard.** Return internal ID, requested and observed target, source mode, storage environment, timestamps, page coverage, issue/page pairs, warnings, nullable metrics and sync pending state. Never forward privileged fields or unescaped HTML. Keep the existing outbox dormant.
5. **Run two acceptance gates only after approval.** Do not expand into recommendations, schema migrations, worker activation, external model calls, browser crawling, Band or site edits in this phase.

### Acceptance criteria

| Gate | Observable pass condition |
|---|---|
| A1 · Authentication and tenancy | Invalid token, inactive user, outsider, viewer POST, disabled site and mismatched workspace/site cause zero producer calls. Viewer can read permitted snapshots. Same domain across two workspaces never crosses IDs. Revocation during a delayed response prevents ingestion. |
| A2 · Contract | Locked sample round-trips with original warnings, nullable fields and test environment. Reject malformed, oversized, nonfinite, wrong-version, mismatched URL, duplicate issue/page, unusable-source and inconsistent provenance responses. Verify no writes on rejected responses. |
| A3 · Atomicity | First valid response yields one scoped analysis, exact issues, one pending outbox item and ingestion activity. Identical replay returns same UUID without duplicates. Changed body for same external ID conflicts. Simulated transaction failure leaves no partial snapshot. Define concurrent conflict behavior explicitly. |
| A4 · Resilience | Mock health mismatch, 400/422/429/5xx, timeout, cancellation and redirect attempts produce bounded safe errors. No request-controlled service URL, secrets in logs, unapproved external traffic or live writes. Show pending versus unavailable accurately. |
| B1 · Real handshake | Two or three sanitized producer reports pass the canonical validator and extra request checks. At least one controlled static page and one partial provider case. Document warnings. Recompute example score and verify actual engine. |
| B2 · Network and rehearsal | Demonstrate simulated denied destinations, pinning, redirect, robots, MIME, byte and concurrency limits before enabling public input. Record sample size, completion rate and latency against deadlines on approved targets. Demonstrate failure and labeled replay. Disable any path missing evidence. |

Gate A permits independent development sign-off only. Gate B is required to claim connected verification. Trusted-live promotion remains a separate owner decision.

## 14. Decisions requiring project owner approval

| When | Decision requested | Recommended default |
|---|---|---|
| Before work | Authorize Phase 4 scope and contract | Gate A first, separate decision for connected tests. |
| Before producer freeze | Choose truthful engine/version and scoring rules | Maintain v1.1.0 for genuine supported engines. Approve parallel version if aiohttp is required. Publish capped rubric separately. |
| Before outbound access | Approve targets, deployment, service authentication, allowed providers, quotas and retention | Controlled static targets, test storage, no optional paid calls. |
| Before memory claims | Authorize scoped test-bank population, reads and evaluation budget | Three arms, no cross-domain reuse, preserve historical artifacts. |
| Before further migrations or edits | Resolve privileged login and approve additive schema, actor policy, site proof, specific connector and rollback procedure | Preview only until proven. No runtime privilege expansion by default. |
| Before operational changes | Decide persistent Windows time remediation, Band exposure and any production rollout | Verify time separately. Defer optional channels until rehearsal succeeds. |

## 15. Final recommendation

Keep the verified Phase 3 foundation and make the next milestone a trustworthy audit snapshot. Ask Member 2 first for an honest engine declaration, two passing reports, a controlled origin and evidence of bounded network behavior. Demonstrate a meaningful recommendation difference only when observed. If time runs short, cut live editing and optional vendors first. Preserve tenant isolation, truthful provenance, human control and a clear distinction between measured technical change and later SEO outcomes.

**Decision pending. Phase 4 has not started.**
