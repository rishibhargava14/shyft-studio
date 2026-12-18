"""Field-path helpers. Paths use dots plus `#id` for list items: `offerings#o_12ab.price`."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from pydantic import BaseModel

from app.schemas.profile import BusinessProfile, ProfileField, ProposedField, utcnow


class PathError(KeyError):
    pass


def _child(obj: Any, name: str) -> Any:
    if isinstance(obj, BaseModel):
        if name not in type(obj).model_fields:
            raise PathError(name)
        return getattr(obj, name)
    if isinstance(obj, dict):
        if name not in obj:
            raise PathError(name)
        return obj[name]
    raise PathError(name)


def _find_item(items: Any, item_id: str) -> Any:
    for it in items or []:
        iid = it.get("id") if isinstance(it, dict) else getattr(it, "id", None)
        if iid == item_id:
            return it
    raise PathError(f"#{item_id}")


def resolve(profile: BusinessProfile, path: str) -> tuple[ProfileField | None, Any]:
    """Return (nearest enclosing ProfileField, value at path)."""
    obj: Any = profile
    pf: ProfileField | None = None
    for seg in path.split("."):
        name, _, item_id = seg.partition("#")
        obj = _child(obj, name)
        if isinstance(obj, ProfileField):
            pf = obj
            obj = obj.value
        if item_id:
            obj = _find_item(obj, item_id)
    return pf, obj


def get_value(profile: BusinessProfile, path: str, default: Any = None) -> Any:
    try:
        return resolve(profile, path)[1]
    except PathError:
        return default


def get_field(profile: BusinessProfile, path: str) -> ProfileField:
    obj: Any = profile
    for seg in path.split("."):
        obj = _child(obj, seg)
    if not isinstance(obj, ProfileField):
        raise PathError(f"{path} is not a profile field")
    return obj


def path_exists(profile: BusinessProfile, path: str) -> bool:
    try:
        resolve(profile, path)
        return True
    except PathError:
        return False


def iter_fields(model: BaseModel | None = None, prefix: str = "") -> Iterator[tuple[str, ProfileField]]:
    for name in type(model).model_fields:
        val = getattr(model, name)
        path = f"{prefix}{name}"
        if isinstance(val, ProfileField):
            yield path, val
        elif isinstance(val, BaseModel):
            yield from iter_fields(val, path + ".")


def field_paths() -> list[str]:
    return [p for p, _ in iter_fields(BusinessProfile())]


def set_field(
    profile: BusinessProfile,
    path: str,
    value: Any,
    source: str,
    confidence: float = 1.0,
    evidence: str | None = None,
    confirmed: bool | None = None,
) -> ProfileField:
    """Validate `value` against the field's type and write it in place."""
    parent_path, _, leaf = path.rpartition(".")
    parent: Any = profile
    if parent_path:
        for seg in parent_path.split("."):
            parent = _child(parent, seg)
    current = _child(parent, leaf)
    if not isinstance(current, ProfileField):
        raise PathError(f"{path} is not a profile field")
    field_cls = type(current)
    data = {
        "value": value,
        "confidence": confidence,
        "source": source,
        "evidence": evidence,
        "updated_at": utcnow(),
        "confirmed_by_owner": confirmed if confirmed is not None else source in ("owner_edit",),
    }
    new = field_cls.model_validate(data)
    setattr(parent, leaf, new)
    return new


def append_items(profile: BusinessProfile, path: str, items: list[Any], source: str, confidence: float, evidence=None):
    """Append to a list-valued field, skipping duplicates by name/text."""
    pf = get_field(profile, path)
    existing = list(pf.value or [])

    def key(x: Any) -> str:
        if isinstance(x, BaseModel):
            x = x.model_dump()
        if isinstance(x, dict):
            return str(x.get("name") or x.get("text") or x.get("question") or x.get("asset_id") or x).strip().lower()
        return str(x).strip().lower()

    seen = {key(x) for x in existing}
    for it in items:
        if key(it) not in seen:
            existing.append(it)
            seen.add(key(it))
    keep_conf = max(pf.confidence, confidence) if pf.value else confidence
    return set_field(profile, path, existing, source, keep_conf, evidence or pf.evidence, pf.confirmed_by_owner)


def apply_proposal(profile: BusinessProfile, p: ProposedField) -> None:
    pf = get_field(profile, p.path)
    if pf.confirmed_by_owner and p.source in ("lookup", "photo_extraction", "inferred"):
        return  # never overwrite what the owner confirmed with a guess
    if p.mode == "append" and isinstance(p.value, list):
        append_items(profile, p.path, p.value, p.source, p.confidence, p.evidence)
    elif pf.value in (None, [], "") or p.confidence >= pf.confidence:
        set_field(profile, p.path, p.value, p.source, p.confidence, p.evidence)


def update_item(profile: BusinessProfile, list_path: str, item_id: str, patch: dict[str, Any], source: str) -> None:
    pf = get_field(profile, list_path)
    items = [it.model_copy(deep=True) for it in (pf.value or [])]
    for i, it in enumerate(items):
        if it.id == item_id:
            items[i] = type(it).model_validate({**it.model_dump(), **patch})
            break
    else:
        raise PathError(f"{list_path}#{item_id}")
    set_field(profile, list_path, items, source, 1.0, pf.evidence, True)


def remove_item(profile: BusinessProfile, list_path: str, item_id: str, source: str) -> None:
    pf = get_field(profile, list_path)
    items = [it for it in (pf.value or []) if it.id != item_id]
    set_field(profile, list_path, items, source, pf.confidence, pf.evidence, pf.confirmed_by_owner)


def diff_profiles(old: BusinessProfile, new: BusinessProfile) -> list[dict[str, Any]]:
    old_map = {p: f for p, f in iter_fields(old)}
    out = []
    for path, nf in iter_fields(new):
        of = old_map.get(path)
        ov = of.model_dump(mode="json")["value"] if of else None
        nv = nf.model_dump(mode="json")["value"]
        meta_changed = of is not None and (of.confirmed_by_owner != nf.confirmed_by_owner)
        if ov != nv or meta_changed:
            out.append({"path": path, "old": ov, "new": nv, "source": nf.source})
    return out


def min_confidence(profile: BusinessProfile, paths: list[str]) -> float:
    confs = []
    for p in paths:
        try:
            f = get_field(profile, p)
        except PathError:
            continue
        empty = f.value in (None, "", []) or (isinstance(f.value, BaseModel) and not f.value.model_dump(exclude_defaults=True))
        confs.append(0.0 if empty else f.confidence)
    return min(confs) if confs else 1.0
