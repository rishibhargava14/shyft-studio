"""Deterministic image generation for mock providers and golden-business assets.

These are clearly synthetic placeholders (flat illustrations with text), used only in MOCK_MODE and demos.
We never AI-generate images of an owner's products, premises or people (§6.3).
"""

from __future__ import annotations

import hashlib
import io
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont


def _font(size: int) -> ImageFont.ImageFont:
    for name in ("arial.ttf", "DejaVuSans.ttf", "Helvetica.ttc"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _rng(seed: str) -> random.Random:
    return random.Random(int(hashlib.sha256(seed.encode()).hexdigest()[:12], 16))


def _jpeg(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=86)
    return buf.getvalue()


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def menu_board(title: str, items: list[tuple[str, str]], seed: str = "") -> bytes:
    w, h = 1000, 260 + 70 * max(len(items), 3)
    img = Image.new("RGB", (w, h), (34, 40, 36))
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, w - 20, h - 20], outline=(222, 200, 150), width=6)
    d.text((60, 60), title.upper(), font=_font(56), fill=(250, 236, 200))
    d.text((60, 130), "MENU", font=_font(32), fill=(222, 200, 150))
    y = 200
    for name, price in items:
        d.text((60, y), name, font=_font(36), fill=(245, 245, 240))
        d.text((w - 300, y), price, font=_font(36), fill=(250, 210, 120))
        y += 70
    return _jpeg(img)


def visiting_card(name: str, phone: str, address: str, email: str | None = None) -> bytes:
    img = Image.new("RGB", (1050, 600), (250, 248, 242))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 24, 600], fill=(180, 60, 40))
    d.text((70, 80), name, font=_font(60), fill=(40, 30, 28))
    d.text((70, 250), f"Call: {phone}", font=_font(38), fill=(60, 60, 60))
    if email:
        d.text((70, 320), email, font=_font(34), fill=(60, 60, 60))
    d.text((70, 420), address[:48], font=_font(30), fill=(90, 90, 90))
    return _jpeg(img)


def scene(kind: str, label: str, seed: str, size: tuple[int, int] = (1600, 1067)) -> bytes:
    """Flat illustration for storefront/product/interior/team/texture placeholders."""
    r = _rng(seed + kind)
    w, h = size
    base = (r.randint(150, 230), r.randint(110, 200), r.randint(90, 180))
    img = Image.new("RGB", size, base)
    d = ImageDraw.Draw(img)
    if kind == "storefront":
        d.rectangle([0, int(h * 0.75), w, h], fill=(90, 90, 96))
        d.rectangle([int(w * 0.1), int(h * 0.12), int(w * 0.9), int(h * 0.75)], fill=(240, 232, 214))
        awning = (r.randint(140, 210), r.randint(40, 80), r.randint(40, 70))
        for i in range(10):
            x0 = int(w * 0.1 + i * w * 0.08)
            d.rectangle([x0, int(h * 0.12), x0 + int(w * 0.04), int(h * 0.24)], fill=awning)
        d.rectangle([int(w * 0.18), int(h * 0.32), int(w * 0.48), int(h * 0.72)], fill=(120, 160, 180))
        d.rectangle([int(w * 0.56), int(h * 0.32), int(w * 0.82), int(h * 0.75)], fill=(110, 70, 50))
        d.text((int(w * 0.14), int(h * 0.03)), label, font=_font(int(h * 0.07)), fill=(255, 255, 255))
    elif kind == "product":
        d.ellipse([int(w * 0.22), int(h * 0.62), int(w * 0.78), int(h * 0.9)], fill=(235, 235, 235))
        c = (r.randint(170, 240), r.randint(90, 170), r.randint(60, 140))
        d.ellipse([int(w * 0.3), int(h * 0.25), int(w * 0.7), int(h * 0.8)], fill=c)
        d.ellipse([int(w * 0.36), int(h * 0.3), int(w * 0.64), int(h * 0.5)], fill=tuple(min(255, x + 40) for x in c))
        d.text((int(w * 0.05), int(h * 0.05)), label, font=_font(int(h * 0.06)), fill=(255, 255, 255))
    elif kind in ("interior", "team"):
        for _ in range(14):
            x, y = r.randint(0, w), r.randint(0, h)
            rr = r.randint(60, 260)
            col = (r.randint(90, 240), r.randint(90, 240), r.randint(90, 240))
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col)
        img = img.filter(ImageFilter.GaussianBlur(18))
        d = ImageDraw.Draw(img)
        d.text((int(w * 0.05), int(h * 0.85)), label, font=_font(int(h * 0.05)), fill=(255, 255, 255))
    else:  # texture / stock
        for i in range(0, w + h, 40):
            col = tuple(max(0, min(255, b + r.randint(-18, 18))) for b in base)
            d.line([(i, 0), (i - h, h)], fill=col, width=30)
        img = img.filter(ImageFilter.GaussianBlur(6))
    return _jpeg(img)


def logo(initials: str, color: tuple[int, int, int]) -> bytes:
    img = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([20, 20, 580, 580], fill=color + (255,))
    f = _font(240)
    bbox = d.textbbox((0, 0), initials, font=f)
    d.text(((600 - (bbox[2] - bbox[0])) / 2, (600 - (bbox[3] - bbox[1])) / 2 - 30), initials, font=f, fill="white")
    return _png(img)
