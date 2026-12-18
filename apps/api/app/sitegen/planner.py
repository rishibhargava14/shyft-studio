"""SitePlanner (§6.2 #1): which sections, in what order, which variants, which CTA, and why.

The deterministic rule plan decides what the data can support; the ADK agent may reorder and rephrase the
rationale within those limits. Whatever the agent returns is checked and, if needed, repaired by `enforce`.
"""

from __future__ import annotations

from typing import Any

from app.agents.runtime import AgentContext, run_structured
from app.schemas.agent_io import PlannedPage, PlannedSection, SitePlan
from app.schemas.sitespec import SECTION_VARIANTS
from app.sitegen.facts import FactSheet
from app.sitegen.images import ImagePlan
from app.sitegen.props import action_for, primary_cta_kind

OFFERING_TYPES = {"menu_list", "offerings_grid", "price_table", "services_with_booking"}
ALWAYS = ("hero", "contact_cta", "footer")
FLOATING = ("whatsapp_float_button", "sticky_call_bar")

GOAL_PHRASE = {
    "en": {"whatsapp_orders": "orders on WhatsApp", "calls": "phone calls", "bookings": "bookings",
           "walk_ins": "people walking in", "enquiries_form": "enquiries"},
    "hi": {"whatsapp_orders": "WhatsApp पर ऑर्डर", "calls": "फ़ोन कॉल", "bookings": "बुकिंग",
           "walk_ins": "दुकान पर आने वाले ग्राहक", "enquiries_form": "पूछताछ"},
}

WHY: dict[str, dict[str, str]] = {
    "hero": {"en": "The first thing people see is your “{cta}” button, because you want more {goal}.",
             "hi": "सबसे पहले “{cta}” बटन दिखता है, क्योंकि आप ज़्यादा {goal} चाहते हैं।"},
    "hero_nogoal": {"en": "The first thing people see is your name and the “{cta}” button.",
                    "hi": "सबसे पहले आपका नाम और “{cta}” बटन दिखता है।"},
    "owner_quote": {"en": "This is what you told us in your own words — it says more than any slogan we could write.",
                    "hi": "यह आपने अपने शब्दों में कहा था — यह किसी भी स्लोगन से ज़्यादा असरदार है।"},
    "menu_list": {"en": "Your menu has {n} items with prices, so customers can decide before they reach out.",
                  "hi": "आपके मेन्यू में दाम के साथ {n} आइटम हैं, ताकि ग्राहक पहले से तय कर सकें।"},
    "offerings_grid": {"en": "Shows the {n} things you offer, so people know what to ask for.",
                       "hi": "आप जो {n} चीज़ें देते हैं, वो यहाँ दिखती हैं।"},
    "price_table": {"en": "Your {n} rates are shown up front, so customers know the price before they call.",
                    "hi": "आपके {n} दाम पहले से दिखते हैं, ताकि ग्राहक कॉल से पहले जान लें।"},
    "services_with_booking": {"en": "Your {n} services with prices{booking}.",
                              "hi": "आपकी {n} सेवाएँ दाम के साथ{booking}।"},
    "offerings_empty": {"en": "Customers look for this first — add what you sell and your prices here.",
                        "hi": "ग्राहक सबसे पहले यही देखते हैं — यहाँ अपनी चीज़ें और दाम जोड़ें।"},
    "about_story": {"en": "Your story, told the way you told it to us.", "hi": "आपकी कहानी, जैसे आपने हमें बताई।"},
    "about_plain": {"en": "Tells customers who you are and what makes you different.",
                    "hi": "ग्राहकों को बताता है कि आप कौन हैं और क्या ख़ास है।"},
    "gallery": {"en": "{n} photos, so people can see the place before they come.",
                "hi": "{n} फ़ोटो, ताकि लोग आने से पहले जगह देख सकें।"},
    "reviews": {"en": "{count} people reviewed you on Google — a few of their words build trust.",
                "hi": "Google पर {count} लोगों ने रिव्यू दिया है — उनके शब्द भरोसा बनाते हैं।"},
    "hours_location_map_walkins": {"en": "You said most customers walk in, so your address and hours are near the top.",
                                   "hi": "आपने बताया कि ज़्यादातर ग्राहक दुकान पर आते हैं, इसलिए पता और समय ऊपर है।"},
    "hours_location_map": {"en": "Your address, hours and a map, so nobody has to call just to ask.",
                           "hi": "आपका पता, समय और नक्शा, ताकि किसी को सिर्फ़ पूछने के लिए कॉल न करना पड़े।"},
    "service_area": {"en": "Lists the {n} areas you cover, so people know you come to them.",
                     "hi": "आप जिन {n} इलाक़ों में जाते हैं, वो यहाँ हैं।"},
    "service_area_empty": {"en": "Shows which areas you cover — add them so nearby customers know you come to them.",
                           "hi": "आप किन इलाक़ों में जाते हैं — यहाँ जोड़ें।"},
    "faq": {"en": "Answers what customers ask most, like “{q}”.", "hi": "ग्राहकों के आम सवालों के जवाब, जैसे “{q}”।"},
    "contact_cta": {"en": "Ends with an easy way to reach you.", "hi": "आख़िर में आपसे संपर्क का आसान तरीका।"},
    "whatsapp_float_button": {"en": "A WhatsApp button stays on screen, so customers can message you any time.",
                              "hi": "WhatsApp बटन हमेशा स्क्रीन पर रहता है।"},
    "sticky_call_bar": {"en": "On phones, your call buttons stay at the bottom of the screen.",
                        "hi": "फ़ोन पर कॉल के बटन स्क्रीन के नीचे हमेशा दिखते हैं।"},
    "footer": {"en": "Your name, address and phone at the bottom of the page.",
               "hi": "पेज के नीचे आपका नाम, पता और फ़ोन।"},
}
BOOKING_CLAUSE = {"en": ", and customers can ask for a time slot right here",
                  "hi": ", और ग्राहक यहीं समय माँग सकते हैं"}

