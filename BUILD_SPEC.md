# Build Spec: "Dukaan Sites" — an AI website builder where the owner never writes a prompt

> **How to use this file (instructions for Claude Code):**
> You are building a complete, working product from this spec. Read this whole file before writing any code.
> 1. First, produce a written implementation plan (`PLAN.md`) that maps every section below to concrete files, and list any open questions. Do not start coding until the plan exists.
> 2. Build in the phases listed in §14, in order. At the end of each phase: run the tests, fix failures, update `PLAN.md` checkboxes, and make a git commit with a clear message.
> 3. Keep a running `DECISIONS.md` — every non-obvious choice you make (library, schema shape, trade-off) gets a short entry: *decision, alternatives considered, why*.
> 4. The app must run end-to-end **without any API keys** in `MOCK_MODE=true` (deterministic fixtures for LLM, vision, transcription, Places, WhatsApp). Real providers are swapped in via env vars.
> 5. Never leave TODO stubs in a finished phase. If something is out of scope, say so in `DECISIONS.md` instead of faking it.

---

## 1. Product summary

Small local business owners (bakeries, salons, plumbers, clinics, tutors, cafés) get a website that genuinely feels like theirs **without ever writing a prompt**. The system does the asking; the owner just answers — by tapping choices, picking between two options, uploading photos, or recording voice notes.

The product covers the whole lifecycle, not just generation:
1. **Discover** what already exists about the business (links, photos).
2. **Interview** adaptively to fill only what's missing.
3. **Generate** a site through a structured, fact-grounded pipeline.
4. **Reveal** it with a guided tour explaining *why* each choice was made, using the owner's own answers.
5. **Edit** with buttons and follow-up questions, not a prompt box.
6. **Publish** to a subdomain instantly; give them a launch kit (QR poster, share text).
7. **Run day to day**: owner sends updates by chat message ("closed Monday", photo of a new item) → site updates after a one-tap confirm; inquiries land in their inbox; the system nudges them proactively.
8. **Own it**: export the site as static files at any time.

### Product principles (enforce these in code, not just copy)
- **No prompts.** There is no free-text "describe your website" box anywhere. Free text appears only as answers to specific questions (and voice notes).
- **Never fabricate.** Every factual claim on the site (prices, years, reviews, awards, hours, certifications) must trace to a profile field with a source. Missing facts render as honest placeholders ("Call for pricing") or are omitted — never invented.
- **The owner's words win.** Copy should reuse verbatim phrases the owner said (from voice notes / answers) wherever natural. Track this as a metric.
- **Profile is the source of truth.** The website is a rendering of the Business Profile. Every edit updates the profile, and every page re-renders from it.
- **Mobile-first.** Both the builder UI and generated sites are designed for a phone first.
- **Bilingual-ready.** Support English + Hindi (and Hinglish voice input). Generated site language is chosen by the owner.

---

## 2. Tech stack

Monorepo using `pnpm` workspaces + a Python service.

```
/apps
  /web          Next.js 14+ (App Router, TypeScript, Tailwind, shadcn/ui) — builder UI, owner dashboard, published-site serving
  /api          FastAPI (Python 3.11+, Pydantic v2, SQLAlchemy 2, Alembic) — profile, interview, pipeline, channels
/packages
  /site-kit     React section components + themes used to render generated sites (shared by web preview, publishing, export)
  /schemas      JSON Schemas generated from Pydantic models → TypeScript types (keep backend & frontend in sync)
/infra
  docker-compose.yml   postgres, minio (S3-compatible), api, web, worker
/evals          golden businesses + evaluation scripts
```

- **Agents/orchestration:** Google ADK (Python) for the multi-agent pipeline. Wrap model access behind an `LLMProvider` interface (implementations: `MockProvider`, `GeminiProvider`, `AnthropicProvider` via LiteLLM). All agent outputs are **structured** (Pydantic models, validated; on validation failure, retry once with the error message, then fail loudly).
- **Vision:** `VisionProvider` interface (mock + real multimodal model) for extracting data from photos.
- **Speech-to-text:** `TranscriptionProvider` (mock + Whisper API / faster-whisper local).
- **Background jobs:** simple Postgres-backed job queue (or `arq` with Redis if you prefer — record the choice in DECISIONS.md). Generation runs as a job with progress events streamed to the UI over SSE.
- **Storage:** MinIO locally (S3 API), R2/S3 in prod. Images resized to web sizes (Pillow) with dominant-color extraction.
- **Prompts:** every LLM prompt lives in `apps/api/prompts/*.md` with Jinja variables. No prompt strings inline in code.
- **Testing:** pytest (backend), Vitest (frontend units), Playwright (E2E).

