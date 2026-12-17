# Phase 4B — Public audit integration

Implementation `e015688e0f9633c533effdfd8bba8a87864879f3` · Local integration passed. One database cleanup issue remains.

| Public HTTPS target | Pages analyzed | Internal score | Findings | Validation warnings |
|---|---:|---:|---:|---:|
| www.python.org | 2 | 92 | 2 | 0 |
| example.com | 1 | 47 | 5 | 0 |
| example.org | 1 | 47 | 5 | 0 |

The analyzer on 127.0.0.1:8001 used a private ephemeral bearer. Backend port 8000 verified locally signed ES256 tokens and scoped SQLite snapshots. Auth failures and a loopback crawl attempt were rejected. Both services stopped after verification.
Groq openai/gpt-oss-120b returned five validated actions for example.com in 943 ms. No history was sent. The backend verified the audit digest, issue IDs and pages.
106 tests passed, including six crawler and contract tests. No hosted migration, memory write or website edit.

## Scope and operation

Install analyzer/requirements.txt into the backend virtual environment. From backend, run `python -B -m scripts.verify_analyzer` for the explicit external smoke test. It starts both services and generates private credentials.
Standalone from repository root, use `python -m uvicorn analyzer.api:app --app-dir backend --host 127.0.0.1 --port 8001`. Set RM_ANALYZER_HOSTS to comma-separated exact hosts and share a random RM_AUDIT_TOKEN of at least 32 characters privately.
Backend real mode requires RM_AUDIT_MODE=real, RM_DEV_LOOPBACK=1, RM_AUDIT_ORIGIN=http://127.0.0.1:8001, RM_AUDIT_TARGET set to the approved HTTPS origin and RM_PREVIEW_MODE=groq.
Static same-host HTTPS only. v1.1.1 declares aiohttp+bs4. The original v1.1.0 reader and fixture remain. Link checks are sampled, intent is heuristic and sitemap existence, performance, ranks and citations are unmeasured.

## Cleanup exception

The initial verifier incorrectly overrode runtime_engine, which application calls directly. The configured database likely received one active profile for a random local UUID via Application.resolve before workspace authorization returned 403. The UUID was not retained. No deletion was attempted. Review database logs to establish identity before any cleanup. The corrected verifier disables external database URLs and injects the SQLite application directly.
