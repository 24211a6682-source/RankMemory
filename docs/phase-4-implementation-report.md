# Phase 4 — Website Intelligence integration

17 December 2026 · Implementation commit `d03e2d9266e78e61808bf0179c0eeb7fe10c02d2`

**Gate A passed offline. Gate B pending. Phase 5 has not started.**

- Run `uvicorn api:app` from backend with the project environment and Phase 3 authentication/database configuration.
- POST `/api/v1/workspaces/{workspace_id}/websites/{website_id}/audits` with a bearer token and optional JSON options. GET the same path plus `/{audit_id}` using the returned internal UUID.
- Default `RM_AUDIT_MODE=mock` replays the unchanged hybrid acmecloud.io fixture only. Use max_pages 2 or 3. Optional flags do not change recorded observations.
- Real mode requires `RM_AUDIT_MODE=real`, `RM_AUDIT_ORIGIN` (canonical HTTPS origin) and `RM_AUDIT_TOKEN` (service bearer). No silent fallback.
- Async health and audit calls enforce v1.1.0, site identity, 2 MiB response cap, no redirects, sanitized failures and 15/45 s network budgets.
- Access checks precede dispatch and repeat on ingestion. Snapshots stay in test storage. Scorecards include adapter, source provenance, coverage, issues, score, citations, warnings and queue state.
- Same scoped external ID and digest reuse a snapshot. Changed content conflicts. This does not deduplicate network calls with distinct producer IDs.
- All 13 tables retained. No migration, Hindsight delivery, live website change or hosted test performed.

## Verification

One offline unittest discovery run passed 91 of 92 cases. The HTTP mock incorrectly modeled async context management and streaming. After correcting the test double, the failed case passed in isolation. All 92 cases passed across runs.
Coverage includes authorization, revocation during I/O, tenant isolation, invalid responses, bounded HTTP, service failures, atomic rollback and replay.

## Gate B blockers

No approved real endpoint or producer evidence was supplied. Confirm service authentication, truthful v1.1.0 engine, sanitized samples, scoring and network safety before connected testing. Real latency and crawl behavior remain unverified.