---

## 3. Core data model

### 3.1 `ProfileField[T]`
Every profile attribute is wrapped:
```python
class ProfileField(BaseModel, Generic[T]):
    value: T | None
    confidence: float          # 0..1
    source: Literal["lookup", "photo_extraction", "answer", "voice_note", "inferred", "owner_edit", "chat_update"]
    evidence: str | None       # e.g. the quote, the photo id, the question id
    updated_at: datetime
    confirmed_by_owner: bool = False
```

### 3.2 `BusinessProfile` (versioned; every change creates a new version row with a diff)
- **identity:** name, category (enum + free subcategory), tagline_candidates[], year_started, owner_name, languages_spoken
- **location:** address, city, map coords, service_area (for home-service businesses), parking/landmark notes
- **contact:** phone, whatsapp, email, instagram, google_maps_url
- **hours:** weekly schedule + exceptions (holidays, special closures with date ranges)
- **offerings:** list of {name, description, price (exact | range | "on request"), category, is_bestseller, photo_ids[]}
- **primary_goal:** enum {calls, whatsapp_orders, bookings, walk_ins, enquiries_form} + secondary_goal
- **audience:** who the customers are, why they choose this business (list of reasons with sources)
- **story:** origin story, differentiators[], owner_quotes[] (verbatim, with source voice-note/answer id)
- **voice:** sliders {warm↔formal, playful↔serious, traditional↔modern, budget↔premium} as floats; preferred tagline style (learned from this-or-that)
- **visual:** logo asset, brand colors (extracted/confirmed), photo assets with tags (storefront, product, team, interior), preferred theme family (learned)
- **proof:** reviews[] (only real: imported or owner-provided, with source), certifications[], years_in_business, notable_customers (only if owner states)
- **site_preferences:** site language(s), pages wanted, sections hidden by owner

### 3.3 Other entities
`Owner(User)`, `Business`, `ProfileVersion`, `InterviewSession`, `InterviewTurn`, `Asset`, `SiteSpec` (versioned), `Publication` (slug, custom_domain, published_version), `Lead` (inquiries/bookings), `ChannelMessage` (inbound/outbound owner chat), `PendingChange` (proposed profile diffs awaiting owner confirm), `Nudge`, `AnalyticsEvent`, `Job`.

### 3.4 `SiteSpec` (output of the pipeline, input to the renderer)
```jsonc
{
  "theme": { "family": "warm-artisan", "palette": {...tokens}, "fonts": {"heading": "...", "body": "..."}, "radius": "...", "density": "..." },
  "language": "en",
  "pages": [
    { "slug": "/", "sections": [
      { "type": "hero", "variant": "photo-left", "props": {...}, "provenance": {"headline": ["story.owner_quotes[2]"], ...} },
      ...
    ]}
  ],
  "seo": { "title": "...", "description": "...", "jsonld": {...LocalBusiness schema} },
  "primary_cta": { "type": "call", "label": "...", "href": "tel:..." },
  "rationale": [ { "section_id": "...", "because": "You said most customers walk in, so address & hours are at the top", "profile_refs": [...] } ]
}
```
`provenance` maps every factual prop to profile field paths. `rationale` powers the guided tour.

---

## 4. Feature: Discovery ("we already know a lot about you")

**Entry screen:** one input — "Business name + city" OR "Paste your Google Maps / Instagram / website link". Plus a big "Upload photos" button (visiting card, menu board, rate card, storefront, products).

Build these enrichers, each implementing `Enricher.run(business) -> list[ProposedField]`:
1. **GooglePlacesEnricher** — name/city or Maps URL → category, address, hours, phone, rating, reviews (top N with author + date), photos. (Mock fixture in MOCK_MODE.)
2. **WebsiteEnricher** — if they have an existing site URL: fetch, extract text, pull services/contact/about.
3. **PhotoExtractionEnricher** — vision model on each uploaded image: classify (menu, visiting card, storefront, product, logo, other), extract structured data (items + prices from menus/rate cards; phone/email/address from cards), extract dominant colors from logo/storefront.
4. **Instagram** — do **not** scrape. Accept the handle to store as a contact link, and invite the owner to upload screenshots of their profile/posts, which go through PhotoExtractionEnricher.

