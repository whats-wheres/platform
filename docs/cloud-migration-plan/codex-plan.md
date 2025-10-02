# WhatsWhere Cloud Migration Plan (Codex)

## 1) Executive Summary

This plan migrates the current Docker Compose–based GIS platform (Django API + PostGIS + Redis + React + Nginx) to the proposed cloud-native architecture:

- Railway: Django API, Worker(s), Redis, managed Postgres (PostGIS + pgvector)
- Supabase: Authentication and all PII (profiles, sessions, MFA), real‑time features
- Stripe: Payment processing via webhooks/edge functions
- Netlify: Frontend hosting (React SPA) + CDN
- Cloudflare: Global CDN, DNS, TLS termination, WAF, and DDoS protection

The migration reduces operational overhead and cost, hardens security by isolating PII into Supabase, and improves reliability and scalability (no cold starts; autoscaling for API/Workers). The plan is phased to minimize downtime and includes rollbacks.


## 2) Current State (Summary)

- Backend: Django 4.2 (GeoDjango) + DRF; search, datasets, OGC endpoints; custom users/auth; Stripe integration; semantic search scaffolding
- Data: PostGIS 15; pgvector; Redis (cache/broker)
- Frontend: React 18 (CRA) + Leaflet; built assets present
- Orchestration: Docker Compose with `api`, `db_platform`, `db_billing`, `redis`, `frontend`, `nginx`
- Background: Celery-ready code paths present, but no dedicated worker service defined in Compose
- Security: JWT cookies and API key auth; Nginx CSP/rate-limits
- Gaps: No Supabase integration; prod compose references missing files/services; Celery worker missing; multi-DB router not enabled in active settings; Stripe Edge/Functions not used


## 3) Target Architecture (High Level)

- Identity & PII: Supabase (Auth, user profiles, RLS policies, MFA)
- API Layer: Django API on Railway (gunicorn, stateless) serving datasets/search/OGC/semantic endpoints
- Workers: Separate Celery workers on Railway for harvesters, semantic enrichment, and Stripe webhook processing
- Data: Single managed Postgres instance (PostGIS + pgvector) on Railway (or Neon) for platform data; no PII tables in API database
- Caching/Queue: Redis on Railway (broker + cache)
- Frontend: Netlify serving React SPA; Cloudflare as CDN/DNS in front
- Payments: Stripe Checkout + Webhooks (Cloudflare Worker or Railway webhook endpoint), minimal state mirrored to platform DB


## 4) Gap Analysis (Delta)

- Auth/PII: Currently Django-based (users, profiles, API keys). Target is Supabase for auth/PII. Delta: remove Django auth endpoints and PII models from the API path; add Supabase JWT verification middleware.
- Workers: No Celery worker service in Compose. Target: dedicated Railway worker services with Redis broker.
- DB Routing: Router supports billing-only DB, but active settings use a single default DB. Target: simplify to a single platform DB (recommended) or enable proper multi-DB configuration.
- Stripe: Direct API in Django. Target: Stripe Checkout; process events via webhook handler or edge function; API should not store or handle card data.
- Infra as Code: No Railway manifests; no Netlify config; prod compose references a missing `nginx.prod.conf`. Target: provision Railway services, add Netlify config, and adopt Cloudflare DNS/WAF.
- Frontend: Container runs dev server; target: Netlify static build with SPA redirects and API proxy to `api.whatswhere.com`.
- Observability: Add health checks, logs, metrics (Railway + Cloudflare logs), and smoke tests.


## 5) Migration Strategy (Phased)

Phasing minimizes risk and keeps the platform usable throughout. Each phase ends with acceptance tests and a rollback option.

### Phase 0 — Preparation (1–2 days)
- Establish environments: staging and production for Railway, Supabase, Netlify, Cloudflare, Stripe
- Create secrets vault and naming conventions (Railway variables, Netlify envs, Cloudflare secrets)
- Freeze current main branch; enable feature flags for auth provider and billing mode

Deliverables:
- Secrets inventory; environment matrix; migration runbooks drafted

### Phase 1 — Infra Foundations (3–4 days)
- Railway: create Postgres (with PostGIS + pgvector), Redis; deploy baseline API and Worker services
- Netlify: configure site, SPA redirects, build command; connect to repo
- Cloudflare: set up zones, DNS (CNAME to Netlify, A/AAAA/Proxy to Railway), TLS, WAF rules
- Stripe: configure products/prices; set webhook endpoints for staging and prod

Deliverables:
- Live but limited staging stack: API `/health`, Redis ready, DB ready, frontend deployed

