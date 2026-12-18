"""Category blueprints (§6.1)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

DIR = Path(__file__).parent


class Blueprint(BaseModel):
    category: str
    label: dict[str, str]
    schema_type: str
    noun: dict[str, str]
    required_fields: list[str]
    recommended_pages: list[dict[str, str]]
    default_cta: str
    must_have_sections: list[str]
    offerings_section: str
    call_above_fold: bool = False
    theme_bias: dict[str, float] = Field(default_factory=dict)
    order_by_goal: dict[str, list[str]]
    differentiator_options: list[dict[str, str]] = Field(default_factory=list)
    audience_options: list[dict[str, str]] = Field(default_factory=list)

    def order_for(self, goal: str | None) -> list[str]:
        return list(self.order_by_goal.get(goal or "default") or self.order_by_goal["default"])


@lru_cache
def blueprints() -> dict[str, Blueprint]:
    out = {}
    for p in sorted(DIR.glob("*.yaml")):
        data: dict[str, Any] = yaml.safe_load(p.read_text(encoding="utf-8"))
        out[data["category"]] = Blueprint.model_validate(data)
    return out


def blueprint_for(category: str | None) -> Blueprint:
    return blueprints().get(category or "other") or blueprints()["other"]