**Discovery review screen:** "Here's what we found" — cards grouped by area, each with its source badge ("from Google", "from your menu photo"). Owner can ✓ confirm, ✎ fix, or ✕ remove each item. Confirmed items get `confidence=1, confirmed_by_owner=true`.

---

## 5. Feature: Adaptive interview engine

### 5.1 Question bank
`apps/api/interview/questions.yaml` — each question has:
- `id`, `targets` (profile field paths it fills), `applies_to` (categories), `format`, `importance` (1–5), `depends_on` (conditions), copy in en/hi, and a `parser` (how the answer maps to fields).

### 5.2 Question formats (all must be implemented as UI components)
| Format | Use | Example |
|---|---|---|
| `chips_single` / `chips_multi` | facts | "How do most customers reach you?" → Call / WhatsApp / Walk in / Book online |
| `this_or_that` | taste & voice | two tagline cards, or two mini hero previews rendered with site-kit → "Which feels more like you?" (includes "Neither" + "Both are fine") |
| `slider` | personality | Traditional ↔ Modern |
| `voice_or_text` | stories | "Tell me about a customer who loved what you do" — record (max 90s) or type |
| `photo_request` | visuals | "Got a photo of your best-selling item?" |
| `list_builder` | offerings | add/edit items with price type selector (exact/range/on request) |
| `confirm_card` | summaries | "So: you're known for custom cakes and most orders come on WhatsApp. Right?" |
| `hours_picker` | hours | weekly grid with quick presets |

### 5.3 Next-question selection
Implement `select_next_question(profile, history)`:
- For each candidate question whose `applies_to` matches and `depends_on` is satisfied, score = `importance × (1 − min_confidence(targets))`, minus a penalty if a similar question was skipped.
- Stop when every **required** field (per category blueprint, §6.1) has confidence ≥ 0.8 **and** at least one story/quote and one this-or-that taste signal exist — or after 14 questions, whichever first.
- Always allow "Skip" and "I'm not sure". Skipped required fields become placeholders, not inventions.
- Show progress as "about N quick questions left", not a percentage bar.

### 5.4 Answer processing
- Chips/sliders/pickers map directly to fields.
- Voice notes: transcribe → **Extractor agent** returns structured facts + `quotable_lines[]` (verbatim fragments ≤ 20 words that are vivid and specific). Store quotes in `story.owner_quotes` with source ids. The extractor must never paraphrase into quotes — quotes are exact substrings of the transcript (validate this in code).
- This-or-that: update voice sliders / theme family preference with a simple Bayesian-ish update; record which option was chosen.
- After every 3–4 answers, show a `confirm_card` summarizing what was learned so far.

### 5.5 Interview UX
- One question per screen, big tap targets, works one-handed on a phone.
- Session is resumable (owner can leave and come back via link/OTP).
- Language toggle (en/hi) at top.

---

## 6. Feature: Generation pipeline (ADK multi-agent)

### 6.1 Category blueprints
`apps/api/blueprints/*.yaml` for MVP categories: `bakery_cafe`, `salon_spa`, `home_services` (plumber/electrician/AC repair), `clinic`, `tutor_coaching`. Each defines: required profile fields, recommended pages, section ordering rules by `primary_goal`, default CTA, must-have sections (e.g. home_services: click-to-call above the fold + service area; bakery: menu + hours + map; salon: services with prices + booking).

