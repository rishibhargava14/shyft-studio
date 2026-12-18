# Dukaan Sites

An AI website builder for small Indian businesses (bakeries, salons, clinics, tutors, plumbers) where **the owner never writes a prompt**. We look the business up, read photos of the menu board and visiting card, ask 8–14 tap-and-talk questions in Hindi, English or Hinglish, and build a fast, fact-checked website from the answers. After launch the owner keeps it current by sending a WhatsApp-style message ("closed Monday for Diwali", a photo + "new item mango cheesecake 250"). Every change is previewed and only goes live after they reply **YES**.

Nothing on a generated site is made up. Facts come from a versioned business profile with provenance; an LLM writes only the prose around them, and a FactChecker removes any claim the profile can't support.

- **[DEMO.md](DEMO.md)**: a 5-minute walkthrough of the full lifecycle
- **[DECISIONS.md](DECISIONS.md)**: every design decision, with the alternatives and why
- **[PLAN.md](PLAN.md)**: build phases and their status
- **[evals/report.md](evals/report.md)** and **[evals/lighthouse.md](evals/lighthouse.md)**: quality results for the six golden businesses

## Quick start (no API keys needed)

Requirements: **Node 22**, **pnpm** (`corepack enable`), and **[uv](https://docs.astral.sh/uv/)** (it installs Python 3.12 for you). Docker is not needed for local development.

```bash
pnpm run setup # Python venv + deps, JS deps, database migrations, generated types; copies .env.example → .env
pnpm demo      # seeds 6 published demo businesses, then starts the API (:8000) and the web app (:3000)
```

(`pnpm run setup` and `pnpm run ci` need `run`: `pnpm setup` and `pnpm ci` are pnpm built-ins.)

Open http://localhost:3000 and log in with any phone number. The code is always **123456** in mock mode.

| Demo owner (phone) | Business | Live site |
|---|---|---|
| 9000000101 (admin) | Sharma's Bakery (English) | http://localhost:3000/s/sharmas-bakery |
| 9000000102 | Glow Salon (bookings) | http://localhost:3000/s/glow-salon |
| 9000000103 | QuickFix Plumbing (service area) | http://localhost:3000/s/quickfix-plumbing |
| 9000000104 | Dr. Mehta Dental Clinic | http://localhost:3000/s/dr-mehta-dental-clinic |
| 9000000105 | Bright Minds Tutorials | http://localhost:3000/s/bright-minds-tutorials |
| 9000000106 | Chai Adda Café (Hindi) | http://localhost:3000/s/chai-adda-cafe |

The seed prints the exact slugs and logins. Published sites also answer on `http://{slug}.dukaan.localhost:3000`, because browsers resolve `*.localhost` to your machine. A new phone number starts onboarding from scratch.

`pnpm dev` starts both servers without seeding.

## Mock mode and real mode

`MOCK_MODE=true` (the default) runs the whole product deterministically with no keys: the LLM, photo reading, voice transcription, Google Places, stock photos and the WhatsApp channel are replaced by fixture-driven fakes. They use the same prompt templates, schemas and validation as the real providers. Emails are logged instead of sent when `SMTP_HOST` is empty.

For real mode, set `MOCK_MODE=false` and configure the providers you want in `.env`:

```bash
LLM_PROVIDER=gemini            # or anthropic, openai, groq, openrouter, mistral, ollama, or any LiteLLM prefix
LLM_MODEL=gemini-2.5-flash
GEMINI_API_KEY=...
VISION_PROVIDER=gemini
STT_PROVIDER=whisper_api       # OPENAI_API_KEY
GOOGLE_PLACES_API_KEY=...
UNSPLASH_ACCESS_KEY=...
CHANNEL_PROVIDER=twilio        # or whatsapp_cloud (see below)
```

Any provider left unset falls back to its mock, so you can turn things on one at a time.

### Owners can bring their own keys

In the app, **Settings → AI models & API keys** lets each owner choose a provider and model and paste their own key for every service: writing (LLM), reading photos, voice notes, business lookup, stock photos and the WhatsApp channel. Any LiteLLM provider works for text and vision. Keys are encrypted at rest with a key derived from `APP_SECRET` and are never sent back to the browser; only the last four characters are shown. Lookup order is the **owner's key → server `.env` → mock**. "Test the connection" makes one tiny structured call with the chosen model.

### WhatsApp

Owners message from the phone number they log in with.
- **Twilio:** point the WhatsApp sender's webhook to `POST {API_URL}/webhooks/twilio`. Signatures are checked with `TWILIO_AUTH_TOKEN`.
- **WhatsApp Cloud API:** set the callback to `{API_URL}/webhooks/whatsapp`, with `WHATSAPP_VERIFY_TOKEN` for the GET handshake and `WHATSAPP_APP_SECRET` to verify `X-Hub-Signature-256`.

Both feed the same pipeline as the in-app chat at `/b/{id}/updates`.

## Environment variables

Every variable is listed with a comment in [`.env.example`](.env.example). The main ones:

| Variable | Purpose |
|---|---|
| `MOCK_MODE` | `true` = no keys, deterministic fixtures for every external service |
| `APP_SECRET` | signs login tokens and preview links; derives the key that encrypts owner API keys |
| `APP_URL`, `API_URL`, `NEXT_PUBLIC_API_URL` | where the web app and API live |
| `BASE_DOMAIN` | published sites are served at `{slug}.{BASE_DOMAIN}`; custom domains CNAME to `sites.{BASE_DOMAIN}` |
| `DATABASE_URL` | SQLite by default; `postgresql+psycopg://…` in production |
| `STORAGE_BACKEND`, `S3_*` | `local` disk by default; `s3` for S3/MinIO |
| `LLM_PROVIDER`, `LLM_MODEL`, `VISION_*`, `STT_PROVIDER`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` | server-default models (owners can override them in Settings) |
| `GOOGLE_PLACES_API_KEY`, `UNSPLASH_ACCESS_KEY` | business lookup, stock hero photo |
| `CHANNEL_PROVIDER`, `TWILIO_*`, `WHATSAPP_*` | the owner's update channel |
| `SMTP_*` | lead forwarding and the weekly digest by email |
| `RUN_WORKER`, `RUN_SCHEDULER` | background jobs in the API process; daily nudges + Monday digest |

## Architecture

```mermaid
flowchart LR
  subgraph Owner["Owner's phone"]
    UI["Builder web app<br/>Next.js 15 · Tailwind"]
    WA["WhatsApp"]
  end
  Visitor["Customer's phone"]

  subgraph Web["apps/web (Next.js)"]
    Pages["Onboarding · editor · publish<br/>Home · Updates · Enquiries · Visits · Settings"]
    Render["Site routes /s/{slug}, /render/{id}, /preview/{id}<br/>server-rendered with site-kit (no hydration)"]
    Launch["Poster PDF · share image · export .zip<br/>(headless Chromium, jszip)"]
  end

  subgraph API["apps/api (FastAPI)"]
    Routers["REST + SSE routers<br/>auth · discovery · interview · sites · editor · publish · ops · settings · admin"]
    Agents["Google ADK agents<br/>extractor · site planner · copywriter · claim checker · SEO · update interpreter"]
    Pipeline["Generation pipeline<br/>plan → copy → build → fact-check → design → SEO → save"]
    Ops["Ops<br/>chat · leads · nudges · digest · insights"]
    Worker["DB job queue + worker<br/>scheduler: 9am nudges, Monday digest"]
    Providers["Provider layer<br/>owner key → env → mock"]
  end

  DB[("SQLite / Postgres<br/>profiles + versions, site specs + versions,<br/>jobs, leads, nudges, llm_calls")]
  Files[("Local disk / S3<br/>photos, voice notes")]
  Ext["Gemini · Anthropic · any LiteLLM model<br/>Whisper · Google Places · Unsplash<br/>Twilio / WhatsApp Cloud · SMTP"]

  UI --> Pages --> Routers
  WA -->|webhooks| Routers
  Visitor --> Render
  Render -->|public site, leads, beacons| Routers
  Launch --> Render
  Routers --> Pipeline & Ops
  Routers --> Worker
  Worker --> Pipeline & Ops
  Pipeline --> Agents
  Ops --> Agents
  Agents --> Providers --> Ext
  Routers --> DB & Files
  Worker --> DB
```

**The flow:**
1. **Discovery:** Google Places plus photo, website and Instagram extraction write *proposed* facts into the `BusinessProfile`. Every field carries its source, confidence and evidence.
2. **Interview:** a scored question bank picks the next most valuable question until the category's must-haves are covered.
3. **Generation:** an ADK pipeline plans sections, writes prose around facts, and builds fact-bearing sections (menu, prices, hours, map, reviews) deterministically from the profile. The FactChecker then strips unsupported claims before the design and SEO steps; the result is a versioned `SiteSpec`.
4. **Rendering:** `packages/site-kit` renders that one `SiteSpec` everywhere: the editor iframe, live sites, chat previews, the export zip and the poster. It uses React on the server only, one CSS file and a small vanilla `runtime.js` (about 16 KB, no dependencies) for forms, bookings, the WhatsApp order basket and the cookie-free beacon.
5. **Editing:** each edit re-runs only the affected step plus the FactChecker and saves a new version. Undo and redo move version pointers.
6. **After launch:** messages from the owner become typed operations. Code validates each one against the owner's own words and writes the human summary; a signed preview link and a YES apply it. Nudges, leads and insights all run on the same profile.

See [DECISIONS.md](DECISIONS.md) for the reasoning behind each piece.

## Repository layout

```
apps/api            FastAPI app, ADK agents, pipeline, ops, Alembic migrations, tests
  app/agents          ADK runtime (run_structured, retry-once, llm_calls log) + mock LLM
  app/discovery       Places / photo / website lookups → proposed profile facts
  app/interview       question bank, scoring, answer processing
  app/sitegen         pipeline steps, fact checker, editor, live facts (hours, banner)
  app/ops             owner chat, update interpreter, leads, nudges, digest, insights
  app/providers       LLM, vision, STT, Places, stock, storage, DNS, channels, email
  prompts/            one Markdown prompt per agent (system + user parts)
apps/web            Next.js builder app + site routes, Playwright E2E tests
packages/site-kit   section components, 4 theme families, runtime.js, poster / OG card
packages/schemas    TypeScript types generated from the Pydantic schemas (pnpm gen:types)
evals/              six golden businesses, eval runner, quality and Lighthouse reports
infra/              Dockerfiles + docker-compose (Postgres, MinIO, API, worker, web)
```

## Tests and quality

```bash
pnpm run ci                          # ruff, pytest (API), schema generation, typecheck, unit tests
pnpm --filter web e2e                # Playwright: onboarding → generate → tour → edit → publish → chat → leads → 360px QA
pnpm eval                            # runs the six golden businesses; writes evals/report.md
pnpm lighthouse                      # mobile Lighthouse on a demo site; writes evals/lighthouse.md
```

The E2E suite starts its own seeded API (port 8001) and web app (port 3001) in mock mode. It needs Chromium (`pnpm --filter web exec playwright install chromium`). The evals check for zero fabricated facts, 100% must-have coverage, reuse of the owner's own words, and WCAG AA contrast in every theme.

## Running in production

`infra/docker-compose.yml` runs Postgres, MinIO, the API, a separate worker and the web app. Notes:
- Set `RUN_WORKER=false` on API replicas when a dedicated worker runs (`python -m app.worker`). Run the scheduler on one worker only.
- The web image needs Chromium for the poster PDF and share image (`playwright install chromium`). Without it those two endpoints return a clear 503 and everything else works.
- Wildcard DNS for `*.{BASE_DOMAIN}` plus on-demand TLS for owners' custom domains (e.g. Caddy `on_demand_tls`, asking `GET /public/domains/{host}`) are the hosting layer's job.
- Change `APP_SECRET` before going live. It also protects owners' stored API keys, so rotating it means owners must re-enter their keys.
- `/admin/llm` (admins only) shows every LLM call with prompt id, inputs hash, output, latency and tokens.


## Deploying on Render (free tier) — read this before you demo

- **Cold starts:** free services sleep after ~15 minutes. `.github/workflows/keepalive.yml` pings the API and a sample site every 10 minutes. Enable Actions on the repo.
- **Storage:** `STORAGE_BACKEND=local` writes to an ephemeral disk, so uploaded photos vanish on restart (the seeded demo is regenerated, so it is unaffected). For anything real set `STORAGE_BACKEND=s3` and the `S3_*` variables (Cloudflare R2 and Backblaze B2 have free tiers).
- **Database:** use Neon Postgres via `DATABASE_URL`, as in `render.yaml`.
- **Demo data:** every start runs the idempotent seed. It also re-creates upcoming booking slots, and a daily job keeps them topped up, so the salon booking widget always has times to pick.

## Sample-site features added in the final pass

- **WhatsApp order basket** on menu sites: tap + on items, review, and send the full order as a pre-filled WhatsApp message. The order is also saved to the owner's Enquiries inbox (kind `order`).
- **Booking picker:** choose a service, then a time.
- **"Checked before launch" card** on the publish screen: made-up facts (0), removed claims, section coverage, contrast.
- **Landing page:** the testimonials were removed because they were invented; it now shows example scenarios instead.

## Where AI tools were used

Fill this in honestly before you submit: which parts Claude (or other tools) wrote, what you rejected or changed, and attach the exported chat history.
