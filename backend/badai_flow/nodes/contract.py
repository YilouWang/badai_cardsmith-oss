"""Contract node: validate config before rendering.

Runs two validation layers:
1. badai validate — JSON schema validation (hard errors)
2. badai check — semantic capacity/content validation (errors block, warnings pass)

If errors are found, routes back to compose with structured feedback.
"""

from __future__ import annotations

import json

from badai_flow.cli_bridge import badai_check, badai_validate
from badai_flow.log import step_banner, log, done, warn, error, sub_banner
from badai_flow.state import BadaiState

MAX_CONTRACT_RETRIES = 2


def contract_node(state: BadaiState) -> dict:
    """Validate config.json before rendering.

    Returns contract_issues (list of error strings) for downstream routing.
    On error: sets slide_feedback so graph routes back to compose (max 2 retries).
    On pass: clears contract_issues so graph proceeds to render.
    """
    config_path = state.get("config_path", "")
    if not config_path:
        raise ValueError("[contract] No config_path in state — compose may have failed")

    retries = state.get("contract_retries", 0)
    step_banner("contract", f"Validating config (attempt {retries + 1})")
    log("contract", f"Config: {config_path}")

    all_issues: list[str] = []
    slide_feedback: dict[str, str] = {}

    # ── Step 1: JSON schema validation ──
    sub_banner("Schema validation (badai validate)")
    log("contract", "Running schema validation...")
    schema_result = badai_validate(config_path)
    if schema_result["returncode"] != 0:
        # Parse schema errors from stdout/stderr
        output = (schema_result["stdout"] + "\n" + schema_result["stderr"]).strip()
        all_issues.append(f"Schema validation failed: {output[:300]}")
        error("contract", f"Schema FAILED: {output[:200]}")
    else:
        done("contract", "Schema validation passed")

    # ── Step 2: Semantic capacity/content validation ──
    sub_banner("Semantic validation (badai check)")
    log("contract", "Running semantic checks...")
    check_result = badai_check(config_path)
    if check_result["returncode"] != 0:
        # Parse check output for structured issues
        stdout = check_result["stdout"]

        # Try to parse JSON issues from stdout
        try:
            check_data = json.loads(stdout)
            issues = check_data.get("issues", [])
        except (json.JSONDecodeError, ValueError):
            # Fallback: treat stdout as plain text
            issues = []
            if stdout.strip():
                all_issues.append(f"Check failed: {stdout[:300]}")

        error_count = 0
        warning_count = 0
        for issue in issues:
            severity = issue.get("severity", "warning")
            slide_num = issue.get("slide")
            rule = issue.get("rule", "?")
            message = issue.get("message", "")
            suggestion = issue.get("suggestion", "")

            issue_text = f"[{rule}] {message}"
            if suggestion:
                issue_text += f" → {suggestion}"

            if severity == "error":
                error_count += 1
                all_issues.append(issue_text)
                error("contract", f"  ERROR: {issue_text[:150]}")
                # Map to per-slide feedback for compose retry
                if slide_num is not None:
                    idx = str(slide_num - 1)  # check uses 1-based, state uses 0-based
                    existing = slide_feedback.get(idx, "")
                    slide_feedback[idx] = (existing + "; " + issue_text).lstrip("; ")
            else:
                warning_count += 1
                warn("contract", f"  WARN:  {issue_text[:150]}")

        log("contract", f"Check result: {error_count} errors, {warning_count} warnings")
    else:
        done("contract", "Semantic checks passed")

    # ── Result ──
    has_errors = bool(all_issues)
    if has_errors and retries < MAX_CONTRACT_RETRIES:
        error("contract", f"BLOCKED — {len(all_issues)} error(s), routing back to compose (retry {retries + 1}/{MAX_CONTRACT_RETRIES})")
        base = {"contract_issues": all_issues, "contract_retries": retries + 1}
        if not slide_feedback:
            feedback_text = "Contract validation errors:\n" + "\n".join(f"- {i}" for i in all_issues)
            return {**base, "human_feedback": feedback_text, "slide_feedback": {}}
        return {**base, "human_feedback": None, "slide_feedback": slide_feedback}
    elif has_errors:
        warn("contract", f"Max retries reached ({MAX_CONTRACT_RETRIES}) — proceeding with unresolved issues:")
        for issue in all_issues:
            warn("contract", f"  UNRESOLVED: {issue[:150]}")
        return {
            "contract_issues": [],
            "contract_retries": retries,
            "quality_issues": [f"[contract-unresolved] {i}" for i in all_issues],
            "human_feedback": None,
            "slide_feedback": {},
        }
    else:
        done("contract", "PASSED — proceeding to render")
        return {
            "contract_issues": [],
            "contract_retries": 0,
            "human_feedback": None,
            "slide_feedback": {},
        }
