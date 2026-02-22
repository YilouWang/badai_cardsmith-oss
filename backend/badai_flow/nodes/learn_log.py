"""Learn/log node: record pipeline results as learnable samples."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from badai_flow.feedback import append_run_event
from badai_flow.log import step_banner, log, done
from badai_flow.prompts import get_prompt_versions
from badai_flow.state import BadaiState


def learn_log_node(state: BadaiState) -> dict:
    """Log pipeline run to feedback.jsonl and local run_log.json."""
    config_path = state.get("config_path", "")
    if not config_path:
        log("learn_log", "No config_path, skipping log.")
        return {}

    step_banner("learn_log", "Recording pipeline results")

    # Extract template IDs from config slides
    config = state.get("config", {})
    template_ids = [s.get("type", "?") for s in config.get("slides", [])]

    log("learn_log", f"Templates: {', '.join(template_ids)}")
    log("learn_log", f"Machine score: {state.get('quality_score', 0)} ({state.get('quality_grade', '?')})")
    if state.get("llm_score") is not None:
        log("learn_log", f"LLM score: {state.get('llm_score', 0)} ({state.get('llm_grade', '?')})")
    log("learn_log", f"Iterations: {state.get('iteration', 0)}")

    # Write to feedback.jsonl (append-only event stream)
    run_id = append_run_event(
        series=state.get("series", ""),
        iteration=state.get("iteration", 0),
        quality_score=state.get("quality_score", 0),
        quality_grade=state.get("quality_grade", ""),
        score_breakdown=state.get("score_breakdown", []),
        template_ids=template_ids,
        slide_count=len(state.get("slide_paths", [])),
        ai_images_count=len(state.get("ai_image_paths", [])),
        config_path=config_path,
        prompt_versions=get_prompt_versions(),
        llm_score=state.get("llm_score"),
        llm_dimensions=state.get("llm_dimensions"),
        llm_critique=state.get("llm_critique"),
    )
    done("learn_log", f"Wrote run event {run_id} to feedback.jsonl")

    # Also write local run_log.json (backwards compat)
    output_dir = Path(config_path).parent
    log_path = output_dir / "run_log.json"

    log_entry = {
        "run_id": run_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "series": state.get("series", ""),
        "iterations": state.get("iteration", 0),
        "quality_score": state.get("quality_score", 0),
        "quality_grade": state.get("quality_grade", ""),
        "quality_issues_count": len(state.get("quality_issues", [])),
        "slide_count": len(state.get("slide_paths", [])),
        "ai_images_count": len(state.get("ai_image_paths", [])),
    }
    if state.get("llm_score") is not None:
        log_entry["llm_score"] = state.get("llm_score")
        log_entry["llm_grade"] = state.get("llm_grade", "")

    existing: list[dict] = []
    if log_path.exists():
        try:
            existing = json.loads(log_path.read_text(encoding="utf-8"))
            if not isinstance(existing, list):
                existing = [existing]
        except (json.JSONDecodeError, ValueError):
            existing = []

    existing.append(log_entry)
    log_path.write_text(
        json.dumps(existing, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    done("learn_log", f"Logged to {log_path}")

    return {"run_id": run_id}