### Phase 2 — Auth & PII to Supabase (5–7 days)
- Supabase: enable Auth; define `profiles` with RLS; optional additional PII tables
- Backend: add Supabase JWT validation middleware; map `sub` (user id/email) to internal user context
- Frontend: replace local auth with `@supabase/supabase-js` session handling; update API calls to send `Authorization: Bearer <access_token>`
- Data migration: export current users; invite or import into Supabase (password reset flow acceptable)
- Deprecate/disable Django `users/*` endpoints and related PII models from API surface

Deliverables:
- Staging sign-in/out working via Supabase; API authorizes Supabase JWTs; no PII in platform DB

### Phase 3 — Billing to Stripe Webhooks/Edge (3–5 days)
- Move checkout/session creation to Stripe-hosted flow; restrict API to read-only product listings and status endpoints
- Implement webhook processor (Railway endpoint or Cloudflare Worker) to sync subscription state keyed by Supabase user id
- Remove card/PII handling from API; keep minimal subscription mirror (tier, status, current_period_end) in platform DB

Deliverables:
- End-to-end checkout and cancel flows in staging; subscription tier reflected in API responses

### Phase 4 — Data & Search Stabilization (3–5 days)
- Confirm PostGIS + pgvector extensions enabled; run migrations for platform schema
- Stand up Celery worker(s) with Redis; offload harvesters and semantic tasks
- Add health checks and caching policies; tighten Nginx (if used) and CORS per new domains

Deliverables:
- Stable query latency; background jobs processed by workers; search endpoints verified

### Phase 5 — Production Cutover (2–3 days)
- Promote staging to production; update DNS in Cloudflare; enable WAF managed rules and rate-limits
- Rotate secrets; validate Stripe webhooks in prod; monitor saturation/scale

Deliverables:
- Production green; app and billing functioning under Cloudflare + Netlify + Railway

### Phase 6 — Decommission & Cleanup (1–2 days)
- Remove old Django auth endpoints/PII DB tables; delete unused Docker services; archive Nginx unless required behind Cloudflare
- Update docs and runbooks

Deliverables:
- Reduced surface area; docs reflect new architecture


## 6) Workstreams & Key Tasks

### A) Backend API (Django)
- Add Supabase JWT verification middleware (accepts `Authorization: Bearer …`); map claims to request user context
- Remove or feature-flag legacy `users/*` endpoints; keep usage tracking on non-PII
- Replace dev server with gunicorn in production; configure ASGI/WSGI as needed
- Refactor Stripe endpoints: expose only product listing and status; move checkout creation/client secrets to Stripe flow
- Add `/api/health/` (200) and `/health/` (OK); consistent health path for Railway

Acceptance:
- Auth protected endpoints accept Supabase JWT; legacy Django auth paths closed in prod

### B) Workers (Celery)
- Introduce Railway worker service using same image; set `CELERY_BROKER_URL` to Redis
- Route harvesters/semantic enrichment and Stripe webhooks processing to workers

Acceptance:
- Long-running jobs do not block API; retry semantics verified

### C) Database
- Provision Railway Postgres; enable PostGIS + pgvector; apply migrations
- Collapse to single platform DB unless there’s a clear compliance need to isolate billing
- Remove PII columns/models from platform DB; key Supabase users via immutable identifier (e.g., `auth.users.id` as foreign key value)

Acceptance:
- Schema contains no PII; all data functions as expected (datasets/search/ogc/semantic)

### D) Auth & Identity (Supabase)
- Configure providers, MFA, password policies
- Create `profiles` table with RLS; duplicate non-sensitive preferences if needed
- Migrate users: invite flow or import tool; reconcile roles/tiers mapped from Stripe

Acceptance:
- End-to-end login/logout; profile fetch via Supabase; API authorization passes

### E) Billing & Payments (Stripe)
- Products/Prices modeled in Stripe; optional mirror in DB for caching
- Webhook handler (Railway or Cloudflare Worker) updates subscription mirror keyed by Supabase user id
- Frontend uses Stripe Checkout; no sensitive data flows through API

Acceptance:
- New checkout and cancellation function; subscription reflected in API and UI

### F) Frontend (Netlify)
- Add `netlify.toml` with SPA redirects and API proxy
- Use Supabase client; include environment variables in Netlify context
- Point to `https://api.whatswhere.com` (Cloudflare proxied)

Acceptance:
- Build succeeds; SPA routes work; authenticated calls reach API with Supabase JWT

