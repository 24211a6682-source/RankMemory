# Phase 8 — local Band MCP integration

Implemented `backend/band_mcp.py`: official MCP SDK stdio server with six tools:
`create_audit`, `list_audits`, `get_audit`, `recall_memory`,
`generate_recommendations`, `compare_memory`. Each forwards to the existing HTTP
route; no backend business logic, bank selection, migrations or website changes.

User access tokens are entered through a hidden interactive terminal prompt and
stored with the explicit Windows Credential Manager backend. They are scoped to
API origin and Supabase project, verified using the existing JWT verifier on every
call, and never accepted in tool arguments. No service-role tokens or refresh tokens
are used. Expiry requires manual renewal. API authentication and tenant checks remain
authoritative. This is Windows-user isolation, not isolation from other processes
running as the same Windows user.

HTTP uses a fixed HTTPS origin (HTTP allowed only for 127.0.0.1), no ambient proxies,
no redirects/retries, a timeout and a 2 MiB response limit. Successful JSON and
provenance pass through; backend error codes/status are preserved in `ok:false`
envelopes. Arbitrary error bodies are suppressed. MCP validation errors remain MCP
errors. Audit creation is marked as a write; other tools are previews/reads and may
incur provider cost. Runtime logging is disabled to protect sessions.

## Install and configure

From `D:\RankMemory`:

```powershell
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-mcp.txt
backend/.venv/Scripts/python.exe backend/band_mcp.py --project https://YOUR-PROJECT.supabase.co --login
```

Use your actual backend Supabase public project origin in place of `YOUR-PROJECT`.
Enter a current authenticated user access token only in the hidden terminal prompt,
never in chat or MCP configuration. The backend must already be running with its
normal configuration. Use `--logout` with the same origin/project to remove the
stored session. No credentials were read or populated during implementation.

Band **Agent Options → MCP → Add server → local command**:

```json
{
  "command": "D:\\RankMemory\\backend\\.venv\\Scripts\\python.exe",
  "args": [
    "D:\\RankMemory\\backend\\band_mcp.py",
    "--api", "http://127.0.0.1:8000",
    "--project", "https://YOUR-PROJECT.supabase.co"
  ]
}
```

These are exact command/argument fields; substitute the public project origin.
No environment secrets or working-directory setting are needed. Restart the Band
agent session after saving. The current session cannot acquire new MCP tools merely
by creating these files.

## Verification

Offline regression command from `backend`:
`.venv/Scripts/python.exe -m unittest discover -s tests -q`.
119 tests passed (112 baseline plus seven adapter tests). Checks cover all six HTTP
mappings, provenance, token-free schemas/results, missing/expired/service-role
tokens, redirect refusal, API/provider error preservation, and adapter calls through
the actual FastAPI app with isolated SQLite showing successful audit/list then
cross-tenant 403. That backend fixture uses mocked authentication, not hosted login.

An SDK client launched the real stdio executable, negotiated initialization,
discovered six tools and invoked `list_audits`, receiving the expected missing-session
401. This is protocol verification, **not authenticated invocation from Band AI**.
Graphify code-only refresh completed; its output remains local.

Live Band initialization/discovery and authenticated invocation remain pending the
person's MCP UI configuration, session restart and private authentication. Once
enabled, use an owned workspace/site with `list_audits` and `get_audit`, then verify
read-only recall/preview as supported. Do not claim live evidence from offline mocks.
Existing restrictions remain: test-bank recall, frozen mock snapshot comparisons,
and real-audit recommendations only with Groq and history `none`. Phase 9 not started.
