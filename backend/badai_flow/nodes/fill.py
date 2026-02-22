"""Fill node: category outline → page outline (template-specific content) via ONE batch LLM call.

Step 2 of progressive disclosure: given the full category_outline,
the LLM picks a concrete template for each page and fills all required fields
in a single call. Failed slides are retried selectively.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from badai_flow.llm import get_llm
from badai_flow.log import step_banner, log, done, warn, _out, dump_messages, dump_llm_response
from badai_flow.feedback_digest import get_digest
from badai_flow.prompts.fill_system import build_fill_batch_prompt
from badai_flow.registry_loader import load_registry, load_series
from badai_flow.state import BadaiState

STEP = "fill"
FILL_RETRY = 2  # max retries for failed slides

# templates/ref/ lives at project root
REF_DIR = Path(__file__).resolve().parent.parent.parent.parent / "templates" / "ref"


def _get_valid_types() -> set[str]:
    """Load the set of valid template type names from registry."""
    registry = load_registry()
    return set(registry.keys())


def _load_all_refs() -> str:
    """Load and concatenate ALL category ref docs."""
    parts = []
    for ref_path in sorted(REF_DIR.glob("*.md")):
        parts.append(ref_path.read_text(encoding="utf-8"))
    return "\n\n---\n\n".join(parts)


def _validate_slide(slide: dict, expected_category: str, valid_types: set[str]) -> list[str]:
    """Validate a single filled slide. Returns list of error messages."""
    errors: list[str] = []
    slide_type = slide.get("type", "")
    title = slide.get("title", "")

    if not slide_type:
        errors.append("missing 'type' field")
    elif not slide_type.startswith(expected_category):
        errors.append(f"type '{slide_type}' does not match category '{expected_category}'")
    elif slide_type not in valid_types:
        category_options = sorted(t for t in valid_types if t.startswith(expected_category + "."))
        errors.append(f"type '{slide_type}' does not exist in registry; valid {expected_category} types: {category_options}")

    if not title or not title.strip():
        errors.append("missing or empty 'title'")

    return errors


def _llm_json_array(llm, messages, tag: str = "fill", label: str = "") -> list[dict]:
    """Call LLM and parse response as a JSON array."""
    resp = llm.invoke(messages)
    content = resp.content
    if isinstance(content, list):
        content = "".join(
            p.get("text", "") if isinstance(p, dict) else str(p) for p in content
        )
    text = content.strip()

    dump_llm_response(tag, text, label)

    # Strip markdown fences
    m = re.match(r"^```\w*\s*\n(.*?)```\s*$", text, re.DOTALL)
    if m:
        text = m.group(1).strip()

    try:
        result = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"LLM returned invalid JSON: {text[:300]}... (error: {e})")

    if not isinstance(result, list):
        raise ValueError(f"Expected JSON array, got {type(result).__name__}: {str(result)[:200]}")

    return result


def fill_node(state: BadaiState) -> dict:
    """Fill all pages in category_outline with template-specific content in one batch LLM call.

    1. Load all template ref docs
    2. One LLM call to fill all slides
    3. Validate each slide against its expected category
    4. If any fail, retry with failed_slides + prev_output (up to FILL_RETRY times)
    """
    category_outline = state["category_outline"]
    series = state.get("series", "ai_event")
    quality_issues = state.get("quality_issues", []) or []

    try:
        series_info = load_series(series)
    except FileNotFoundError:
        series_info = f"系列: {series}"

    llm = get_llm()
    valid_types = _get_valid_types()
    all_refs = _load_all_refs()
    total = len(category_outline)
    digest = get_digest()

    step_banner(STEP, f"Filling {total} slides in one batch call")
    log(STEP, f"Series: {series} | Templates available: {len(valid_types)} | Ref docs: {len(list(REF_DIR.glob('*.md')))} files")

    # --- First call ---
    messages = build_fill_batch_prompt(
        category_outline=category_outline,
        all_refs=all_refs,
        series_info=series_info,
        quality_issues=quality_issues if quality_issues else None,
        feedback_digest=digest.get("fill", ""),
    )
    dump_messages(STEP, messages, label="batch (initial)")

    page_outline = _llm_json_array(llm, messages, tag=STEP, label="batch (initial)")

    # --- Validate + retry loop ---
    for attempt in range(FILL_RETRY):
        # Build category lookup from outline
        category_by_page = {}
        for co in category_outline:
            category_by_page[co.get("page", 0)] = co.get("category", "text")

        # Validate all slides
        failed_slides = []
        for slide in page_outline:
            page_num = slide.get("page", 0)
            expected_cat = category_by_page.get(page_num, "text")
            errors = _validate_slide(slide, expected_cat, valid_types)
            if errors:
                failed_slides.append({"page": page_num, "errors": errors})
                log(STEP, f"  [CHECK] Page {page_num}: type='{slide.get('type','')}' title='{slide.get('title','')}'")
                for e in errors:
                    _out(f"  [CHECK]   FAIL: {e}")
            else:
                log(STEP, f"  [CHECK] Page {page_num}: type='{slide.get('type','')}' -> OK")

        if not failed_slides:
            log(STEP, f"All {len(page_outline)} slides passed validation (attempt {attempt + 1})")
            break

        warn(STEP, f"{len(failed_slides)} slides failed validation, retrying (attempt {attempt + 2}/{FILL_RETRY + 1})...")

        # Retry with failed info
        retry_messages = build_fill_batch_prompt(
            category_outline=category_outline,
            all_refs=all_refs,
            series_info=series_info,
            quality_issues=quality_issues if quality_issues else None,
            failed_slides=failed_slides,
            prev_output=page_outline,
            feedback_digest=digest.get("fill", ""),
        )
        dump_messages(STEP, retry_messages, label=f"batch (retry {attempt + 1})")

        page_outline = _llm_json_array(llm, retry_messages, tag=STEP, label=f"batch (retry {attempt + 1})")
    else:
        # Final validation after all retries exhausted
        for slide in page_outline:
            page_num = slide.get("page", 0)
            expected_cat = category_by_page.get(page_num, "text")
            errors = _validate_slide(slide, expected_cat, valid_types)
            if errors:
                warn(STEP, f"Page {page_num} still failing after {FILL_RETRY} retries: {errors}")

    # --- Force-merge locked pages from approved snapshot ---
    approved_po = state.get("approved_page_outline", []) or []
    locked_pages = state.get("locked_pages", [])

    if locked_pages and approved_po:
        approved_by_page = {p["page"]: p for p in approved_po}
        for page in page_outline:
            pn = page.get("page")
            if (pn - 1) in locked_pages and pn in approved_by_page:
                idx = page_outline.index(page)
                page_outline[idx] = approved_by_page[pn]
                log(STEP, f"Page {pn}: FORCE-KEPT (locked, score ≥90)")

    # --- Selective editing: merge untargeted pages from approved snapshot ---
    slide_feedback = state.get("slide_feedback", {}) or {}

    if approved_po and slide_feedback and "_all" not in slide_feedback:
        targeted_pages = {int(k) + 1 for k in slide_feedback.keys()}  # 0-indexed → 1-indexed
        approved_by_page = {p["page"]: p for p in approved_po}

        if len(page_outline) == len(approved_po):  # page count unchanged = safe to merge
            merged = []
            for page in page_outline:
                pn = page.get("page")
                if pn not in targeted_pages and pn in approved_by_page:
                    merged.append(approved_by_page[pn])
                    log(STEP, f"Page {pn}: KEPT from approved (not targeted)")
                else:
                    merged.append(page)
            page_outline = merged
            log(STEP, f"Selective merge: {len(page_outline) - len(targeted_pages)} pages kept from approved")
        else:
            warn(STEP, f"Page count changed ({len(approved_po)} -> {len(page_outline)}), skipping merge")

    # --- Output summary ---
    done(STEP, f"{len(page_outline)} pages filled")
    _out("")
    for p in page_outline:
        t = p.get('type', '?')
        title = p.get('title', '')
        _out(f"  [{p.get('page', '?')}] {t}: {title}")
        for k, v in p.items():
            if k in ('page', 'type', 'title'):
                continue
            if isinstance(v, list):
                _out(f"       {k}: [{len(v)} items]")
                for item in v[:3]:
                    _out(f"         - {str(item)[:100]}")
                if len(v) > 3:
                    _out(f"         ... ({len(v)} items total)")
            elif isinstance(v, str) and v:
                _out(f"       {k}: {v[:120]}")
            elif isinstance(v, dict):
                _out(f"       {k}: {json.dumps(v, ensure_ascii=False)[:120]}")

    return {"page_outline": page_outline}
