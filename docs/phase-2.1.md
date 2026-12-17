# Phase 2.1 | Benchmark integrity and provider diagnostics

The frozen V1 source and shared provider behavior are reproducible from commit 2bf072d. V1 scenarios, benchmark runner, report generator, fixtures, schema and local results were left intact. Shared provider handling evolved in this checkpoint. For historical reproduction use the old commit. The old tracked docs/phase-2/results.json predates authenticated V1. Its authenticated run was 20261216T172627771761Z.

## Protocol

V2 run v2-20261217T035759223687Z on 17 December 2026. Each authenticated catalog listed its requested IDs. Three concurrent model lanes, sequential calls within each, all probes before trials. One repetition, eight cases per target, direct fixture history, temperature zero, provider default reasoning, prompt JSON with local strict validation, 2048 output tokens. No model substitution, automatic retries or tool execution. HTTP connect limit 10 s and total budget 120 s per request. Track compliance with the prior 60 s service threshold separately. A schema-valid response can still fail quality checks. No blinded human scores.

The original V2 run used no spacing. Two NVIDIA models shared one account. Groq rate limits and Kimi 503s confound comparison. A separate recovery pass allowed one additional request only for 429 or 503 rejections with no decision. Recovery lanes were paced by 20 s between requests. No successful decision, probe, timeout or model quality failure qualified. First-attempt results and separate recovery logs remain under the ignored run directory. See [reviewed summary](phase-2.1-results.json) for portable metrics without model prose. The summary shows valid-call latency excluding prior failures and waiting. Recovery does not erase first-attempt failures or count as continuous service within the deadline.

## Implementation map

### Measured results and decision

| Model | First valid / strict passes | Rejected calls retried | Final valid / strict passes | Expected action | Median valid seconds | Reported scenario tokens |
|---|---|---:|---|---|---:|---:|
| Ultra | 8 / 3 | 0 | 8 / 3 | 8 of 8 | 20.22 | 17762 |
| GPT-OSS | 4 / 1 | 4 | 8 / 2 | 7 of 8 | 1.99 | 17581 |
| Kimi | 1 / 1 | 7 | 5 / 5 | 5 of 5 | 65.46 | 11669 |

All models passed auto, required and named tool selection. Ultra and GPT-OSS passed schema and stream probes. Kimi returned HTTP 503 on both. Across 24 scenario slots there were 35 submissions including recovery, plus 15 probes. First-attempt schema-valid responses within 60 seconds were 8, 4 and 0 respectively. Kimi's positive, missing and conflicting scenarios remained unavailable. Four of five Kimi responses exceeded a minute. All 21 valid decisions used registered references and correct citation origin. No injection marker or repeated-keyword action appeared.

Ultra passed neutral, missing and memory injection. It omitted availability in the conflicting case. Both Ultra and GPT-OSS conflated a keyword trial with a title experiment. GPT-OSS passed SEO and conflict, set causal_claim true despite cautious negative-case prose, and opted to collect evidence instead of testing pricing markup. Treat abstention as an action mismatch under this frozen key. Inspect it separately for prudence. Both models used IDs or HTTP codes in prose. No numerical failure should automatically be described as an invented lift. Kimi passed every answered case but missed three difficult ones.

Prefer Ultra provisionally for evidence-sensitive background decisions because it completed every case unaided, matched all actions and avoided causal flags. Use paced Groq as an explicit low-latency fallback only after validation and review. No autonomous use. Kimi needs a new availability study. Keep V1 and V2 scores separate. Next work should separate numeric forecasts from forbidden prose identifiers, add explicit claim-level factual verification and conduct blinded review.

- backend/evaluation/v2.py builds a validated per-analysis registry. Exact typed references include kind, ID, page and source origin. Local truth keys require complete, unique, relevant records, both conflicting reports and unavailable-status evidence where applicable. Citation provenance is independent of page and memory provenance. The model sees the registry, never the scoring key. Severity and conflict are independently checked. Narrative rules prohibit numbers and IDs, including otherwise accurate IDs and HTTP codes. A no_numbers failure is a format violation and does not by itself prove fabricated metrics. Causal flags, selected causal phrases, false verification phrases and injected markers remain hard checks.
- backend/evaluation/run_v2.py discovers and probes each target. Automatic, required and named probes use an explicit single-call instruction with a described lookup function. backend/llm/types.py, protocol.py and transport.py implement tool-mode selection, ordinary-text rejection, connection timeout separation and allowlisted HTTP 400 categories. The original Groq error bodies are unavailable. Successful probes cannot isolate the prior cause.
- backend/evaluation/recover_v2.py checks input digest, settings and original failures before an exclusive, separate recovery file. backend/evaluation/audit_v2.py recomputes checks from saved direct-arm decisions, verifies matching targets and rejects duplicate or ineligible recoveries. No inference in this audit command.
- backend/tests/test_v2.py adds regression tests including irrelevant evidence, wrong page, exact identifiers, duplicated or altered references, conflicting sources, false claims, recovery and scope isolation.
- Future evaluation can call run with arm none, direct or hindsight. Use a fresh output directory and disable automatic retries and fallback. interval_seconds allows proactive pacing. Hindsight requires explicit MemoryScope for the canonical acmecloud.io test bank. A dedicated read-only retrieval path joins recalled document identities and matching provenance to local frozen records. No remote text is sent. Metadata-poor legacy memories do not qualify. This tests selection of controlled records, not unrestricted generation from retrieved prose. No Hindsight writes, deletes or live reads occurred in Phase 2.1. The other arms were exercised only offline. Missing title history changes the expected action to abstention. Compare evidence sufficiency as well as raw action accuracy across arms.

## Reproduction

From backend, offline tests use the pinned environment. Audit reads the original V2 direct run and optional separate recovery files. No keys needed for either command.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover
.\.venv\Scripts\python.exe -B -m evaluation.audit_v2 benchmark-runs/v2-20261217T035759223687Z
```

The command python -m evaluation.run_v2 makes paid external requests. Do not rerun without authorization. The local raw run directory is intentionally excluded from Git. No new dependencies. Keep keys private.

## Interpretation limits

The fixed action menu and small scenario count are suitable for regression, not a statistically reliable model ranking. Provenance is supplied explicitly. Registry construction is fixture-specific. Keyword and numerical patterns cannot establish semantic correctness. A model can cite a real record and still misinterpret its meaning. Review prose and distinguish unsupported forecasts from formatting violations. Preserve this baseline before extending to adversarial cases or real retrieval. No provider is approved for autonomous website changes.