REFS: dict[str, list[str]] = {
    "hero": ["primary_goal", "identity.name"],
    "owner_quote": ["story.owner_quotes"],
    "menu_list": ["offerings"], "offerings_grid": ["offerings"], "price_table": ["offerings"],
    "services_with_booking": ["offerings"],
    "about_story": ["story.origin", "identity.year_started", "story.differentiators"],
    "gallery": ["visual.photos"],
    "reviews": ["proof.reviews", "proof.rating"],
    "hours_location_map": ["location.address", "hours.weekly"],
    "service_area": ["location.service_area"],
    "faq": ["faq"],
    "contact_cta": ["contact.phone", "contact.whatsapp"],
    "whatsapp_float_button": ["contact.whatsapp"],
    "sticky_call_bar": ["contact.phone"],
    "footer": ["identity.name", "location.address", "contact.phone"],
}


def _w(key: str, lang: str, **kw: Any) -> str:
    t = WHY[key].get(lang) or WHY[key]["en"]
    return t.format(**kw)


def availability(fs: FactSheet, images: ImagePlan) -> dict[str, str]:
    """Section type -> short note on the data behind it. Missing types are not supported by the data."""
    p = fs.profile
    must = set(fs.blueprint.must_have_sections)
    out: dict[str, str] = {"hero": "always", "contact_cta": "always", "footer": "always"}
    n_off = len(fs.offerings)
    out[fs.blueprint.offerings_section] = f"{n_off} offerings"
    if fs.quotes:
        out["owner_quote"] = f"{len(fs.quotes)} owner quotes"
    if p.story.origin.value or fs.quotes or fs.differentiators or p.identity.year_started.value or "about_story" in must:
        out["about_story"] = "story facts"
    if len(images.gallery) >= 2:
        out["gallery"] = f"{len(images.gallery)} photos"
    if fs.reviews:
        out["reviews"] = f"{len(fs.reviews)} reviews"
    if p.location.address.value or fs.has_hours or p.location.coords.value or "hours_location_map" in must:
        out["hours_location_map"] = "address/hours"
    if fs.service_area or "service_area" in must:
        out["service_area"] = f"{len(fs.service_area)} areas"
    if (p.faq.value or []) or fs.has_hours or p.location.address.value:
        out["faq"] = "faq facts"
    if fs.whatsapp:
        out["whatsapp_float_button"] = "has WhatsApp"
    if fs.phone and (fs.blueprint.call_above_fold or fs.goal == "calls" or "sticky_call_bar" in must):
        out["sticky_call_bar"] = "phone, calls matter"
    for m in must:  # must-haves always render (with placeholders if a fact is missing)
        out.setdefault(m, "must-have")
    # only the blueprint's offerings section, to avoid repeating the same list twice
    for t in OFFERING_TYPES - {fs.blueprint.offerings_section}:
        if t not in must:
            out.pop(t, None)
    return out


