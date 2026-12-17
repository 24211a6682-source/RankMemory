# Phase 7 — Frontend and API integration

React, Vite, TypeScript and Tailwind dashboard with Supabase registration, login and sign-out. Authenticated APIs support workspace and website creation and selection, real audits, test snapshot history and read-only Hindsight recall. The dashboard shows findings, keywords, source status, observed versus proposed actions and both recorded Phase 6 runs.

## Verification

- 112 backend tests passed, including tenant denial, scoped audit history and recall provenance. TypeScript and Vite production build passed. The main bundle triggered a size warning at 515 kB minified, 150 kB gzip.
- Browser-tested the Supabase SDK against a disposable local auth adapter with ES256 and temporary SQLite. Registration, sign-out, login, workspace creation, website registration and saved snapshot retrieval passed.
- Real example.com crawl returned score 47, five findings and unavailable citations. Groq recommendation previews rendered. The comparison lab displayed the recorded synthetic experiments.
- Browser recall correctly reported unavailable with Hindsight disabled. Successful recall was tested with an offline service double. Hosted Supabase login and email confirmation remain unverified because the publishable key was absent.
- No hosted migration, hosted test data, live memory writes, external website changes or Phase 8 work.

## Run

Set the two public frontend variables from frontend/.env.example for the backend's Supabase project. In frontend run `npm ci` then `npm run dev`. Vite proxies /api/ and /preview/learning to FastAPI on 127.0.0.1:8000. For deployment serve dist over HTTPS and proxy both paths on the same origin.
Use the [Phase 4B service settings](phase-4b-implementation-report.md) for real audits and Groq. Registration does not expand the analyzer allowlist. Hindsight reads only the authenticated site's test bank. Pending outbox items are separate from recalled observations.
