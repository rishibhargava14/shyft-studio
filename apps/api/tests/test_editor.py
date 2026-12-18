from __future__ import annotations

import asyncio
from typing import Any

from evals.driver import run_golden

from app.agents import mock_handlers  # noqa: F401  (registers the mock agents)
from app.fixtures import golden
from app.services.jobs import run_pending


def _setup(client, auth, gid: str = "sharmas_bakery") -> tuple[dict[str, str], str]:
    g = golden()[gid]
    h = auth(g["owner_phone"])
    biz_id = run_golden(client, g, h)["business_id"]
    client.post(f"/businesses/{biz_id}/generate", headers=h)
    asyncio.run(run_pending())
    return h, biz_id


def _site(client, h, biz_id) -> dict[str, Any]:
    return client.get(f"/businesses/{biz_id}/site", headers=h).json()


def _sec(spec: dict[str, Any], sid: str) -> dict[str, Any] | None:
    return next((s for s in spec["pages"][0]["sections"] if s["id"] == sid), None)


def _edit(client, h, biz_id, action: str, section_id: str | None = None, value: Any = None, status: int = 200):
    r = client.post(f"/businesses/{biz_id}/site/edit", headers=h,
                    json={"action": action, "section_id": section_id, "value": value})
    assert r.status_code == status, r.text
    return r.json()


def test_hours_edit_updates_everywhere_and_undo_restores(client, auth):
    h, biz = _setup(client, auth)
    before = _site(client, h, biz)
    old_rows = _sec(before["spec"], "hours_location_map")["props"]["hours"]
    old_ld = before["spec"]["seo"]["jsonld"]["openingHoursSpecification"]
    assert before["history"]["can_undo"] is False

    opts = client.get(f"/businesses/{biz}/site/sections/hours_location_map", headers=h).json()
    hours = next(f for f in opts["facts"] if f["path"] == "hours.weekly")
    assert hours["kind"] == "hours"
    every = [{"open": "06:30", "close": "23:00"}]
    week = {d: every for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}
    out = _edit(client, h, biz, "fact", "hours_location_map", {"path": "hours.weekly", "value": week})
    assert out["history"]["can_undo"] is True
    assert "hours_location_map" in out["changed"] and "hero" in out["changed"]

    after = _site(client, h, biz)
    spec = after["spec"]
    assert after["profile_version"] > before["profile_version"]
    assert _sec(spec, "hours_location_map")["props"]["hours"] == [
        {"day": "Mon–Sun", "text": "6:30am–11pm", "days": "mon,tue,wed,thu,fri,sat,sun", "is_today": True}]
    assert "6:30am–11pm" in _sec(spec, "hero")["props"]["status_line"]
    ld = spec["seo"]["jsonld"]["openingHoursSpecification"]
    assert ld != old_ld and all(x["opens"] == "06:30" and x["closes"] == "23:00" for x in ld)
    assert spec["stats"]["fabrications"] == 0

    # undo moves both pointers back: the old hours are everywhere again
    r = client.post(f"/businesses/{biz}/site/undo", headers=h).json()
    assert r["history"]["can_redo"] is True
    back = _site(client, h, biz)
    assert _sec(back["spec"], "hours_location_map")["props"]["hours"] == old_rows
    assert back["spec"]["seo"]["jsonld"]["openingHoursSpecification"] == old_ld
    assert back["profile_version"] == before["profile_version"]
    # redo re-applies
    client.post(f"/businesses/{biz}/site/redo", headers=h)
    assert "6:30am–11pm" in _sec(_site(client, h, biz)["spec"], "hero")["props"]["status_line"]


def test_copy_styles_are_fact_checked_and_keep_owner_words(client, auth):
    h, biz = _setup(client, auth)
    spec = _site(client, h, biz)["spec"]
    about = _sec(spec, "about_story")["props"]["body"]

    _edit(client, h, biz, "copy", "about_story", "shorter")
    short = _sec(_site(client, h, biz)["spec"], "about_story")["props"]["body"]
    assert len(short) < len(about)

    _edit(client, h, biz, "copy", "about_story", "my_words")
    s = _site(client, h, biz)["spec"]
    assert s["stats"]["fabrications"] == 0
    quotes = [q["text"].lower().rstrip(".") for q in _profile_quotes(client, h, biz)]
    assert any(q in _sec(s, "about_story")["props"]["body"].lower() for q in quotes)

    # Hindi for one section only: labels and copy switch, the rest stays English
    _edit(client, h, biz, "copy", "contact_cta", "lang:hi")
    s = _site(client, h, biz)["spec"]
    cta = _sec(s, "contact_cta")
    assert cta["overrides"]["lang"] == "hi"
    assert any("ऀ" <= ch <= "ॿ" for ch in str(cta["props"]))
    assert s["language"] == "en"

    _edit(client, h, biz, "copy", "menu_list", "shorter", status=400)  # facts-only section


