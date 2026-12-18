"""Publishing & handover (§10): slugs, public URLs, custom domains, share texts, QR code, data export."""

from __future__ import annotations

import io
import re
import unicodedata
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import qrcode
import qrcode.image.svg
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Asset, Business, Lead, ProfileVersion, Publication, SiteSpecVersion
from app.profile.service import load_profile
from app.providers.dns import cname_target, dns_provider
from app.services.assets import asset_out

RESERVED = {"www", "app", "api", "admin", "s", "mail", "static", "dev", "dukaan", "help", "support", "blog", "sites",
            "status", "docs", "login", "assets", "media", "cdn"}
SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,38}[a-z0-9])$")
HOST_RE = re.compile(r"^(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
TWO_LEVEL = ("co.in", "org.in", "net.in", "firm.in", "gen.in", "ind.in", "co.uk", "com.au")


class PublishError(ValueError):
    """Shown to the owner as-is."""


# ---------------- slugs & URLs ----------------


def slugify(text: str) -> str:
    ascii_ = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    ascii_ = ascii_.lower().replace("'", "").replace("&", " and ")
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9]+", "-", ascii_)).strip("-")[:40].strip("-")


def slug_problem(db: Session, slug: str, business_id: str) -> str | None:
    if not SLUG_RE.match(slug):
        return "Use 3–40 letters, numbers or dashes."
    if slug in RESERVED:
        return "That name is reserved. Try another."
    other = db.scalar(select(Publication).where(Publication.slug == slug))
    if other is not None and other.business_id != business_id:
        return "That name is taken. Try another."
    return None


def suggest_slug(db: Session, biz: Business) -> str:
    profile = load_profile(db, biz)
    base = slugify(biz.name or "")
    if len(base) < 3:  # e.g. a name written only in Devanagari
        base = slugify(f"{profile.location.city.value or ''} {biz.category.replace('_', ' ')}") or "my-shop"
    city = slugify(profile.location.city.value or "")
    candidates = [base, f"{base}-{city}" if city and city not in base else None]
    candidates += [f"{base}-{i}" for i in range(2, 50)]
    for c in candidates:
        if c and not slug_problem(db, c[:40].strip("-"), biz.id):
            return c[:40].strip("-")
    return f"{base[:30]}-{biz.id[:6]}"


def site_url(slug: str) -> str:
    """Local: {APP_URL}/s/{slug}. Production: https://{slug}.{BASE_DOMAIN} (served by the Next.js middleware)."""
    s = get_settings()
    host = urlparse(s.app_url).hostname or ""
    # BASE_DOMAIN=path (or empty) = no wildcard DNS available (e.g. *.onrender.com): serve sites at {APP_URL}/s/{slug}
    if host in ("localhost", "127.0.0.1") or s.base_domain.endswith(".localhost") or s.base_domain in ("", "path"):
        return f"{s.app_url.rstrip('/')}/s/{slug}"
    return f"https://{slug}.{s.base_domain}"


def public_url(pub: Publication) -> str:
    if pub.custom_domain and pub.domain_verified:
        return f"https://{pub.custom_domain}"
    return site_url(pub.slug)


def og_url(pub: Publication) -> str:
    return f"{site_url(pub.slug)}/og.png"


# ---------------- publish ----------------


def publish(db: Session, biz: Business, slug: str | None = None) -> Publication:
    if not biz.current_spec_version:
        raise PublishError("Build your website first.")
    pub = db.scalar(select(Publication).where(Publication.business_id == biz.id))
    slug = (slug or "").strip().lower() or (pub.slug if pub else suggest_slug(db, biz))
    if problem := slug_problem(db, slug, biz.id):
        raise PublishError(problem)
    if pub is None:
        pub = Publication(business_id=biz.id, slug=slug)
        db.add(pub)
    pub.slug = slug
    pub.published_version = biz.current_spec_version
    pub.published_at = datetime.now(UTC)
    db.flush()
    return pub


