from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime, timedelta

from app.db import session_scope
from app.models import AnalyticsEvent, Business, Lead
from app.ops import insights as ins
from app.ops import nudges as nudgesvc
from app.profile.service import load_profile
from app.sitegen.live import banner_for
from tests.test_editor import _jpeg, _setup


def _live(client, h, biz):
    client.post(f"/businesses/{biz}/publish", headers=h, json={})
    return client.get(f"/businesses/{biz}/publication", headers=h).json()["slug"]


def _say(client, h, biz, text=None, asset_id=None):
    r = client.post(f"/businesses/{biz}/chat", headers=h, json={"text": text, "asset_id": asset_id})
    assert r.status_code == 200, r.text
    return r.json()["messages"][-1]


def test_chat_photo_new_item_needs_yes_then_goes_live(client, auth):
    h, biz = _setup(client, auth)
    slug = _live(client, h, biz)
    photo = client.post(f"/businesses/{biz}/assets", headers=h, data={"purpose": "chat"},
                        files={"file": ("cake.jpg", _jpeg(), "image/jpeg")}).json()["asset"]["id"]

    reply = _say(client, h, biz, "new item mango cheesecake 250", photo)
    assert reply["direction"] == "out" and "Mango Cheesecake" in reply["text"] and "250" in reply["text"]
    pid, url = reply["meta"]["pending_id"], reply["meta"]["preview_url"]
    assert "YES" in reply["text"]
    live = json.dumps(client.get(f"/public/sites/{slug}").json()["spec"])
    assert "Mango Cheesecake" not in live  # nothing changes before YES

    token = url.split("?t=")[1]
    assert client.get(f"/public/previews/{pid}", params={"t": "bad"}).status_code == 404
    prev = client.get(f"/public/previews/{pid}", params={"t": token}).json()
    assert "Mango Cheesecake" in json.dumps(prev["spec"]) and prev["status"] == "pending"

    done = _say(client, h, biz, "YES")
    assert done["meta"]["status"] == "applied" and slug in done["text"]
    live = client.get(f"/public/sites/{slug}").json()["spec"]
    assert "Mango Cheesecake" in json.dumps(live)
    with session_scope() as db:
        p = load_profile(db, db.get(Business, biz))
        item = next(o for o in p.offerings.value if o.name == "Mango Cheesecake")
        assert item.price.amount == 250 and item.photo_ids == [photo]
    assert _say(client, h, biz, "yes")["text"].startswith("There's nothing waiting")
    chat = client.get(f"/businesses/{biz}/chat", headers=h).json()
    assert chat["pending"] is None and len(chat["messages"]) >= 6


def test_chat_closure_banner_and_auto_expiry(client, auth):
    h, biz = _setup(client, auth)
    slug = _live(client, h, biz)
    reply = _say(client, h, biz, "closed Monday for Diwali")
    assert "Diwali" in reply["text"] and reply["meta"]["pending_id"]
    _say(client, h, biz, "haan")
    banner = client.get(f"/public/sites/{slug}").json()["spec"]["banner"]
    assert banner and "Diwali" in banner["text"] and banner["tone"] in ("closed", "info")

    with session_scope() as db:
        ex = load_profile(db, db.get(Business, biz)).hours.exceptions.value
    monday = ex[0].start_date
    assert monday.weekday() == 0 and ex[0].closed and ex[0].auto_expire
    assert banner_for(ex, "en", monday)["tone"] == "closed"
    assert banner_for(ex, "en", monday + timedelta(days=1)) is None  # expired: never shown
    assert nudgesvc.expire_exceptions(biz, today=monday) == 0
    assert nudgesvc.expire_exceptions(biz, today=monday + timedelta(days=1)) == 1
    with session_scope() as db:
        assert load_profile(db, db.get(Business, biz)).hours.exceptions.value == []


