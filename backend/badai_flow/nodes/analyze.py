"""Outline node: raw text → category outline via LLM.

Step 1 of progressive disclosure: split text into pages and pick a category
(cover, text, list, compare, timeline, kpi, ending, quote) for each page.
No template details at this stage.
"""

from __future__ import annotations

import json
import re

from badai_flow.llm import get_llm, llm_json_call
from badai_flow.log import step_banner, log, done, warn, sub_banner, _out, dump_messages
from badai_flow.feedback_digest import get_digest
from badai_flow.prompts.outline_system import build_outline_prompt
from badai_flow.registry_loader import load_registry, load_series
from badai_flow.state import BadaiState

STEP = "outline"
MAX_RETRY = 2  # retry if LLM returns unchanged outline


def _valid_categories(registry: dict) -> set[str]:
    """Derive valid categories dynamically from registry."""
    return {meta.get("category", "") for meta in registry.values() if meta.get("category")}


def _validate_outline(outline: list[dict], valid_categories: set[str]) -> list[str]:
    """Validate outline structure. Returns list of error messages (empty = ok)."""
    errors: list[str] = []
    if not outline:
        return ["Outline is empty"]

    for i, page in enumerate(outline):
        cat = page.get("category", "")
        title = page.get("title", "")
        if not cat or cat not in valid_categories:
            errors.append(f"Page {i+1}: invalid category '{cat}' (valid: {', '.join(sorted(valid_categories))})")
        if not title or not title.strip():
            errors.append(f"Page {i+1}: missing title")
        if "page" not in page:
            errors.append(f"Page {i+1}: missing page number")

    # Structure rules
    first_cat = outline[0].get("category", "")
    if first_cat != "cover":
        errors.append(f"First page must be cover, got '{first_cat}'")
    last_cat = outline[-1].get("category", "")
    if last_cat != "ending":
        errors.append(f"Last page must be ending, got '{last_cat}'")

    return errors


def _outline_fingerprint(outline: list[dict]) -> set[str]:
    """Return a set of per-page keys for diff detection."""
    return {
        f"{p.get('page', '?')}:{p.get('category', '?')}:{p.get('title', '')}:{p.get('summary', '')}"
        for p in outline
    }


