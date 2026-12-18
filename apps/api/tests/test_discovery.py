from __future__ import annotations

import io

from PIL import Image

from app.config import REPO_ROOT

ASSETS = REPO_ROOT / "evals" / "businesses" / "assets"


def _create(client, h, **body):
    r = client.post("/businesses", headers=h, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _cards(review):
    return {c["path"]: c for g in review["groups"] for c in g["cards"]}


def test_sharmas_bakery_discovery_with_menu_photo(client, auth):
    """Phase 1 acceptance: name + city in mock mode + a menu photo -> pre-filled, source-badged profile."""
    h = auth()
    out = _create(client, h, name="Sharma's Bakery", city="Indore")
    biz_id = out["business"]["id"]
    cards = _cards(out["review"])
    assert cards["contact.phone"]["badge"] == "from Google"
    assert cards["identity.category"]["display"] == "Bakery / Café"
    assert cards["hours.weekly"]["value"]["mon"][0] == {"open": "08:00", "close": "22:00"}
    assert len(cards["proof.reviews"]["value"]) == 3
    assert cards["visual.photos"]["display"][0]["attribution"] == "Photo from Google Maps"

    menu = (ASSETS / "sharmas_bakery" / "menu.jpg").read_bytes()
    r = client.post(f"/businesses/{biz_id}/assets", headers=h, files={"file": ("menu.jpg", menu, "image/jpeg")},
                    data={"purpose": "discovery"})
    assert r.status_code == 200, r.text
    assert r.json()["extraction"]["kind"] == "menu"
    cards = _cards(r.json()["review"])
    offerings = cards["offerings"]
    assert offerings["badge"] == "from your menu photo"
    names = [o["name"] for o in offerings["value"]]
    assert "Pineapple Cake (1 kg)" in names
    photo_cake = next(o for o in offerings["value"] if o["name"].startswith("Custom Photo"))
    assert photo_cake["price"] == {"type": "range", "amount": None, "min": 1100.0, "max": 1600.0,
                                   "currency": "INR", "unit": None}

    # confirm / fix / remove
    r = client.post(f"/businesses/{biz_id}/discovery/confirm", headers=h, json={"path": "contact.phone"})
    c = _cards(r.json())["contact.phone"]
    assert c["confirmed"] and c["confidence"] == 1.0
    r = client.post(f"/businesses/{biz_id}/discovery/fix", headers=h,
                    json={"path": "location.city", "value": "Indore (MP)"})
    c = _cards(r.json())["location.city"]
    assert c["value"] == "Indore (MP)" and c["badge"] == "you edited" and c["confirmed"]
    puff = next(o for o in offerings["value"] if o["name"] == "Veg Puff")
    r = client.post(f"/businesses/{biz_id}/discovery/remove", headers=h, json={"path": "offerings", "item_id": puff["id"]})
    assert "Veg Puff" not in [o["name"] for o in _cards(r.json())["offerings"]["value"]]

    versions = client.get(f"/businesses/{biz_id}/profile/versions", headers=h).json()
    assert len(versions) >= 4 and versions[-1]["diff"][0]["path"] == "offerings"


def test_unknown_business_is_not_invented(client, auth):
    out = _create(client, auth(), name="Raju Tailors", city="Nagpur")
    cards = _cards(out["review"])
    assert set(cards) <= {"identity.name", "identity.category", "location.city"}
    assert "couldn't find you on Google" in " ".join(out["notes"])


def test_website_and_instagram_enrichers(client, auth):
    out = _create(client, auth(), name="Dr. Mehta Dental Clinic", city="Jaipur",
                  link="https://mehtadental.example", instagram="https://instagram.com/mehta.dental")
    cards = _cards(out["review"])
    assert cards["contact.instagram"]["value"] == "@mehta.dental"
    assert cards["contact.email"]["badge"] == "from your website"
    assert "Root canal treatment" in [o["name"] for o in cards["offerings"]["value"]]
    assert "Instagram" in " ".join(out["notes"])


def test_visiting_card_and_exif_gps_stripped(client, auth):
    h = auth()
    biz_id = _create(client, h, name="Dr. Mehta Dental Clinic", city="Jaipur")["business"]["id"]
    img = Image.open(ASSETS / "mehta_dental" / "card.jpg")
    exif = Image.Exif()
    exif[0x8825] = {2: (26.0, 54.0, 0.0), 1: "N"}  # GPSInfo
    exif[0x010F] = "PhoneMaker"
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    assert b"PhoneMaker" in buf.getvalue()
    r = client.post(f"/businesses/{biz_id}/assets", headers=h, files={"file": ("card.jpg", buf.getvalue(), "image/jpeg")})
    asset = r.json()["asset"]
    cards = _cards(r.json()["review"])
    assert cards["contact.email"]["badge"] == "from your visiting card"
    stored = client.get(asset["url"].replace("http://testserver", "")).content
    original = client.get(asset["url"].replace("http://testserver", "").replace("w800.webp", "original.jpg")).content
    assert b"PhoneMaker" not in stored and b"PhoneMaker" not in original
    assert not Image.open(io.BytesIO(original)).getexif()


def test_upload_validation(client, auth):
    h = auth()
    biz_id = _create(client, h, name="Glow Salon", city="Pune")["business"]["id"]
    r = client.post(f"/businesses/{biz_id}/assets", headers=h, files={"file": ("x.jpg", b"not an image", "image/jpeg")})
    assert r.status_code == 415
    r = client.post(f"/businesses/{biz_id}/assets", headers=h,
                    files={"file": ("big.jpg", b"\xff\xd8" + b"0" * (11 * 1024 * 1024), "image/jpeg")})
    assert r.status_code == 413


def test_other_owner_cannot_access(client, auth):
    biz_id = _create(client, auth("9000000001"), name="Glow Salon", city="Pune")["business"]["id"]
    assert client.get(f"/businesses/{biz_id}", headers=auth("9000000002")).status_code == 404
