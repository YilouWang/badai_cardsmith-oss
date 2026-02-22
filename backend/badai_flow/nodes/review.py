"""HITL review nodes using LangGraph interrupt.

Per-slide feedback: interrupt returns dict[str, str] mapping slide indices
to feedback text. Empty dict or None = approve all.
"""

from __future__ import annotations

import json

from langgraph.types import interrupt

from badai_flow.log import step_banner, log, done, warn
from badai_flow.state import BadaiState


def _should_skip(state: BadaiState, stage: str) -> bool:
    """Check if this HITL stage should be skipped."""
    skip = state.get("skip_hitl", [])
    return "all" in skip or stage in skip


def _parse_slide_feedback(feedback) -> dict:
    """Parse interrupt response into per-slide feedback dict.

    Accepts:
      - dict with "slide_feedback" key: per-slide {index: text}
      - dict with "action"/"feedback" keys: legacy structured response
      - str: single feedback (legacy)
      - None / "approve" / "ok": empty dict (approve)
    Returns: {slide_index_str: feedback_text} or empty dict.
    """
    if feedback is None:
        return {}

    if isinstance(feedback, dict):
        # New format: per-slide feedback
        sf = feedback.get("slide_feedback")
        if sf and isinstance(sf, dict):
            return {
                k: v for k, v in sf.items()
                if isinstance(v, str) and v.strip()
                and v.strip().lower() not in ("ok", "approve", "y", "yes", "")
            }
        # Legacy: single feedback string in dict
        fb = feedback.get("feedback", "")
        if fb and fb.strip():
            return {"_all": fb}
        return {}

    if isinstance(feedback, str):
        stripped = feedback.strip().lower()
        if stripped in ("ok", "approve", "y", "yes", ""):
            return {}
        # Single string feedback — applies to unspecified slides
        return {"_all": feedback}

    return {}


def hitl_outline(state: BadaiState) -> dict:
    """HITL 1: Review filled page outline (template + content) before compose."""
    step_banner("hitl_1", "Review page outline")
    if _should_skip(state, "hitl_1"):
        log("hitl_1", "SKIPPED (auto-approve)")
        return {}

    outline = state.get("page_outline", [])
    summary = "\n".join(
        f"  Page {p.get('page', '?')}: [{p.get('type', '?')}] {p.get('title', '')}"
        for p in outline
    )
    log("hitl_1", f"Waiting for human review of {len(outline)} pages...")

    feedback = interrupt({
        "stage": "hitl_1",
        "message": f"Page outline ({len(outline)} pages):\n{summary}\n\nApprove or provide feedback:",
        "data": outline,
    })

    sf = _parse_slide_feedback(feedback)
    if sf:
        log("hitl_1", f"User provided feedback → routing to clarify_1 → outline")
        # Clear stale locks/approvals from previous cycles — we're going back to outline
        reset = {
            "locked_pages": [],
            "approved_page_outline": [],
            "approved_image_specs": [],
        }
        if "_all" in sf:
            return {"human_feedback": sf["_all"], **reset}
        parts = [f"Page {int(k)+1}: {v}" for k, v in sf.items() if k != "_all"]
        return {"human_feedback": "\n".join(parts), **reset}
    done("hitl_1", "Approved → routing to compose")
    return {
        "human_feedback": None,
        "approved_page_outline": state.get("page_outline", []),
    }