def outline_node(state: BadaiState) -> dict:
    """Split raw text into a category outline.

    Each page gets: page, category, title, summary, content_notes.
    """
    raw_text = state["raw_text"]
    series = state.get("series", "ai_event")
    feedback = state.get("human_feedback")
    slide_feedback = state.get("slide_feedback", {}) or {}

    # Bug fix: when hitl_4 sends per-slide feedback via clarify_4,
    # it arrives as slide_feedback (not human_feedback). Build combined feedback.
    if not feedback and slide_feedback:
        parts = []
        for idx_str, fb_text in slide_feedback.items():
            if idx_str == "_all":
                parts.append(fb_text)
            else:
                parts.append(f"页{int(idx_str)+1}: {fb_text}")
        feedback = "\n".join(parts)

    try:
        series_info = load_series(series)
    except FileNotFoundError:
        series_info = f"系列: {series}（无详细描述）"

    registry = load_registry()
    valid_cats = _valid_categories(registry)
    llm = get_llm()
    digest = get_digest()
    messages = build_outline_prompt(
        raw_text, series_info, registry=registry,
        feedback_digest=digest.get("outline", ""),
    )

    is_redo = bool(feedback and feedback.strip())
    prev_outline = state.get("category_outline", [])
    locked_pages = state.get("locked_pages", [])
    score_breakdown = state.get("score_breakdown", [])

    # If there's human feedback from HITL, append it so LLM can adjust
    if is_redo:
        step_banner(STEP, "Re-outlining with feedback")
        log(STEP, f"Feedback: {feedback[:300]}{'...' if len(str(feedback)) > 300 else ''}")
        if locked_pages:
            log(STEP, f"Locked pages: {[p+1 for p in locked_pages]}")

        # Build context: current config summary with scores
        config = state.get("config", {})
        config_slides = config.get("slides", [])
        context_lines = []
        for i, s in enumerate(config_slides):
            bd_score = "?"
            for bd in score_breakdown:
                if bd.get("index") == i + 1:
                    bd_score = bd.get("score", "?")
                    break
            lock_mark = " ★锁定" if i in locked_pages else ""
            context_lines.append(
                f"Page {i+1} [{s.get('type', '?')}]: \"{s.get('title', '')[:50]}\" "
                f"(机器评分: {bd_score}){lock_mark}"
            )
        config_summary = "\n".join(context_lines)

        # Build locked/focus page annotations
        locked_note = ""
        if locked_pages:
            locked_display = ", ".join(f"Page {p+1}" for p in locked_pages)
            locked_note = f"\n## 锁定页（质量优秀，不允许修改）\n{locked_display}\n"

        focus_pages = []
        for bd in score_breakdown:
            page_idx = bd.get("index", 0) - 1
            if page_idx not in locked_pages and bd.get("score", 100) < 80:
                deducts = ", ".join(bd.get("deductions", [])[:3]) or "无"
                focus_pages.append(f"Page {page_idx+1} ({bd.get('score', '?')}分): {deducts}")
        focus_note = ""
        if focus_pages:
            focus_note = "\n## 重点修改页（评分较低）\n" + "\n".join(f"- {fp}" for fp in focus_pages) + "\n"

        messages.append({
            "role": "assistant",
            "content": json.dumps(prev_outline, ensure_ascii=False),
        })
        messages.append({
            "role": "user",
            "content": (
                "你之前生成了上面的大纲。用户审核后提出了修改意见。\n\n"
                "## ⚠️ 最重要的原则：默认保留，只改用户说的\n\n"
                "用户没有提到的页面，必须**原封不动**地保留（title、category、summary、content_notes 全部不变）。\n"
                "只有用户明确指出要修改的页面，才做修改。\n"
                "不要擅自修改用户没有提到的页面的标题、内容、类型。\n"
                "不要因为你觉得可以改进就自作主张修改未提及的页面。\n\n"
                + (f"## 当前成品状态\n{config_summary}\n" if config_summary else "")
                + f"{locked_note}"
                + f"{focus_note}"
                + "\n## 修改要求（只改这些，其他保持原样）\n\n"
                f"{feedback}\n\n"
                "## 输出要求\n"
                "- 锁定页（★标记）的内容必须完全保持原样\n"
                "- **用户未提及的页面：原样复制，一字不改**\n"
                "- 用户提及的页面：严格按修改要求调整\n"
                "- 输出完整的修改后大纲（JSON数组），包含所有页面\n"
                "- page 编号从 1 开始连续递增\n"
                "- 每页必须包含 page, category, title, summary, content_notes"
            ),
        })
    else:
        step_banner(STEP, "Generating category outline from raw text")
        log(STEP, f"Raw text: {len(raw_text)} chars | Series: {series}")
        log(STEP, f"Valid categories: {', '.join(sorted(valid_cats))}")

    prev_fp = _outline_fingerprint(prev_outline) if is_redo else set()

    # Dump prompts to log
    dump_messages(STEP, messages)

    log(STEP, "Calling LLM for outline generation...")
    outline = None
    for attempt in range(MAX_RETRY + 1):
        outline = llm_json_call(llm, messages, tag=STEP, label=f"attempt {attempt+1}")

        # Validate basic structure
        if not isinstance(outline, list):
            if attempt < MAX_RETRY:
                warn(STEP, f"LLM returned non-list ({type(outline).__name__}), retrying ({attempt+1}/{MAX_RETRY+1})...")
                messages.append({"role": "assistant", "content": json.dumps(outline, ensure_ascii=False)})
                messages.append({"role": "user", "content": "输出格式错误，必须返回 JSON 数组。请重新生成。"})
                continue
            raise ValueError(f"LLM returned non-list outline after {MAX_RETRY + 1} attempts: {type(outline)}")

        # Validate fields and structure
        validation_errors = _validate_outline(outline, valid_cats)
        # Log check details
        sub_banner(f"Outline Validation (attempt {attempt + 1})")
        _out(f"  [CHECK] pages: {len(outline)}")
        _out(f"  [CHECK] first_category: {outline[0].get('category', '?')} (expect: cover)")
        _out(f"  [CHECK] last_category: {outline[-1].get('category', '?')} (expect: ending)")
        for idx, p in enumerate(outline):
            cat = p.get('category', '')
            cat_ok = cat in valid_cats
            title = p.get('title', '')
            has_notes = bool(p.get('content_notes', ''))
            status = "OK" if (cat_ok and title) else "FAIL"
            _out(f"  [CHECK] page {idx+1}: cat={cat}({'OK' if cat_ok else 'INVALID'}) title={'OK' if title else 'MISSING'} notes={'OK' if has_notes else 'MISSING'}")
        if validation_errors:
            for e in validation_errors:
                _out(f"  [CHECK] ERROR: {e}")
        else:
            _out(f"  [CHECK] All checks passed")

        if validation_errors and attempt < MAX_RETRY:
            error_msg = "\n".join(f"- {e}" for e in validation_errors)
            warn(STEP, f"Validation failed (attempt {attempt + 1}/{MAX_RETRY + 1}):\n{error_msg}")
            messages.append({"role": "assistant", "content": json.dumps(outline, ensure_ascii=False)})
            messages.append({
                "role": "user",
                "content": (
                    f"你的输出有以下问题，请修正后重新输出完整大纲：\n{error_msg}\n\n"
                    f"可用类型：{', '.join(sorted(valid_cats))}"
                ),
            })
            continue
        elif validation_errors:
            error_msg = "\n".join(f"- {e}" for e in validation_errors)
            raise ValueError(
                f"[{STEP}] Outline validation failed after {MAX_RETRY + 1} attempts:\n{error_msg}"
            )

        # Check if LLM actually made changes when feedback was given
        if is_redo and prev_fp:
            new_fp = _outline_fingerprint(outline)
            changed = prev_fp.symmetric_difference(new_fp)
            if not changed and attempt < MAX_RETRY:
                warn(STEP, f"LLM returned unchanged outline ({attempt + 1}/{MAX_RETRY + 1}), retrying...")
                messages.append({
                    "role": "assistant",
                    "content": json.dumps(outline, ensure_ascii=False),
                })
                messages.append({
                    "role": "user",
                    "content": (
                        "你返回的大纲和之前完全一样，没有做任何修改！"
                        "请务必根据修改要求对相关页面做出实质性的内容改动，"
                        "不要复制粘贴原来的内容。"
                    ),
                })
                continue
            elif not changed:
                warn(STEP, f"LLM still returned unchanged outline after {MAX_RETRY + 1} attempts")
            else:
                log(STEP, f"Outline modified ({len(changed)} page(s) changed)")
        break

    # --- Force-merge locked pages from previous outline ---
    if is_redo and locked_pages and prev_outline:
        prev_by_page = {p["page"]: p for p in prev_outline}
        for i, page in enumerate(outline):
            pn = page.get("page")
            if (pn - 1) in locked_pages and pn in prev_by_page:
                outline[i] = prev_by_page[pn]
                log(STEP, f"Page {pn}: FORCE-KEPT (locked)")

    # --- Selective editing: merge untargeted pages from previous outline ---
    # Works both for per-slide feedback AND for _all feedback (parses page refs from text)
    if is_redo and prev_outline:
        if slide_feedback and "_all" not in slide_feedback:
            # Per-slide feedback: targeted pages from dict keys
            targeted_pages = {int(k) + 1 for k in slide_feedback.keys()}
        else:
            # _all feedback or human_feedback: parse page references from feedback text
            fb_text = feedback or ""
            targeted_pages = set()
            for m in re.finditer(r'(?:P|Page\s*|页|第)(\d+)', fb_text, re.IGNORECASE):
                targeted_pages.add(int(m.group(1)))
            # Also catch "亮点一/二/三/四" patterns indicating specific content pages
            for m in re.finditer(r'亮点[一二三四]', fb_text):
                # Map: 亮点一→typically P4, etc. Use outline context
                pass  # Page numbers from P/Page patterns are more reliable

        if targeted_pages:
            prev_by_page = {p["page"]: p for p in prev_outline}
            # Only merge if page count is same (no pages added/removed)
            if len(outline) == len(prev_outline):
                merged = []
                for page in outline:
                    pn = page.get("page")
                    if pn not in targeted_pages and pn in prev_by_page:
                        merged.append(prev_by_page[pn])
                        log(STEP, f"Page {pn}: FORCE-KEPT (not mentioned in feedback)")
                    else:
                        merged.append(page)
                outline = merged
                log(STEP, f"Selective merge: {len(outline) - len(targeted_pages)} pages kept from previous")
            else:
                log(STEP, f"Page count changed ({len(prev_outline)} → {len(outline)}), cannot auto-merge")

    # Deduplicate: remove pages with identical title+summary
    seen = set()
    deduped = []
    for page in outline:
        key = f"{page.get('title', '')}|{page.get('summary', '')}"
        if key in seen:
            warn(STEP, f"Removed duplicate page: {page.get('title', '?')}")
            continue
        seen.add(key)
        deduped.append(page)

    # Re-number pages sequentially
    if len(deduped) < len(outline):
        for i, page in enumerate(deduped):
            page["page"] = i + 1
        log(STEP, f"Deduped: {len(outline)} → {len(deduped)} pages")
        outline = deduped

    done(STEP, f"{len(outline)} pages generated")
    _out("")
    for p in outline:
        cat = p.get('category', '?')
        title = p.get('title', '')
        summary = p.get('summary', '')
        notes = p.get('content_notes', '')
        _out(f"  Page {p.get('page', '?')}: [{cat}] {title}")
        if summary:
            _out(f"           summary: {summary[:120]}")
        if notes:
            _out(f"           notes:   {str(notes)[:120]}")

    return {"category_outline": outline, "human_feedback": None}
