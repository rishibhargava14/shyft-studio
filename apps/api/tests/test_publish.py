from __future__ import annotations

from app.services.publishing import is_apex, normalize_domain, slugify
from tests.test_editor import _edit, _setup


def test_slugify_and_domains():
    assert slugify("Sharma's Bakery") == "sharmas-bakery"
    assert slugify("Chai Adda Café") == "chai-adda-cafe"
    assert slugify("चाय अड्डा") == ""
    assert normalize_domain("https://WWW.SharmaBakery.in/menu") == "www.sharmabakery.in"
    assert is_apex("sharmabakery.in") and is_apex("sharma.co.in") and not is_apex("shop.sharma.co.in")


def test_publish_flow_public_read_and_share_texts(client, auth):
    h, biz = _setup(client, auth)
    pub = client.get(f"/businesses/{biz}/publication", headers=h).json()
    assert pub["published"] is False and pub["suggested_slug"] == "sharmas-bakery"
    assert client.get("/public/sites/sharmas-bakery").status_code == 404

    assert client.get(f"/businesses/{biz}/slug-check", params={"slug": "api"}, headers=h).json()["ok"] is False
    assert client.get(f"/businesses/{biz}/slug-check", params={"slug": "x!"}, headers=h).json()["ok"] is False
    out = client.post(f"/businesses/{biz}/publish", headers=h, json={}).json()
    assert out["published"] and out["slug"] == "sharmas-bakery"
    assert out["url"].endswith("/s/sharmas-bakery") and out["has_changes"] is False
    share = out["share"]
    assert "Sharma's Bakery" in share["whatsapp"] and out["url"] in share["whatsapp"]
    assert "menu" in share["whatsapp"].lower() and "WhatsApp" in share["whatsapp"]
    assert len(share["instagram_bio"]) <= 150 and out["url"] in share["instagram_bio"]
    assert share["scan_line"] == "Scan to see our menu"

    site = client.get("/public/sites/sharmas-bakery").json()
    assert site["version"] == out["published_version"]
    assert site["spec"]["seo"]["canonical"] == out["url"]
    assert site["spec"]["seo"]["og_image"].endswith("/s/sharmas-bakery/og.png")
    assert site["spec"]["pages"][0]["sections"][0]["props"]["status_line"]  # live facts resolved

    qr = client.get("/public/sites/sharmas-bakery/qr.svg")
    assert qr.status_code == 200 and qr.headers["content-type"].startswith("image/svg") and b"<svg" in qr.content

    # an edit doesn't change the live site until it is published again
    _edit(client, h, biz, "variant", "menu_list")
    pub = client.get(f"/businesses/{biz}/publication", headers=h).json()
    assert pub["has_changes"] is True
    assert client.get("/public/sites/sharmas-bakery").json()["version"] == out["published_version"]
    again = client.post(f"/businesses/{biz}/publish", headers=h, json={}).json()
    assert again["has_changes"] is False and again["published_version"] > out["published_version"]

    # a second business can't take the slug
    h2, biz2 = _setup(client, auth, "chai_adda")
    r = client.post(f"/businesses/{biz2}/publish", headers=h2, json={"slug": "sharmas-bakery"})
    assert r.status_code == 400 and "taken" in r.json()["detail"]
    assert client.post(f"/businesses/{biz2}/publish", headers=h2, json={}).json()["slug"] == "chai-adda-cafe"
    chai = client.get(f"/businesses/{biz2}/publication", headers=h2).json()["share"]
    assert "ऑनलाइन" in chai["whatsapp"]  # Hindi site, Hindi texts

    client.post(f"/businesses/{biz}/unpublish", headers=h)
    assert client.get("/public/sites/sharmas-bakery").status_code == 404


def test_custom_domain_flow(client, auth):
    h, biz = _setup(client, auth)
    r = client.put(f"/businesses/{biz}/domain", headers=h, json={"domain": "sharmabakery.in"})
    assert r.status_code == 400  # publish first
    client.post(f"/businesses/{biz}/publish", headers=h, json={})
    assert client.put(f"/businesses/{biz}/domain", headers=h, json={"domain": "not a domain"}).status_code == 400

    pub = client.put(f"/businesses/{biz}/domain", headers=h, json={"domain": "sharmabakery.in"}).json()
    assert pub["custom_domain"] == "www.sharmabakery.in" and pub["domain_verified"] is False
    kinds = [(x["type"], x["name"]) for x in pub["dns_records"]]
    assert ("CNAME", "www") in kinds and ("Forwarding", "@") in kinds
    assert pub["dns_records"][0]["value"] == pub["cname_target"]
    assert client.get("/public/domains/www.sharmabakery.in").status_code == 404  # not verified yet

    pub = client.post(f"/businesses/{biz}/domain/verify", headers=h).json()
    assert pub["domain_verified"] is True and pub["url"] == "https://www.sharmabakery.in"
    assert client.get("/public/domains/www.sharmabakery.in").json() == {"slug": "sharmas-bakery"}

    # MOCK_MODE treats hosts containing "notset" as not pointing at us
    client.put(f"/businesses/{biz}/domain", headers=h, json={"domain": "menu.notset-bakery.in"})
    pub = client.post(f"/businesses/{biz}/domain/verify", headers=h).json()
    assert pub["domain_verified"] is False and pub["dns_records"][0]["name"] == "menu"


def test_data_export(client, auth):
    h, biz = _setup(client, auth)
    r = client.get(f"/businesses/{biz}/export/data", headers=h)
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    data = r.json()
    assert data["profile"]["identity"]["name"]["value"] == "Sharma's Bakery"
    assert data["website"]["business_name"] == "Sharma's Bakery"
    assert data["profile_history"] and data["photos_and_files"]
    other = auth("+919000000098")
    assert client.get(f"/businesses/{biz}/export/data", headers=other).status_code == 404


def test_analytics_beacon(client, auth):
    from sqlalchemy import select

    from app.db import session_scope
    from app.models import AnalyticsEvent

    h, biz = _setup(client, auth)
    assert client.post("/public/sites/sharmas-bakery/events", content=b'{"type":"page_view"}').status_code == 204
    client.post(f"/businesses/{biz}/publish", headers=h, json={})
    for body in (b'{"type":"page_view","path":"/"}', b'{"type":"cta","target":"whatsapp"}', b'{"type":"evil"}', b"not json"):
        assert client.post("/public/sites/sharmas-bakery/events", content=body,
                           headers={"Content-Type": "text/plain"}).status_code == 204
    with session_scope() as db:
        rows = [(e.type, e.target) for e in db.scalars(select(AnalyticsEvent).order_by(AnalyticsEvent.id))]
    assert rows == [("page_view", None), ("cta", "whatsapp")]
