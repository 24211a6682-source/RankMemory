# RankMemory

**Phase 3** adds the transactional state and identity foundation. Read the [setup guide and ER diagram](docs/phase-3.md), [Phase 2.1 results](docs/phase-2.1.md) and [current handoff](RankMemory_Codex_Handoff.md).
## Roadmap

- **Phase 3 closed on 17 December 2026.** Hosted authentication, tenant isolation and cleanup passed. The project owner manually confirmed exactly one revision row, `0002_security`, in Supabase SQL Editor. The CLI could not authenticate. See the [final verification report](docs/phase-3-final-verification.md).
- **Open operations.** Resolve privileged CLI authentication before future migrations. Persistent Windows time synchronization remains unverified.
- **Phase 4 is on hold.** Work has not started and requires separate approval.

RankMemory includes an offline-tested v1.1.0 analysis boundary, Hindsight integration, NVIDIA and Groq clients, and a controlled evaluation runner. See the [Phase 1 foundation](docs/phase-1.md) and [Phase 2 provider and benchmark guide](docs/phase-2.md). The application server and dashboard are future phases.

## Backend setup on Windows

From the repository root, use CPython 3.15.2 and the existing backend virtual environment if present. For a new checkout only, create and populate it with the following commands.

```powershell
Set-Location backend
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run the offline checks from `backend`. These need no keys.

```powershell
.\.venv\Scripts\python.exe -B -m pip check
.\.venv\Scripts\python.exe -B test_schema.py
.\.venv\Scripts\python.exe -B -m unittest discover -v
```

`requirements.in` records direct dependencies. `requirements.txt` pins the full installed Windows environment. Regenerate it only in an isolated environment after reviewing upgrades and running the suite. No additional test runner is needed.

## Secrets and diagnostics

For a new checkout, use `.env.example` as a template for `backend/.env`. Preserve any existing values. Process environment variables take precedence. Keep secrets in the backend only and out of logs and source control.

After configuring NVIDIA_API_KEY and GROQ_API_KEY locally, run the following from `backend`.

```powershell
.\.venv\Scripts\python.exe -B -m scripts.check_models
```

The diagnostic sends authenticated GET requests to fixed model-list endpoints only. It skips missing keys and exits nonzero if either provider is skipped, fails or has no requested IDs. An ID in a catalog does not establish successful inference.

The legacy Hindsight smoke scripts `test_hindsight.py`, `test_memory.py` and `test_outcomes.py` require `--write-test-bank` when invoked directly. They can upsert existing remote documents. Use only with a disposable Hindsight environment and explicit permission. They are never executed by the offline suite.
