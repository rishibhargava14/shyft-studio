from __future__ import annotations

import asyncio
from typing import Any

import pytest
from evals.driver import run_golden

from app.agents import mock_handlers  # noqa: F401  (registers the mock agents)
from app.fixtures import golden
from app.providers import mock_llm
from app.schemas.profile import Price, TimeRange, WeeklySchedule
from app.schemas.sitespec import SECTION_VARIANTS, Section
from app.services.jobs import run_pending
from app.sitegen.factcheck import check_sections, strip_claims
from app.sitegen.format import hours_rows, inr, price_text, time_text

# ---------------- formatting ----------------


def test_indian_grouping_and_prices():
    assert inr(650) == "₹650"
    assert inr(1100) == "₹1,100"
    assert inr(125000) == "₹1,25,000"
    assert inr(10000000) == "₹1,00,00,000"
    assert price_text(Price(type="range", min=1100, max=1600)) == "₹1,100–₹1,600"
    assert price_text(Price(type="exact", amount=199, unit="per visit")) == "₹199 per visit"
    assert price_text(Price()) is None  # unknown price -> placeholder, never a made-up number


def test_hours_rows_group_consecutive_days():
    r = [TimeRange(open="08:00", close="22:00")]
    w = WeeklySchedule(mon=r, tue=r, wed=r, thu=r, fri=r, sat=[TimeRange(open="08:00", close="22:30")], sun=[])
    rows = hours_rows(w, "en")
    assert [(x["day"], x["text"]) for x in rows] == [("Mon–Fri", "8am–10pm"), ("Sat", "8am–10:30pm"), ("Sun", "Closed")]
    assert hours_rows(w, "hi")[0]["day"] == "सोम–शुक्र"
    assert time_text("00:00") == "12am" and time_text("12:30") == "12:30pm"


def test_strip_claims_removes_whole_sentences():
    t = "We bake every morning. Best bakery in Indore! Order on WhatsApp."
    assert strip_claims(t, ["Best"]) == "We bake every morning. Order on WhatsApp."


# ---------------- end to end ----------------


def _generate(client, h, biz_id: str) -> dict[str, Any]:
    r = client.post(f"/businesses/{biz_id}/generate", headers=h)
    assert r.status_code == 200, r.text
    job_id = r.json()["job_id"]
    asyncio.run(run_pending())
    job = client.get(f"/jobs/{job_id}", headers=h).json()
    assert job["status"] == "done", job
    return {"job": job, **client.get(f"/businesses/{biz_id}/site", headers=h).json()}


def _profile(client, h, biz_id):
    return client.get(f"/businesses/{biz_id}/profile", headers=h).json()["profile"]


@pytest.mark.parametrize("gid", sorted(golden()))
def test_golden_site_generation(client, auth, gid):
    g = golden()[gid]
    h = auth(g["owner_phone"])
    biz_id = run_golden(client, g, h)["business_id"]
    out = _generate(client, h, biz_id)
    spec, job = out["spec"], out["job"]
    stats = spec["stats"]

    # progress events in order, ending with done
    steps = [e["data"].get("step") for e in job["events"] if e["kind"] == "progress"]
    assert steps == ["plan", "copy", "check", "design", "seo", "save"]

    # acceptance criteria (§14 phase 4)
    assert stats["fabrications"] == 0, stats
    assert stats["must_have_coverage"] == 1.0, stats
    if g.get("voice_transcripts"):
        assert stats["quote_reuse_rate"] > 0, stats
    assert stats["contrast_violations"] == []

    sections = spec["pages"][0]["sections"]
    types = [s["type"] for s in sections]
    assert types[0] == "hero" and "footer" in types
    for s in sections:
        assert s["variant"] in SECTION_VARIANTS[s["type"]]
    for extra in g.get("must_haves_extra", []):
        assert extra in types, (extra, types)

    prof = _profile(client, h, biz_id)
    # every rendered price equals the profile
    by_id = {o["id"]: o for o in prof["offerings"]["value"] or []}
    for s in sections:
        items = [i for gr in s["props"].get("groups", []) for i in gr["items"]] + s["props"].get("items", []) \
            + s["props"].get("rows", []) if s["type"] in ("menu_list", "offerings_grid", "price_table", "services_with_booking") else []
        for it in items:
            o = by_id[it["offering_id"]]
            expected = price_text(Price(**o["price"]))
            assert it["price_text"] == expected or (expected is None and "$placeholder" in it["price_text"])

    # the owner's words: hero/about reuse a verbatim quote, credited
    quotes = [q["text"] for q in prof["story"]["owner_quotes"]["value"] or []]
    hero = sections[0]["props"]
    if quotes and hero.get("quote_credit"):
        assert any(q.lower().rstrip(".") in hero["headline"].lower() for q in quotes)

    # provenance + rationale for every section
    assert {r["section_id"] for r in spec["rationale"]} == {s["id"] for s in sections}
    assert all(r["because"] for r in spec["rationale"])
    assert sections[0]["provenance"]["headline"]

    # SEO
    assert g["query"]["name"].split("'")[0] in spec["seo"]["title"]
    assert spec["seo"]["jsonld"]["@context"] == "https://schema.org"
    assert spec["language"] == g.get("site_language", "en")
    text = str(spec).lower()
    assert "lorem" not in text and "ipsum" not in text


