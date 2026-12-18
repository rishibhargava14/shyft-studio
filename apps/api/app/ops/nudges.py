"""Proactive nudges (§11.3): a daily rules engine. Each nudge is actionable in one tap, max 2 per week,
and owners can mute a category. Delivered in the dashboard and on the chat channel."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import func, select

from app.agents.runtime import AgentContext
from app.config import get_settings
from app.credentials import resolve
from app.db import session_scope
from app.models import Business, Lead, Nudge, Owner, SiteSpecVersion
from app.ops.apply import apply_and_publish, apply_ops
from app.ops.channel import send_to_owner
from app.ops.interpreter import day_text
from app.profile import paths
from app.profile.service import load_profile, save_profile
from app.providers.places import places_provider
from app.schemas.profile import BusinessProfile, Review
from app.sitegen.format import now_ist, price_text

MAX_PER_WEEK = 2
PRICE_STALE_DAYS = 90
FESTIVAL_LOOKAHEAD = 10
CATEGORIES = ("reviews", "prices", "stock_photos", "faq", "festival")
FAQ_CLUSTERS: dict[str, tuple[str, tuple[str, ...]]] = {
    "parking": ("Is there parking nearby?", ("parking", "park ", "पार्किंग")),
    "timings": ("What are your timings?", ("timing", "what time", "open on", "kab khul", "समय", "kab tak")),
    "delivery": ("Do you deliver?", ("deliver", "delivery", "डिलीवरी", "ghar pe")),
    "eggless": ("Do you have eggless options?", ("eggless", "without egg", "बिना अंडे")),
    "location": ("Where exactly are you?", ("where are you", "address", "location", "kahan", "पता")),
    "payment": ("Do you accept UPI / cards?", ("upi", "card", "gpay", "paytm", "payment")),
}


@dataclass
class Draft:
    category: str
    dedupe_key: str
    title: str
    body: str | None = None
    actions: list[dict[str, Any]] = field(default_factory=list)
    payload: dict[str, Any] = field(default_factory=dict)


@lru_cache
def festivals() -> list[dict[str, Any]]:
    rows = yaml.safe_load((Path(__file__).parent / "festivals.yaml").read_text(encoding="utf-8"))
    return [{**r, "date": r["date"] if isinstance(r["date"], date) else date.fromisoformat(str(r["date"]))} for r in rows]


def _place_id(profile: BusinessProfile) -> str | None:
    for _, f in paths.iter_fields(profile):
        ev = f.evidence or ""
        if ev.startswith("google_places:"):
            return ev.split(":", 1)[1]
    return None


DISMISS = {"id": "dismiss", "label": "Not now"}


async def rule_reviews(profile: BusinessProfile, owner_id: str, **_: Any) -> Draft | None:
    pid = _place_id(profile)
    if not pid:
        return None
    with session_scope() as db:
        provider = places_provider(resolve(db, owner_id, "places"))
    known = {re.sub(r"\W+", "", (r.text or "").lower()) for r in profile.proof.reviews.value or []}
    try:
        fetched = await provider.reviews(pid, len(known))
    except Exception:  # pragma: no cover - network
        return None
    new = [r for r in fetched if re.sub(r"\W+", "", (r.get("text") or "").lower()) not in known and r.get("text")]
    if not new:
        return None
    key = hashlib.sha1("|".join(sorted(r["text"] for r in new)).encode()).hexdigest()[:16]
    n = len(new)
    return Draft("reviews", f"reviews:{key}", f"{n} new Google review{'s' if n > 1 else ''} — add {'them' if n > 1 else 'it'} to your site?",
                 f"“{new[0]['text'][:120]}” — {new[0].get('author', 'a customer')}",
                 [{"id": "add_reviews", "label": "Add to my site"}, DISMISS], {"reviews": new})


async def rule_prices(profile: BusinessProfile, created_at: datetime, now: datetime, **_: Any) -> Draft | None:
    stale = []
    for o in profile.offerings.value or []:
        if o.price.type == "on_request":
            continue
        seen = o.price_confirmed_at or created_at
        seen = seen if seen.tzinfo else seen.replace(tzinfo=UTC)
        if now - seen > timedelta(days=PRICE_STALE_DAYS):
            stale.append({"id": o.id, "name": o.name, "price": price_text(o.price)})
    if not stale:
        return None
    return Draft("prices", f"prices:{now.year}-q{(now.month - 1) // 3}", "Are these prices still right?",
                 ", ".join(f"{s['name']} {s['price']}" for s in stale[:4]) + ("…" if len(stale) > 4 else ""),
                 [{"id": "confirm_prices", "label": "Yes, all correct"},
                  {"id": "edit_prices", "label": "Change a price", "href": "site"}], {"items": stale})


async def rule_stock(spec: dict[str, Any] | None, now: datetime, **_: Any) -> Draft | None:
    if not spec or not (spec.get("stats") or {}).get("stock_images"):
        return None
    return Draft("stock_photos", f"stock:{now.year}-{now.month}", "Replace the stock photo with your own?",
                 "Your website still uses a sample picture at the top. A real photo of your shop or work gets more taps.",
                 [{"id": "replace_photo", "label": "Add my photo", "href": "site?section=hero&tab=photo"}, DISMISS])


async def rule_faq(profile: BusinessProfile, business_id: str, now: datetime, **_: Any) -> Draft | None:
    with session_scope() as db:
        msgs = [m.lower() for m in db.scalars(select(Lead.message).where(
            Lead.business_id == business_id, Lead.status != "spam", Lead.created_at >= now - timedelta(days=30))) if m]
    have = " ".join(f.question.lower() for f in profile.faq.value or [])
    best: tuple[int, str] | None = None
    for key, (_, words) in FAQ_CLUSTERS.items():
        n = sum(1 for m in msgs if any(w in m for w in words))
        if n >= 3 and not any(w.strip() in have for w in words) and (best is None or n > best[0]):
            best = (n, key)
    if best is None:
        return None
    n, key = best
    question = FAQ_CLUSTERS[key][0]
    return Draft("faq", f"faq:{key}", f"{n} people asked about {key} — add an answer to your site?",
                 f"Suggested question: “{question}”. Write the answer in your own words.",
                 [{"id": "answer_faq", "label": "Write the answer", "input": "text"}, DISMISS], {"question": question})


async def rule_festival(profile: BusinessProfile, now: datetime, **_: Any) -> Draft | None:
    today = now.date()
    ex = profile.hours.exceptions.value or []
    for f in festivals():
        d = f["date"]
        if today < d <= today + timedelta(days=FESTIVAL_LOOKAHEAD) and not any(e.start_date <= d <= e.end_date for e in ex):
            when = day_text(d, "en")
            return Draft("festival", f"festival:{f['name']}:{d.isoformat()}", f"Will you be open on {f['name']} ({when})?",
                         "Tell us once and your website shows it to customers that day.",
                         [{"id": "open_as_usual", "label": "Open as usual"}, {"id": "closed", "label": "Closed that day"},
                          {"id": "special_hours", "label": "Different hours", "input": "hours"}],
                         {"date": d.isoformat(), "festival": f["name"]})
    return None


RULES = (rule_festival, rule_reviews, rule_stock, rule_faq, rule_prices)


def nudge_out(n: Nudge) -> dict[str, Any]:
    return {"id": n.id, "category": n.category, "title": n.title, "body": n.body, "actions": n.actions,
            "payload": n.payload, "status": n.status, "created_at": n.created_at.isoformat()}


async def run_nudges(business_id: str, now: datetime | None = None, deliver: bool = True) -> list[dict[str, Any]]:
    n = now_ist(now)
    with session_scope() as db:
        biz = db.get(Business, business_id)
        owner = db.get(Owner, biz.owner_id)
        muted = set((owner.settings or {}).get("muted_nudges", []))
        profile = load_profile(db, biz)
        row = db.scalar(select(SiteSpecVersion).where(SiteSpecVersion.business_id == business_id,
                                                      SiteSpecVersion.version == biz.current_spec_version))
        spec = row.spec if row else None
        recent = db.scalar(select(func.count()).select_from(Nudge).where(
            Nudge.business_id == business_id, Nudge.created_at >= n - timedelta(days=7))) or 0
        seen = set(db.scalars(select(Nudge.dedupe_key).where(Nudge.business_id == business_id)))
        owner_id, created = owner.id, biz.created_at
    budget = MAX_PER_WEEK - recent
    out: list[dict[str, Any]] = []
    for rule in RULES:
        if budget <= 0:
            break
        d = await rule(profile=profile, owner_id=owner_id, created_at=created, now=n, spec=spec, business_id=business_id)
        if d is None or d.category in muted or d.dedupe_key in seen:
            continue
        with session_scope() as db:
            row_n = Nudge(business_id=business_id, category=d.category, dedupe_key=d.dedupe_key, title=d.title,
                          body=d.body, actions=d.actions, payload=d.payload)
            db.add(row_n)
            db.flush()
            out.append(nudge_out(row_n))
        budget -= 1
        if deliver:
            link = f"{get_settings().app_url.rstrip('/')}/b/{business_id}"
            await send_to_owner(business_id, f"💡 {d.title}\n{d.body or ''}\nAnswer in one tap: {link}".replace("\n\n", "\n"),
                                {"nudge_id": out[-1]["id"], "kind": "nudge"})
    return out


class NudgeError(ValueError):
    pass


def _save_profile_ops(business_id: str, ops: list[dict[str, Any]], reason: str) -> None:
    with session_scope() as db:
        biz = db.get(Business, business_id)
        profile = load_profile(db, biz)
        apply_ops(profile, ops, reason)
        save_profile(db, biz, profile, reason)


async def act(business_id: str, ctx: AgentContext, nudge_id: str, action: str, value: Any = None) -> dict[str, Any]:
    with session_scope() as db:
        nd = db.get(Nudge, nudge_id)
        if nd is None or nd.business_id != business_id:
            raise NudgeError("Not found")
        if nd.status != "open":
            return nudge_out(nd)
        cat, payload = nd.category, dict(nd.payload or {})
    status = "done"
    if action == "dismiss":
        status = "dismissed"
    elif action == "mute":
        with session_scope() as db:
            owner = db.get(Owner, db.get(Business, business_id).owner_id)
            owner.settings = {**(owner.settings or {}), "muted_nudges": sorted({*(owner.settings or {}).get("muted_nudges", []), cat})}
        status = "dismissed"
    elif action == "add_reviews":
        reviews = [Review(author=r.get("author") or "Google user", rating=r.get("rating"), text=r["text"], date=r.get("date"))
                   for r in payload.get("reviews", [])]
        await apply_and_publish(business_id, ctx, [{"op": "add_reviews", "reviews": reviews}], "nudge · new reviews", "Google reviews")
    elif action == "confirm_prices":
        _save_profile_ops(business_id, [{"op": "confirm_prices"}], "prices confirmed")
    elif action == "answer_faq":
        answer = str(value or "").strip()
        if len(answer) < 2:
            raise NudgeError("Write a short answer first.")
        await apply_and_publish(business_id, ctx, [{"op": "add_faq", "question": payload["question"], "answer": answer[:500]}],
                                "nudge · new FAQ", "owner answer")
    elif action in ("closed", "special_hours"):
        d = payload["date"]
        op: dict[str, Any] = {"op": "add_hours_exception", "start_date": d, "end_date": d, "closed": action == "closed",
                              "reason": payload.get("festival")}
        if action == "special_hours":
            v = value or {}
            if not (re.fullmatch(r"\d{2}:\d{2}", str(v.get("open", ""))) and re.fullmatch(r"\d{2}:\d{2}", str(v.get("close", "")))):
                raise NudgeError("Pick opening and closing times.")
            op |= {"open": v["open"], "close": v["close"]}
        _save_profile_ops(business_id, [op], f"{payload.get('festival')} hours")
    elif action not in ("open_as_usual", "edit_prices", "replace_photo"):
        raise NudgeError("Unknown action")
    with session_scope() as db:
        nd = db.get(Nudge, nudge_id)
        nd.status = status
        return nudge_out(nd)


def expire_exceptions(business_id: str, today: date | None = None) -> int:
    """Auto-expiring closures: remove exceptions that ended (the banner already stopped showing them)."""
    t = today or now_ist().date()
    with session_scope() as db:
        biz = db.get(Business, business_id)
        profile = load_profile(db, biz)
        cur = profile.hours.exceptions.value or []
        keep = [e for e in cur if not (e.auto_expire and e.end_date < t)]
        if len(keep) == len(cur):
            return 0
        paths.set_field(profile, "hours.exceptions", keep, "owner_edit", 1.0, "auto-expired", True)
        save_profile(db, biz, profile, "closures expired")
        return len(cur) - len(keep)