### G) Infrastructure & Ops
- Railway: define services, health checks, CPU/memory autoscaling targets
- Cloudflare: DNS, TLS, WAF, Bot mitigation; cache rules for SPA/static
- Observability: logs, request ID propagation, basic SLOs, smoke tests (post-deploy)

Acceptance:
- Health checks pass; logs visible; WAF not blocking legitimate traffic

### H) Security & Compliance
- Secrets lifecycle and rotation; principle of least privilege across all services
- RLS enabled in Supabase; CORS tightened to principal domains
- CSP enforced via Netlify/Cloudflare; cookies secure/httponly where used

Acceptance:
- External scan shows no major misconfig; internal review OK


## 7) Environment & Secrets Map (Indicative)

Frontend (Netlify):
- `REACT_APP_API_URL=https://api.whatswhere.com`
- `REACT_APP_SUPABASE_URL` / `REACT_APP_SUPABASE_ANON_KEY`
- `REACT_APP_STRIPE_PUBLISHABLE_KEY`

API (Railway):
- `DJANGO_SECRET_KEY`
- `DATABASE_URL` (Railway Postgres)
- `REDIS_URL`
- `ALLOWED_HOSTS=api.whatswhere.com`
- `CORS_ALLOWED_ORIGINS=https://www.whatswhere.com,https://app.whatswhere.com`
- `SUPABASE_JWT_SECRET` (for token verification)
- `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`

Workers (Railway):
- `CELERY_BROKER_URL=${REDIS_URL}`
- `CELERY_RESULT_BACKEND=${REDIS_URL}`

Stripe (Dashboard/Workers):
- Product/Price ids, webhook secrets (stage/prod)

Cloudflare:
- DNS zone, API token for CI if automating DNS; optional Workers secrets if using Workers


## 8) Deployment Topology (Railway/Netlify)

Railway Services:
- `django-api`: gunicorn `gis_project.wsgi:application`, min 1, max 4 instances, health `/api/health/`
- `worker-harvest`: `celery -A <proj> worker -Q harvest -l info`
- `worker-semantic`: `celery -A <proj> worker -Q semantic -l info`
- `redis-cache`: managed Redis
- `postgres-main`: Postgres 15 with PostGIS + pgvector

Netlify:
- `build`: `npm run build`
- SPA redirects: `/api/* => https://api.whatswhere.com/:splat` (200)

Cloudflare:
- `A/CNAME`: `api.whatswhere.com` -> Railway; `www.whatswhere.com` -> Netlify
- WAF: OWASP core + rate limits for `/api/`


## 9) Risks & Mitigations

- Auth breakage during cutover
  - Mitigation: dual auth feature flag; staged rollout; backout toggles
- Data inconsistencies (Supabase vs platform DB)
  - Mitigation: idempotent sync; nightly reconciliation job; dashboards
- Webhook delivery failures
  - Mitigation: Stripe retry; dead-letter logging; manual replay runbook
- Performance regressions
  - Mitigation: caching, index review, autoscaling, load tests pre‑cutover
- Cost creep
  - Mitigation: budgets/alerts; scale-to-zero workers; right-sized DB


## 10) Rollback Plan

- Keep legacy Django auth endpoints behind feature flag until full stabilization
- Maintain daily DB snapshots; keep old Compose stack runnable for 2 sprints
- Disable Cloudflare proxy (orange cloud) to route traffic back if necessary
- Revert DNS to prior targets if critical outage


## 11) Timeline & Milestones (Indicative)

- Week 1: Phase 0–1 (prep + infra) complete; staging API up
- Week 2: Phase 2 (Supabase auth) complete; staging auth end‑to‑end
- Week 3: Phase 3–4 (billing + workers/data) complete; performance tuned
- Week 4: Phase 5 (prod cutover) + Phase 6 (cleanup)


## 12) Acceptance Criteria

- Auth: Supabase login/logout; API authorizes Supabase JWT; no PII in platform DB
- Billing: Checkout completes; webhook updates subscription; UI reflects tier
- Data/Jobs: Harvesters and semantic tasks run async; API remains responsive
- Frontend: SPA works under Netlify + Cloudflare; API proxied; CORS/CSP pass
- Ops/Sec: Health checks pass; logs visible; WAF not blocking legit traffic


## 13) Next Actions (Owner/Status)

- Create Railway services (API, workers, Postgres, Redis) — Platform Eng
- Create Supabase project, auth providers, profiles with RLS — Backend Eng
- Add Supabase JWT middleware to Django; feature flag legacy auth — Backend Eng
- Move Stripe flows to Checkout + webhooks; wire webhook handler — Backend Eng
- Add `netlify.toml`, update frontend auth to Supabase — Frontend Eng
- Configure Cloudflare DNS/WAF; connect domains to Netlify/Railway — Platform Eng
- Draft runbooks: user migration, webhook replay, incident rollback — Team


