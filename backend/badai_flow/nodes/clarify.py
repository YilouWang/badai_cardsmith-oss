"""Clarify nodes: translate raw user feedback into actionable instructions via LLM.

Supports both per-slide feedback (slide_feedback dict) and legacy single-string
feedback. Per-slide feedback is clarified independently per slide.
"""

from __future__ import annotations

import json

from badai_flow.llm import get_llm
from badai_flow.log import step_banner, log, done, dump_messages, dump_llm_response
from badai_flow.prompts.clarify_system import build_clarify_prompt
from badai_flow.state import BadaiState


def _clarify(raw_feedback: str, context: str, stage: str) -> str:
    """Call LLM to clarify user feedback into precise instructions."""
    messages = build_clarify_prompt(raw_feedback, context, stage)
    dump_messages(f"clarify:{stage}", messages)
    llm = get_llm()
    log(f"clarify:{stage}", f"Calling LLM to clarify feedback...")
    resp = llm.invoke(messages)
    content = resp.content
    if isinstance(content, list):
        content = "".join(
            p.get("text", "") if isinstance(p, dict) else str(p) for p in content
        )
    clarified = content.strip()
    dump_llm_response(f"clarify:{stage}", clarified)
    log(f"clarify:{stage}", f"Raw:      {raw_feedback[:150]}{'...' if len(raw_feedback) > 150 else ''}")
    log(f"clarify:{stage}", f"Clarified: {clarified[:250]}{'...' if len(clarified) > 250 else ''}")
    return clarified


def _clarify_per_slide(slide_feedback: dict, slides: list[dict], stage: str) -> dict:
    """Clarify per-slide feedback. Returns updated slide_feedback with clarified text."""
    if not slide_feedback:
        return {}

    clarified_sf = {}
    for idx_str, raw_fb in slide_feedback.items():
        if idx_str == "_all":
            # Legacy: single feedback for all — clarify once with full context
            context = "\n".join(
                f"[{s.get('pageNum', '?')}] {s.get('type', '?')}: {s.get('title', '')}"
                for s in slides
            )
            clarified_sf["_all"] = _clarify(raw_fb, context, stage)
            continue

        idx = int(idx_str)
        if idx < len(slides):
            slide = slides[idx]
            context = json.dumps(slide, ensure_ascii=False, indent=2)
        else:
            context = f"Slide index {idx} (out of range)"

        clarified_sf[idx_str] = _clarify(raw_fb, context, f"{stage}_slide{idx+1}")

    return clarified_sf


def clarify_1_node(state: BadaiState) -> dict:
    """Clarify feedback for outline (hitl_1 → outline → fill)."""
    raw = state.get("human_feedback", "")
    if not raw or not raw.strip():
        return {}
    step_banner("clarify_1", "Clarifying outline feedback")
    outline = state.get("page_outline", [])
    context = json.dumps(outline, ensure_ascii=False, indent=2)
    clarified = _clarify(raw, context, "outline")
    done("clarify_1", "Feedback clarified → routing to outline")
    return {"human_feedback": clarified}


def clarify_2_node(state: BadaiState) -> dict:
    """Clarify feedback for config/layout (hitl_2 → compose)."""
    slide_feedback = state.get("slide_feedback", {})
    config = state.get("config", {})
    slides = config.get("slides", [])

    step_banner("clarify_2", "Clarifying config feedback")
    if slide_feedback:
        log("clarify_2", f"Per-slide feedback for {len(slide_feedback)} slides")
        clarified_sf = _clarify_per_slide(slide_feedback, slides, "config")
        done("clarify_2", "Feedback clarified → routing to compose")
        return {"slide_feedback": clarified_sf}

    # Legacy: single string feedback
    raw = state.get("human_feedback", "")
    if not raw or not raw.strip():
        return {}
    slides_summary = "\n".join(
        f"[{s.get('pageNum', '?')}] {s.get('type', '?')}: {s.get('title', '')} — {json.dumps(s.get('body', ''), ensure_ascii=False)[:80]}"
        for s in slides
    )
    context = f"Theme: {config.get('theme', '?')}\nSlides:\n{slides_summary}"
    clarified = _clarify(raw, context, "config")
    done("clarify_2", "Feedback clarified → routing to compose")
    return {"human_feedback": clarified}


