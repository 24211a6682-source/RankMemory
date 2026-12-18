# Phase 11 — Production Deployment Guide

## 1. Hosting Compatibility, Cost & Architecture Assessment

| Component | Target | Assessment & Rationale |
|---|---|---|
| Frontend | **Vercel** (Hobby / Free) | Pure Vite static SPA (`dist/`). Static headers (`nosniff`, `DENY`, strict referrer/permissions) and SPA rewrites are configured in `frontend/vercel.json`. Calls Render backend directly over HTTPS (`VITE_API_BASE_URL`) to avoid Vercel Hobby 10s–25s proxy timeouts during crawls/Groq/Hindsight calls. |
| Backend + Analyzer | **Render** (Docker Web Service) | **Compatibility note:** `backend/requirements.txt` and `analyzer/requirements.txt` are locked against CPython 3.15 (`fastapi==0.168.1`, `pydantic==2.14.4`, `psycopg-binary==3.3.10`). Using `Dockerfile` (`python:3.15-slim`) avoids native Python buildpack version mismatches. **Colocation & cost:** Render Private Services require a paid plan, and free Web Services spin down after 15 minutes (~30–50s cold start). Colocating `analyzer` on `127.0.0.1:8001` inside the single Render container (`RM_COLOCATE_ANALYZER=1`) keeps `analyzer` unreachable from the public internet, avoids double cold-start timeouts, preserves `RM_AUDIT_TOKEN` auth + SSRF controls, and runs on a single Render Free or Starter ($7/mo for always-on demo) instance. |
| Database & Auth | **Supabase Staging** | Existing PostgreSQL (`0004_outcomes`, 17 forced-RLS tables) + ES256/RS256 JWKS auth. |
| Memory & LLM | **Hindsight & Groq** | Existing `https://` Vectorize Hindsight deployment and Groq `openai/gpt-oss-120b`. |
| Band AI | **Local MCP (`band_mcp.py`)** | Local stdio MCP server targets the deployed `https://<render-service>.onrender.com` origin and scopes Windows Credential Manager sessions per `(api_origin, supabase_project)`. |

---

## 2. Render Deployment (`rankmemory-api`)

1. After deployment approval, choose **New → Blueprint** in Render, connect the private GitHub repository on `main` and review `render.yaml`. Confirm the free plan before applying.
2. Set the required **environment variables / secrets** in the Render Dashboard (never commit them):
   - `SUPABASE_URL`: `https://<PROJECT_REF>.supabase.co`
   - `DATABASE_URL`: `postgresql+psycopg://rankmemory_app.<PROJECT_REF>:<ENCODED_PASSWORD>@<HOST>:<PORT>/postgres`
   - `DATABASE_CA_PEM`: full contents of the Supabase root CA certificate (written to a `0600` temp file at startup by `backend/start.py`), **or** mount a Render Secret File at `/etc/secrets/supabase-ca.crt` and set `DATABASE_CA_FILE=/etc/secrets/supabase-ca.crt`.
   - `HINDSIGHT_BASE_URL` and `HINDSIGHT_API_KEY`
   - `GROQ_API_KEY`
   - Keep the Blueprint's Groq primary settings. Remove stale `LLM_FALLBACK_PROVIDER` and `LLM_FALLBACK_MODEL` overrides on existing services. A duplicate fallback causes plan generation to fail even when readiness passes.
   - `RM_CORS_ORIGINS`: exact Vercel origin, e.g. `https://<your-app>.vercel.app` (no trailing slash, no `*`)
   - `RM_AUDIT_MODE` defaults to `real` in the Blueprint. Configure only an explicitly approved target.
   - `RM_AUDIT_TARGET`: e.g. `https://example.com` (required only when `RM_AUDIT_MODE=real`)
   - `RM_ANALYZER_HOSTS`: comma-separated exact hosts matching `RM_AUDIT_TARGET`
3. Verify Render health checks:
   - Render probes `GET /health/ready` for database and analyzer readiness. Use `GET /health` to verify real audit and Groq modes.
   - Verify readiness manually via `GET https://<render-service>.onrender.com/health/ready` -> expects `200 {"status": "ready", ...}`.

---

## 3. Vercel Deployment (`frontend`)

1. Import the repository in Vercel with **Root Directory** set to `frontend` (uses `frontend/vercel.json`).
2. Configure **Environment Variables** in Vercel:
   - `VITE_SUPABASE_URL`: `https://<PROJECT_REF>.supabase.co`
   - `VITE_SUPABASE_PUBLISHABLE_KEY`: `sb_publishable_...`
   - `VITE_API_BASE_URL`: `https://<render-service>.onrender.com` (must be `https://` origin without trailing slash)
3. In **Supabase Dashboard -> Authentication -> URL Configuration**:
   - Set **Site URL** to `https://<your-app>.vercel.app`
   - Add the exact root URL `https://<your-app>.vercel.app/` to **Redirect URLs**. Preserve existing authorized redirects.
4. Confirm the actual Vercel origin matches Render's `RM_CORS_ORIGINS`. Update and redeploy Render if necessary. Verify the dashboard can load `/preview/learning` and that unauthenticated workspace requests return HTTP 401.

---

## 4. Band AI Local MCP Configuration (Production API)

1. Store a fresh user session scoped to the deployed HTTPS backend (interactive terminal only):
   ```powershell
   D:\RankMemory\backend\.venv\Scripts\python.exe D:\RankMemory\backend\band_mcp.py `
     --api https://<render-service>.onrender.com `
     --project https://<PROJECT_REF>.supabase.co `
     --login
   ```
2. Update Band **Agent Options -> MCP -> RankMemory** args:
   ```json
   {
     "command": "D:\\RankMemory\\backend\\.venv\\Scripts\\python.exe",
     "args": [
       "D:\\RankMemory\\backend\\band_mcp.py",
       "--api", "https://<render-service>.onrender.com",
       "--project", "https://<PROJECT_REF>.supabase.co"
     ]
   }
   ```
3. Restart the Band AI agent session.

---

## 5. Production Smoke-Test Checklist

1. **Liveness & readiness**:
   ```powershell
   Invoke-RestMethod https://<render-service>.onrender.com/health
   Invoke-RestMethod https://<render-service>.onrender.com/health/ready
   ```
2. **CORS restriction**: Confirm browser requests from `https://<your-app>.vercel.app` succeed and unapproved origins receive no `Access-Control-Allow-Origin` header.
3. **Authentication & tenant isolation**: Sign in on Vercel -> load workspace and registered site -> verify `GET /api/v1/workspaces` and `GET .../memories` return `200`.
4. **Band MCP**: Run `list_audits` and `recall_memory` in Band AI Desktop against the deployed HTTPS API (`200`).
5. **Cold-start warning**: On Render Free tier, wake the backend with `GET /health` 60 seconds before any live demo or upgrade `render.yaml` `plan` to `starter`.
