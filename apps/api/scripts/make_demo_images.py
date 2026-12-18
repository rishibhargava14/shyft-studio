"""Builds the site-kit demo images (apps/web/public/demo) from the golden eval photos. Run: node scripts/py.mjs scripts/make_demo_images.py"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "evals" / "businesses" / "assets" / "sharmas_bakery"
OUT = ROOT / "apps" / "web" / "public" / "demo"
WIDTHS = (480, 960, 1600)


def texture() -> Image.Image:
    im = Image.new("RGB", (1600, 1067), (236, 224, 207))
    d = ImageDraw.Draw(im)
    for i in range(0, 1600, 40):
        d.line([(i, 0), (i - 500, 1067)], fill=(222, 205, 182), width=14)
    return im.filter(ImageFilter.GaussianBlur(6))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    images = {
        "storefront": Image.open(SRC / "storefront.jpg"),
        "cake": Image.open(SRC / "cake.jpg"),
        "texture": texture(),
    }
    for name, im in images.items():
        im = im.convert("RGB")
        for w in WIDTHS:
            h = round(im.height * w / im.width)
            im.resize((w, h), Image.LANCZOS).save(OUT / f"{name}-{w}.webp", "WEBP", quality=72, method=6)
        print(name, im.size)


if __name__ == "__main__":
    main()