def default_variant(t: str, fs: FactSheet, images: ImagePlan) -> str:
    n = len(fs.offerings)
    return {
        "hero": "photo-left",
        "menu_list": "columns" if n > 6 else "single",
        "offerings_grid": "cards" if any(o.photo_ids for o in fs.offerings) else "compact",
        "price_table": "table" if n > 3 else "cards",
        "services_with_booking": "list" if n > 4 else "cards",
        "gallery": "grid" if len(images.gallery) >= 3 else "strip",
        "service_area": "chips" if len(fs.service_area) <= 10 else "list",
        "reviews": "cards" if len(fs.reviews) >= 2 else "carousel",
    }.get(t, SECTION_VARIANTS[t][0])


def because(t: str, fs: FactSheet, images: ImagePlan, primary: str) -> str:
    lang = fs.lang
    n = len(fs.offerings)
    if t == "hero":
        cta = action_for(primary, fs)
        label = cta["label"] if cta else ""
        goal = GOAL_PHRASE.get(lang, GOAL_PHRASE["en"]).get(fs.goal or "")
        return _w("hero", lang, cta=label, goal=goal) if goal else _w("hero_nogoal", lang, cta=label)
    if t in OFFERING_TYPES:
        if n == 0:
            return _w("offerings_empty", lang)
        if t == "services_with_booking":
            return _w(t, lang, n=n, booking=BOOKING_CLAUSE[lang] if primary == "booking" else "")
        return _w(t, lang, n=n)
    if t == "about_story":
        return _w("about_story" if fs.quotes or fs.profile.story.origin.value else "about_plain", lang)
    if t == "gallery":
        return _w(t, lang, n=len(images.gallery))
    if t == "reviews":
        return _w(t, lang, count=fs.profile.proof.review_count.value or len(fs.reviews))
    if t == "hours_location_map":
        return _w("hours_location_map_walkins" if fs.goal == "walk_ins" else t, lang)
    if t == "service_area":
        return _w(t, lang, n=len(fs.service_area)) if fs.service_area else _w("service_area_empty", lang)
    if t == "faq":
        first = (fs.profile.faq.value or [None])[0]
        q = first.question if first else ("What are your timings?" if lang == "en" else "आप कब खुले रहते हैं?")
        return _w(t, lang, q=q)
    return _w(t, lang)


def rule_plan(fs: FactSheet, images: ImagePlan) -> SitePlan:
    avail = availability(fs, images)
    order = [t for t in fs.blueprint.order_for(fs.goal) if t in avail]
    for t in fs.blueprint.must_have_sections:  # must-haves missing from the order go before the contact band
        if t not in order and t not in FLOATING:
            order.insert(max(0, order.index("contact_cta") if "contact_cta" in order else len(order)), t)
    for t in ("hero",):
        if t not in order:
            order.insert(0, t)
    for t in ("contact_cta", "footer"):
        if t not in order:
            order.append(t)
    order += [t for t in FLOATING if t in avail]
    primary = primary_cta_kind(fs, "services_with_booking" in order)
    sections = [PlannedSection(type=t, variant=default_variant(t, fs, images), because=because(t, fs, images, primary),
                               profile_refs=REFS.get(t, [])) for t in order]
    return SitePlan(pages=[PlannedPage(slug="/", title="Home", sections=sections)], primary_cta=primary)  # type: ignore[arg-type]


