"""Pydantic -> JSON Schema for the frontend. `pnpm gen:types` then converts these to TypeScript."""

from __future__ import annotations

import json
from pathlib import Path

from app.config import REPO_ROOT
from app.schemas.interview import QuestionOut
from app.schemas.profile import BusinessProfile
from app.schemas.sitespec import SiteSpec

OUT = REPO_ROOT / "packages" / "schemas" / "json"
MODELS = {"BusinessProfile": BusinessProfile, "SiteSpec": SiteSpec, "Question": QuestionOut}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, model in MODELS.items():
        schema = model.model_json_schema(mode="serialization")
        schema["title"] = name
        (OUT / f"{name}.json").write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {Path(OUT / name).relative_to(REPO_ROOT)}.json")


if __name__ == "__main__":
    main()