### 6.2 Agents (each with its own prompt file and Pydantic I/O)
1. **SitePlanner** — input: profile + blueprint → output: pages, ordered sections (from the site-kit catalogue only), variants, primary CTA, and a `rationale` entry per section citing profile fields.
2. **Copywriter** — per section, writes props using **only** profile facts; must prefer owner quotes for headline/about where available; respects voice sliders and site language; outputs provenance for every factual prop.
3. **FactChecker** — deterministic checks first (numbers, prices, years, ratings, hours in copy must match profile values exactly; every review shown must exist in `proof.reviews`), then an LLM pass that flags unsupported claims ("award-winning", "best in city", "since 1990" without source). Flagged items are rewritten by Copywriter once; if still failing, the claim is removed.
4. **DesignEngine** (mostly deterministic code, not LLM) — picks theme family from this-or-that results + sliders; derives palette from logo/brand colors (ensure WCAG AA contrast — compute and adjust); picks a font pairing from a curated list keyed by voice; picks hero photo by asset tags + quality score.
5. **SEOAgent** — title/description, `LocalBusiness` (or subtype) JSON-LD from profile, OpenGraph image.

Pipeline runs as a background job, emits progress events ("Planning your pages…", "Writing in your words…", "Checking every fact…", "Picking your colors…") streamed over SSE to the UI.

### 6.3 Images
Priority: owner's photos → Google photos (with attribution where required) → tasteful stock (Unsplash API; mark `is_stock=true` and surface a "replace with your own photo" nudge). **Never** AI-generate images of the owner's products, premises, or people. Abstract background textures are allowed.

### 6.4 Placeholders
If a required fact is missing, render a clearly styled placeholder in the *editor* preview ("Add your prices") and a graceful fallback on the *published* site ("Call us for prices"). Never publish lorem ipsum.

---

## 7. Feature: site-kit (renderer)

`packages/site-kit` — React components rendered from `SiteSpec`. Must be fast, accessible, and look genuinely good (not template-y).

- **Section catalogue (minimum):** `hero` (3 variants), `about_story`, `owner_quote`, `offerings_grid`, `menu_list`, `price_table`, `services_with_booking`, `gallery`, `reviews`, `hours_location_map`, `service_area`, `faq`, `contact_cta`, `whatsapp_float_button`, `sticky_call_bar` (mobile), `footer`.
- **Theme families (minimum 4):** `warm-artisan`, `clean-modern`, `bold-local`, `calm-premium`. Each defines typography scale, spacing, radius, image treatment, and section variant defaults; palette tokens are injected per business.
- All factual text comes from props; components contain no hard-coded marketing copy.
- Lighthouse targets for a generated site: Performance ≥ 90, Accessibility ≥ 95, SEO ≥ 95 on mobile. Add a script that runs Lighthouse CI against a generated demo site.
- Analytics beacon (privacy-friendly, no cookies): page view, CTA taps (call/WhatsApp/directions/booking), form submits.

---

## 8. Feature: The reveal & guided tour

After generation, show the site inside a phone frame (toggle to desktop).
- A 5–7 step guided tour with highlights on sections, each step showing the `rationale` text, e.g. *"You said most customers walk in — so your address and hours are right at the top."* / *"This headline is your own words from your voice note."*
- Owner-quote usage is visibly credited in the tour ("your words").
- End of tour: **Publish** (primary), **Make changes**, **Try a different look** (regenerates only the DesignEngine step with the next-best theme, keeping copy).

---

## 9. Feature: Prompt-free editor

- Tap any section → bottom sheet with contextual actions:
  - Copy: *Shorter · Longer · Warmer · More formal · Use my words more · Rewrite in Hindi/English*
  - Layout: *Try another layout* (cycles variants) · *Move up/down* · *Hide section*
  - Media: *Swap photo* (from their assets, or upload) · *Crop*
  - Facts: tapping a price/hours/phone opens the **profile field editor**, not a text editor — edits update the profile and every place it appears.
- **"Something's not right here"** button → the system asks a follow-up chip question ("What's off? Wording / Wrong info / Doesn't look like us / Missing something") and routes to the right fix. Still no blank prompt box.
- Undo/redo and version history (restore any previous SiteSpec/profile version).
- Edits re-run only the affected pipeline step for that section, then FactChecker on that section.

---

## 10. Feature: Publishing & handover

- **Instant publish** to `{slug}.{BASE_DOMAIN}`; locally, serve at `http://localhost:3000/s/{slug}` and support subdomain routing via Next.js middleware for prod.
- **Custom domain** flow: owner enters domain → show exact DNS records (CNAME) → verify button polls DNS → mark verified. (Domain purchase itself is out of scope; document it.)
- **Launch kit** (generated assets downloadable from dashboard):
  - Printable A5 QR poster (PDF) in their theme: name, tagline, QR to site, "Scan to see our menu/services".
  - Ready-to-send WhatsApp message text + Instagram bio link text.
  - Social share image (OG image).