---

This plan aligns with the “Railway + Supabase Hybrid” strategy outlined in the cost‑effective deployment tasks. It prioritizes security (PII isolation), cost control (usage‑based services), and operational simplicity (managed services, autoscaling), with clear phases, acceptance criteria, and rollback points.

## 14) Production Cutover Checklist (Environment‑Specific)

Pre‑Cutover (T‑72h to T‑2h)
- Lower DNS TTLs: Set `api.whatswhere.com` and primary web domains to 300s at Cloudflare.
- Freeze deploys: Lock main branch and package versions for API/Workers/Frontend.
- Backups: Snapshot current Postgres (platform/billing) and export critical tables; export Stripe product/price IDs and current webhook configs.
- Secrets review: Verify Railway, Netlify, Stripe, Supabase, and Cloudflare secrets exist and match staging.
- SSL/TLS: Ensure Cloudflare proxied (orange) with valid certificates for all domains.
- Database readiness: Confirm PostGIS + pgvector enabled; run dry‑run migrations against staging DB.
- Supabase readiness: Auth providers/MFA configured; `profiles` table with RLS; service key available; test JWT verification with sample token.
- Stripe readiness: Products/Prices set; test mode webhooks configured for staging; draft production webhook endpoint URL.
- CORS/Hosts: Prepare `ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS` to include final prod domains (API and app).
- Observability: Dashboards ready (Railway metrics), log drains/alerts configured; smoke tests scripted.

T‑120m to T‑60m
- Announce maintenance window (if required); prepare status page update.
- Scale up: Increase Railway API/Worker min instances by 1 (headroom for cache warmup).
- Warm caches: Hit `/api/health/`, `/api/datasets/search/` representative queries, and OGC endpoints in staging/prod preview.
- Final data sync: Run migrations on staging snapshot; validate search, OGC, billing reads.

T‑30m (Change Window Begins)
- Enable feature flags: Turn on Supabase JWT auth path in API; keep legacy Django auth behind fallback for admin only.
- Deploy API/Workers: Promote staging images to production in Railway.
- Run DB migrations: Apply production migrations to Railway Postgres.
- Configure Stripe webhooks: Add production webhook target (new API/Worker URL or Worker script) and temporarily keep old endpoint active.
- Netlify cutover prep: Ensure `netlify.toml` proxies `/api/*` to `https://api.whatswhere.com` and SPA redirects are present.

Cutover (DNS/Traffic Switch)
- Cloudflare DNS: Point `api.whatswhere.com` to Railway; `www/app.whatswhere.com` to Netlify. Keep proxy on; purge CDN cache.
- Health checks: Verify `/api/health/` (200), `/health` (OK) from multiple regions.
- Smoke tests:
  - Supabase auth: login/logout, token refresh, authorized API call.
  - Search: `/api/datasets/search/` with text, bbox, and lat/lon filters.
  - OGC endpoints: landing, conformance, collections.
  - Stripe flow: test checkout (test mode), confirm webhook processes and subscription mirror updates.
  - Background jobs: enqueue sample harvester/semantic tasks; verify processed by workers.
- Disable legacy paths: Turn off legacy Django `users/*` endpoints in prod routing.
- Stripe: Remove old webhook endpoint after verifying events flowing to new target.

Post‑Cutover (T+30m to T+48h)
- Raise DNS TTLs: Back to 1–4 hours after stability confirmed.
- Tighten WAF/rate limits: Enable managed rules and per‑route limits (search, auth) in Cloudflare; verify not blocking legitimate traffic.
- Monitoring: Watch Railway CPU/mem, 95p latency, worker queue depth, DB connections; adjust autoscaling targets.
- Logs: Validate error budget; triage any 4xx/5xx spikes.
- Secrets rotation: Rotate temporary secrets used for staging if any were shared.
- Documentation: Update runbooks and on‑call procedures; record final Stripe webhook IDs and Cloudflare changes.

Rollback Quick‑Steps (if SLOs breach)
- DNS: Revert `api.whatswhere.com` to prior origin; disable Cloudflare proxy if needed for direct routing.
- Feature flags: Re‑enable legacy Django auth endpoints; disable Supabase auth path.
- Stripe: Re‑enable old webhook endpoint; pause new one.
- Data: If needed, restore Postgres snapshot (only if destructive migrations occurred). Communicate incident and ETA.
