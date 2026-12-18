# 5-minute demo: from "find my business" to running it by WhatsApp

Everything below works in mock mode with no API keys. Use a phone-sized browser window (Chrome DevTools → device toolbar → Pixel 7) because the product is built for phones.

**Before you start** (once):

```bash
pnpm run setup
pnpm demo        # seeds 6 published demo sites, starts the API on :8000 and the app on :3000
```

Keep the photos in `evals/businesses/assets/sharmas_bakery/` (menu, visiting card, shop front, cake) handy. The login code is always **123456**.

---

## 0:00 – 0:20 · The promise

Open http://localhost:3000.

> "Small shop owners don't write prompts and don't fill forms. They tap, talk and send photos. Everything on the site comes from what they told us or what we found, and nothing is made up."

## 0:20 – 1:10 · We already know a lot about you

1. **Get started** → log in with a **new** number, e.g. `9000000199`, code `123456`.
2. Business name **Sharma's Bakery**, city **Indore**. Tap **Upload photos** and add `menu.jpg`, `card.jpg`, `storefront.jpg`.
3. **Find my business**. The review screen shows cards for what was found: address, hours, phone and Google reviews from the listing; menu items with prices read from the menu photo; phone and Instagram from the visiting card. Each card says where it came from.
4. Fix one thing with ✎ to show it's editable, then tap **Everything is right**.

> "That's half the website, and the owner hasn't typed anything yet."

## 1:10 – 2:00 · The interview: tap and talk, 8–14 questions

- Point out the progress bar and that each question is chosen by what's still missing for a bakery. It's never a fixed form.
- Answer a **chips** question and a **this-or-that** question (two looks side by side).
- On the **"How did you start?"** voice question, tap the mic and speak (in mock mode any recording returns a scripted answer), or tap **Type instead**. Mention Hindi and Hinglish work too.
- **Skip** one question to show that "I'm not sure" is always allowed.

## 2:00 – 2:40 · Generation and the reveal

- The build screen streams real progress: *Planning your pages → Writing in your words → Checking every fact → Picking your colors → Getting you found on Google*.
- The **guided tour** walks 5–7 sections and says *why* each one is there. Stop on a section marked **your words**: the owner's own sentence from the voice answer is quoted on the site.

## 2:40 – 3:20 · Editing without prompts

1. **Make changes** → tap the hours section → **Facts** → change Sunday's closing time → **Save**. The hours table, the "Open today" line at the top and the Google structured data all change together, because they come from one fact.
2. Tap any text → **Words** → **Shorter** or **Warmer** (fixed buttons, never a text box).
3. **Try a different look** keeps every word and changes the theme.
4. **Undo** in the toolbar restores the previous version.

## 3:20 – 3:50 · Publish and hand over

**Publish** → keep the suggested address → **Publish**.
- The live link works at `/s/{slug}`, and as `{slug}.dukaan.localhost:3000`.
- **Tell your customers** gives a ready WhatsApp message and an Instagram bio.
- **Download poster (PDF)** is A5 with a QR code, in the site's colors and ready to print for the counter. **Download picture** is the share image WhatsApp shows when the link is pasted.
- **Download my website (.zip)** works offline on any host, and **Download my data (.json)** exports everything.

## 3:50 – 4:40 · Day-to-day: "just message us your updates"

Switch to the seeded bakery to show a site with some history: log out, then log in as **9000000101**.

1. **Updates** tab. Attach `cake.jpg` and send **"new item mango cheesecake 250"**. The reply restates the change in plain words; tap **See the change** for a preview of the site with the new item. Nothing is live yet.
2. Tap **YES**. The reply says it's live; open the live site to show the item on the menu.
3. Send **"closed Monday for Diwali"** → **YES**. The live site now shows a closure banner. It disappears by itself after the day ends.
4. On the live site, fill **the contact form** as a customer. Back in **Updates**, the enquiry arrives as a message (*"Reply DONE 1 once you've replied"*; the number counts up per enquiry). The **Enquiries** tab has it too, with Call and WhatsApp buttons.

> "The same pipeline runs on real WhatsApp through Twilio or the WhatsApp Cloud API. The owner just messages from their phone."

## 4:40 – 5:00 · It keeps the site fresh on its own

- **Home → Needs your answer**: *"New Google reviews — add them to your site?"* → **Add to my site** (one tap). Near a festival you'll also see *"Will you be open on Christmas?"*. There are at most two suggestions a week, and each type can be turned off.
- **Visits**: visits, button taps by type (Call / WhatsApp / Directions) and the most-read parts of the page, plus a weekly summary that also goes to WhatsApp and email.
- **Settings ⚙️ → AI models & API keys**: any owner can plug in their own Gemini, Claude, OpenAI or any LiteLLM model key. It's stored encrypted, only the last four characters are shown, and **Test the connection** checks it. Without one, the server's default (or mock) is used.
- Optional, for technical audiences: **AI call log (admin)** at `/admin/llm` lists every LLM call with its prompt, inputs hash, output, latency and tokens.

---

### If something goes wrong

- **Blank or old data:** stop the servers, delete `apps/api/data/dukaan.db`, and run `pnpm demo` again.
- **Poster/share image says it's unavailable:** install Chromium once with `pnpm --filter web exec playwright install chromium`.
- **Port in use:** the app needs :3000 and :8000 free.
