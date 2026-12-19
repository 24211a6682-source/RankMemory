# RankMemory contributor integration review

Branch: `codex/friend-integration` (draft PR only). Base/authoritative commit `ef64a83c898157fd6cd964c45732c92284fcb2bf`; contributor `d767931b30df7e93a6e98a02728b4850cbf5ba7f` from Maniteja8883/RankMemory. Both refs fetched before comparison. One contributor commit, 21 changed files.

## File-by-file decision

| Contributor file | Classification / decision |
|---|---|
| `README.md` | Documentation-only. Preserve our comprehensive history and update it. |
| `TEST_REPORT.md` | Documentation-only. Claims reviewed, original reference checker unavailable in Git. |
| `analyzer/api.py` | Integrate with modifications. Authenticated bounded quick endpoints use existing private analyzer. |
| `backend/.gitignore` | Incompatible. No shared history/cache files are introduced. |
| `backend/api.py` | Integrate with modifications. Register authenticated routes; retain separate Vite hosting. |
| `backend/band_mcp.py` | Integrate with modifications. Keep verified Windows credential storage and existing nine tools. |
| `backend/rankmemory_mcp.py` | Unsafe. Standalone fallback and unscoped mutations rejected. Two useful tools adapted into Band. |
| `backend/services/quick_flow.py` | Integrate with modifications. Eleven weighted checks, safe bounded crawler and offline proposals; no fallback HTML, live demo edits or domain-only memory. |
| `backend/services/quick_routes.py` | Integrate with modifications. Authenticated stateless endpoints, ZIP returned per request; no global cache, history, reset or outcome API. |
| `backend/start.py` | Incompatible. Retain explicit runtime configuration and private analyzer environment. |
| `backend/tests/test_quick_flow.py` | Integrate with modifications. Independent archive/parser and scoring tests, no shared history mutation or remote seeding. |
| `backend/tests/test_rankmemory_mcp.py` | Integrate with modifications. Existing authenticated protocol, route and tool tests extended. |
| `frontend/interaction.test.mjs` | Already implemented. Existing interaction coverage retained. |
| `frontend/src/QuickApp.tsx` | Integrate with modifications. Single Quick scan panel in current dashboard. |
| `frontend/src/QuickHistory.tsx` | Unsafe. Shared global history rejected; existing tenant history remains authoritative. |
| `frontend/src/QuickMcpModal.tsx` | Incompatible. Existing Band configuration and documentation retained; avoid exposing machine paths and unscoped tools. |
| `frontend/src/main.tsx` | Integrate with modifications. Additional navigation item, existing views and root route preserved. |
| `frontend/src/quickTypes.ts` | Integrate with modifications. Minimal types for new result and artifact. |
| `frontend/src/style.css` | Integrate with modifications. Responsive controls and check cards reuse dashboard style. |
| `frontend/vite.config.ts` | Already implemented. Existing API proxy covers new endpoints. |
| `run.sh` | Incompatible. Existing production entrypoint and Windows setup retained. |

## Verification (19 December 2026)

- Backend 153 tests passed, including crawler SSRF/DNS/redirect checks, workspace CRUD, tenant denial, recommendation evidence, approval, execution/rollback, outbox retention and memory isolation. These regressions use isolated fixtures, not live websites or banks.
- Frontend interaction suite and `tsc --noEmit` / Vite production build passed. Used actual local browser with isolated in-memory SQLite and real analyzer. Quick scan displayed 75/100 and eleven checks; mobile (390 x 844) and desktop (1440 x 900) layouts examined, Fix Pack completion displayed. ZIP bytes independently parsed via authenticated local API.
- Actual authenticated workspace creation, website registration, three-page Vintage Vibe audit (95/100, two findings), saved-audit list/get and website name edit returned HTTP 200/201. All test records in memory only.
- Latest direct protected crawler: Vintage Vibe observed 75, offline 75 → 75 (zero proposals); docs.python.org homepage 55 → 63 (one); excalidraw.com 70 → 78 (one). All used eleven checks, network observations held constant. The contributor's exact deep paths and old scores were not reproduced; our crawler accepts HTTPS origins and its scoring rules intentionally differ for empty decorative alt attributes, unknown sitemap and structured data.
- ZIP contains inert before and after HTML, changes, reparse results. The synthetic regression independently parses the artifact with stdlib HTMLParser, verifies no active resources, checks weights total 100 and verifies 23-point fixture improvement and noindex preservation. No ranking or traffic uplift claimed.
- Original contributor quick-flow tests passed 2/2 in a temporary credential-free archived checkout with external network connections blocked. They reproduce the 41 → 88 demo fixture with mocked Hindsight and the synthetic fallback case; they establish neither an actual Hindsight call nor external site improvement. The claimed live external 100 scores remain unverified. The standalone universal server's remote-seeding test was not executed; its global state and domain-only isolation are incompatible with this project. Existing controlled execution/rollback uses tenant test authority and is verified in regressions.
- Actual MCP calls through FastMCP and the authenticated local HTTP adapter returned 200 for both new tools. Eleven registrations, no raw ZIP in the model-facing Fix Pack result. The existing stdio protocol regression passed; Band Desktop GUI was not manually exercised again.
- Actual isolated Hindsight endpoint returned HTTP 200 with zero facts for the new UUID-scoped test bank. No remote memory write or populated-memory trial was performed.
- Actual three-model comparison on the same Vintage Vibe audit and empty test-bank retrieval returned HTTP 200. GPT-OSS: two validated actions (885 ms); Nemotron: two validated actions (30,615 ms); Kimi: `nvidia_timeout`, zero actions. One isolated Kimi retry returned HTTP 502 with the same timeout. No fallback substituted for the failed arm. Kimi live verification remains a provider blocker; no change was made to inference policy or timeouts.

## Security and limitations

Quick endpoints use existing authenticated sessions, same-origin HTTPS URL validation, real producer only, pinned public DNS, robots and same-host canonical redirect handling, shared analyzer concurrency/timeouts and response limits. The quick flow does not use a database, retain memory, generate credentials, apply patches to websites or persist archives. Existing scoped Hindsight and approval/rollback code remains untouched. Offline copies strip scripts (except inert parsed JSON-LD), forms, navigation, and external assets, preserve robots policy, and only propose grounded metadata changes. They are review artifacts, not deployable replicas. A tie is valid when no safe improvement exists. Static HTML, metadata heuristics and sitemap presence do not establish indexing, schema correctness, accessibility or search ranking. No hosted migrations or website writes. No main merge or production deployment.