def unpublish(db: Session, biz: Business) -> Publication | None:
    pub = db.scalar(select(Publication).where(Publication.business_id == biz.id))
    if pub is not None:
        pub.published_version = None
    return pub


# ---------------- custom domain ----------------


def normalize_domain(raw: str) -> str:
    d = raw.strip().lower()
    d = re.sub(r"^[a-z]+://", "", d).split("/")[0].split(":")[0].rstrip(".")
    if not HOST_RE.match(d):
        raise PublishError("That doesn't look like a domain. Example: www.sharmabakery.in")
    if d.endswith("." + get_settings().base_domain) or d == get_settings().base_domain:
        raise PublishError("That's already your free address — enter a domain you bought.")
    return d


def is_apex(domain: str) -> bool:
    labels = domain.split(".")
    suffix_len = 2 if any(domain.endswith("." + s) for s in TWO_LEVEL) else 1
    return len(labels) == suffix_len + 1


def set_domain(db: Session, biz: Business, raw: str | None) -> Publication:
    pub = db.scalar(select(Publication).where(Publication.business_id == biz.id))
    if pub is None:
        raise PublishError("Publish your website first, then connect your own domain.")
    if not raw:
        pub.custom_domain, pub.domain_verified, pub.domain_checked_at = None, False, None
        return pub
    domain = normalize_domain(raw)
    if is_apex(domain):  # CNAMEs can't sit on the bare domain at most registrars: serve www, forward the apex
        domain = f"www.{domain}"
    other = db.scalar(select(Publication).where(Publication.custom_domain == domain))
    if other is not None and other.business_id != biz.id:
        raise PublishError("That domain is already connected to another site.")
    if pub.custom_domain != domain:
        pub.custom_domain, pub.domain_verified, pub.domain_checked_at = domain, False, None
    return pub


def dns_records(pub: Publication) -> list[dict[str, str]]:
    if not pub.custom_domain:
        return []
    host = pub.custom_domain
    apex = host.removeprefix("www.") if host.startswith("www.") and is_apex(host.removeprefix("www.")) else None
    sub = host[: -len(apex) - 1] if apex else host.split(".")[0]
    records = [{"type": "CNAME", "name": sub, "value": cname_target(), "note": f"Points {host} to your website"}]
    if apex:
        records.append({"type": "Forwarding", "name": "@", "value": f"https://{host}",
                        "note": f"In your registrar's settings, forward {apex} to https://{host}"})
    return records


async def verify_domain(db: Session, pub: Publication) -> bool:
    if not pub.custom_domain:
        raise PublishError("Add your domain first.")
    try:
        targets = await dns_provider().cname(pub.custom_domain)
    except Exception:  # pragma: no cover - network
        targets = []
    pub.domain_verified = cname_target() in targets
    pub.domain_checked_at = datetime.now(UTC)
    return pub.domain_verified


# ---------------- launch kit ----------------

SEE = {
    "en": {"menu_list": "See our menu and prices", "price_table": "See our prices", "offerings_grid": "See what we offer",
           "services_with_booking": "See our services and book a slot"},
    "hi": {"menu_list": "हमारा मेन्यू और दाम देखें", "price_table": "हमारे दाम देखें", "offerings_grid": "देखें हम क्या देते हैं",
           "services_with_booking": "हमारी सेवाएँ देखें और समय बुक करें"},
}
DO = {
    "en": {"whatsapp": "order on WhatsApp in one tap", "call": "call us in one tap", "booking": "book in a minute",
           "directions": "get directions to us", "form": "send us a message"},
    "hi": {"whatsapp": "एक टैप में WhatsApp पर ऑर्डर करें", "call": "एक टैप में कॉल करें", "booking": "एक मिनट में बुक करें",
           "directions": "हम तक पहुँचने का रास्ता देखें", "form": "हमें मैसेज भेजें"},
}
SCAN = {
    "en": {"menu_list": "Scan to see our menu", "price_table": "Scan to see our prices",
           "services_with_booking": "Scan to see services & book", "offerings_grid": "Scan to see what we offer"},
    "hi": {"menu_list": "मेन्यू देखने के लिए स्कैन करें", "price_table": "दाम देखने के लिए स्कैन करें",
           "services_with_booking": "सेवाएँ देखने और बुक करने के लिए स्कैन करें", "offerings_grid": "स्कैन करके देखें हम क्या देते हैं"},
}


