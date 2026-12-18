"""Generate the synthetic demo photos for golden businesses: `python -m evals.make_assets`.

Images are flat placeholder illustrations (menu boards, cards, simple shop fronts) used for uploads in
demos and E2E tests. File names match the `photos:` keys in each golden YAML.
"""

from __future__ import annotations

from pathlib import Path

from app.fixtures import golden
from app.services import imagegen

OUT = Path(__file__).parent / "businesses" / "assets"


def _price(it: dict) -> str:
    p = f"Rs {int(it['price'])}" if it.get("price") is not None else ""
    if it.get("price_max"):
        p += f"-{int(it['price_max'])}"
    return p


def build(force: bool = False) -> list[Path]:
    written = []
    for gid, g in golden().items():
        d = OUT / gid
        d.mkdir(parents=True, exist_ok=True)
        name = g["places"]["name"]
        for fname, ext in (g.get("photos") or {}).items():
            path = d / fname
            if path.exists() and not force:
                continue
            kind = ext["kind"]
            if kind in ("menu", "rate_card"):
                data = imagegen.menu_board(name, [(it["name"], _price(it)) for it in ext.get("items", [])], gid)
            elif kind == "visiting_card":
                data = imagegen.visiting_card(name, ext.get("phone", ""), ext.get("address", ""), ext.get("email"))
            elif kind == "logo":
                initials = "".join(w[0] for w in name.split()[:2]).upper()
                data = imagegen.logo(initials, (180, 70, 40))
            else:
                data = imagegen.scene(kind if kind != "team" else "team", ext.get("caption") or name, gid + fname)
            path.write_bytes(data)
            written.append(path)
    return written


if __name__ == "__main__":
    for p in build(force=True):
        print("wrote", p.relative_to(OUT.parent.parent))
