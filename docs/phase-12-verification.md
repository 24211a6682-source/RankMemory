# Phase 12 | Verification record

**Result — critical demonstration verified.** Backend fix `4bd2d05` was deployed on Render Free. Vercel Hobby served the existing frontend. See the [demo script](phase-12-demo.md).

## Production evidence

- Signed-in browser displayed the dedicated Phase 12 Demo 18 Dec workspace, example.com findings and persisted approval controls. The authenticated API drove the mutations, with explicit human approval in chat.
- Audit `808388a9-9bab-4801-82f1-cbd9e6aef5da` used aiohttp + BeautifulSoup, schema 1.1.1. One page scored 47. Five findings included evidence. Citation rate and performance score were unavailable.
- Initial plan creation returned 500. Render had identical primary and fallback targets. Removed both fallback settings in Render and the Blueprint, preserved validation and added a deployment regression. Groq openai/gpt-oss-120b then produced five actions.
- The owner approved the missing-description preview with hash `c197f59bbe5b5ea148446ceaf379df23c290ab3c62f412f07211bc1f2ca273e5`. The draft cut off mid-word. Approval applied only to the isolated test.
- Execution `6cb21392-a8d5-44dd-8662-9af625e05f72` applied once. The same idempotency key replayed it. Synthetic 67 → 60 was classified degraded. No ranking, traffic or live SEO effect was measured.
- Experiment `5550d238-b4c7-4000-8c89-9a2622c74fd6` moved from pending to sent. Two real Hindsight facts referenced that synthetic experiment. Advice changed from drafting a page-specific description to pausing the tactic. The adapted plan used local rules with matched evidence.
- Rollback returned rolled_back. History contained one isolated execution and 11 audit events at verification. Authority was revoked and rechecked.
- A second hosted identity signed in via the approved disposable email alias. Its workspace list excluded the demo. Audits, memories, plans, executions and outcomes each returned 403. Test sign-out returned 204.
- Band used the verified HTTPS session from Windows Credential Manager. The prior conversation failed to resume. A fresh chat visibly invoked both tools. Recall returned HTTP 200 and two synthetic facts for the same experiment. Recommendation generation returned HTTP 200 and five Groq actions.

## Reliability and boundaries

- In a separate fresh test bank and local SQLite outbox, a simulated failure after successful remote retain triggered retry. Delivery completed with one document and the same two fact IDs before and after retry. This verifies one recovery case, not universal exactly-once delivery.
- Observed Hindsight's missing-bank 404 and restricted empty results to its exact bank-specific detail. Generic and mismatched 404s now fail closed. Regression checks cover allowlisting, mixed DNS answers, pinning, private IPs, redirects, robots, size limits and timeouts.
- 134 backend tests passed. TypeScript and Vite passed with a 528 kB minified bundle warning. At 390 × 844 the approvals page had no document-level horizontal overflow. Loading and fetch-error states were observed across deployment checks. Full mobile device coverage remains open.
- HTTPS frontend, health, readiness and comparison replay returned 200. Unauthenticated workspace access returned 401, production preflight 200, unrelated origin 400 and public OpenAPI 404. Known configured backend key and database URL values matched neither 142 tracked files nor the deployed JS bundle. This was a targeted check.
- Production uses the restricted analyzer target and test-only adapter. No hosted migrations, live site changes, live memory writes or existing user deletions. Test data and disposable identities remain for authorized review.

## Remaining operational limits

Band's short-lived login was verified with hidden password entry and a verified access token. Automatic refresh and expiry-to-renewal were not exercised. Workspace and site discovery could wrap the existing authenticated GET routes with two read-only tools returning scoped IDs and labels. Deferred to preserve the verified six-tool contract.
Warm Render before presenting. Provider latency and quotas vary. The fresh chat and saved replay are the preferred fallback paths.