def _jpeg() -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (1200, 800), (180, 120, 80)).save(buf, "JPEG")
    return buf.getvalue()


def _profile_quotes(client, h, biz):
    prof = client.get(f"/businesses/{biz}/profile", headers=h).json()["profile"]
    return prof["story"]["owner_quotes"]["value"] or []


def test_layout_move_hide_look_and_photo(client, auth):
    h, biz = _setup(client, auth)
    spec = _site(client, h, biz)["spec"]
    order = [s["id"] for s in spec["pages"][0]["sections"]]
    family = spec["theme"]["family"]

    menu = _sec(spec, "menu_list")
    _edit(client, h, biz, "variant", "menu_list")
    assert _sec(_site(client, h, biz)["spec"], "menu_list")["variant"] != menu["variant"]

    i = order.index("reviews")
    _edit(client, h, biz, "move", "reviews", "up")
    new_order = [s["id"] for s in _site(client, h, biz)["spec"]["pages"][0]["sections"]]
    assert new_order.index("reviews") == i - 1
    _edit(client, h, biz, "move", "footer", "up", status=400)

    _edit(client, h, biz, "hide", "faq")
    s = _site(client, h, biz)["spec"]
    assert _sec(s, "faq")["hidden"] is True
    prof = client.get(f"/businesses/{biz}/profile", headers=h).json()["profile"]
    assert "faq" in prof["site_preferences"]["hidden_sections"]["value"]  # survives a rebuild
    _edit(client, h, biz, "hide", "hero", status=400)

    # try a different look: theme changes, words do not
    hero_before = _sec(s, "hero")["props"]["headline"]
    _edit(client, h, biz, "look")
    s2 = _site(client, h, biz)["spec"]
    assert s2["theme"]["family"] != family
    assert _sec(s2, "hero")["props"]["headline"] == hero_before

    # photo upload + swap + crop
    up = client.post(f"/businesses/{biz}/assets", headers=h, data={"purpose": "editor"},
                     files={"file": ("new.jpg", _jpeg(), "image/jpeg")}).json()["asset"]
    _edit(client, h, biz, "photo", "hero", up["id"])
    opts = client.get(f"/businesses/{biz}/site/sections/hero", headers=h).json()
    assert opts["image"]["current"] == up["id"] and up["id"] in [c["asset_id"] for c in opts["image"]["choices"]]
    choices = [up["id"]]
    _edit(client, h, biz, "crop", "hero", "top")
    img = _sec(_site(client, h, biz)["spec"], "hero")["props"]["image"]
    assert img["asset_id"] == choices[0] and img["position"] == "top"
    # owner choices survive a fact edit that rebuilds every section
    _edit(client, h, biz, "fact", "footer", {"path": "contact.instagram", "value": "sharmasbakery_indore"})
    img = _sec(_site(client, h, biz)["spec"], "hero")["props"]["image"]
    assert img["asset_id"] == choices[0] and img["position"] == "top"

    # versions + restore the first one
    versions = client.get(f"/businesses/{biz}/site/versions", headers=h).json()
    assert len(versions) >= 8
    r = client.post(f"/businesses/{biz}/site/versions/1/restore", headers=h).json()
    restored = _site(client, h, biz)["spec"]
    assert restored["theme"]["family"] == family and [x["id"] for x in restored["pages"][0]["sections"]] == order
    assert r["history"]["can_undo"]


def test_add_missing_section_and_offering_price(client, auth):
    h, biz = _setup(client, auth, "quickfix_plumbing")
    spec = _site(client, h, biz)["spec"]
    opts = client.get(f"/businesses/{biz}/site/sections/hero", headers=h).json()
    present = {s["type"] for s in spec["pages"][0]["sections"]}
    assert all(t not in present for t in opts["addable"])
    _edit(client, h, biz, "add", None, "gallery", status=400)  # no photos to show

    offer_sec = next(s for s in spec["pages"][0]["sections"] if s["type"] in ("price_table", "services_with_booking", "offerings_grid", "menu_list"))
    facts = client.get(f"/businesses/{biz}/site/sections/{offer_sec['id']}", headers=h).json()["facts"]
    offerings = next(f for f in facts if f["path"] == "offerings")["value"]
    first = offerings[0]
    _edit(client, h, biz, "fact", offer_sec["id"],
          {"path": "offerings", "item_id": first["id"], "value": {"price": {"type": "exact", "amount": 349}}})
    s = _site(client, h, biz)["spec"]
    assert "₹349" in str(_sec(s, offer_sec["id"])["props"])
    assert s["stats"]["fabrications"] == 0
    # jsonld offers follow the profile
    assert "349" in str(s["seo"]["jsonld"])


def test_other_owner_cannot_edit(client, auth):
    h, biz = _setup(client, auth)
    other = auth("+919000000099")
    r = client.post(f"/businesses/{biz}/site/edit", headers=other, json={"action": "look"})
    assert r.status_code == 404
