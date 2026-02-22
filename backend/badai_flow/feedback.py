"""Append-only JSONL event stream for feedback and run records.

Design: Every write is an append. Never rewrite existing lines.
- type="run": pipeline completion record (machine metrics)
- type="feedback": human rating event (references a run_id)

Read-time merge: load_feedback() joins run + feedback by run_id.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
FEEDBACK_DIR = PROJECT_ROOT / "feedback"
FEEDBACK_PATH = FEEDBACK_DIR / "feedback.jsonl"

# ── Reason tags for human feedback ──
REASON_TAGS = [
    "too_small_text",
    "too_crowded",
    "too_empty",
    "bad_hierarchy",
    "bad_alignment",
    "color_not_harmonious",
    "no_focus",
    "good_balance",
    "good_readability",
    "good_visual_impact",
]


def _append_event(event: dict) -> None:
    """Append a single JSON line to feedback.jsonl."""
    FEEDBACK_DIR.mkdir(parents=True, exist_ok=True)
    with open(FEEDBACK_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def append_run_event(
    *,
    series: str,
    iteration: int,
    quality_score: int,
    quality_grade: str,
    score_breakdown: list[dict],
    template_ids: list[str],
    slide_count: int,
    ai_images_count: int,
    config_path: str,
    prompt_versions: dict[str, str] | None = None,
    llm_score: int | None = None,
    llm_dimensions: dict | None = None,
    llm_critique: list[str] | None = None,
) -> str:
    """Append a type='run' event. Returns the generated run_id."""
    run_id = str(uuid.uuid4())[:8]
    event = {
        "type": "run",
        "run_id": run_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "series": series,
        "iteration": iteration,
        "quality_score": quality_score,
        "quality_grade": quality_grade,
        "score_breakdown": score_breakdown,
        "template_ids": template_ids,
        "slide_count": slide_count,
        "ai_images_count": ai_images_count,
        "config_path": config_path,
        "prompt_versions": prompt_versions or {},
    }
    if llm_score is not None:
        event["llm_score"] = llm_score
    if llm_dimensions is not None:
        event["llm_dimensions"] = llm_dimensions
    if llm_critique is not None:
        event["llm_critique"] = llm_critique
    _append_event(event)
    return run_id


def append_feedback_event(
    run_id: str,
    rating: int,
    tags: list[str] | None = None,
    note: str = "",
) -> None:
    """Append a type='feedback' event referencing a run_id."""
    event = {
        "type": "feedback",
        "run_id": run_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "human_rating": rating,
        "human_tags": tags or [],
        "human_note": note,
    }
    _append_event(event)


def load_feedback(rated_only: bool = False) -> list[dict]:
    """Read all events, merge run+feedback by run_id.

    Returns list of merged records. Each record has all run fields
    plus human_rating/human_tags/human_note from the latest feedback event.
    """
    if not FEEDBACK_PATH.exists():
        return []

    runs: dict[str, dict] = {}
    feedbacks: dict[str, dict] = {}

    for line in FEEDBACK_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue

        etype = event.get("type")
        rid = event.get("run_id")
        if not rid:
            continue

        if etype == "run":
            runs[rid] = event
        elif etype == "feedback":
            # Keep latest feedback per run_id
            feedbacks[rid] = event

    # Merge
    results = []
    for rid, run in runs.items():
        merged = {**run}
        fb = feedbacks.get(rid)
        if fb:
            merged["human_rating"] = fb.get("human_rating")
            merged["human_tags"] = fb.get("human_tags", [])
            merged["human_note"] = fb.get("human_note", "")
        else:
            merged["human_rating"] = None
            merged["human_tags"] = []
            merged["human_note"] = ""
        results.append(merged)

    if rated_only:
        results = [r for r in results if r.get("human_rating") is not None]

    return results
