"""Golden-business fixtures (evals/businesses/*.yaml) back every mock provider in MOCK_MODE."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.config import API_ROOT, REPO_ROOT

GOLDEN_DIR = REPO_ROOT / "evals" / "businesses"
DEFAULTS_FILE = API_ROOT / "app" / "fixture_defaults.yaml"


def norm(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower().replace("'s", "s"))


@lru_cache
def golden() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for p in sorted(Path(GOLDEN_DIR).glob("*.yaml")):
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
        out[data["id"]] = data
    return out


@lru_cache
def defaults() -> dict[str, Any]:
    return yaml.safe_load(DEFAULTS_FILE.read_text(encoding="utf-8"))


def find_by_name(name: str | None, city: str | None = None) -> dict[str, Any] | None:
    n = norm(name)
    if not n:
        return None
    best = None
    for g in golden().values():
        gn = norm(g["places"]["name"])
        if n == gn or (len(n) >= 5 and (n in gn or gn in n)):
            if city and norm(city) and norm(g["places"].get("city")) != norm(city):
                best = best or g
                continue
            return g
    return best


def find_by_url(url: str) -> dict[str, Any] | None:
    u = url.lower()
    for g in golden().values():
        p = g["places"]
        if p.get("google_maps_url") and p["google_maps_url"].lower() in u:
            return g
        if g.get("website", {}).get("url", "").lower() in u and g.get("website"):
            return g
        if norm(p["name"]) in norm(u):
            return g
    return None


def guess_category(text: str) -> str:
    t = (text or "").lower()
    rules = defaults()["category_keywords"]
    for cat, words in rules.items():
        if any(w in t for w in words):
            return cat
    return "other"
