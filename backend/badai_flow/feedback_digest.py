"""Aggregate feedback.jsonl into concise digest strings for LLM prompts.

Each digest is <500 tokens, cached via fingerprint to avoid re-computation.
Provides pipeline memory: LLMs learn from past runs without seeing raw data.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from badai_flow.feedback import FEEDBACK_PATH, load_feedback

DIGEST_CACHE_PATH = FEEDBACK_PATH.parent / "digest_cache.json"


def _fingerprint() -> str:
    """Return md5 of mtime:size for feedback.jsonl. Empty string if no file."""
    if not FEEDBACK_PATH.exists():
        return ""
    stat = FEEDBACK_PATH.stat()
    raw = f"{stat.st_mtime}:{stat.st_size}"
    return hashlib.md5(raw.encode()).hexdigest()


def _load_cache() -> dict:
    """Load cached digest if fingerprint matches."""
    if not DIGEST_CACHE_PATH.exists():
        return {}
    try:
        cache = json.loads(DIGEST_CACHE_PATH.read_text(encoding="utf-8"))
        if cache.get("fingerprint") == _fingerprint():
            return cache.get("digests", {})
    except (json.JSONDecodeError, KeyError):
        pass
    return {}


def _save_cache(digests: dict[str, str]) -> None:
    """Write cache with current fingerprint."""
    cache = {
        "fingerprint": _fingerprint(),
        "digests": digests,
    }
    DIGEST_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    DIGEST_CACHE_PATH.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _build_outline_digest(records: list[dict]) -> str:
    """Analyze template type patterns across runs."""
    if len(records) < 3:
        return ""

    # Split into high/low scoring groups
    high = [r for r in records if r.get("quality_score", 0) >= 80]
    low = [r for r in records if r.get("quality_score", 0) < 80]

    lines = []

    # Template type frequency across all runs
    all_types = Counter()
    for r in records:
        all_types.update(r.get("template_ids", []))

    # Anti-pattern: templates that appear >3 times in a single run (monotony)
    monotony_runs = 0
    monotony_types = Counter()
    for r in records:
        ids = r.get("template_ids", [])
        tc = Counter(ids)
        for t, count in tc.items():
            if count > 3:
                monotony_runs += 1
                monotony_types[t] += 1
                break

    if monotony_runs > 0:
        pct = monotony_runs * 100 // len(records)
        top_mono = monotony_types.most_common(2)
        types_str = "、".join(f"{t}(×{c})" for t, c in top_mono)
        lines.append(f"- 历史 {pct}% 的运行存在模板单调问题，常见重复类型：{types_str}")

    # High-score template combos
    if high:
        high_type_sets = []
        for r in high:
            ids = r.get("template_ids", [])
            high_type_sets.append(set(ids))
        # Find types common in high-scoring runs
        if len(high_type_sets) >= 2:
            common_in_high = set.intersection(*high_type_sets)
            if common_in_high:
                lines.append(f"- 高分运行常用模板类型：{', '.join(sorted(common_in_high))}")

    # Low-score patterns
    if low:
        low_type_counts = Counter()
        for r in low:
            low_type_counts.update(set(r.get("template_ids", [])))
        # Types that appear in >50% of low-scoring runs but not in high-scoring
        high_types = set()
        for r in high:
            high_types.update(r.get("template_ids", []))
        risky = [
            t for t, c in low_type_counts.items()
            if c > len(low) * 0.5 and t not in high_types
        ]
        if risky:
            lines.append(f"- 低分运行中高频出现但高分运行未使用的类型：{', '.join(risky)}")

    return "\n".join(lines) if lines else ""


def _build_fill_digest(records: list[dict]) -> str:
    """Analyze content density issues from score breakdowns."""
    if len(records) < 3:
        return ""

    lines = []

    # Count density-related deductions
    blank_count = 0
    overflow_count = 0
    small_text_count = 0
    total_slides = 0

    for r in records:
        for slide in r.get("score_breakdown", []):
            total_slides += 1
            for d in slide.get("deductions", []):
                if d.startswith("blank("):
                    blank_count += 1
                elif d.startswith("overflow("):
                    overflow_count += 1
                elif d.startswith("smallText("):
                    small_text_count += 1

    if total_slides == 0:
        return ""

    # User tags analysis
    too_empty = sum(1 for r in records if "too_empty" in r.get("human_tags", []))
    too_crowded = sum(1 for r in records if "too_crowded" in r.get("human_tags", []))

    if blank_count > total_slides * 0.15:
        pct = blank_count * 100 // total_slides
        lines.append(f"- {pct}% 的页面被扣「留白过多」分，注意内容充实度")

    if overflow_count > 0 or small_text_count > total_slides * 0.1:
        lines.append("- 部分页面出现溢出或字太小问题，控制每页内容量")

    if too_empty > 0:
        lines.append(f"- 用户 {too_empty} 次标记「内容太空」，适当增加内容密度")
    if too_crowded > 0:
        lines.append(f"- 用户 {too_crowded} 次标记「内容太挤」，适当减少内容量")

    return "\n".join(lines) if lines else ""


def _build_compose_digest(records: list[dict]) -> str:
    """Analyze styling issues and user notes."""
    if len(records) < 3:
        return ""

    lines = []

    # Most common deductions across all runs
    deduction_counter = Counter()
    for r in records:
        for slide in r.get("score_breakdown", []):
            for d in slide.get("deductions", []):
                # Normalize: strip the number part, keep rule name
                rule = d.split("(")[0].split(":")[0].strip()
                deduction_counter[rule] += 1

    top_deductions = deduction_counter.most_common(3)
    if top_deductions:
        items = "、".join(f"{rule}(×{count})" for rule, count in top_deductions)
        lines.append(f"- 历史最常见扣分规则：{items}")

    # User tags about style
    style_tags = Counter()
    for r in records:
        for tag in r.get("human_tags", []):
            if tag in ("bad_hierarchy", "color_not_harmonious", "bad_alignment", "no_focus"):
                style_tags[tag] += 1

    if style_tags:
        tag_labels = {
            "bad_hierarchy": "层次不清",
            "color_not_harmonious": "配色不和谐",
            "bad_alignment": "对齐问题",
            "no_focus": "缺乏重点",
        }
        items = "、".join(
            f"{tag_labels.get(t, t)}(×{c})" for t, c in style_tags.most_common(3)
        )
        lines.append(f"- 用户风格反馈：{items}")

    # Recent user notes (last 3)
    notes = [
        r.get("human_note", "")
        for r in sorted(records, key=lambda x: x.get("timestamp", ""), reverse=True)
        if r.get("human_note")
    ][:3]
    if notes:
        lines.append("- 最近用户评语：")
        for note in notes:
            lines.append(f"  - 「{note[:80]}」")

    return "\n".join(lines) if lines else ""


def _build_llm_score_digest(records: list[dict]) -> str:
    """Analyze calibration drift between LLM scores and user ratings."""
    # Only use records that have both LLM score and human rating
    calibrated = [
        r for r in records
        if r.get("llm_score") is not None and r.get("human_rating") is not None
    ]

    if len(calibrated) < 3:
        return ""

    lines = []

    # Compare LLM scores with human ratings (normalized to 0-100 scale)
    # human_rating is 1-5, map to 20-100
    diffs = []
    for r in calibrated:
        llm = r["llm_score"]
        human_normalized = r["human_rating"] * 20  # 1→20, 2→40, 3→60, 4→80, 5→100
        diffs.append(llm - human_normalized)

    avg_diff = sum(diffs) / len(diffs)

    if avg_diff > 10:
        lines.append(f"- 你的评分比用户偏高约 {avg_diff:.0f} 分，请适当从严评分")
    elif avg_diff < -10:
        lines.append(f"- 你的评分比用户偏低约 {abs(avg_diff):.0f} 分，请适当宽松评分")

    # Check which dimensions the LLM tends to overrate
    dim_diffs: dict[str, list[float]] = {}
    for r in calibrated:
        human_norm = r["human_rating"] * 20
        for dim_name, dim_data in r.get("llm_dimensions", {}).items():
            if isinstance(dim_data, dict):
                dim_diffs.setdefault(dim_name, []).append(
                    dim_data.get("score", 0) - human_norm
                )

    overrated = []
    for dim, dlist in dim_diffs.items():
        avg = sum(dlist) / len(dlist)
        if avg > 15:
            overrated.append(dim)

    if overrated:
        lines.append(f"- 你倾向于高估以下维度：{', '.join(overrated)}")

    return "\n".join(lines) if lines else ""


def get_digest() -> dict[str, str]:
    """Return {outline, fill, compose, llm_score} digest strings.

    Empty strings when insufficient data (<3 runs).
    Results are cached and invalidated when feedback.jsonl changes.
    """
    # Try cache first
    cached = _load_cache()
    if cached:
        return cached

    records = load_feedback()
    if not records:
        return {"outline": "", "fill": "", "compose": "", "llm_score": ""}

    digests = {
        "outline": _build_outline_digest(records),
        "fill": _build_fill_digest(records),
        "compose": _build_compose_digest(records),
        "llm_score": _build_llm_score_digest(records),
    }

    _save_cache(digests)
    return digests