- **Export / no lock-in:** "Download my website" → zip of static HTML/CSS/assets rendered from site-kit (`renderToStaticMarkup` + compiled Tailwind), deployable anywhere. Also "Download my data" → profile JSON.

---

## 11. Feature: Day-to-day operations

### 11.1 Owner chat channel ("just message us your updates")
- `ChannelAdapter` interface with `MockChatAdapter` (an in-app chat UI that looks like WhatsApp, used in demo) and `TwilioWhatsAppAdapter` / `WhatsAppCloudAdapter` (real, env-configured). Inbound webhook → `ChannelMessage`.
- **UpdateInterpreter agent**: message (+ optional photo / voice note) → proposed profile diff (`PendingChange`), e.g.:
  - "closed Monday for Diwali" → hours exception for the right date range
  - photo + "new item mango cheesecake 250" → new offering with photo and price
  - "price of haircut now 300" → update offering price
  - "we now do home delivery" → new differentiator + FAQ entry suggestion
- System replies with a human summary + preview link: *"I'll add 'Mango Cheesecake – ₹250' with your photo to the menu. Reply YES to publish or tell me what to change."* Only publishes on explicit confirm. Ambiguous messages get a clarifying question, never a guess.
- Temporary changes (holiday closures) auto-expire and show a banner on the site while active.

### 11.2 Leads inbox
- Contact form / booking request / "request a callback" submissions → `Lead` → forwarded instantly to owner's WhatsApp/email (via adapter) and listed in the dashboard inbox with status (new / contacted / done).
- Simple booking: owner-defined slots per service; customer picks a slot; owner gets a confirm/decline message.

### 11.3 Proactive nudges (scheduled job, daily)
Rules engine producing `Nudge`s, delivered in dashboard + chat channel, each actionable in one tap:
- New Google reviews detected → "Add these 3 to your site?"
- Prices not confirmed in 90 days → "Are these prices still right?" (chips per item)
- Stock photos still in use → "Replace with your own photo?"
- Repeated questions in leads (cluster lead messages) → "4 people asked about parking — add an FAQ?"
- Upcoming festival/holiday (static calendar) → "Will you be open on Diwali?"
- Rate-limit nudges (max 2/week) and let owner mute categories.

### 11.4 Weekly digest
Every Monday: visits, CTA taps by type, leads count, top viewed section/item, one suggested improvement. Delivered via channel + email; also shown in dashboard.

---

## 12. Owner dashboard (deliberately minimal)

Tabs: **My Site** (preview, edit, publish status, share/launch kit) · **Inbox** (leads) · **Updates** (chat with the system + pending changes) · **Insights** (digest numbers, simple charts) · **Settings** (language, channels, domain, export, delete account).
Auth: phone number + OTP (mock OTP `123456` in MOCK_MODE).

---

## 13. Quality, evaluation & guardrails

