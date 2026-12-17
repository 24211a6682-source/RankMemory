# Phase 5 — Preview integration and verification

Implementation commit `fa56a1b2fbe2feaaf8b83bdf5093d4987d50b7da`
**Phase 5B passed** in `b285a07`. Phase 4B integration `8a5e128` awaits real verification.

## Follow-up verification

- Reused the original tenant test bank without writes. Recall verified exp-001 through exp-003.
- Reproduction captured empty strings for unmatched references in all arms. The original discarded outputs cannot be reconstructed. The strict schema now enumerates valid IDs and the literal `none`. Exact issue, page, action and arm checks remain.
- Same Groq configuration across arms. All five actions validated in each arm. No history 2.232 s, direct 1.229 s, Hindsight 1.328 s. Zero advice changes and one evidence-only change. No uplift claim.
- 99 tests passed after Phase 5B and 100 after Phase 4B integration. Offline HTTP and model doubles verified the scoped audit-to-recommendation path.
- Real crawling remains blocked. Supply Member 2's approved service, network safety evidence and controlled site. Configure RM_AUDIT_ORIGIN, RM_AUDIT_TOKEN and RM_AUDIT_TARGET privately. Use RM_AUDIT_MODE=real and RM_PREVIEW_MODE=groq with history none. Real snapshots remain test-only.

## Original run before correction

- Default RM_PREVIEW_MODE=mock. Set groq for real inference and tenant test-bank recall on the stored AcmeCloud mock audit. No automatic seeding or fallback.
- The isolated verifier used temporary SQLite tenant IDs and a new Hindsight test bank. The bank remains available. Its scope and baseline are local under backend/benchmark-runs/preview-6398f21530904224ad193fcb1107c1a0.
- All three synthetic experiments retained synchronously and recalled with matching document IDs and provenance. Only matching frozen fixture records entered inference.
- One comparison, Groq openai/gpt-oss-120b, temperature 0, low reasoning, strict schema, 2048 output token cap, same prompt, no retries.
- Groq selected actions and experiment references. Server rules rendered the advice.
- No history passed with five page-bound actions in 1.554 seconds.
- Direct history and Hindsight each supplied exp-001 through exp-003. Both failed the recommendation validator. No uplift or tie can be inferred.
- The original run did not preserve the failed choices. Exact count, index, action or reference mismatch is unknown. No replacement runs were made.
- Updated comparison handling preserves accepted plans and reports rejected arms separately.
- Browser-tested /preview against a local replay of the accepted plan and observed rejection statuses with dummy inputs. No authenticated live browser run.
- 98 offline tests passed. Dashboard JavaScript syntax passed. Graphify refreshed.
- Phase 4B remains deferred. No live bank access, migrations, website edits or Phase 6 work.
