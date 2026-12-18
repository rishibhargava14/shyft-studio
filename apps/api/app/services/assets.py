"""Upload pipeline: validate + size-limit, strip EXIF (incl. GPS), web-size variants, dominant colours, quality score."""

from __future__ import annotations

import io
import uuid
from collections import Counter

from fastapi import HTTPException
from PIL import Image, ImageFilter, ImageOps, ImageStat, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Asset
from app.providers.storage import get_storage

IMAGE_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
AUDIO_TYPES = {"audio/webm", "audio/ogg", "audio/mpeg", "audio/mp4", "audio/wav", "audio/x-wav", "audio/aac",
               "audio/m4a", "audio/x-m4a", "video/webm"}
AUDIO_MAGIC = (b"\x1aE\xdf\xa3", b"OggS", b"ID3", b"RIFF", b"\xff\xfb", b"\xff\xf3", b"\xff\xf1")
WIDTHS = (400, 800, 1600)
Image.MAX_IMAGE_PIXELS = 40_000_000  # decompression-bomb guard


def _limit_bytes() -> int:
    return get_settings().max_upload_mb * 1024 * 1024


def hex_color(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb[:3])


def dominant_colors(img: Image.Image, n: int = 5) -> list[str]:
    small = img.convert("RGB").resize((96, 96))
    q = small.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    palette = q.getpalette() or []
    counts = Counter(q.getdata())
    out = []
    for idx, _ in counts.most_common():
        rgb = tuple(palette[idx * 3: idx * 3 + 3])
        if len(rgb) == 3:
            out.append(hex_color(rgb))  # type: ignore[arg-type]
        if len(out) >= n:
            break
    return out


def quality_score(img: Image.Image) -> float:
    """0..1 from resolution, sharpness (edge energy) and exposure."""
    w, h = img.size
    res = min(1.0, (w * h) / (1600 * 1000))
    gray = img.convert("L").resize((min(w, 512), max(1, int(h * min(w, 512) / max(w, 1)))))
    edges = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).mean[0]
    sharp = min(1.0, edges / 25)
    mean = ImageStat.Stat(gray).mean[0]
    exposure = 1 - abs(mean - 128) / 128
    return round(0.45 * res + 0.4 * sharp + 0.15 * exposure, 3)


def _clean_image(raw: bytes) -> tuple[Image.Image, str]:
    try:
        img = Image.open(io.BytesIO(raw))
        fmt = img.format or ""
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(415, "That file doesn't look like a photo. Please upload a JPG, PNG or WEBP.")
    if fmt not in IMAGE_FORMATS:
        raise HTTPException(415, "Please upload a JPG, PNG or WEBP photo.")
    img = ImageOps.exif_transpose(img)  # apply rotation, then drop all metadata (EXIF GPS included)
    if img.mode == "P":
        img = img.convert("RGBA")
    elif img.mode not in ("RGB", "RGBA", "L", "LA"):
        img = img.convert("RGB")
    clean = Image.new(img.mode, img.size)  # fresh image: no info dict, no EXIF, no XMP
    clean.paste(img)
    return clean, fmt


def _encode(img: Image.Image, fmt: str, **kw) -> bytes:
    buf = io.BytesIO()
    if fmt == "JPEG" and img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    img.save(buf, fmt, **kw)
    return buf.getvalue()


def store_image(
    db: Session, business_id: str, raw: bytes, filename: str | None, *, tags: list[str] | None = None,
    is_stock: bool = False, attribution: str | None = None,
) -> Asset:
    if len(raw) > _limit_bytes():
        raise HTTPException(413, f"Photos must be under {get_settings().max_upload_mb} MB.")
    img, fmt = _clean_image(raw)
    storage = get_storage()
    aid = uuid.uuid4().hex[:16]
    base = f"b/{business_id}/img/{aid}"
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    orig_fmt = "PNG" if has_alpha else "JPEG"
    orig_key = f"{base}/original.{'png' if has_alpha else 'jpg'}"
    storage.put(orig_key, _encode(img, orig_fmt, quality=90), IMAGE_FORMATS[orig_fmt])
    variants: dict[str, str] = {}
    for w in WIDTHS:
        if img.width < w and variants:
            continue
        v = img.copy()
        v.thumbnail((w, w * 4))
        key = f"{base}/w{w}.webp"
        storage.put(key, _encode(v, "WEBP", quality=80, method=4), "image/webp")
        variants[str(w)] = key
    asset = Asset(
        id=aid, business_id=business_id, kind="image", original_name=(filename or "photo")[:255],
        storage_key=orig_key, content_type=IMAGE_FORMATS[orig_fmt], variants=variants,
        width=img.width, height=img.height, dominant_colors=dominant_colors(img), tags=tags or [],
        quality_score=quality_score(img), is_stock=is_stock, attribution=attribution,
    )
    db.add(asset)
    db.flush()
    return asset


def store_audio(db: Session, business_id: str, raw: bytes, filename: str | None, content_type: str | None) -> Asset:
    if len(raw) > _limit_bytes():
        raise HTTPException(413, "Voice notes must be under 90 seconds.")
    ctype = (content_type or "").split(";")[0].strip().lower()
    if ctype not in AUDIO_TYPES and not raw[:4].startswith(AUDIO_MAGIC) and raw[4:8] != b"ftyp":
        raise HTTPException(415, "That file doesn't look like a voice note.")
    aid = uuid.uuid4().hex[:16]
    ext = {"audio/ogg": "ogg", "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/wav": "wav"}.get(ctype, "webm")
    key = f"private/{business_id}/audio/{aid}.{ext}"  # never served publicly
    get_storage().put(key, raw, ctype or "audio/webm")
    asset = Asset(id=aid, business_id=business_id, kind="audio", original_name=(filename or "voice")[:255],
                  storage_key=key, content_type=ctype or "audio/webm")
    db.add(asset)
    db.flush()
    return asset


def asset_url(asset: Asset, width: int = 800) -> str:
    storage = get_storage()
    key = asset.variants.get(str(width)) or next(iter(sorted(asset.variants.values())), None) or asset.storage_key
    return storage.url(key)


def asset_srcset(asset: Asset) -> str:
    storage = get_storage()
    return ", ".join(f"{storage.url(k)} {w}w" for w, k in sorted(asset.variants.items(), key=lambda x: int(x[0])))


def asset_out(asset: Asset) -> dict:
    return {
        "id": asset.id, "kind": asset.kind, "tags": asset.tags, "is_stock": asset.is_stock,
        "attribution": asset.attribution, "width": asset.width, "height": asset.height,
        "dominant_colors": asset.dominant_colors, "quality_score": asset.quality_score,
        "url": asset_url(asset) if asset.kind == "image" else None,
        "thumb": asset_url(asset, 400) if asset.kind == "image" else None,
        "extraction": asset.extraction or {}, "transcript": asset.transcript,
        "original_name": asset.original_name,
    }
