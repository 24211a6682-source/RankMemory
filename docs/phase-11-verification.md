# Phase 11 deployment verification — 18 December 2026

Deployed main at `1aafa92` on Vercel Hobby and Render Free.

- [Frontend](https://rankmemory-frontend.vercel.app) returned HTTPS 200. The Vite bundle targets the Render API. The browser overview loaded after the CORS redeploy.
- [Health](https://rankmemory-api.onrender.com/health) and [readiness](https://rankmemory-api.onrender.com/health/ready) returned 200. Health reported real audits and Groq previews.
- Production POST preflight with Authorization and Content-Type returned 200. HTTPS localhost and an unrelated origin returned 400. Unauthenticated workspace access returned 401.
- The public learning endpoint returned both recorded comparisons. No new inference or measurement was requested.
- Supabase Site URL is `https://rankmemory-frontend.vercel.app`. The sole allowed redirect is the exact root URL with trailing slash. Both persisted after reload.

Band Desktop saved the Render HTTPS origin and reconnected. The production session in Windows Credential Manager passed JWT verification. The authenticated workspace request returned 200. A separate stdio client using Band’s configured MCP server discovered six tools and received HTTP 200 with `ok=true` from `list_audits` for the registered test site. This check ran outside Band chat. Renew the short-lived session when it expires.

Phase 11 is complete. Phase 12 has not started.
