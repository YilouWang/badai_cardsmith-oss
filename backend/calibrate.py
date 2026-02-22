"""Alignment calibration: fit scoring weights to human feedback.

Reads feedback/feedback.jsonl, extracts per-slide raw metrics as features,
fits a Ridge regression to centered human ratings, and outputs updated weights.

Usage:
    python backend/calibrate.py              # Fit and write new weights
    python backend/calibrate.py --dry-run    # Report only, don't write
    python backend/calibrate.py --eval       # Spearman correlation comparison
    python backend/calibrate.py --rollback v0  # Rollback to version
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WEIGHTS_DIR = PROJECT_ROOT / "lib" / "quality" / "weights"
ACTIVE_PATH = WEIGHTS_DIR / "active.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from badai_flow.feedback import load_feedback  # noqa: E402

# ── Feature extraction ──────────────────────────────────────

# Map from feature name to how we extract it from a slide's metrics
FEATURE_DEFS = [
    ("overflow_count",      lambda m: m.get("overflowCount", 0)),
    ("safe_area_count",     lambda m: len(m.get("safeAreaViolations", []))),
    ("overlap_count",       lambda m: len(m.get("overlaps", []))),
    ("min_font_size",       lambda m: m.get("minFontSize", 40)),
    ("small_text_count",    lambda m: m.get("smallTextCount", 0)),
    ("accent_count",        lambda m: m.get("accentCount", 5)),
    ("title_body_gap",      lambda m: m.get("titleBodyGap", 40) if m.get("titleBodyGap", -1) >= 0 else 40),
    ("orphan_count",        lambda m: len(m.get("orphanChars", []))),
    ("blank_ratio",         lambda m: m.get("blankRatio", 0.2)),
    # Run-level features (placeholders — overridden in extract_features from template_ids)
    ("template_max_repeat", lambda m: 0),
    ("consecutive_dupes",   lambda m: 0),
]


def extract_features(record: dict) -> list[float]:
    """Extract average per-slide feature vector from a run record.

    Per-slide features are averaged across all slides.
    Run-level features (template_max_repeat, consecutive_dupes) are
    extracted directly from template_ids.
    """
    breakdown = record.get("score_breakdown", [])
    if not breakdown:
        return [0.0] * len(FEATURE_DEFS)

    # Average metrics across all slides (first 9 per-slide features)
    per_slide_count = len(FEATURE_DEFS) - 2  # last 2 are run-level
    sums = [0.0] * per_slide_count
    for slide in breakdown:
        metrics = slide.get("metrics", {})
        for i in range(per_slide_count):
            _, extractor = FEATURE_DEFS[i]
            sums[i] += extractor(metrics)

    n = len(breakdown)
    features = [s / n for s in sums]

    # Run-level features from template_ids
    template_ids = record.get("template_ids", [])
    if template_ids:
        from collections import Counter
        type_counts = Counter(template_ids)
        max_repeat = max(type_counts.values())
        consecutive = sum(
            1 for i in range(1, len(template_ids))
            if template_ids[i] == template_ids[i - 1]
        )
    else:
        max_repeat = 0
        consecutive = 0

    features.append(float(max_repeat))
    features.append(float(consecutive))

    return features


# ── Constraint definitions ──────────────────────────────────

def load_constraints() -> dict:
    """Load constraint definitions from active weights."""
    try:
        w = json.loads(ACTIVE_PATH.read_text(encoding="utf-8"))
        return w.get("constraints", {})
    except Exception:
        return {"absolute": ["minFont_floor", "safeArea"], "tiered": ["overflow", "overlap"]}


# Feature-to-rule mapping for applying constraints
FEATURE_TO_RULE = {
    "overflow_count": "overflow",
    "safe_area_count": "safeArea",
    "overlap_count": "overlap",
    "min_font_size": "minFont_floor",
    "small_text_count": "smallText",
    "accent_count": "noAccent",
    "title_body_gap": "titleBodyClose",
    "orphan_count": "orphan",
    "blank_ratio": "blank",
    "template_max_repeat": "templateMonotony",
    "consecutive_dupes": "consecutiveDupe",
}


def apply_constraints(scale_factors: dict[str, float], constraints: dict) -> dict[str, float]:
    """Apply Goodhart protection to scale factors.

    - absolute: clamp >= 1.0 (only stricter)
    - tiered: severe cases (original scale > 1.5) never go below 1.0
    - soft: free to adjust
    """
    absolute = set(constraints.get("absolute", []))
    tiered = set(constraints.get("tiered", []))

    result = {}
    for feat_name, factor in scale_factors.items():
        rule = FEATURE_TO_RULE.get(feat_name)
        if rule in absolute:
            # Only allow increasing penalty
            result[feat_name] = max(1.0, factor)
        elif rule in tiered:
            # Allow minor relaxation but not below 0.7
            result[feat_name] = max(0.7, factor)
        else:
            # Soft: free adjustment but clamp to reasonable range
            result[feat_name] = max(0.3, min(3.0, factor))
    return result


# ── Weight update ──────────────────────────────────────────

def compute_new_weights(scale_factors: dict[str, float]) -> dict:
    """Apply scale factors to current weights, produce new weights dict."""
    current = json.loads(ACTIVE_PATH.read_text(encoding="utf-8"))
    rules = current["rules"]

    # Map feature scale factors to rule adjustments
    sf = scale_factors

    def scale_rule(rule_key: str, feat_key: str):
        """Scale a rule's penalties by the feature's scale factor."""
        factor = sf.get(feat_key, 1.0)
        rule = rules.get(rule_key)
        if not rule or not isinstance(rule, dict):
            return
        for k in ("penalty", "base", "per_item"):
            if k in rule:
                rule[k] = round(rule[k] * factor, 1)
        # Don't scale caps up beyond reasonable limits
        if "cap" in rule:
            rule["cap"] = round(rule["cap"] * min(factor, 1.5), 1)

    scale_rule("overflow", "overflow_count")
    scale_rule("safeArea", "safe_area_count")
    scale_rule("overlap", "overlap_count")
    scale_rule("minFont_floor", "min_font_size")
    scale_rule("minFont_low", "min_font_size")
    scale_rule("smallText", "small_text_count")
    scale_rule("noAccent", "accent_count")
    scale_rule("accentOveruse", "accent_count")
    scale_rule("titleBodyClose", "title_body_gap")
    scale_rule("titleBodyFar", "title_body_gap")
    scale_rule("orphan", "orphan_count")
    scale_rule("blank", "blank_ratio")
    scale_rule("templateMonotony", "template_max_repeat")
    scale_rule("consecutiveDupe", "consecutive_dupes")

    # Bump version
    v_num = int(current.get("version", "v0").lstrip("v")) + 1
    current["version"] = f"v{v_num}"
    current["rules"] = rules

    return current


# ── Main calibration ────────────────────────────────────────

def calibrate(dry_run: bool = False, eval_only: bool = False):
    """Main calibration routine."""
    records = load_feedback(rated_only=True)

    if len(records) < 10:
        print(f"Only {len(records)} rated records found. Need at least 10 for calibration.")
        print("Run more pipelines and rate them in the Streamlit UI first.")
        return

    print(f"Loaded {len(records)} rated records.")

    # Build feature matrix and target vector
    X_raw = [extract_features(r) for r in records]
    y_raw = [r["human_rating"] for r in records]
    machine_scores = [r.get("quality_score", 0) for r in records]

    try:
        import numpy as np
        from scipy.stats import spearmanr
        from sklearn.linear_model import Ridge
    except ImportError:
        print("Error: scikit-learn and scipy required. Install with:")
        print("  pip install scikit-learn scipy")
        return

    X = np.array(X_raw)
    y = np.array(y_raw, dtype=float)

    # Center target to remove rater bias
    y_centered = y - y.mean()

    # Fit Ridge regression
    model = Ridge(alpha=1.0)
    model.fit(X, y_centered)

    # Compute scale factors from coefficients
    # Positive coeff = feature correlates with higher rating = reduce penalty
    # Negative coeff = feature correlates with lower rating = increase penalty
    feature_names = [name for name, _ in FEATURE_DEFS]
    raw_factors = {}
    for i, name in enumerate(feature_names):
        coeff = model.coef_[i]
        # Convert coefficient to scale factor:
        # Large negative coeff → increase penalty (factor > 1)
        # Large positive coeff → decrease penalty (factor < 1)
        # Normalized so average factor ≈ 1.0
        raw_factors[name] = max(0.1, 1.0 - coeff * 0.5)

    # Apply constraints
    constraints = load_constraints()
    constrained_factors = apply_constraints(raw_factors, constraints)

    # ── Report ──
    print(f"\n{'Feature':<25} {'Coeff':>8} {'Raw SF':>8} {'Constrained':>12}")
    print("-" * 55)
    for name in feature_names:
        idx = feature_names.index(name)
        coeff = model.coef_[idx]
        raw_sf = raw_factors[name]
        con_sf = constrained_factors[name]
        marker = " *" if abs(raw_sf - con_sf) > 0.01 else ""
        print(f"  {name:<23} {coeff:>8.3f} {raw_sf:>8.2f} {con_sf:>11.2f}{marker}")

    print(f"\n  R² (centered): {model.score(X, y_centered):.3f}")

    # Spearman correlation comparison
    y_pred_v0 = np.array(machine_scores)
    y_pred_new = model.predict(X) + y.mean()

    sp_v0, _ = spearmanr(y, y_pred_v0)
    sp_new, _ = spearmanr(y, y_pred_new)
    print(f"\n  Spearman (machine vs human):  v0={sp_v0:.3f}  →  calibrated={sp_new:.3f}")
    delta = sp_new - sp_v0
    print(f"  Delta: {'+' if delta > 0 else ''}{delta:.3f}")

    if eval_only:
        print("\n  [eval mode] No files written.")
        return

    if dry_run:
        print("\n  [dry-run] Would write new weights. Use without --dry-run to save.")
        return

    # Write new weights
    new_weights = compute_new_weights(constrained_factors)
    version = new_weights["version"]
    new_path = WEIGHTS_DIR / f"{version}.json"
    new_path.write_text(json.dumps(new_weights, indent=2, ensure_ascii=False), encoding="utf-8")
    shutil.copy2(new_path, ACTIVE_PATH)

    print(f"\n  Wrote {new_path}")
    print(f"  Updated active.json → {version}")


def rollback(version: str):
    """Rollback active.json to a specific version."""
    target = WEIGHTS_DIR / f"{version}.json"
    if not target.exists():
        print(f"Version file not found: {target}")
        available = sorted(WEIGHTS_DIR.glob("v*.json"))
        if available:
            print(f"Available: {', '.join(p.stem for p in available)}")
        return
    shutil.copy2(target, ACTIVE_PATH)
    print(f"Rolled back active.json → {version}")


def main():
    parser = argparse.ArgumentParser(description="Calibrate scoring weights from human feedback")
    parser.add_argument("--dry-run", action="store_true", help="Report only, don't write files")
    parser.add_argument("--eval", action="store_true", help="Evaluate correlation only")
    parser.add_argument("--rollback", metavar="VERSION", help="Rollback to specific version (e.g. v0)")
    args = parser.parse_args()

    if args.rollback:
        rollback(args.rollback)
    else:
        calibrate(dry_run=args.dry_run, eval_only=args.eval)


if __name__ == "__main__":
    main()
