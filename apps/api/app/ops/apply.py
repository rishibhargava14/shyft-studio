"""Apply resolved ops to the profile (the source of truth), then rebuild + republish the site."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select

from app.agents.runtime import AgentContext
from app.db import session_scope
from app.models import Publication
from app.profile import paths
from app.schemas.profile import BusinessProfile, FaqItem, HoursException, Offering, PhotoRef, Price, TimeRange
from app.sitegen.editor import rebuild_with

SRC = "owner_edit"


def _set(profile: BusinessProfile, path: str, value: Any, evidence: str) -> str:
    paths.set_field(profile, path, value, SRC, 1.0, evidence, True)
    return path


def apply_ops(profile: BusinessProfile, ops: list[dict[str, Any]], evidence: str = "owner chat") -> list[str]:
    """Mutates `profile`; returns the changed field paths."""
    changed: list[str] = []
    for op in ops:
        k = op["op"]
        if k == "add_offering":
            price = Price(type="exact", amount=op["amount"]) if op.get("amount") else Price()
            if op.get("amount") and op.get("amount_max"):
                price = Price(type="range", min=op["amount"], max=op["amount_max"])
            item = Offering(name=op["name"], description=op.get("description"), price=price, category=op.get("category"),
                            source="answer", photo_ids=[op["photo_asset_id"]] if op.get("photo_asset_id") else [],
                            price_confirmed_at=datetime.now(UTC) if op.get("amount") else None)
            changed.append(_set(profile, "offerings", [*(profile.offerings.value or []), item], evidence))
            if op.get("photo_asset_id"):
                refs = [*(profile.visual.photos.value or []), PhotoRef(asset_id=op["photo_asset_id"], tags=["product"],
                                                                     caption=op["name"])]
                changed.append(_set(profile, "visual.photos", refs, evidence))
        elif k == "update_offering_price":
            items = []
            for o in profile.offerings.value or []:
                if o.id == op["offering_id"]:
                    o = o.model_copy(update={"price": Price(type="exact", amount=op["amount"], unit=o.price.unit),
                                             "price_confirmed_at": datetime.now(UTC)})
                items.append(o)
            changed.append(_set(profile, "offerings", items, evidence))
        elif k == "remove_offering":
            changed.append(_set(profile, "offerings", [o for o in profile.offerings.value or [] if o.id != op["offering_id"]], evidence))
        elif k == "add_hours_exception":
            ex = HoursException(start_date=date.fromisoformat(op["start_date"]), end_date=date.fromisoformat(op["end_date"]),
                                closed=op.get("closed", True), reason=op.get("reason"), auto_expire=True,
                                ranges=[] if op.get("closed", True) else [TimeRange(open=op["open"], close=op["close"])])
            changed.append(_set(profile, "hours.exceptions", [*(profile.hours.exceptions.value or []), ex], evidence))
        elif k == "add_differentiator":
            cur = list(profile.story.differentiators.value or [])
            if op["text"].lower() not in (c.lower() for c in cur):
                changed.append(_set(profile, "story.differentiators", [*cur, op["text"]], evidence))
        elif k == "add_faq":
            changed.append(_set(profile, "faq", [*(profile.faq.value or []),
                                                 FaqItem(question=op["question"], answer=op["answer"], source="answer")], evidence))
        elif k == "set_contact":
            changed.append(_set(profile, f"contact.{op['field']}", op["value"], evidence))
        elif k == "add_reviews":
            changed.append(_set(profile, "proof.reviews", [*(profile.proof.reviews.value or []), *op["reviews"]], evidence))
        elif k == "confirm_prices":
            now = datetime.now(UTC)
            changed.append(_set(profile, "offerings", [o.model_copy(update={"price_confirmed_at": now})
                                                       for o in profile.offerings.value or []], evidence))
    return list(dict.fromkeys(changed))


def republish(business_id: str) -> str | None:
    """If the site is live, make the current version the live one. Returns the slug when republished."""
    with session_scope() as db:
        pub = db.scalar(select(Publication).where(Publication.business_id == business_id))
        if pub is None or pub.published_version is None:
            return None
        from app.models import Business

        pub.published_version = db.get(Business, business_id).current_spec_version
        pub.published_at = datetime.now(UTC)
        return pub.slug


async def apply_and_publish(business_id: str, ctx: AgentContext, ops: list[dict[str, Any]], label: str,
                            evidence: str = "owner chat") -> dict[str, Any]:
    """The owner confirmed: change the profile, rebuild the site (fact-checked, undoable) and put it live."""
    out = await rebuild_with(business_id, ctx, lambda p: apply_ops(p, ops, evidence), label)
    out["slug"] = republish(business_id)
    return out


async def preview_ops(business_id: str, ctx: AgentContext, ops: list[dict[str, Any]]) -> dict[str, Any]:
    out = await rebuild_with(business_id, ctx, lambda p: apply_ops(p, ops), "preview", save=False)
    return out["spec"].model_dump(mode="json")