def test_chat_clarifies_rejects_and_ignores_unsupported_claims(client, auth):
    h, biz = _setup(client, auth)
    _live(client, h, biz)
    hello = _say(client, h, biz, "hi")
    assert "closed Monday" in hello["text"] or "update" in hello["text"].lower()
    vague = _say(client, h, biz, "change the price")
    assert vague["meta"].get("options") and "pending_id" not in vague["meta"]
    first = _say(client, h, biz, "closed tomorrow")
    second = _say(client, h, biz, "rusk ka daam ab 140")  # Hinglish
    assert "140" in second["text"] and "Rusk" in second["text"]
    assert first["meta"]["pending_id"] != second["meta"]["pending_id"]  # the newer change supersedes
    assert _say(client, h, biz, "no")["meta"]["status"] == "rejected"
    assert _say(client, h, biz, "yes")["text"].startswith("There's nothing waiting")


def test_leads_spam_booking_and_chat_commands(client, auth):
    h, biz = _setup(client, auth, "glow_salon")
    slug = _live(client, h, biz)
    ok = client.post(f"/public/sites/{slug}/leads", json={"kind": "contact", "name": "Riya", "phone": "+91 98765 11111",
                                                          "message": "Do you do bridal makeup?"})
    assert ok.status_code == 200
    spam = client.post(f"/public/sites/{slug}/leads", json={"name": "SEO", "phone": "9876500000",
                                                           "message": "cheap seo services http://a.io http://b.io"})
    assert spam.status_code == 200
    honey = client.post(f"/public/sites/{slug}/leads", json={"name": "Bot", "phone": "9876500001", "website": "x"})
    assert honey.status_code == 200
    leads = client.get(f"/businesses/{biz}/leads", headers=h).json()
    assert [x["name"] for x in leads] == ["Riya"] and leads[0]["code"] == 1

    msgs = client.get(f"/businesses/{biz}/chat", headers=h).json()["messages"]
    assert "Riya" in msgs[-1]["text"] and "DONE 1" in msgs[-1]["text"]
    assert "#1" in _say(client, h, biz, "done 1")["text"]
    assert client.get(f"/businesses/{biz}/leads", headers=h).json()[0]["status"] == "done"

    days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    out = client.post(f"/businesses/{biz}/slots", headers=h,
                      json={"service": "Haircut", "days": days, "times": ["11:00", "16:00"], "weeks": 1}).json()
    assert out["created"] >= 10
    slots = client.get(f"/public/sites/{slug}/slots").json()
    sid = slots[0]["id"]
    assert slots[0]["service"] == "Haircut" and "Haircut" in slots[0]["label"]
    book = {"kind": "booking", "name": "Asha", "phone": "9876522222", "slot_id": sid}
    assert client.post(f"/public/sites/{slug}/leads", json=book).status_code == 200
    assert sid not in [s["id"] for s in client.get(f"/public/sites/{slug}/slots").json()]  # held
    assert client.post(f"/public/sites/{slug}/leads", json={**book, "name": "Late"}).status_code == 400
    assert "YES 2" in client.get(f"/businesses/{biz}/chat", headers=h).json()["messages"][-1]["text"]
    assert "declined" in _say(client, h, biz, "NO 2")["text"]
    assert sid in [s["id"] for s in client.get(f"/public/sites/{slug}/slots").json()]  # free again
    r = client.patch(f"/businesses/{biz}/leads/{leads[0]['id']}", headers=h, json={"status": "bogus"})
    assert r.status_code == 400


def test_nudges_rate_limit_actions_and_mute(client, auth):
    h, biz = _setup(client, auth)
    _live(client, h, biz)
    now = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)
    made = asyncio.run(nudgesvc.run_nudges(biz, now=now))
    cats = [n["category"] for n in made]
    assert cats == ["festival", "reviews"]  # Christmas within 10 days + 2 new Google reviews; max 2 a week
    assert asyncio.run(nudgesvc.run_nudges(biz, now=now)) == []
    chat = client.get(f"/businesses/{biz}/chat", headers=h).json()["messages"]
    assert sum(1 for m in chat if (m["meta"] or {}).get("kind") == "nudge") == 2

    listed = {n["category"]: n for n in client.get(f"/businesses/{biz}/nudges", headers=h).json()}
    rv = client.post(f"/businesses/{biz}/nudges/{listed['reviews']['id']}", headers=h, json={"action": "add_reviews"})
    assert rv.json()["status"] == "done"
    site = client.get(f"/businesses/{biz}/site", headers=h).json()["spec"]
    assert "Best rusk in Palasia" in json.dumps(site)
    fest = client.post(f"/businesses/{biz}/nudges/{listed['festival']['id']}", headers=h,
                       json={"action": "special_hours", "value": {"open": "10:00", "close": "14:00"}}).json()
    assert fest["status"] == "done"
    with session_scope() as db:
        ex = load_profile(db, db.get(Business, biz)).hours.exceptions.value
    assert ex[0].start_date == date(2026, 12, 25) and not ex[0].closed and ex[0].ranges[0].open == "10:00"

    later = now + timedelta(days=100)  # prices now stale; festival handled; reviews known
    nxt = asyncio.run(nudgesvc.run_nudges(biz, now=later, deliver=False))
    assert "prices" in [n["category"] for n in nxt]
    p = next(n for n in nxt if n["category"] == "prices")
    client.post(f"/businesses/{biz}/nudges/{p['id']}", headers=h, json={"action": "mute"})
    owner = client.get("/settings", headers=h).json()
    assert "prices" in json.dumps(owner)
    assert all(n["category"] != "prices" for n in asyncio.run(
        nudgesvc.run_nudges(biz, now=later + timedelta(days=200), deliver=False)))