def share_texts(spec: dict[str, Any], url: str, city: str | None) -> dict[str, str]:
    """Ready-to-send texts built from facts only (no LLM, nothing to fact-check)."""
    lang = spec.get("language", "en")
    name = spec["business_name"]
    types = [s["type"] for p in spec["pages"] for s in p["sections"] if not s.get("hidden")]
    offer = next((t for t in types if t in SEE[lang]), None)
    cta = spec["primary_cta"]
    hero = next((s for p in spec["pages"] for s in p["sections"] if s["type"] == "hero"), None)
    kind = (hero or {}).get("props", {}).get("eyebrow") or ""
    if offer == "services_with_booking" and cta["type"] == "booking":
        offer_only = True  # "see our services and book a slot" already says it
    else:
        offer_only = False
    if lang == "hi":
        do = DO[lang][cta["type"]]
        middle = f"{SEE[lang][offer]}:" if offer_only else (f"{SEE[lang][offer]} और {do}:" if offer else f"{do}:")
        lines = [f"नमस्ते! 🙏 {name} अब ऑनलाइन है।", middle, url]
        bio = f"{kind} · {cta['label']} 👇" if kind else f"{cta['label']} 👇"
    else:
        do = DO[lang][cta["type"]]
        middle = f"{SEE[lang][offer]}:" if offer_only else (f"{SEE[lang][offer]}, or {do}:" if offer else f"{do.capitalize()}:")
        lines = [f"Namaste! 🙏 {name} now has a website.", middle, url]
        bio = f"{kind} · {cta['label']} 👇" if kind else f"{cta['label']} 👇"
    bio = f"{bio}\n{url}"
    return {"whatsapp": "\n".join(lines), "instagram_bio": bio[:150],
            "scan_line": SCAN[lang].get(offer or "", "Scan to visit our website" if lang == "en" else "हमारी वेबसाइट देखने के लिए स्कैन करें")}


def qr_svg(url: str) -> bytes:
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=2, box_size=10)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue()


# ---------------- data export ----------------


def export_data(db: Session, biz: Business) -> dict[str, Any]:
    pub = db.scalar(select(Publication).where(Publication.business_id == biz.id))
    spec = db.scalar(select(SiteSpecVersion).where(SiteSpecVersion.business_id == biz.id,
                                                    SiteSpecVersion.version == biz.current_spec_version))
    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "business": {"id": biz.id, "name": biz.name, "category": biz.category},
        "profile": load_profile(db, biz).model_dump(mode="json"),
        "profile_history": [{"version": r.version, "reason": r.reason, "created_at": r.created_at.isoformat(), "diff": r.diff}
                            for r in db.scalars(select(ProfileVersion).where(ProfileVersion.business_id == biz.id)
                                                .order_by(ProfileVersion.version))],
        "website": spec.spec if spec else None,
        "website_versions": [{"version": r.version, "reason": r.reason, "created_at": r.created_at.isoformat()}
                             for r in db.scalars(select(SiteSpecVersion).where(SiteSpecVersion.business_id == biz.id)
                                                 .order_by(SiteSpecVersion.version))],
        "publication": {"slug": pub.slug, "url": public_url(pub), "custom_domain": pub.custom_domain,
                        "published_version": pub.published_version} if pub else None,
        "photos_and_files": [asset_out(a) for a in db.scalars(select(Asset).where(Asset.business_id == biz.id))],
        "leads": [{"id": x.id, "kind": x.kind, "name": x.name, "phone": x.phone, "message": x.message,
                   "created_at": x.created_at.isoformat()} for x in db.scalars(select(Lead).where(Lead.business_id == biz.id))],
    }