def hitl_config(state: BadaiState) -> dict:
    """HITL 2: Review generated config — per-slide feedback."""
    step_banner("hitl_2", "Review generated config")
    if _should_skip(state, "hitl_2"):
        log("hitl_2", "SKIPPED (auto-approve)")
        return {}
    if state.get("skip_image_pipeline"):
        log("hitl_2", "SKIPPED (hitl_4 redo, no image changes)")
        return {"human_feedback": None, "slide_feedback": {}}

    config = state.get("config", {})
    slides = config.get("slides", [])
    slide_summary = "\n".join(
        f"  [{s.get('pageNum', '?')}] {s.get('type', '?')}: {s.get('title', '')}"
        for s in slides
    )
    log("hitl_2", f"Waiting for human review of {len(slides)} slides...")

    feedback = interrupt({
        "stage": "hitl_2",
        "message": f"Generated config ({len(slides)} slides):\n{slide_summary}\n\nApprove or provide per-slide feedback:",
        "data": {"config_path": state.get("config_path", ""), "slides": slides},
    })

    sf = _parse_slide_feedback(feedback)
    if sf:
        log("hitl_2", f"User provided feedback ({len(sf)} slides) → routing to clarify_2 → compose")
        if "_all" in sf:
            return {"human_feedback": sf["_all"], "slide_feedback": {}}
        return {"human_feedback": None, "slide_feedback": sf}
    done("hitl_2", "Approved → routing to image_gen")
    return {"human_feedback": None, "slide_feedback": {}}


def hitl_images(state: BadaiState) -> dict:
    """HITL 3: Review AI-generated images before rendering."""
    step_banner("hitl_3", "Review AI images")
    if _should_skip(state, "hitl_3"):
        log("hitl_3", "SKIPPED (auto-approve)")
        return {}
    if state.get("skip_image_pipeline"):
        log("hitl_3", "SKIPPED (hitl_4 redo, no image changes)")
        return {"human_feedback": None}

    image_paths = state.get("ai_image_paths", [])
    image_prompts = state.get("ai_image_prompts", [])

    summary = "\n".join(
        f"  Image {i+1}: {image_prompts[i][:60]}... → {p}"
        if i < len(image_prompts) else f"  Image {i+1}: {p}"
        for i, p in enumerate(image_paths)
    )

    log("hitl_3", f"Waiting for human review of {len(image_paths)} images...")

    feedback = interrupt({
        "stage": "hitl_3",
        "message": f"Generated {len(image_paths)} AI images:\n{summary}\n\nApprove or provide feedback:",
        "data": {"image_paths": image_paths, "image_prompts": image_prompts},
    })

    sf = _parse_slide_feedback(feedback)
    if sf:
        log("hitl_3", f"User provided feedback → routing to clarify_3 → image_gen")
        if "_all" in sf:
            return {"human_feedback": sf["_all"]}
        parts = [f"Image {int(k)+1}: {v}" for k, v in sf.items() if k != "_all"]
        return {"human_feedback": "\n".join(parts)}
    done("hitl_3", "Approved → routing to contract")
    return {
        "human_feedback": None,
        "approved_image_specs": state.get("ai_image_specs", []),
    }


SCORE_THRESHOLD = 80


