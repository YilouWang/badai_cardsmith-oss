"""Compose node: page outline → config.json via per-slide LLM calls.

Each slide is styled independently. On redo, only slides with feedback
are restyled — untouched slides are preserved exactly.

Compose adds style parameters (font sizes, colors, dense, columns, etc.)
to slides that already have template type + content from analyze.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from badai_flow.feedback_digest import get_digest
from badai_flow.llm import get_llm, llm_json_call
from badai_flow.log import step_banner, log, done, warn, dump_messages
from badai_flow.prompts.compose_system import build_compose_slide_prompt
from badai_flow.registry_loader import load_registry, load_series
from badai_flow.state import BadaiState

# Default output location for generated configs
DEFAULT_OUTPUT_BASE = Path(__file__).resolve().parent.parent.parent.parent / "rednotes"
THEMES_DIR = Path(__file__).resolve().parent.parent.parent.parent / "themes"


def _load_theme(theme_name: str) -> dict:
    """Load theme JSON from themes/ directory."""
    theme_path = THEMES_DIR / f"{theme_name}.json"
    if theme_path.exists():
        return json.loads(theme_path.read_text(encoding="utf-8"))
    return {}


def _get_illustration_types(registry: dict) -> list[str]:
    """Get template types that support optional illustrations."""
    return sorted(
        t for t, meta in registry.items()
        if meta.get("illustration")
    )


MAX_ILLUSTRATIONS_PER_RUN = 2


def _style_single_slide(
    page: dict,
    page_num: str,
    registry: dict,
    series_info: str,
    llm,
    quality_issues: list[str] | None = None,
    illustration_types: list[str] | None = None,
    image_budget: int = 0,
    feedback_digest: str = "",
) -> dict:
    """Add style parameters to a single slide."""
    messages = build_compose_slide_prompt(
        page_outline=page,
        page_num=page_num,
        registry=registry,
        series_info=series_info,
        quality_issues=quality_issues,
        illustration_types=illustration_types,
        image_budget=image_budget,
        feedback_digest=feedback_digest,
    )
    dump_messages("compose", messages, label=f"Slide {page_num}")
    slide = llm_json_call(llm, messages, tag="compose", label=f"Slide {page_num}")
    # Ensure pageNum and type are preserved
    if "pageNum" not in slide:
        slide["pageNum"] = page_num
    if "type" not in slide and "type" in page:
        slide["type"] = page["type"]

    # Guard: strip imagePrompt if this template doesn't support illustrations
    slide_type = slide.get("type", "")
    if slide.get("imagePrompt") and slide_type not in (illustration_types or []):
        warn("compose", f"{slide_type} does not support illustrations — stripping imagePrompt")
        del slide["imagePrompt"]

    return slide


def compose_node(state: BadaiState) -> dict:
    """Generate config.json from page outline, one slide at a time.

    Analyze already picked templates and formatted content.
    Compose adds style parameters and assembles the final config.

    On first run: styles all slides independently.
    On redo: only restyles slides that have feedback in slide_feedback.
    """
    outline = state["page_outline"]
    series = state.get("series", "ai_event")
    quality_issues = state.get("quality_issues", [])
    iteration = state.get("iteration", 0)
    slide_feedback = state.get("slide_feedback", {})
    human_feedback = state.get("human_feedback", "")
    score_breakdown = state.get("score_breakdown", [])
    existing_config = state.get("config", {})
    locked_pages = state.get("locked_pages", [])

    try:
        series_info = load_series(series)
    except FileNotFoundError:
        series_info = f"系列: {series}"

    theme_data = _load_theme(series)
    registry = load_registry()
    illustration_types = _get_illustration_types(registry)
    llm = get_llm()
    digest = get_digest()
    compose_digest = digest.get("compose", "")

    total = len(outline)
    existing_slides = existing_config.get("slides", [])
    is_redo = bool(existing_slides) and (bool(slide_feedback) or bool(human_feedback))

    # When global feedback (no per-slide keys), parse page refs to build targeted set
    # so we only restyle pages the user actually mentioned
    if is_redo and human_feedback and not slide_feedback:
        fb_text = human_feedback or ""
        mentioned_pages: set[int] = set()
        for m in re.finditer(r'(?:P|Page\s*|页|第)(\d+)', fb_text, re.IGNORECASE):
            mentioned_pages.add(int(m.group(1)))
        if mentioned_pages:
            # Convert to slide_feedback format so the per-slide logic kicks in
            slide_feedback = {str(p - 1): human_feedback for p in mentioned_pages}
            log("compose", f"Parsed global feedback → targeting pages: {sorted(mentioned_pages)}")

    if is_redo:
        fb_count = len(slide_feedback) if slide_feedback else 0
        fb_desc = f"{fb_count} slides with feedback" if slide_feedback else "global feedback"
        step_banner("compose", f"Re-composing (iteration {iteration + 1}, {fb_desc})")
        if locked_pages:
            log("compose", f"  Locked pages (score ≥90): {[p+1 for p in locked_pages]}")
        for idx, fb in slide_feedback.items():
            log("compose", f"  Slide {int(idx)+1} feedback: {str(fb)[:150]}")
        if human_feedback and not slide_feedback:
            log("compose", f"  Global feedback: {human_feedback[:200]}")
    else:
        step_banner("compose", f"Styling {total} slides into config.json")
        log("compose", f"Series: {series} | Theme: {theme_data.get('badge', series)}")
        log("compose", f"Illustration types: {', '.join(illustration_types[:5])}{'...' if len(illustration_types) > 5 else ''}")

    # Track image budget: count existing images from kept slides on redo
    image_budget = MAX_ILLUSTRATIONS_PER_RUN
    if is_redo:
        for s in existing_slides:
            if s.get("imagePrompt") or s.get("imagePath"):
                image_budget -= 1

    slides: list[dict] = []
    for i, page in enumerate(outline):
        page_num = f"{i + 1}/{total}"
        idx_str = str(i)

        # Locked pages (both scores ≥90): never re-compose
        if i in locked_pages and i < len(existing_slides):
            slides.append(existing_slides[i])
            log("compose", f"Slide {i + 1}/{total}: LOCKED (score ≥90)")
            continue

        if is_redo and slide_feedback and idx_str not in slide_feedback:
            # Per-slide mode: no feedback for this slide — keep existing
            if i < len(existing_slides):
                slides.append(existing_slides[i])
                log("compose", f"Slide {i + 1}/{total}: KEPT (no feedback)")
                continue

        # Build per-slide quality issues
        per_slide_issues: list[str] = []
        if iteration > 0:
            # Get quality deductions for this specific slide
            # score_breakdown index is 1-based; i is 0-based
            for bd in score_breakdown:
                if bd.get("index") == i + 1 and bd.get("deductions"):
                    per_slide_issues.extend(bd["deductions"])

        # Add per-slide feedback if available
        fb = slide_feedback.get(idx_str, "")
        if fb:
            per_slide_issues.append(f"用户反馈: {fb}")
        # Add global feedback (from human_feedback string) to all slides
        elif human_feedback and not slide_feedback:
            per_slide_issues.append(f"用户反馈: {human_feedback}")

        log("compose", f"Slide {i + 1}/{total}: styling '{page.get('type', '?')}' — calling LLM...")
        slide = _style_single_slide(
            page=page,
            page_num=page_num,
            registry=registry,
            series_info=series_info,
            llm=llm,
            quality_issues=per_slide_issues or None,
            illustration_types=illustration_types,
            image_budget=max(0, image_budget),
            feedback_digest=compose_digest,
        )

        # Hard cap: strip imagePrompt if budget exhausted
        if slide.get("imagePrompt") and image_budget <= 0:
            del slide["imagePrompt"]
            log("compose", f"Slide {i + 1}/{total}: imagePrompt stripped (budget exhausted)")
        elif slide.get("imagePrompt"):
            image_budget -= 1

        # Preserve imagePath and imageStyle from previous iteration
        if is_redo and i < len(existing_slides):
            old = existing_slides[i]
            if old.get("imagePath") and "imagePath" not in slide:
                slide["imagePath"] = old["imagePath"]
            if old.get("imageStyle") and "imageStyle" not in slide:
                slide["imageStyle"] = old["imageStyle"]

        slides.append(slide)
        action = "RESTYLED" if is_redo else "styled"
        log("compose", f"Slide {i + 1}/{total}: {action} → {slide.get('type', '?')} | '{slide.get('title', '')[:50]}'")

    # Assemble full config
    config = {
        "theme": series,
        "slides": slides,
    }
    # Force branding from theme
    if theme_data.get("badge"):
        config["badge"] = theme_data["badge"]
    if theme_data.get("watermark"):
        config["watermark"] = theme_data["watermark"]
    if theme_data.get("series"):
        config["series"] = theme_data["series"]

    # Write config to disk
    title = slides[0].get("title", "untitled") if slides else "untitled"
    safe_title = "".join(c for c in title if c.isalnum() or c in " _-")[:30].strip()
    output_dir = DEFAULT_OUTPUT_BASE / safe_title
    output_dir.mkdir(parents=True, exist_ok=True)
    config_path = output_dir / "config.json"
    config_path.write_text(
        json.dumps(config, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    done("compose", f"Config written → {config_path}")
    print(flush=True)
    for s in slides:
        img = " 🖼" if s.get("imagePrompt") else ""
        print(f"  [{s.get('pageNum', '?')}] {s.get('type', '?')}: {s.get('title', '')[:60]}{img}", flush=True)

    return {
        "config": config,
        "config_path": str(config_path),
        "iteration": iteration + 1,
        "human_feedback": None,
        "slide_feedback": {},
    }
