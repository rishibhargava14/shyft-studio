"""Drives the real API end-to-end for a golden business (used by tests, evals and the seed script)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

ASSETS = Path(__file__).parent / "businesses" / "assets"
# Minimal WebM/EBML header: the mock STT returns the fixture transcript; real STT would need real audio.
FAKE_VOICE = b"\x1aE\xdf\xa3" + b"\x00" * 64


def scripted_value(q: dict[str, Any], script: dict[str, Any], client, base: str, headers, gid: str) -> dict[str, Any]:
    qid = q["question_id"]
    if qid == "confirm":
        return {"question_id": "confirm", "value": "yes"}
    if qid in script:
        v = script[qid]
        if v == "skip":
            return {"question_id": qid, "status": "skipped"}
        if v == "voice":
            r = client.post(f"{base}/assets", headers=headers, files={"file": ("voice.webm", FAKE_VOICE, "audio/webm")},
                            data={"purpose": "interview"})
            r.raise_for_status()
            return {"question_id": qid, "asset_id": r.json()["asset"]["id"]}
        if isinstance(v, str) and v.startswith("photo:"):
            data = (ASSETS / gid / v.split(":", 1)[1]).read_bytes()
            r = client.post(f"{base}/assets", headers=headers, files={"file": (v.split(":", 1)[1], data, "image/jpeg")},
                            data={"purpose": "interview"})
            r.raise_for_status()
            return {"question_id": qid, "asset_id": r.json()["asset"]["id"]}
        if isinstance(v, str) and v.startswith("first:"):
            return {"question_id": qid, "value": [o["value"] for o in q["options"][: int(v.split(":")[1])]]}
        return {"question_id": qid, "value": v}
    if q.get("prefill") not in (None, [], "", {}):
        return {"question_id": qid, "value": q["prefill"]}
    return {"question_id": qid, "status": "skipped"}


def run_golden(client, golden: dict[str, Any], headers: dict[str, str], prefix: str = "") -> dict[str, Any]:
    """Create the business, upload discovery photos, confirm discovery, and complete the interview."""
    gid = golden["id"]
    r = client.post(f"{prefix}/businesses", headers=headers, json=golden["query"])
    r.raise_for_status()
    biz_id = r.json()["business"]["id"]
    base = f"{prefix}/businesses/{biz_id}"
    for fname in golden.get("uploads", []):
        data = (ASSETS / gid / fname).read_bytes()
        client.post(f"{base}/assets", headers=headers, files={"file": (fname, data, "image/jpeg")},
                    data={"purpose": "discovery"}).raise_for_status()
    client.post(f"{base}/discovery/confirm_all", headers=headers, json={"path": "*"}).raise_for_status()
    q = client.post(f"{base}/interview", headers=headers, json={}).json()["question"]
    asked: list[str] = []
    script = golden.get("interview", {})
    for _ in range(40):
        if q["done"]:
            break
        asked.append(q["question_id"])
        body = scripted_value(q, script, client, base, headers, gid)
        r = client.post(f"{base}/interview/answer", headers=headers, json=body)
        r.raise_for_status()
        q = r.json()["question"]
    return {"business_id": biz_id, "asked": asked, "final": q}
