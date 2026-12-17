# Phase 6 — Hindsight learning demonstration

Open /preview for recorded comparisons, supporting synthetic experiment IDs and model-selected reasons. Replay makes no provider calls.
Each run used the same AcmeCloud homepage projection, questions, prompt and Groq openai/gpt-oss-120b settings across arms (temperature 0, low reasoning, 2048 tokens, no retries).
Actual read-only Hindsight retrieval selected all three provenance-checked synthetic records. Direct history supplied the same records.

| Proposal | No memory | Direct | Hindsight |
|---|---|---|---|
| Descriptive title, positive exp-001 | Gather evidence | Test | Test |
| Repetition, negative exp-002 | Avoid | Avoid | Avoid |
| FAQ markup, neutral exp-003 | Test | Gather evidence | Gather evidence |

The initial no-memory response failed reason validation. Both history arms passed. The table shows the complete repeat after clarifying reason labels equally for all arms. Both recordings are preserved in frontend/learning*.json.
Two actions changed against no memory. Direct and Hindsight tied throughout. This small demonstration cannot establish superiority or SEO impact.
109 regression tests passed. JavaScript syntax checked. No hosted database changes, migrations or live-bank access.
