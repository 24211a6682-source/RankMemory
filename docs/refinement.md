# RankMemory refinement verification

Local branch `codex/product-refinement` starts at `bf95f18`. Production remains unchanged. No migration, website edit, bank write or deployment was performed.

## Changes by commit

| Commit | Files and purpose |
| --- | --- |
| a064639 | backend/services/execution.py and tests/test_execution.py, frontend/src/{main,panels,status}.tsx, style.css, interaction.test.mjs and npm manifests. Whole-word drafts, scoped forms, previews and mutation feedback. |
| 386df27 | Frontend entry page, favicon, panels, styles and interaction tests. Public /comparison uses recorded synthetic experiments. |
| 860f1f6 | Frontend workflow.tsx, effects.tsx, main.tsx, panels.tsx, status.tsx, styles and tests. Audit progress, navigation, native dialogs, delayed loading help and reduced motion. |
| 0bfc5cc | backend/band_mcp.py, tests/test_band_mcp.py and README.md. Two authenticated read-only discovery tools. |
| 3d968fe | backend/scripts/recheck_preview.py, tests/test_grounded.py and [recorded results](controlled-comparison.json). |
| 19a0407 | Workflow, panels and interaction tests. Exclude superseded proposals and check responsive breakpoints. |

## Controlled experiment

One frozen AcmeCloud fixture, five findings, synthetic experiments and read-only recall from the existing tenant test bank. Run from backend with `.\.venv\Scripts\python.exe -B -m scripts.recheck_preview` only when another provider run is intended. Requires the original ignored scope and digest files and configured providers. Captures remain local under benchmark-runs.

All three calls used Groq openai/gpt-oss-120b, the same system prompt, ordered findings, schema, validation, temperature 0, low reasoning and 2,048 token limit. Only the synthetic history field varied. The model selects a permitted fix or deferral. The server validates the exact finding and experiment, then renders advice from templates.

| Arm | History | Validated | Inference time | Local policy pauses |
| --- | --- | --- | --- | --- |
| None | Empty | 5/5 | 2,154 ms | 0 |
| Direct | exp-001 through exp-003 | 5/5 | 3,652 ms | 0 |
| Hindsight | Same three verified IDs | 5/5 | 1,775 ms | 0 |

All five actions tied. Both history arms cited exp-003 on the third finding. Exact matching requires that reference. No arm failed. No evidence of better advice, latency or SEO performance follows from this single run. Local rule pauses were evaluated separately. The deployed learning loop still uses deterministic rules for outcome-informed plans. The public lab retains its original recordings.

## Verification

- Backend unittest discovery passed 139 tests versus 134 before refinement. Includes authentication, tenant isolation, crawler SSRF, approvals, execution, rollback and outbox tests. Nine MCP tests and seven grounded tests passed independently.
- Frontend TypeScript, Vite build and Node DOM interactions passed. Node 24+ is needed for the test harness. The public replay test requested only /preview/learning without authorization. Axe reported zero violations on that DOM with contrast disabled. CSS rules checked at 320, 390, 660, 768, 1024 and 1440 px. These checks cannot measure rendered layout.
- Production npm audit reported zero known vulnerabilities. The diff scan found no common credential signatures. Only example environment templates are tracked.
- JS minified/gzip grew from 528.10/152.90 to 535.64/156.04 kB. CSS grew from 14.20/4.42 to 16.79/5.16 kB. Vite still warns about the main chunk above 500 kB. No new runtime dependency. Progress can request plans and outcomes via the existing query cache.
- React Bits patterns adapted in local TypeScript and CSS after reviewing [Stepper](https://reactbits.dev/components/stepper), [SpotlightCard](https://reactbits.dev/components/spotlight-card), [CountUp](https://reactbits.dev/text-animations/count-up) and [AnimatedList](https://reactbits.dev/components/animated-list). Milestones follow saved records. Recall requires a matching experiment in the current query cache. Motion is optional and unavailable metrics stay static.

## Manual acceptance before release

1. With local test configuration, run `.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000` from backend and `npm run dev -- --port 5173` from frontend. Leave VITE_API_BASE_URL empty for the local proxy.
2. Open http://127.0.0.1:5173/comparison signed out, refresh and switch recordings. Inspect at 320, 390, 768 and 1440 px. Check stacking, long previews, contrast and reduced motion. Return home and check signup guidance.
3. Sign in with a test identity. Open New workspace and Add website by keyboard. Tab through each modal and press Escape. Verify focus returns. Select an existing test audit and navigate all six milestones. Check two execution drafts independently without submitting. Recall on an authorized test site and check the experiment reference.
4. Restart the existing local RankMemory-MCP server in Band. If authentication expires, renew privately using the [HTTPS instructions](phase-11-deployment.md). Confirm eight tools and use the [discovery prompt](../README.md#band-desktop). Confirm only authorized workspaces and sites are offered.
5. Browser rendering, screenshots, real Band chat and hosted acceptance remain owner checks. Merge and deployment require approval.