- **Golden businesses** in `/evals/businesses/*.yaml`: at least 6 (e.g. Sharma's Bakery Indore, Glow Salon Pune, QuickFix Plumbing Bengaluru, Dr. Mehta Dental Clinic Jaipur, Bright Minds Tutorials Lucknow, Chai Adda Café Delhi), each with fixture discovery data, scripted interview answers (including a voice transcript), and expected must-haves.
- **Eval script** (`pnpm eval` / `python -m evals.run`) runs the full pipeline per golden business and reports:
  - fabrication count (FactChecker deterministic violations) — must be 0
  - owner-quote reuse rate (% of hero/about copy containing verbatim owner quotes)
  - blueprint must-have coverage (%)
  - contrast/accessibility violations
  - generation latency
  - Output a markdown report `evals/report.md`.
- **Security/privacy:** validate & size-limit uploads, strip EXIF GPS from photos, rate-limit public form endpoints, honeypot + basic spam filter on lead forms, sanitize all rendered text (no raw HTML from LLM ever reaches the DOM), secrets only via env.
- **Observability:** structured logs with request/job ids; store every LLM call (prompt id, inputs hash, output, latency, tokens) in an `llm_calls` table viewable on an internal `/admin/llm` page.

---

## 14. Build phases & acceptance criteria

**Phase 0 — Foundations**
Monorepo, docker-compose (postgres, minio), FastAPI + Next.js skeletons, Pydantic models → JSON Schema → TS types pipeline, provider interfaces with Mock implementations, migrations, CI script (lint + tests).
✅ `docker compose up` + `pnpm dev` brings everything up; healthcheck passes; types generate.

**Phase 1 — Profile & Discovery**
BusinessProfile with ProfileField + versioning, enrichers (mock + real Places/vision), photo upload pipeline, discovery review screen.
✅ Entering "Sharma's Bakery, Indore" in mock mode + uploading a menu photo yields a pre-filled, source-badged profile the owner can confirm/fix.

**Phase 2 — Interview engine**
Question bank YAML, all question formats as components, selection algorithm, voice notes + transcription + quote extraction (with verbatim-substring validation), confirm cards, resumable sessions, en/hi.
✅ Unit tests for selection scoring and stop conditions; a scripted Playwright run completes the interview for 2 golden businesses in ≤ 14 questions.

**Phase 3 — site-kit**
All sections, 4 theme families, token injection, contrast adjustment, Storybook-style gallery page at `/dev/site-kit` showing every section × theme.
✅ Gallery renders; Lighthouse on a static demo page meets targets.

**Phase 4 — Generation pipeline**
Blueprints, ADK agents, FactChecker (deterministic + LLM), DesignEngine, SEO, SSE progress, provenance + rationale.
✅ `evals` run: 0 fabrications across all golden businesses; must-have coverage 100%; quote reuse > 0 for every business with a voice note.

**Phase 5 — Reveal, tour & editor**
Phone-frame preview, guided tour from rationale, section action sheets, profile-field editing, "Something's not right" flow, variant cycling, undo/redo, version restore, "Try a different look".
✅ E2E: change bakery hours from the editor → updated in hero, hours section and JSON-LD; undo restores.

**Phase 6 — Publishing & handover**
Slug publishing, subdomain middleware, custom domain DNS verify flow, QR poster PDF, share texts, OG image, static export zip, data export.
✅ Published site loads at `/s/{slug}`; export zip opens offline and looks identical; QR poster PDF generated.

**Phase 7 — Day-to-day ops**
Channel adapters (mock chat UI + real WhatsApp adapter), UpdateInterpreter with PendingChange confirm flow, auto-expiring exceptions, leads inbox + forwarding, simple booking, nudges scheduler, weekly digest, analytics beacon + Insights tab.
✅ E2E: in mock chat, send photo + "new item mango cheesecake 250" → preview → reply YES → item appears on live site. Send "closed Monday for Diwali" → banner appears and auto-expires. Submit a lead on the site → appears in inbox and mock chat.

**Phase 8 — Polish & docs**
Empty/error/loading states everywhere, mobile QA on 360px width, admin LLM log page, seed script that creates all golden businesses as published demo sites, `README.md` (setup, mock vs real mode, env vars, architecture diagram in Mermaid), `DECISIONS.md` complete, `DEMO.md` (a 5-minute demo script walking through the full lifecycle).
✅ Fresh clone → one command → seeded demo with 6 published sites and a working owner login.

---

## 15. Explicitly out of scope (document, don't build)
Payments/billing, domain purchase/registration, multi-user staff accounts, e-commerce checkout, native mobile apps, languages beyond en/hi. Mention how each would be added in `DECISIONS.md`.

## 16. Environment variables (create `.env.example`)
`MOCK_MODE`, `DATABASE_URL`, `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `LLM_PROVIDER` (`mock|gemini|anthropic`), `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `VISION_PROVIDER`, `STT_PROVIDER`, `OPENAI_API_KEY` (Whisper), `GOOGLE_PLACES_API_KEY`, `UNSPLASH_ACCESS_KEY`, `CHANNEL_PROVIDER` (`mock|twilio|whatsapp_cloud`), `TWILIO_*`, `WHATSAPP_*`, `BASE_DOMAIN`, `APP_URL`, `SMTP_*`.

---

**Start now:** read this file fully, write `PLAN.md`, list open questions (if any are blocking, ask me; otherwise choose a sensible default and log it in `DECISIONS.md`), then begin Phase 0.
