"""Score node: call badai CLI to run quality check + scoring."""

from __future__ import annotations

import json
from pathlib import Path

from badai_flow.cli_bridge import badai_quality
from badai_flow.log import step_banner, log, done, warn
from badai_flow.state import BadaiState


def _read_quality_report(config_path: str) -> list[dict]:
    """Read quality_report.json to get raw metrics per slide."""
    config_dir = Path(config_path).parent
    report_path = config_dir / "quality_report.json"
    if not report_path.exists():
        report_path = config_dir / "output" / "quality_report.json"
    if not report_path.exists():
        warn("score", f"quality_report.json not found in {config_dir}")
        return []
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        return report.get("slides", [])
    except (json.JSONDecodeError, ValueError) as e:
        warn("score", f"Failed to parse quality_report.json: {e}")
        return []


def score_node(state: BadaiState) -> dict:
    """Run quality evaluation and extract score data with full breakdown."""
    config_path = state["config_path"]

    step_banner("score", "Quality evaluation")
    log("score", f"Config: {config_path}")
    log("score", "Running Puppeteer quality analysis + scoring...")

    score_data = badai_quality(config_path)

    overall_score = score_data.get("overallScore", 0)
    grade = score_data.get("grade", "F")

    # Read raw metrics from quality_report.json
    report_slides = _read_quality_report(config_path)
    metrics_by_index = {s.get("index"): s.get("metrics", {}) for s in report_slides}

    # Build full breakdown: score + deductions + raw metrics per slide
    breakdown = []
    issues = []
    for slide in score_data.get("slides", []):
        idx = slide.get("index", 0)
        slide_entry = {
            "index": idx,
            "type": slide.get("type", "?"),
            "score": slide.get("score", 0),
            "deductions": slide.get("deductions", []),
            "metrics": metrics_by_index.get(idx, {}),
        }
        breakdown.append(slide_entry)

        for d in slide.get("deductions", []):
            issues.append(f"Slide {idx} ({slide.get('type', '?')}): {d}")

    # Print detailed results
    print(flush=True)
    grade_bar = "█" * (overall_score // 5) + "░" * (20 - overall_score // 5)
    print(f"  SCORE: {overall_score}/100 ({grade})  [{grade_bar}]", flush=True)
    print(flush=True)

    print(f"  Per-slide breakdown:", flush=True)
    for bd in breakdown:
        idx = bd["index"]
        s_type = bd["type"]
        s_score = bd["score"]
        deductions = bd.get("deductions", [])
        bar = "█" * (s_score // 5) + "░" * (20 - s_score // 5)
        deduct_str = ", ".join(deductions[:3]) if deductions else "none"
        print(f"    Slide {idx} [{s_type}]: {s_score} [{bar}]", flush=True)
        if deductions:
            print(f"      deductions: {deduct_str}", flush=True)

    if issues:
        print(f"\n  Total issues: {len(issues)}", flush=True)
        for issue in issues[:8]:
            print(f"    - {issue[:120]}", flush=True)
        if len(issues) > 8:
            print(f"    ... ({len(issues)} total)", flush=True)

    done("score", f"Score: {overall_score} ({grade})")

    return {
        "quality_score": overall_score,
        "quality_grade": grade,
        "quality_issues": issues,
        "score_breakdown": breakdown,
    }