def plan_problems(plan: SitePlan, fs: FactSheet, images: ImagePlan) -> list[str]:
    avail = availability(fs, images)
    problems: list[str] = []
    if len(plan.pages) != 1 or plan.pages[0].slug != "/":
        problems.append("return exactly one page with slug '/'")
    secs = [s for p in plan.pages for s in p.sections]
    types = [s.type for s in secs]
    for s in secs:
        if s.type not in SECTION_VARIANTS:
            problems.append(f"unknown section type {s.type!r}")
        elif s.type not in avail:
            problems.append(f"section {s.type!r} has no data behind it; allowed: {sorted(avail)}")
        elif s.variant not in SECTION_VARIANTS[s.type]:
            problems.append(f"variant {s.variant!r} invalid for {s.type}; use one of {SECTION_VARIANTS[s.type]}")
        if not s.because.strip():
            problems.append(f"missing 'because' for {s.type}")
    for m in fs.blueprint.must_have_sections:
        if m not in types:
            problems.append(f"must-have section {m!r} is missing")
    if len(set(types)) != len(types):
        problems.append("each section type may appear only once")
    if types and types[0] != "hero":
        problems.append("hero must be first")
    body = [t for t in types if t not in FLOATING]
    if body and body[-1] != "footer":
        problems.append("footer must be the last section")
    if not action_for(plan.primary_cta, fs) and plan.primary_cta not in ("form",):
        problems.append(f"primary_cta {plan.primary_cta!r} has no contact detail behind it")
    if plan.primary_cta == "booking" and "services_with_booking" not in types:
        problems.append("booking CTA needs a services_with_booking section")
    return problems


def enforce(plan: SitePlan, fs: FactSheet, images: ImagePlan) -> SitePlan:
    """Keep the agent's ordering and wording where valid; fill the rest from the rule plan."""
    base = rule_plan(fs, images)
    avail = availability(fs, images)
    base_by_type = {s.type: s for s in base.pages[0].sections}
    kept: list[PlannedSection] = []
    for s in (x for p in plan.pages for x in p.sections):
        if s.type in avail and s.type in SECTION_VARIANTS and all(k.type != s.type for k in kept):
            variant = s.variant if s.variant in SECTION_VARIANTS[s.type] else base_by_type[s.type].variant
            kept.append(PlannedSection(type=s.type, variant=variant, because=s.because.strip() or base_by_type[s.type].because,
                                       profile_refs=s.profile_refs or REFS.get(s.type, [])))
    types = [k.type for k in kept]
    for t in fs.blueprint.must_have_sections + list(ALWAYS):
        if t not in types and t in base_by_type:
            kept.append(base_by_type[t])
            types.append(t)
    floating = [k for k in kept if k.type in FLOATING]
    body = [k for k in kept if k.type not in FLOATING and k.type not in ("hero", "footer")]
    hero = next(k for k in kept if k.type == "hero")
    footer = next(k for k in kept if k.type == "footer")
    ordered = [hero, *body, footer, *floating]
    primary = plan.primary_cta
    if (not action_for(primary, fs) and primary != "form") or (primary == "booking" and "services_with_booking" not in types):
        primary = base.primary_cta
    return SitePlan(pages=[PlannedPage(slug="/", title="Home", sections=ordered)], primary_cta=primary)


async def plan_site(fs: FactSheet, images: ImagePlan, ctx: AgentContext) -> SitePlan:
    base = rule_plan(fs, images)
    avail = availability(fs, images)
    context = {
        "language": fs.lang,
        "business": fs.context()["business"],
        "story.differentiators": fs.differentiators,
        "blueprint": {"category": fs.category, "must_have_sections": fs.blueprint.must_have_sections,
                      "order_for_goal": fs.blueprint.order_for(fs.goal), "default_cta": fs.blueprint.default_cta},
        "available_sections": [{"type": t, "data": note, "variants": SECTION_VARIANTS[t]} for t, note in avail.items()],
        "default_plan": base.model_dump(),
    }
    plan = await run_structured(
        "site_planner", "site_planner", SitePlan, context, ctx,
        validate=lambda r: plan_problems(r, fs, images),
        repair=lambda r: enforce(r, fs, images),
    )
    # defence in depth: the result always satisfies the rules
    return enforce(plan, fs, images) if plan_problems(plan, fs, images) else plan