def clarify_3_node(state: BadaiState) -> dict:
    """Clarify feedback for AI images (hitl_3 → image_gen)."""
    raw = state.get("human_feedback", "")
    if not raw or not raw.strip():
        return {}
    step_banner("clarify_3", "Clarifying image feedback")
    prompts = state.get("ai_image_prompts", [])
    paths = state.get("ai_image_paths", [])
    context = "\n".join(
        f"Image {i+1}: prompt={p}, path={paths[i] if i < len(paths) else '?'}"
        for i, p in enumerate(prompts)
    )
    clarified = _clarify(raw, context, "images")
    done("clarify_3", "Feedback clarified → routing to image_gen")
    return {"human_feedback": clarified}


def clarify_4_node(state: BadaiState) -> dict:
    """Smart router for hitl_4 redo: analyzes feedback + scores to decide routing.

    Unlike other clarify nodes that just translate text, clarify_4:
    1. Computes locked_pages (both scores ≥90, no negative LLM feedback)
    2. Calls LLM to analyze feedback and determine redo_target + per-slide instructions
    3. Sets skip_image_pipeline based on whether feedback involves images
    """
    from badai_flow.llm import get_llm, llm_json_call
    from badai_flow.prompts.clarify4_router_system import build_clarify4_router_prompt

    slide_feedback = state.get("slide_feedback", {})
    human_feedback = state.get("human_feedback", "")
    config = state.get("config", {})
    slides = config.get("slides", [])
    score_breakdown = state.get("score_breakdown", [])
    llm_critique = state.get("llm_critique", [])
    llm_slide_notes = state.get("llm_slide_notes", {})
    llm_score_val = state.get("llm_score", 0)

    step_banner("clarify_4", "Smart routing: analyzing feedback + scores")

    if not human_feedback and not slide_feedback:
        return {}

    # ── Step 1: Compute locked_pages ──
    # Three-tier priority:
    #   1. User explicitly says "keep/lock this page" → LOCK (highest priority)
    #   2. User explicitly says "change/rewrite this page" → NEVER LOCK
    #   3. User didn't mention the page → auto-lock if combined score ≥ 90
    #
    # Combined score = average(machine_score, llm_per_page_score)
    import re
    llm_slide_scores = state.get("llm_slide_scores", {})

    # Parse user feedback to classify pages into "user wants to change" vs "user wants to keep"
    all_feedback_text = (human_feedback or "") + " " + " ".join(
        str(v) for v in (slide_feedback or {}).values()
    )

    user_change_pages: set[int] = set()  # pages user wants to modify (1-indexed)
    user_keep_pages: set[int] = set()    # pages user wants to keep (1-indexed)

    # Match patterns: 页N, Page N, P N, 第N页
    for m in re.finditer(r'(?:页|Page\s*|P|第)(\d+)', all_feedback_text, re.IGNORECASE):
        page_num = int(m.group(1))
        # Check surrounding context for keep/change intent
        start = max(0, m.start() - 30)
        end = min(len(all_feedback_text), m.end() + 30)
        context = all_feedback_text[start:end]
        keep_indicators = ["保持", "不变", "不用改", "不改", "不动", "保留", "是好的", "很好", "没问题", "OK", "ok"]
        if any(ind in context for ind in keep_indicators):
            user_keep_pages.add(page_num)
        else:
            user_change_pages.add(page_num)

    # slide_feedback keys (0-indexed) → user wants to change these
    if slide_feedback:
        for idx_str in slide_feedback:
            try:
                user_change_pages.add(int(idx_str) + 1)
            except ValueError:
                pass

    # If a page appears in both sets, "change" wins
    user_keep_pages -= user_change_pages

    if user_change_pages:
        log("clarify_4", f"User wants to CHANGE pages: {sorted(user_change_pages)}")
    if user_keep_pages:
        log("clarify_4", f"User wants to KEEP pages: {sorted(user_keep_pages)}")

    locked_pages: list[int] = []
    for bd in score_breakdown:
        page_num = bd.get("index", 0)  # 1-indexed
        page_idx = page_num - 1        # 0-indexed
        machine_score = bd.get("score", 0)

        # Priority 1: User explicitly wants to change → NEVER lock
        if page_num in user_change_pages:
            log("clarify_4", f"  Page {page_num}: user wants change — NOT locked")
            continue

        # Priority 2: User explicitly wants to keep → ALWAYS lock
        if page_num in user_keep_pages:
            locked_pages.append(page_idx)
            log("clarify_4", f"  Page {page_num}: LOCKED (user explicitly wants to keep)")
            continue

        # Priority 3: Auto-lock by combined score ≥ 90
        llm_page_score = llm_slide_scores.get(str(page_num), llm_score_val)
        if isinstance(llm_page_score, str):
            try:
                llm_page_score = int(llm_page_score)
            except ValueError:
                llm_page_score = llm_score_val

        combined = (machine_score + llm_page_score) / 2
        if combined >= 90:
            locked_pages.append(page_idx)
            log("clarify_4", f"  Page {page_num}: LOCKED (combined={combined:.0f}, machine={machine_score}, llm={llm_page_score})")
        else:
            log("clarify_4", f"  Page {page_num}: combined={combined:.0f} (machine={machine_score}, llm={llm_page_score}) — NOT locked")

    log("clarify_4", f"Locked pages: {[p+1 for p in locked_pages] if locked_pages else 'none'}")

    # ── Step 2: Build slides summary for LLM ──
    summary_lines = []
    for i, s in enumerate(slides):
        bd_score = "?"
        for bd in score_breakdown:
            if bd.get("index") == i + 1:
                bd_score = bd.get("score", "?")
                break
        lock_mark = " [LOCKED]" if i in locked_pages else ""
        summary_lines.append(
            f"Page {i+1} [{s.get('type', '?')}]: \"{s.get('title', '')[:40]}\" "
            f"(machine: {bd_score}){lock_mark}"
        )
    slides_summary = "\n".join(summary_lines)

    # ── Step 3: LLM routing call ──
    messages = build_clarify4_router_prompt(
        user_feedback=human_feedback,
        slide_feedback=slide_feedback,
        score_breakdown=score_breakdown,
        llm_critique=llm_critique,
        llm_slide_notes=llm_slide_notes,
        slides_summary=slides_summary,
        locked_pages=locked_pages,
    )
    dump_messages("clarify_4", messages)

    llm = get_llm()
    result = llm_json_call(llm, messages, tag="clarify_4", label="router")

    redo_target = result.get("redo_target", "compose")
    image_related = result.get("image_related", False)
    clarified = result.get("clarified_feedback", human_feedback)
    per_slide = result.get("per_slide_instructions", {})

    log("clarify_4", f"Route decision: redo_target={redo_target}, image_related={image_related}")
    log("clarify_4", f"Clarified: {clarified[:200]}")
    if per_slide:
        for idx_str, instr in per_slide.items():
            log("clarify_4", f"  Slide {int(idx_str)+1}: {instr[:120]}")

    skip_images = not image_related
    done("clarify_4", f"→ {redo_target} | skip_images={skip_images} | locked={len(locked_pages)} pages")

    return {
        "redo_target": redo_target,
        "locked_pages": locked_pages,
        "skip_image_pipeline": skip_images,
        "human_feedback": clarified,
        "slide_feedback": per_slide,
    }
