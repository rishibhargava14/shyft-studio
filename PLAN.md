# Dukaan Sites — Implementation Plan

Maps every section of `BUILD_SPEC.md` to concrete files. Phases follow §14; each phase ends with tests green, checkboxes updated, and a commit.

Environment notes (see `DECISIONS.md` for rationale): dev runs on **SQLite + local-disk storage** (no Docker on the build machine); Postgres + MinIO remain supported through `DATABASE_URL` / `STORAGE_BACKEND=s3` and `infra/docker-compose.yml`. Python 3.12 via `uv`, Node 22 + pnpm 9.

## Repository layout

```
apps/api/                     FastAPI service (Python 3.12)
  app/config.py               env settings (§16)
  app/db.py, app/models.py    SQLAlchemy 2 models (§3.3) + session
  alembic/                    migrations
  app/schemas/                Pydantic: profile.py (§3.1–3.2), sitespec.py (§3.4), interview.py, api.py
  app/profile/                path get/set, versioning + diff, provenance resolution
  app/providers/              llm.py (LLMProvider: Mock/Gemini/Anthropic/LiteLLM-any), mock_llm.py,
                              vision.py, transcription.py, places.py, stock.py, storage.py, channels.py, email.py
  app/credentials.py          BYO API keys + model choice per owner (encrypted), env fallback
  app/agents/                 ADK agents: runtime.py (structured run, retry-once, llm_calls log),
                              site_planner, copywriter, fact_checker, design_engine, seo, extractor,
                              tagline_writer, update_interpreter, vision_extractor, pipeline.py (ADK orchestrator)
  app/discovery/              enrichers (Places, Website, PhotoExtraction, Instagram handle)
  app/interview/              questions.yaml, engine.py (selection/stop), parsers.py, confirm cards
  app/blueprints/             *.yaml (5 categories) + loader
  app/sitegen/                deterministic props builder, placeholders, section catalogue, contrast utils
  app/services/               assets (Pillow, EXIF strip, variants, colours), jobs (DB queue + worker + scheduler),
                              publishing, domains, launch_kit (QR PDF, OG image, share text), leads, booking,
                              nudges, digest, analytics, editor (actions, undo/redo), updates (chat flow)
  app/routers/                auth, businesses, discovery, assets, interview, generation (SSE), editor,
                              publishing, launch_kit, channels (mock + webhooks), leads, nudges, insights,
                              settings, admin, public (published site API, beacon, forms)
  prompts/*.md                every LLM prompt (Jinja)
  tests/                      pytest
apps/web/                     Next.js 14 App Router + Tailwind (builder, dashboard, published sites)
packages/site-kit/            React section components + 4 themes + CSS tokens + vanilla runtime (forms/beacon)
packages/schemas/             JSON Schema (generated from Pydantic) → TypeScript types
infra/docker-compose.yml      postgres, minio, api, web, worker
evals/                        golden businesses (YAML) + `python -m evals.run` → evals/report.md
scripts/                      dev runner, lighthouse, seed wrappers
```

## Phase checklist

### Phase 0 — Foundations
- [x] Monorepo (pnpm workspaces), `.env.example`, `.gitignore`, `infra/docker-compose.yml`
- [x] FastAPI skeleton + `/health`; Next.js skeleton
- [x] SQLAlchemy models for every §3.3 entity + Alembic initial migration
- [x] Pydantic profile/SiteSpec models → JSON Schema → TS types (`pnpm gen:types`)
- [x] Provider interfaces + Mock implementations (LLM via ADK `BaseLlm`, vision, STT, Places, stock, channel, storage)
- [x] BYO credentials model (owner-supplied keys/models, env fallback)
- [x] CI script (`pnpm run ci`: ruff + pytest + tsc + vitest)

### Phase 1 — Profile & Discovery
- [x] ProfileField + BusinessProfile + versioning/diff
- [x] Enrichers: GooglePlaces (mock fixtures + real API), Website, PhotoExtraction (mock + real vision), Instagram handle
- [x] Upload pipeline: validation, size limit, EXIF strip, web sizes, dominant colours, quality score
- [x] Discovery review screen with source badges, confirm / fix / remove

### Phase 2 — Interview engine
- [x] `questions.yaml` (en/hi), parsers, `select_next_question`, stop conditions, skip/not-sure
- [x] All 8 question formats as UI components
- [x] Voice notes → transcription → Extractor agent with verbatim-quote validation
- [x] This-or-that Bayesian-ish updates; confirm cards every 3–4 answers; resumable sessions; en/hi toggle
- [x] Unit tests for scoring/stop; Playwright interview for 2 golden businesses ≤ 14 questions

### Phase 3 — site-kit
- [x] 16 sections (hero ×3 variants), 4 theme families, token injection, WCAG contrast adjustment
- [x] `/dev/site-kit` gallery; Lighthouse script (all 4 themes meet targets — see `evals/lighthouse.md`)

### Phase 4 — Generation pipeline
- [x] 5 blueprints; ADK agents (planner, copywriter, fact-checker, SEO) + deterministic DesignEngine
- [x] Job queue + SSE progress; provenance + rationale
- [x] Golden businesses ×6 + `python -m evals.run` → `evals/report.md` (0 fabrications, 100% must-haves)

### Phase 5 — Reveal, tour & editor
- [x] Phone/desktop frame, guided tour from rationale, owner-quote credit
- [x] Section action sheet (copy/layout/media/facts), "Something's not right" flow, undo/redo, version restore, "Try a different look"
- [x] E2E: change bakery hours from the editor → hero, hours section and JSON-LD update; undo restores (`apps/web/e2e/generate.spec.ts`)

### Phase 6 — Publishing & handover
- [x] `/s/{slug}` + subdomain middleware, custom-domain DNS verify
- [x] QR poster PDF, share texts, OG image, static export zip, data export
- [x] E2E: live site at `/s/{slug}` (+ subdomain, custom domain), poster PDF (A5), OG image, export zip opened offline matches the live page (`apps/web/e2e/publish.spec.ts`)

### Phase 7 — Day-to-day ops
- [x] Channel adapters (mock chat UI, Twilio, WhatsApp Cloud) + UpdateInterpreter + PendingChange confirm
- [x] Auto-expiring exceptions + banner; leads inbox + forwarding; booking slots
- [x] Nudges scheduler (rate-limited, mutable); weekly digest; analytics beacon + Insights

### Phase 8 — Polish & docs
- [x] Empty/error/loading states, 360px QA (`e2e/mobile.spec.ts`), `/admin/llm`, Settings UI for own keys/models
- [x] Seed script (6 published demo sites + owner login) — pulled forward in Phase 6; E2E runs on the seeded API
- [x] README (Mermaid), DECISIONS, DEMO

## Open questions (resolved with the user on 2026-12-17)
1. No Docker locally → SQLite + local disk in dev, Postgres/S3 via env in prod. **Resolved.**
2. Scope → all phases, backend-first. **Resolved.**
3. Real LLM default → Gemini through ADK; any LiteLLM provider usable. **Resolved.**
4. Extra requirement → owners can add their own API keys of any kind and choose models in Settings; env keys are the fallback. **Added to Phase 0/7/8.**
