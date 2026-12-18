"""SEOAgent (§6.2 #5): title/description from the LLM (fact-checked), JSON-LD built deterministically."""

from __future__ import annotations

import re
from typing import Any

from app.agents.runtime import AgentContext, run_structured
from app.schemas.agent_io import SeoCopy
from app.schemas.profile import DAYS
from app.sitegen.factcheck import text_problems
from app.sitegen.facts import FactSheet
from app.sitegen.format import inr, price_text, tel_href

SCHEMA_DAYS = dict(zip(DAYS, ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"), strict=True))


def schema_type(fs: FactSheet) -> str:
    text = " ".join([fs.name, fs.profile.identity.subcategory.value or "", *(o.name for o in fs.offerings[:12])]).lower()
    base = fs.blueprint.schema_type
    if fs.category == "bakery_cafe" and re.search(r"caf[eé]|chai|coffee|tea", text):
        return "CafeOrCoffeeShop"
    if fs.category == "clinic" and re.search(r"dent|tooth|teeth", text):
        return "Dentist"
    if fs.category == "home_services":
        if re.search(r"plumb", text):
            return "Plumber"
        if re.search(r"electric", text):
            return "Electrician"
        if re.search(r"\bac\b|hvac|air ?condition", text):
            return "HVACBusiness"
    return base


KIND = {
    "Bakery": ("Bakery", "बेकरी"), "CafeOrCoffeeShop": ("Café", "कैफ़े"), "Dentist": ("Dental clinic", "डेंटल क्लिनिक"),
    "MedicalClinic": ("Clinic", "क्लिनिक"), "Plumber": ("Plumber", "प्लंबर"), "Electrician": ("Electrician", "इलेक्ट्रीशियन"),
    "HVACBusiness": ("AC repair", "AC रिपेयर"), "HomeAndConstructionBusiness": ("Home services", "होम सर्विस"),
    "BeautySalon": ("Salon", "सैलून"), "EducationalOrganization": ("Tuition classes", "ट्यूशन क्लासेस"),
}


def kind_label(fs: FactSheet) -> str | None:
    """Readable kind of business (Bakery, Dental clinic, Plumber) from the detected schema.org type."""
    if fs.profile.identity.subcategory.value:
        return fs.profile.identity.subcategory.value
    pair = KIND.get(schema_type(fs))
    return (pair[1] if fs.lang == "hi" else pair[0]) if pair else None


def seo_title(fs: FactSheet) -> str:
    kind, city, name = kind_label(fs), fs.city(), fs.name
    redundant = not kind or kind.split()[0].lower().rstrip("s") in name.lower()
    if redundant:
        return f"{name}, {city}" if (city and fs.lang == "hi") else f"{name} in {city}" if city else name
    if fs.lang == "hi":
        return f"{name} — {city} में {kind}" if city else f"{name} — {kind}"
    return f"{name} — {kind} in {city}" if city else f"{name} — {kind}"


def opening_hours(fs: FactSheet) -> list[dict[str, Any]]:
    weekly = fs.profile.hours.weekly.value
    if weekly is None:
        return []
    grouped: dict[tuple[str, str], list[str]] = {}
    for d in DAYS:
        for r in getattr(weekly, d):
            grouped.setdefault((r.open, r.close), []).append(SCHEMA_DAYS[d])
    return [{"@type": "OpeningHoursSpecification", "dayOfWeek": days, "opens": o, "closes": c}
            for (o, c), days in grouped.items()]


def price_range(fs: FactSheet) -> str | None:
    amounts = [x for o in fs.offerings for x in (o.price.amount, o.price.min, o.price.max) if x is not None]
    if not amounts:
        return None
    lo, hi = min(amounts), max(amounts)
    return inr(lo) if lo == hi else f"{inr(lo)}–{inr(hi)}"


def jsonld(fs: FactSheet, description: str, image: str | None = None, url: str | None = None) -> dict[str, Any]:
    p = fs.profile
    data: dict[str, Any] = {"@context": "https://schema.org", "@type": schema_type(fs), "name": fs.name,
                            "description": description}
    if url:
        data["url"] = url
    if fs.phone:
        data["telephone"] = tel_href(fs.phone)[4:]
    if p.contact.email.value:
        data["email"] = p.contact.email.value
    if image:
        data["image"] = [image]
    if p.location.address.value:
        data["address"] = {"@type": "PostalAddress", "streetAddress": p.location.address.value,
                           "addressLocality": fs.city(), "addressCountry": "IN"}
    if (c := p.location.coords.value) is not None:
        data["geo"] = {"@type": "GeoCoordinates", "latitude": c.lat, "longitude": c.lng}
    if hours := opening_hours(fs):
        data["openingHoursSpecification"] = hours
    if p.proof.rating.value is not None and p.proof.review_count.value:
        data["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": p.proof.rating.value,
                                   "reviewCount": p.proof.review_count.value}
    if pr := price_range(fs):
        data["priceRange"] = pr
    if fs.service_area:
        data["areaServed"] = [{"@type": "Place", "name": a} for a in fs.service_area]
    same = [u for u in [f"https://instagram.com/{p.contact.instagram.value.lstrip('@')}" if p.contact.instagram.value else None,
                        p.contact.google_maps_url.value] if u and u.startswith("http")]
    if same:
        data["sameAs"] = same
    offers = []
    for o in fs.offerings[:15]:
        offer: dict[str, Any] = {"@type": "Offer", "itemOffered": {"@type": "Service" if fs.category != "bakery_cafe" else "Product",
                                                                    "name": o.name}}
        if o.price.type == "exact" and o.price.amount is not None:
            offer.update(price=o.price.amount, priceCurrency="INR")
        elif o.price.type == "range" and o.price.min is not None:
            offer["priceSpecification"] = {"@type": "PriceSpecification", "minPrice": o.price.min,
                                           "maxPrice": o.price.max, "priceCurrency": "INR"}
        offers.append(offer)
    if offers:
        data["makesOffer"] = offers
    return data


def fallback_seo(fs: FactSheet) -> SeoCopy:
    title = seo_title(fs)
    bits = [fs.profile.identity.tagline.value] + fs.differentiators[:2]
    names = [o.name for o in fs.offerings[:3]]
    desc = ". ".join(b.rstrip(".") for b in bits if b)
    if names:
        desc = (desc + ". " if desc else "") + ", ".join(names)
    if fs.profile.location.address.value:
        desc += f". {fs.profile.location.address.value}"
    return SeoCopy(title=title[:70], description=(desc.strip(". ") + ".")[:170])


def seo_problems(r: SeoCopy, fs: FactSheet) -> list[str]:
    problems = []
    if fs.name.lower() not in r.title.lower():
        problems.append("title must contain the business name exactly")
    allowed, support, verbatim = fs.allowed_numbers(), fs.support_corpus(), fs.verbatim_corpus()
    for key, txt in (("title", r.title), ("description", r.description)):
        for kind, detail in text_problems(txt, fs, allowed, support, verbatim):
            problems.append(f"{key} has an unsupported {kind}: {detail!r}")
    if len(r.description) < 50:
        problems.append("description should be 50-170 characters")
    return problems


async def write_seo(fs: FactSheet, ctx: AgentContext) -> SeoCopy:
    context = {"language": fs.lang, "facts": fs.context(), "schema_type": schema_type(fs), "kind": kind_label(fs),
               "suggested_title": seo_title(fs),
               "price_examples": [f"{o.name}: {price_text(o.price)}" for o in fs.offerings[:5] if price_text(o.price)]}
    result = await run_structured("seo_writer", "seo_writer", SeoCopy, context, ctx,
                                  validate=lambda r: seo_problems(r, fs), repair=lambda r: fallback_seo(fs))
    return result if not seo_problems(result, fs) else fallback_seo(fs)