def hitl_score(state: BadaiState) -> dict:
    """HITL 4: Review quality score — per-slide feedback or approve."""
    step_banner("hitl_4", "Review quality score")
    if _should_skip(state, "hitl_4"):
        score = state.get("quality_score", 0)
        iteration = state.get("iteration", 0)
        max_iter = state.get("max_iterations", 3)

        if score >= SCORE_THRESHOLD:
            done("hitl_4", f"Auto-approve: score {score} >= {SCORE_THRESHOLD}")
            return {"human_feedback": None, "slide_feedback": {}, "redo_target": None}
        if iteration >= max_iter:
            warn("hitl_4", f"Max iterations ({max_iter}) reached, accepting score {score}")
            return {"human_feedback": None, "slide_feedback": {}, "redo_target": None}

        # Auto-retry: build per-slide feedback from quality deductions
        breakdown = state.get("score_breakdown", [])
        auto_sf = {}
        for bd in breakdown:
            slide_score = bd.get("score", 100)
            deductions = bd.get("deductions", [])
            if slide_score < SCORE_THRESHOLD and deductions:
                idx = str(bd.get("index", 1) - 1)
                auto_sf[idx] = f"Auto-fix: score {slide_score}. Issues: {'; '.join(deductions[:3])}"

        if not auto_sf:
            issues = state.get("quality_issues", [])
            auto_feedback = f"Auto-retry: score {score} < {SCORE_THRESHOLD}. Issues: {'; '.join(issues[:5])}"
            log("hitl_4", f"{auto_feedback} → routing to clarify_4 → compose")
            return {"human_feedback": auto_feedback, "slide_feedback": {}, "redo_target": "compose"}

        log("hitl_4", f"Auto-retry: {len(auto_sf)} slides below threshold → routing to clarify_4 → compose")
        return {
            "human_feedback": None,
            "slide_feedback": auto_sf,
            "redo_target": "compose",
        }

    # Interactive mode
    score = state.get("quality_score", 0)
    grade = state.get("quality_grade", "?")
    issues = state.get("quality_issues", [])
    llm_score_val = state.get("llm_score", 0)
    llm_grade_val = state.get("llm_grade", "?")
    llm_slide_scores = state.get("llm_slide_scores", {})
    score_breakdown = state.get("score_breakdown", [])
    issue_summary = "\n".join(f"  - {i}" for i in issues[:10])

    # Build per-page score table
    config = state.get("config", {})
    slides = config.get("slides", [])
    page_lines = []
    for i, s in enumerate(slides):
        page_num = i + 1
        m_score = "?"
        for bd in score_breakdown:
            if bd.get("index") == page_num:
                m_score = bd.get("score", "?")
                break
        l_score = llm_slide_scores.get(str(page_num), "?")
        # Combined score for auto-lock hint
        try:
            combined = (int(m_score) + int(l_score)) / 2
            lock_hint = " ★" if combined >= 90 else ""
        except (ValueError, TypeError):
            lock_hint = ""
        page_lines.append(
            f"  P{page_num} [{s.get('type', '?')}] {s.get('title', '')[:30]}"
            f"  (machine:{m_score} llm:{l_score}){lock_hint}"
        )
    page_table = "\n".join(page_lines)

    log("hitl_4", f"Score: {score} ({grade}) | LLM: {llm_score_val} ({llm_grade_val})")
    log("hitl_4", f"Waiting for human review...")

    feedback = interrupt({
        "stage": "hitl_4",
        "message": f"Quality: machine {score} ({grade}) | LLM {llm_score_val} ({llm_grade_val})\n"
                   + f"\nPer-page scores (★ = auto-lock candidate, combined ≥ 90):\n{page_table}\n"
                   + (f"\nTop issues:\n{issue_summary}\n" if issues else "\nNo issues.\n")
                   + "\n💡 Tips:"
                   + "\n  - 想保留某页不改动？请标注：页N保持不变 / Page N OK"
                   + "\n  - 未提及的高分页(★)将自动锁定不修改"
                   + "\n  - 想大改内容？用 redo_text action 回到 outline 重写"
                   + "\n\nApprove / provide feedback:",
        "data": {"score": score, "grade": grade, "llm_score": llm_score_val, "llm_grade": llm_grade_val},
    })

    # Parse response
    sf = _parse_slide_feedback(feedback)
    if not sf:
        done("hitl_4", "Approved → routing to learn_log → END")
        return {
            "human_feedback": None, "slide_feedback": {},
            "redo_target": None, "locked_pages": [], "skip_image_pipeline": False,
        }

    # Determine redo target
    redo_target = "compose"
    if isinstance(feedback, dict) and feedback.get("action") == "redo_text":
        redo_target = "outline"

    log("hitl_4", f"User provided feedback → routing to clarify_4 → {redo_target}")
    if "_all" in sf:
        return {"human_feedback": sf["_all"], "slide_feedback": {}, "redo_target": redo_target}
    return {
        "human_feedback": None,
        "slide_feedback": sf,
        "redo_target": redo_target,
    }