def test_jsonld_types_and_facts(client, auth):
    results = {}
    for gid in ("sharmas_bakery", "mehta_dental", "quickfix_plumbing"):
        g = golden()[gid]
        h = auth(g["owner_phone"])
        biz_id = run_golden(client, g, h)["business_id"]
        results[gid] = _generate(client, h, biz_id)["spec"]
    bakery = results["sharmas_bakery"]["seo"]["jsonld"]
    assert bakery["@type"] == "Bakery"
    assert bakery["aggregateRating"] == {"@type": "AggregateRating", "ratingValue": 4.6, "reviewCount": 418}
    assert bakery["address"]["addressLocality"] == "Indore"
    assert any("Saturday" in h["dayOfWeek"] for h in bakery["openingHoursSpecification"])
    assert results["mehta_dental"]["seo"]["jsonld"]["@type"] == "Dentist"
    plumber = results["quickfix_plumbing"]["seo"]["jsonld"]
    assert plumber["@type"] == "Plumber" and plumber["areaServed"]
    # home services: click-to-call above the fold + sticky bar
    secs = results["quickfix_plumbing"]["pages"][0]["sections"]
    assert secs[0]["props"]["cta"]["type"] == "call"
    assert "sticky_call_bar" in [s["type"] for s in secs]


def test_fact_checker_catches_fabrications(client, auth):
    g = golden()["sharmas_bakery"]
    h = auth(g["owner_phone"])
    biz_id = run_golden(client, g, h)["business_id"]
    spec = _generate(client, h, biz_id)["spec"]
    from app.db import session_scope
    from app.models import Business
    from app.profile.service import load_profile
    from app.sitegen.facts import FactSheet

    with session_scope() as db:
        fs = FactSheet(load_profile(db, db.get(Business, biz_id)))
    sections = [Section.model_validate(s) for s in spec["pages"][0]["sections"]]
    assert check_sections(sections, fs) == []
    hero = sections[0]
    hero.props["headline"] = "Indore's best bakery since 1950"
    reviews = next(s for s in sections if s.type == "reviews")
    reviews.props["items"].append({"id": "rv_fake", "author": "Someone", "rating": 5, "text": "Amazing!", "source_label": ""})
    menu = next(s for s in sections if s.type == "menu_list")
    menu.props["groups"][0]["items"][0]["price_text"] = "₹1"
    kinds = sorted({v.kind for v in check_sections(sections, fs)})
    assert kinds == ["claim", "number", "price", "review"]


def test_pipeline_rewrites_then_removes_unsupported_claims(client, auth, monkeypatch):
    """A copywriter that insists on fabricating: the claim is flagged, rewritten once, then removed."""
    original = mock_llm.HANDLERS["copywriter"]

    def fabricating(ctx, meta):
        out = original(ctx, meta)
        if ctx["section"] == "about_story":
            for f in out["fields"]:
                if f["key"] == "body":
                    f["text"] += " We are the most famous bakery in Indore. We have won 3 awards."
        return out

    monkeypatch.setitem(mock_llm.HANDLERS, "copywriter", fabricating)
    g = golden()["sharmas_bakery"]
    h = auth(g["owner_phone"])
    biz_id = run_golden(client, g, h)["business_id"]
    spec = _generate(client, h, biz_id)["spec"]
    stats = spec["stats"]
    assert stats["caught_claims"] >= 2
    assert "about_story" in stats["rewritten_sections"]
    assert stats["removed_claims"]
    assert stats["fabrications"] == 0
    about = next(s for s in spec["pages"][0]["sections"] if s["type"] == "about_story")
    assert "famous" not in about["props"]["body"] and "award" not in about["props"]["body"]
    assert "1987" in about["props"]["body"]  # the true parts stay


def test_placeholders_when_prices_missing(client, auth):
    g = golden()["sharmas_bakery"]
    h = auth(g["owner_phone"])
    biz_id = run_golden(client, g, h)["business_id"]
    prof = _profile(client, h, biz_id)
    o = prof["offerings"]["value"][0]
    r = client.patch(f"/businesses/{biz_id}/profile", headers=h,
                     json={"path": "offerings", "item_id": o["id"], "value": {"price": {"type": "on_request"}}})
    assert r.status_code == 200, r.text
    spec = _generate(client, h, biz_id)["spec"]
    menu = next(s for s in spec["pages"][0]["sections"] if s["type"] == "menu_list")
    item = next(i for gr in menu["props"]["groups"] for i in gr["items"] if i["offering_id"] == o["id"])
    ph = item["price_text"]["$placeholder"]
    assert ph["editor"] == "Add a price" and ph["published"] == "Ask for price"
    assert "offerings.price" in menu["placeholders"]


def test_sse_stream_and_versions(client, auth):
    g = golden()["glow_salon"]
    h = auth(g["owner_phone"])
    biz_id = run_golden(client, g, h)["business_id"]
    job_id = client.post(f"/businesses/{biz_id}/generate", headers=h).json()["job_id"]
    asyncio.run(run_pending())
    token = h["Authorization"].split()[1]
    with client.stream("GET", f"/jobs/{job_id}/events?token={token}") as r:
        body = "".join(r.iter_text())
    assert "event: progress" in body and "Writing in your words" in body and "event: done" in body
    client.post(f"/businesses/{biz_id}/generate", headers=h, json={"family": "bold-local"})
    asyncio.run(run_pending())
    versions = client.get(f"/businesses/{biz_id}/site/versions", headers=h).json()
    assert [v["version"] for v in versions] == [2, 1] and versions[0]["current"]
    spec = client.get(f"/businesses/{biz_id}/site", headers=h).json()["spec"]
    assert spec["theme"]["family"] == "bold-local"
    assert spec["theme"]["alternatives"] and "bold-local" not in spec["theme"]["alternatives"]
    # salon: booking is the main action and the services section takes requests
    services = next(s for s in spec["pages"][0]["sections"] if s["type"] == "services_with_booking")
    assert services["props"]["booking"]["enabled"]
    assert client.get(f"/jobs/{job_id}", headers=auth("9999900000")).status_code == 404