def test_faq_nudge_from_repeated_questions(client, auth):
    h, biz = _setup(client, auth, "glow_salon")
    slug = _live(client, h, biz)
    for i, q in enumerate(["Is there parking?", "where do I park the car, any parking", "parking available?"]):
        client.post(f"/public/sites/{slug}/leads", json={"name": f"C{i}", "phone": f"98765333{i:02d}", "message": q})
    with session_scope() as db:
        assert db.query(Lead).count() == 3
    rule = asyncio.run(nudgesvc.rule_faq(profile=_profile(biz), business_id=biz, now=datetime.now(UTC)))
    assert rule and rule.payload["question"] == "Is there parking nearby?" and "3 people" in rule.title


def _profile(biz):
    with session_scope() as db:
        return load_profile(db, db.get(Business, biz))


def test_insights_and_weekly_digest(client, auth):
    h, biz = _setup(client, auth)
    slug = _live(client, h, biz)
    today = date(2026, 12, 21)  # Monday → digest covers Mon 14 – Sun 20 Dec
    with session_scope() as db:
        for d, kind, target in [(14, "page_view", None), (14, "page_view", None), (15, "cta", "whatsapp"),
                                (16, "cta", "call"), (16, "section_view", "menu_list"), (20, "page_view", None),
                                (22, "page_view", None)]:
            db.add(AnalyticsEvent(business_id=biz, type=kind, target=target,
                                  created_at=datetime(2026, 12, d, 6, 0, tzinfo=UTC)))
    data = asyncio.run(ins.make_digest(biz, today=today))
    assert data["start"] == "2026-12-14" and data["end"] == "2026-12-20"
    assert data["visits"] == 3 and data["taps"] == 2 and data["cta"] == {"call": 1, "whatsapp": 1}
    assert data["top_sections"][0]["id"] == "menu_list" and data["suggestion"]
    assert asyncio.run(ins.make_digest(biz, today=today)) == data  # once per week
    msg = client.get(f"/businesses/{biz}/chat", headers=h).json()["messages"][-1]
    assert "3 visits" in msg["text"] and "your menu" in msg["text"]

    r = client.post(f"/public/sites/{slug}/events", json={"type": "section_view", "target": "faq"})
    assert r.status_code in (200, 204)
    out = client.get(f"/businesses/{biz}/insights", headers=h).json()
    assert len(out["daily"]) == 28 and out["digests"][0]["visits"] == 3 and "previous" in out


def test_top_up_slots_keeps_booking_demo_bookable(client):
    """A published booking site always has upcoming slots; sites without booking get none."""
    from app.db import session_scope
    from app.models import Business, SiteSpecVersion
    from app.ops.leads import booking_services, open_slots, top_up_slots
    from sqlalchemy import select

    spec = {"pages": [{"sections": [{"type": "services_with_booking", "props": {
        "booking": {"enabled": True}, "items": [{"name": "Haircut"}, {"name": "Facial"}]}}]}]}
    assert booking_services(spec) == ["Haircut", "Facial"]
    assert booking_services({"pages": [{"sections": [{"type": "hero", "props": {}}]}]}) == []
