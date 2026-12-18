# Model and memory comparisons

Local refinement branch only. The authenticated Plan screen requires analyst access or higher. Use an authorized test site with an existing audit. The public Comparison Lab is a recorded replay.

## Controls

- Select GPT-OSS 120B (Groq), Nemotron 3 Ultra (NVIDIA) or Kimi K3.1 Pro (NVIDIA). The existing RM_PREVIEW_MODE=groq setting enables provider inference. Each provider needs its own server-side credential. Mock mode remains separate.
- **Compare models** uses the same audit and selected history for three models. Hindsight is queried once when selected.
- **Compare memory** uses one model with no history, direct site outcomes and Hindsight-verified outcomes. Both history sources use the same latest 50 scoped candidates. Only exact issue and page matches enter inference.
- Each comparison can incur three provider calls. Failed arms stay visible. Empty verified history is labeled. No automatic fallback or retry. The common prompt, temperature 0, schema and 2,048 token limit are fixed. Provider reasoning defaults can differ.
- **Create action plan** performs a new inference. Inspect its actual diff before deciding. Model choices are restricted to the allowed fix or deferral. The server binds the first matching synthetic citation to each finding, restores all matching references and independently checks negative or conflicting outcomes. An advisory pause cannot execute. Approval, authority, hash checks, isolated execution and rollback remain separate.
- Comparisons use POST on the selected audit's /intelligence endpoint and never save plans, change approvals or retain memories. The API rechecks access after inference. Only finding indexes, allowed issue codes, severity, fix codes, temporary references and synthetic outcome labels enter the model input.

## Band Desktop

Use a separate local MCP profile pointed at the matching local backend. Keep the deployed HTTPS profile unchanged. An existing hosted session does not authenticate a different origin. Use the adapter's private interactive login for that local origin. Restart the local adapter and confirm nine tools.

> List my workspaces and ask which to use. List its sites and ask me to choose one. List existing audits. Ask me before running compare_models with hindsight on the chosen audit. Then ask before running compare_memory with model gpt-oss. Show failures, evidence and policy overrides. Do not create an audit.

Model aliases are gpt-oss, nemotron and kimi. Supply model explicitly for generate_recommendations and compare_memory. Omitting it on compare_memory preserves the earlier fixture workflow.

## Verification

Read-only Hindsight recall returned three verified synthetic AcmeCloud experiments. This provider check used the frozen experiment bank. The authenticated site workflow used an isolated database and simulated SDK in regression tests.

| Revised check | Elapsed ms | Result |
| --- | ---: | --- |
| GPT-OSS with Hindsight | 1,186 | 5 validated |
| Nemotron with Hindsight | 8,534 | 5 validated |
| Kimi with Hindsight | — | Provider unavailable |
| Kimi separate retry | 41,362 | 5 validated |
| GPT-OSS without memory | 1,220 | 5 validated |
| GPT-OSS direct history | 1,729 | 5 validated |

The first prototype rejected GPT-OSS's Hindsight response. Nesting references under each finding replaced ambiguous numeric citation indexes. All successful revised runs chose the same five fixes. History added one matching citation. No model or memory advantage was demonstrated. Latencies are individual inference observations.

142 backend tests passed, including authorization, no persistence during comparisons, provider failure, invalid citations, negative history overrides and Band routing. Frontend interaction checks, typecheck and build passed. Manual signed-in browser and Band acceptance remain pending.
