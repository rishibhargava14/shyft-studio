"""Interview question bank + API shapes (§5)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

QuestionFormat = Literal[
    "chips_single", "chips_multi", "this_or_that", "slider", "voice_or_text",
    "photo_request", "list_builder", "confirm_card", "hours_picker",
]


class LocalizedText(BaseModel):
    en: str
    hi: str | None = None

    def get(self, lang: str) -> str:
        return (self.hi if lang == "hi" and self.hi else self.en) or self.en


class OptionDef(BaseModel):
    value: str
    label: LocalizedText
    sets: dict[str, Any] = Field(default_factory=dict)  # extra field writes, e.g. slider deltas


class Condition(BaseModel):
    """depends_on: all listed conditions must hold."""

    path: str
    equals: Any | None = None
    in_: list[Any] | None = Field(default=None, alias="in")
    empty: bool | None = None
    not_equals: Any | None = None
    missing_tag: str | None = None  # for visual.photos: true when no photo carries this tag

    model_config = {"populate_by_name": True}


class QuestionDef(BaseModel):
    id: str
    targets: list[str]
    applies_to: list[str] = Field(default_factory=lambda: ["*"])
    format: QuestionFormat
    importance: int = Field(ge=1, le=5)
    depends_on: list[Condition] = Field(default_factory=list)
    copy_: dict[str, LocalizedText] = Field(alias="copy")  # title, help, slider_left, slider_right
    parser: str
    options: list[OptionDef] = Field(default_factory=list)
    similar_to: list[str] = Field(default_factory=list)
    kind: Literal["fact", "taste", "story", "visual"] = "fact"

    model_config = {"populate_by_name": True}


class OptionOut(BaseModel):
    value: str
    label: str
    preview: dict[str, Any] | None = None  # this_or_that: tagline text or a mini hero spec


class QuestionOut(BaseModel):
    session_id: str
    question_id: str
    format: QuestionFormat
    title: str
    help: str | None = None
    options: list[OptionOut] = Field(default_factory=list)
    slider: dict[str, str] | None = None  # {"left": "...", "right": "...", "value": "0.5"}
    prefill: Any | None = None  # current profile value, so the owner edits rather than retypes
    summary_points: list[str] = Field(default_factory=list)  # confirm_card
    progress_text: str
    questions_asked: int
    remaining_estimate: int
    can_skip: bool = True
    language: Literal["en", "hi"] = "en"
    done: bool = False


class AnswerIn(BaseModel):
    question_id: str
    status: Literal["answered", "skipped", "unsure"] = "answered"
    value: Any | None = None  # depends on format
    asset_id: str | None = None  # voice note or photo
