# Dukaan Sites

> Submission for the **Shyft Studio AI Engineer Intern assignment** · built by Rishi ([@rishibhargava14](https://github.com/rishibhargava14))

## Try it now

| | |
|---|---|
| **Live demo** | https://rishibhargava14-shyft-web.onrender.com |
| **Repo** | https://github.com/rishibhargava14/shyft-studio |
| **Owner login (hosted demo)** | phone `9000000102` (Glow Salon owner) · code `123456` |

Sample websites that the system generated and published: [Sharma's Bakery](https://rishibhargava14-shyft-web.onrender.com/s/sharmas-bakery) · [Glow Salon](https://rishibhargava14-shyft-web.onrender.com/s/glow-salon) · [QuickFix Plumbing](https://rishibhargava14-shyft-web.onrender.com/s/quickfix-plumbing) · [Dr. Mehta Dental Clinic](https://rishibhargava14-shyft-web.onrender.com/s/dr-mehta-dental-clinic) · [Bright Minds Tutorials](https://rishibhargava14-shyft-web.onrender.com/s/bright-minds-tutorials) · [Chai Adda Café](https://rishibhargava14-shyft-web.onrender.com/s/chai-adda-cafe)

To see the owner side, open the live demo, tap **Log in** and use the phone and code above. Or start a brand-new business with any other phone number and the same code. The hosted demo runs in **mock mode** (see [Known limitations](#known-limitations)).

> The demo is on Render's free tier. If nobody has visited for a while, the first load can take up to a minute while the service wakes up.

An AI website builder for small Indian businesses (bakeries, salons, clinics, tutors, plumbers) where **the owner never writes a prompt**. We look the business up, read photos of the menu board and visiting card, ask 8–14 tap-and-talk questions in Hindi, English or Hinglish, and build a fast, fact-checked website from the answers. After launch the owner keeps it current by sending a WhatsApp-style message ("closed Monday for Diwali", a photo + "new item mango cheesecake 250"). Every change is previewed and only goes live after they reply **YES**.

Nothing on a generated site is made up. Facts come from a versioned business profile with provenance; an LLM writes only the prose around them, and a FactChecker removes any claim the profile can't support.

- **[DEMO.md](DEMO.md)**: a 5-minute walkthrough of the full lifecycle
- **[DECISIONS.md](DECISIONS.md)**: every design decision, with the alternatives and why
- **[PLAN.md](PLAN.md)**: build phases and their status
- **[evals/report.md](evals/report.md)** and **[evals/lighthouse.md](evals/lighthouse.md)**: quality results for the six golden businesses

## How this answers the brief

The brief asked for a website builder where the owner never writes a prompt, and for a product rather than a feature demo.

- **The system does the asking.** There is no prompt box. Discovery (Google Places, photos of the menu board and visiting card, website, Instagram handle) pre-fills a business profile. A scored question bank then asks only what is still missing: 8–14 taps or voice notes in Hindi, English or Hinglish. Skip and "not sure" are always allowed.
- **A site that feels theirs.** The owner's own sentences are quoted on the site, their photos are used, and their taste decides the look (this-or-that questions drive the design engine).
- **Nothing is made up.** Prices, hours, addresses and reviews are copied from the profile by code. The LLM only writes the prose around them, and a FactChecker removes any claim the profile cannot support.
- **How it runs day to day.** The owner changes the site by sending a message ("closed Monday for Diwali", a photo plus "new item mango cheesecake 250"). Every change is previewed and goes live only after YES. Nudges, a Monday digest, an enquiries and bookings inbox, and simple visit insights all run on the same profile.
- **How it is presented and handed over.** Live link at `/s/{slug}`, a printable QR poster (PDF), a WhatsApp share image and ready-to-send message, a downloadable website (.zip) and a data export.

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

### Run a real model (with the demo login)

`MOCK_MODE=true` fakes everything. To see a real model without setting up Twilio or Google Places, keep `MOCK_MODE=true` and add `REAL_AI=true`. Writing, photo reading and voice then use the real models from `LLM_PROVIDER`, `VISION_PROVIDER` and `STT_PROVIDER`; login (code `123456`), Places, WhatsApp and DNS stay mocked.

```bash
# apps/api/.env  (or the repo-root .env)
MOCK_MODE=true
REAL_AI=true
LLM_PROVIDER=gemini
LLM_MODEL=gemini-2.5-flash
GEMINI_API_KEY=...
VISION_PROVIDER=gemini

pnpm demo          # then open /admin/llm to see every real call with latency, tokens and retries
pnpm eval          # the six golden businesses against the real model; the report header says "real models"
```

`pnpm eval` with `REAL_AI=true` is the honest quality run: `Caught → removed` and the retry counts in `/admin/llm` are no longer zero by construction.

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

## Stack and why

| Part | Choice | Why |
|---|---|---|
| API | **FastAPI** (Python 3.12, managed by `uv`) | The agent and LLM tooling (Google ADK, LiteLLM, Pydantic structured output) lives in Python. |
| Agents | **Google ADK**, one `LlmAgent` per step with a Pydantic `output_schema`; a custom orchestrator agent runs the pipeline | Every LLM output is validated, retried once on failure, then fails loudly. Each step gets its own short session so earlier outputs do not leak into later prompts (DECISIONS #6, #7, #35). |
| Any model | Provider layer: **owner key → server `.env` → mock**, any LiteLLM provider | Owners can bring their own keys, and every service can fall back to a mock (DECISIONS #8, #11). |
| Web app | **Next.js** (App Router) + Tailwind | Mobile-first builder; published sites are server-rendered with no hydration, so they stay fast on 4G. |
| Site rendering | **`packages/site-kit`**: React on the server, hand-written CSS, a ~16 KB vanilla `runtime.js` | One renderer for the editor preview, live site, export zip and poster, so "export looks identical" (DECISIONS #20, #21). |
| Database | **SQLAlchemy 2 + Alembic**; SQLite locally, Postgres in production | Portable types, so `DATABASE_URL` is the only switch. |
| Jobs | **DB-backed queue + in-process worker and scheduler** | No Redis to run, and the same code works on SQLite and Postgres (DECISIONS #4, #5). |
| Types | Pydantic → JSON Schema → generated TypeScript types | API and UI cannot drift apart. |
| Deploy | **Docker** images + **Render** Blueprint (`render.yaml`) | Two services (API, web) and one Postgres, created from a single file. |

The full list of 83 decisions, with the alternatives considered, is in [DECISIONS.md](DECISIONS.md).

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


## Deploying on Render (free tier)

This is how the live demo is deployed. `render.yaml` at the repo root defines two Docker web services: `rishibhargava14-shyft-api` and `rishibhargava14-shyft-web`.

1. Push the repo to GitHub. `render.yaml` must be at the **top level** of the repo, or Render reports "render.yaml not found".
2. Create a Postgres database (Render Postgres or Neon) and copy its connection string. Use the *internal* URL if the database is in the same region as the API; otherwise use the *external* URL and add `?sslmode=require`.
3. In Render: **New → Blueprint →** pick the repo → branch `main`.
4. When Render asks for `DATABASE_URL` for the API service, paste the connection string. It is deliberately **not** in the repo. `APP_SECRET` is generated for you.
5. Deploy. The first build takes about 10–15 minutes (the web image installs Chromium for the poster PDF).
6. Check `https://rishibhargava14-shyft-web.onrender.com/s/glow-salon` and the API's `/health`. In the API logs, look for `SEED FAILED`: if it appears, the sample sites are missing.

If Render adds a suffix to a service name because it was taken, update the URLs inside `render.yaml` and `.github/workflows/keepalive.yml` to match.

Things to know on the free tier:
- **Cold starts:** services sleep after about 15 minutes. `.github/workflows/keepalive.yml` pings the API and a sample site every 10 minutes. Enable Actions on the repo.
- **Storage:** `STORAGE_BACKEND=local` writes to an ephemeral disk, so uploaded photos disappear on restart. The seeded demo is regenerated on every start, so it is unaffected. For anything real set `STORAGE_BACKEND=s3` and the `S3_*` variables.
- **Database:** a free Render Postgres expires 30 days after creation and has no backups. Use Neon or a paid database for anything lasting.
- **Demo data:** every start runs the idempotent seed, and a daily job tops up booking slots so the salon booking widget always has times to pick.

## Sample-site features added in the final pass

- **WhatsApp order basket** on menu sites: tap + on items, review, and send the full order as a pre-filled WhatsApp message. The order is also saved to the owner's Enquiries inbox (kind `order`).
- **Booking picker:** choose a service, then a time.
- **"Checked before launch" card** on the publish screen: made-up facts (0), removed claims, section coverage, contrast.
- **Landing page:** the testimonials were removed because they were invented; it now shows example scenarios instead.

## Known limitations

This is a working demo of the approach, not a production product.

- **The hosted demo runs in mock mode.** The writing model, photo reading, voice transcription, Google Places and the WhatsApp channel are deterministic fakes that use the same prompts, schemas and validation as the real providers. Real providers need your own keys (`MOCK_MODE=false`, see above). The eval and Lighthouse numbers come from the default mock configuration; with a real model the FactChecker still enforces the rules, but wording quality depends on the model.
- **Login is not real authentication in mock mode.** Any phone number works and the code is always `123456`. With `MOCK_MODE=false` the code is random, expires in 10 minutes and allows 5 attempts, but it needs a working WhatsApp/SMS channel to be delivered.
- **Rate limiting** is in memory by default (one API process). Set `REDIS_URL` to share counters across replicas (fixed window, fails open if Redis is down).
- **Outbound fetches are SSRF-guarded** (`app/netguard.py`): owner-supplied website URLs and Google photo URLs must be http(s) on ports 80/443 and resolve only to public IPs; redirects are re-checked and responses are size-capped. Residual risk: a DNS-rebinding race between the check and the connection; production should also fetch from an egress-restricted worker.
- **Prompt injection** is contained structurally (typed schema outputs, exact-substring quotes, ops validated against the owner's own message, YES before anything goes live) but there is no dedicated injection classifier yet.
- **WhatsApp is simulated on the hosted demo.** Updates go through the in-app chat. Twilio and WhatsApp Cloud API adapters are implemented but need accounts, webhooks and keys.
- **Voice notes** return a scripted answer in mock mode. Local `faster-whisper` is optional and not installed by default because of its size.
- **One-page sites only.** Each blueprint recommends a single `/` page, by design for phone visitors (DECISIONS #37). Only English and Hindi (with Hinglish input) are supported.
- **No payments, domain purchase, staff accounts, e-commerce checkout or native apps.** DECISIONS.md lists how each would be added. Orders go to WhatsApp or a call.
- **Subdomains and custom domains need hosting work.** On Render the sites are path-based (`/s/{slug}`, `BASE_DOMAIN=path`). Wildcard DNS and on-demand TLS belong to the hosting layer.
- **Free-tier hosting limits.** Cold starts, an ephemeral disk, a 30-day database, and Render's free web services block outbound SMTP ports (25, 465, 587), so email forwarding and the weekly digest by email will not send from there. They are logged instead.
- **Festival calendar** (`ops/festivals.yaml`) is a checked-in file. Lunar dates need updating each year.

## Where AI tools were used

I used AI tools throughout and kept the conversations as part of this submission. They are in [`chat-history/`](chat-history/).

**Planning and decisions.** The project is spec-driven: [BUILD_SPEC.md](BUILD_SPEC.md) is the product spec, [PLAN.md](PLAN.md) maps it to phases and files, and [DECISIONS.md](DECISIONS.md) records 83 numbered decisions with the alternatives considered and why each was chosen or rejected.

**Tools used**

| Tool | Used for | Chat history |
|---|---|---|
| Claude (claude.ai) | Getting the repo onto GitHub, deploying to Render (Blueprint, Postgres, environment variables), and packaging this README and the submission | [`chat-history/01-github-and-render-deployment.md`](chat-history/01-github-and-render-deployment.md) |
| **[FILL IN: tool(s) that wrote the application code, e.g. Claude Code, Cursor, ChatGPT]** | **[FILL IN: e.g. API, agents, site-kit, web app, tests]** | **[FILL IN: file name in `chat-history/`]** |

**What I directed, changed or rejected**

- **[FILL IN]** One design or code suggestion from the AI that I rejected or changed, and why.
- **[FILL IN]** One place where I corrected the AI's output after testing it.
- **[FILL IN]** Anything I wrote or decided by hand without AI.

**Deployment problems I hit and fixed (details in the chat log)**

- The repo was first pushed one folder too deep, so Render could not find `render.yaml`. I re-pushed from the project root.
- The first Blueprint tried to create a second free Postgres database, which Render does not allow on one account. I switched to my existing database.
- The first `render.yaml` carried the database wiring. I changed it so the database URL (it contains a password) is pasted into Render and is never committed to the repo.
