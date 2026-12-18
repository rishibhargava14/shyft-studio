"""Deterministic props for every section (shapes match packages/site-kit/src/types.ts).

Facts (prices, hours, address, reviews, contact) are copied from the profile, never written by an LLM.
Generated copy (headline, about, contact text, FAQ drafts) arrives in `copy` after fact-checking.
Each builder returns (props, provenance, placeholders).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.schemas.profile import Offering
from app.sitegen.facts import FactSheet
from app.sitegen.format import (
    hours_rows,
    maps_href,
    pretty_phone,
    price_text,
    tel_href,
    today_status,
    wa_href,
)
from app.sitegen.images import ImagePlan, Photo
from app.sitegen.labels import L, placeholder

MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "hi": ["जन", "फ़र", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अग", "सित", "अक्टू", "नव", "दिस"],
}

Built = tuple[dict[str, Any], dict[str, list[str]], list[str]]


@dataclass
class CopyBlock:
    """Fact-checked generated text for one section."""

    fields: dict[str, str] = field(default_factory=dict)
    provenance: dict[str, list[str]] = field(default_factory=dict)
    quote_ids: dict[str, str] = field(default_factory=dict)  # key -> owner quote id reused verbatim
    faq: list[dict[str, Any]] = field(default_factory=list)


# ---------------- actions ----------------


def action_call(fs: FactSheet, short: bool = False) -> dict[str, str] | None:
    if not fs.phone:
        return None
    label = L(fs.lang, "call_short") if short else L(fs.lang, "call", phone=pretty_phone(fs.phone))
    return {"type": "call", "label": label, "href": tel_href(fs.phone)}


def action_whatsapp(fs: FactSheet, short: bool = False) -> dict[str, str] | None:
    if not fs.whatsapp:
        return None
    key = "whatsapp_short" if short else ("whatsapp_order" if fs.goal == "whatsapp_orders" else "whatsapp")
    return {"type": "whatsapp", "label": L(fs.lang, key), "href": wa_href(fs.whatsapp)}


def action_directions(fs: FactSheet) -> dict[str, str] | None:
    p = fs.profile
    c = p.location.coords.value
    if not (p.location.address.value or c or p.contact.google_maps_url.value):
        return None
    return {"type": "directions", "label": L(fs.lang, "directions"),
            "href": maps_href(p.location.address.value, c.lat if c else None, c.lng if c else None,
                              p.contact.google_maps_url.value)}


def action_booking(fs: FactSheet) -> dict[str, str]:
    return {"type": "booking", "label": L(fs.lang, "book"), "href": "#services_with_booking"}


def action_form(fs: FactSheet) -> dict[str, str]:
    return {"type": "form", "label": L(fs.lang, "enquire"), "href": "#contact_cta"}


def action_for(kind: str, fs: FactSheet) -> dict[str, str] | None:
    return {
        "call": lambda: action_call(fs),
        "whatsapp": lambda: action_whatsapp(fs),
        "directions": lambda: action_directions(fs),
        "booking": lambda: action_booking(fs),
        "form": lambda: action_form(fs),
    }[kind]()


def primary_cta_kind(fs: FactSheet, has_booking_section: bool) -> str:
    """Goal decides the main button; fall back to the blueprint default, then to whatever contact exists."""
    wanted = {
        "whatsapp_orders": "whatsapp", "calls": "call", "bookings": "booking" if has_booking_section else "whatsapp",
        "walk_ins": "directions", "enquiries_form": "form",
    }.get(fs.goal or "", fs.blueprint.default_cta)
    if wanted == "booking" and not has_booking_section:
        wanted = fs.blueprint.default_cta
    for kind in (wanted, fs.blueprint.default_cta, "whatsapp", "call", "form"):
        if kind == "booking" and not has_booking_section:
            continue
        if action_for(kind, fs):
            return kind
    return "form"


def secondary_action(fs: FactSheet, primary: str) -> dict[str, str] | None:
    for kind in ("call", "whatsapp", "directions"):
        if kind != primary and (a := action_for(kind, fs)):
            return a
    return None


# ---------------- offerings ----------------


def _price(o: Offering, fs: FactSheet) -> tuple[Any, bool]:
    t = price_text(o.price)
    return (t, False) if t else (placeholder(fs.lang, "ph_price", f"offerings#{o.id}.price"), True)


def priced_items(fs: FactSheet, images: ImagePlan | None = None, with_images: bool = False) -> tuple[list[dict], bool]:
    items, missing = [], False
    for o in fs.offerings:
        price, ph = _price(o, fs)
        missing |= ph
        item: dict[str, Any] = {"name": o.name, "price_text": price, "offering_id": o.id}
        if o.description:
            item["description"] = o.description
        if o.is_bestseller:
            item["badge"] = L(fs.lang, "bestseller")
        if with_images and images:
            photo = next((images.by_asset[a] for a in o.photo_ids if a in images.by_asset), None)
            if photo:
                item["image"] = photo.img(o.name)
        items.append(item)
    # bestsellers first, keep owner order otherwise
    items.sort(key=lambda i: 0 if i.get("badge") else 1)
    return items, missing


def _offerings_placeholders(fs: FactSheet, items: list[dict], missing_price: bool) -> tuple[dict[str, Any], list[str]]:
    extra: dict[str, Any] = {}
    phs: list[str] = []
    if not items:
        extra["note"] = placeholder(fs.lang, "ph_offerings", "offerings")
        phs.append("offerings")
    elif missing_price:
        phs.append("offerings.price")
    return extra, phs


def build_menu(fs: FactSheet, variant: str, **_: Any) -> Built:
    items, missing = priced_items(fs)
    groups: dict[str, list[dict]] = {}
    for it in items:
        o = next(o for o in fs.offerings if o.id == it["offering_id"])
        groups.setdefault(o.category or "", []).append(it)
    if len(groups) == 1:
        groups = {"": next(iter(groups.values()))}
    props: dict[str, Any] = {"title": L(fs.lang, "menu"), "groups": [{"name": k, "items": v} for k, v in groups.items()]}
    extra, phs = _offerings_placeholders(fs, items, missing)
    props.update(extra)
    return props, {"groups": ["offerings"]}, phs


def build_offerings_grid(fs: FactSheet, variant: str, images: ImagePlan, **_: Any) -> Built:
    items, missing = priced_items(fs, images, with_images=True)
    props: dict[str, Any] = {"title": L(fs.lang, "offerings"), "items": items}
    extra, phs = _offerings_placeholders(fs, items, missing)
    props.update(extra)
    return props, {"items": ["offerings"]}, phs


def build_price_table(fs: FactSheet, variant: str, **_: Any) -> Built:
    items, missing = priced_items(fs)
    props: dict[str, Any] = {
        "title": L(fs.lang, "prices"), "rows": items,
        "headers": {"item": L(fs.lang, "service" if fs.category != "bakery_cafe" else "item"), "price": L(fs.lang, "price")},
    }
    extra, phs = _offerings_placeholders(fs, items, missing)
    props.update(extra)
    return props, {"rows": ["offerings"]}, phs


def build_services(fs: FactSheet, variant: str, primary: str, **_: Any) -> Built:
    items, missing = priced_items(fs)
    lang = fs.lang
    props: dict[str, Any] = {"title": L(lang, "services"), "items": items, "booking": None}
    if primary == "booking":
        props["booking"] = {
            "enabled": True,
            "cta": action_booking(fs),
            "labels": {"pick_slot": L(lang, "pick_slot"), "name": L(lang, "form_name"), "phone": L(lang, "form_phone"),
                       "submit": L(lang, "booking_submit"), "none": L(lang, "slot_none"), "sent": L(lang, "booking_sent"),
                       "error": L(lang, "form_error")},
        }
    extra, phs = _offerings_placeholders(fs, items, missing)
    props.update(extra)
    return props, {"items": ["offerings"]}, phs


# ---------------- story ----------------


def _img(photo: Photo | None, fs: FactSheet) -> dict[str, Any] | None:
    if photo is None:
        return None
    return photo.img(photo.caption or fs.name)


def rating_block(fs: FactSheet, key: str = "rating_label") -> dict[str, Any] | None:
    r, n = fs.profile.proof.rating.value, fs.profile.proof.review_count.value
    if r is None:
        return None
    label = L(fs.lang, key, rating=f"{r:g}", count=n) if n else L(fs.lang, "rating_only", rating=f"{r:g}")
    return {"value": float(r), "count": n, "label": label}


def build_hero(fs: FactSheet, variant: str, images: ImagePlan, copy: CopyBlock, primary: str, **_: Any) -> Built:
    lang = fs.lang
    from app.sitegen.seo import kind_label

    label = kind_label(fs) or fs.blueprint.label.get(lang) or fs.blueprint.label["en"]
    eyebrow = " · ".join(x for x in [label, fs.city()] if x)
    headline = copy.fields.get("headline") or fs.profile.identity.tagline.value or fs.name
    cta = action_for(primary, fs) or action_form(fs)
    props: dict[str, Any] = {
        "eyebrow": eyebrow,
        "headline": headline,
        "subheadline": copy.fields.get("subheadline"),
        "quote_credit": L(lang, "quote_credit") if "headline" in copy.quote_ids else None,
        "image": _img(images.hero, fs),
        "cta": cta,
        "secondary_cta": secondary_action(fs, primary),
        "status_line": today_status(fs.profile.hours.weekly.value, lang, fs.now, fs.profile.hours.exceptions.value),
        "rating": rating_block(fs),
    }
    prov = {
        "eyebrow": ["identity.category", "location.city"],
        "headline": copy.provenance.get("headline") or (["identity.tagline"] if fs.profile.identity.tagline.value else ["identity.name"]),
        "subheadline": copy.provenance.get("subheadline", []),
        "image": ["visual.photos"] if images.hero else [],
        "cta": [f"contact.{'whatsapp' if primary == 'whatsapp' else 'phone'}", "primary_goal"],
        "status_line": ["hours.weekly"],
        "rating": ["proof.rating", "proof.review_count"],
    }
    return props, {k: v for k, v in prov.items() if v and props.get(k)}, []


def build_about(fs: FactSheet, variant: str, images: ImagePlan, copy: CopyBlock, **_: Any) -> Built:
    lang = fs.lang
    facts = []
    year = fs.profile.identity.year_started.value
    if year:
        facts.append({"label": L(lang, "since"), "value": str(year)})
    rb = rating_block(fs)
    if rb:
        facts.append({"label": L(lang, "rating_fact"), "value": f"{rb['value']:g}★"})
    body = copy.fields.get("body")
    phs = []
    if not body:
        body = placeholder(lang, "ph_about", "story.origin")
        phs.append("story.origin")
    props = {"title": copy.fields.get("title") or L(lang, "about"), "body": body, "image": _img(images.about, fs), "facts": facts}
    prov = {"body": copy.provenance.get("body", ["story.origin"]), "facts": ["identity.year_started", "proof.rating"]}
    return props, prov, phs


def pick_section_quote(fs: FactSheet, used_ids: set[str]) -> Any:
    unused = [q for q in fs.quotes if q.id not in used_ids]
    pool = unused or []
    if not pool:
        return None
    # the most quotable: 6-20 words, prefer vivid ones
    return sorted(pool, key=lambda q: (abs(len(q.text.split()) - 13), -len(q.text)))[0]


def build_owner_quote(fs: FactSheet, variant: str, used_quote_ids: set[str], **_: Any) -> Built:
    q = pick_section_quote(fs, used_quote_ids)
    if q is None:
        return {}, {}, ["story.owner_quotes"]
    owner = fs.profile.identity.owner_name.value
    attribution = f"{owner}, {L(fs.lang, 'owner')}" if owner else L(fs.lang, "owner").capitalize()
    props = {"quote": q.text, "attribution": attribution, "credit_label": L(fs.lang, "owner_words"), "quote_id": q.id}
    return props, {"quote": [f"story.owner_quotes#{q.id}"], "attribution": ["identity.owner_name"]}, []


def build_gallery(fs: FactSheet, variant: str, images: ImagePlan, **_: Any) -> Built:
    imgs = [p.img(p.caption or fs.name) for p in images.gallery]
    props: dict[str, Any] = {"title": L(fs.lang, "gallery"), "images": imgs}
    if any(i["is_stock"] for i in imgs):
        props["stock_note"] = L(fs.lang, "stock_note")
    return props, {"images": ["visual.photos"]}, []


def _review_date(d: str | None, lang: str) -> str | None:
    if not d or len(d) < 7:
        return d
    try:
        y, m = int(d[:4]), int(d[5:7])
        return f"{MONTHS.get(lang, MONTHS['en'])[m - 1]} {y}"
    except (ValueError, IndexError):
        return d


def select_reviews(fs: FactSheet, n: int = 6) -> list[Any]:
    good = [r for r in fs.reviews if r.text and (r.rating is None or r.rating >= 4)]
    good.sort(key=lambda r: (r.date or ""), reverse=True)
    return good[:n]


def build_reviews(fs: FactSheet, variant: str, **_: Any) -> Built:
    items = [{"id": r.id, "author": r.author, "rating": r.rating, "text": r.text, "date": _review_date(r.date, fs.lang),
              "source_label": L(fs.lang, "google_review") if r.source == "google" else ""} for r in select_reviews(fs)]
    props = {"title": L(fs.lang, "reviews"), "rating": rating_block(fs, "rating_avg"), "items": items}
    return props, {"items": [f"proof.reviews#{i['id']}" for i in items], "rating": ["proof.rating", "proof.review_count"]}, []


# ---------------- visit & contact ----------------


def build_hours_map(fs: FactSheet, variant: str, **_: Any) -> Built:
    p, lang = fs.profile, fs.lang
    phs: list[str] = []
    address: Any = p.location.address.value
    if not address:
        address = placeholder(lang, "ph_address", "location.address")
        phs.append("location.address")
    rows = hours_rows(p.hours.weekly.value, lang)
    c = p.location.coords.value
    props: dict[str, Any] = {
        "title": L(lang, "visit"),
        "address": address,
        "landmark": p.location.landmark_notes.value,
        "parking": p.location.parking_notes.value,
        "hours_title": L(lang, "hours"),
        "hours": [{"day": r["day"], "text": r["text"], "days": r["days"]} for r in rows],
        "today_status": today_status(p.hours.weekly.value, lang, fs.now, p.hours.exceptions.value),
        "map": {"lat": c.lat, "lng": c.lng, "label": L(lang, "map"), "show_label": L(lang, "show_map")} if c else None,
        "directions": action_directions(fs),
    }
    if not rows:
        props["hours_note"] = placeholder(lang, "ph_hours", "hours.weekly")
        phs.append("hours.weekly")
    prov = {"address": ["location.address"], "hours": ["hours.weekly"], "today_status": ["hours.weekly"],
            "map": ["location.coords"], "landmark": ["location.landmark_notes"]}
    return props, prov, phs


def build_service_area(fs: FactSheet, variant: str, **_: Any) -> Built:
    props: dict[str, Any] = {"title": L(fs.lang, "service_area"), "areas": fs.service_area}
    phs = []
    if not fs.service_area:
        props["note"] = placeholder(fs.lang, "ph_area", "location.service_area")
        phs.append("location.service_area")
    return props, {"areas": ["location.service_area"]}, phs


def build_faq(fs: FactSheet, variant: str, copy: CopyBlock, **_: Any) -> Built:
    items: list[dict[str, str]] = []
    prov: list[str] = []
    seen: set[str] = set()
    for f in fs.profile.faq.value or []:
        k = f.question.strip().lower()
        if k not in seen:
            seen.add(k)
            items.append({"q": f.question, "a": f.answer})
            prov.append(f"faq#{f.id}")
    for d in copy.faq:
        k = d["q"].strip().lower()
        if k not in seen and len(items) < 6:
            seen.add(k)
            items.append({"q": d["q"], "a": d["a"]})
            prov += d.get("provenance", [])
    return {"title": L(fs.lang, "faq"), "items": items}, {"items": sorted(set(prov))}, []


def build_contact(fs: FactSheet, variant: str, copy: CopyBlock, primary: str, **_: Any) -> Built:
    lang = fs.lang
    actions = [a for a in [action_for(primary, fs) if primary not in ("form", "booking") else None,
                           action_whatsapp(fs), action_call(fs)] if a]
    unique: list[dict[str, str]] = []
    for a in actions:
        if all(a["type"] != u["type"] for u in unique):
            unique.append(a)
    kind = "contact" if primary == "form" else "callback"
    props = {
        "title": copy.fields.get("title") or L(lang, "contact"),
        "body": copy.fields.get("body"),
        "actions": unique[:2],
        "form": {"enabled": True, "kind": kind, "labels": {
            "name": L(lang, "form_name"), "phone": L(lang, "form_phone"), "message": L(lang, "form_message"),
            "submit": L(lang, "form_submit_contact" if kind == "contact" else "form_submit_callback"),
            "sent": L(lang, "form_sent"), "error": L(lang, "form_error")}},
    }
    return props, {"actions": ["contact.phone", "contact.whatsapp"], "body": copy.provenance.get("body", [])}, []


def build_wa_float(fs: FactSheet, variant: str, **_: Any) -> Built:
    if not fs.whatsapp:
        return {}, {}, ["contact.whatsapp"]
    return {"href": wa_href(fs.whatsapp), "label": L(fs.lang, "whatsapp")}, {"href": ["contact.whatsapp"]}, []


def build_sticky(fs: FactSheet, variant: str, primary: str, **_: Any) -> Built:
    actions = [a for a in [action_call(fs, short=True), action_whatsapp(fs, short=True) or action_directions(fs)] if a]
    if primary == "booking":
        actions = [{**action_booking(fs), "label": L(fs.lang, "book_short")}] + actions[:1]
    if not actions:
        return {}, {}, ["contact.phone"]
    # site-kit styles the first button as the primary one
    actions.sort(key=lambda a: 0 if a["type"] == primary else 1)
    return {"actions": actions[:2]}, {"actions": ["contact.phone", "contact.whatsapp"]}, []


def build_footer(fs: FactSheet, variant: str, images: ImagePlan, **_: Any) -> Built:
    p, lang = fs.profile, fs.lang
    links = []
    if p.contact.instagram.value:
        handle = p.contact.instagram.value.lstrip("@")
        links.append({"label": L(lang, "instagram"), "href": f"https://instagram.com/{handle}"})
    if (d := action_directions(fs)) is not None:
        links.append({"label": L(lang, "google_maps"), "href": d["href"]})
    if p.contact.email.value:
        links.append({"label": L(lang, "email"), "href": f"mailto:{p.contact.email.value}"})
    props = {
        "name": fs.name,
        "tagline": p.identity.tagline.value,
        "address": p.location.address.value,
        "phone": pretty_phone(fs.phone) if fs.phone else None,
        "links": links,
        "credits": images.credits(lang),
        "made_with": L(lang, "made_with"),
    }
    return props, {"name": ["identity.name"], "address": ["location.address"], "phone": ["contact.phone"]}, []


BUILDERS = {
    "hero": build_hero,
    "about_story": build_about,
    "owner_quote": build_owner_quote,
    "offerings_grid": build_offerings_grid,
    "menu_list": build_menu,
    "price_table": build_price_table,
    "services_with_booking": build_services,
    "gallery": build_gallery,
    "reviews": build_reviews,
    "hours_location_map": build_hours_map,
    "service_area": build_service_area,
    "faq": build_faq,
    "contact_cta": build_contact,
    "whatsapp_float_button": build_wa_float,
    "sticky_call_bar": build_sticky,
    "footer": build_footer,
}
