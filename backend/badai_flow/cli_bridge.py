"""Subprocess bridge to the Node.js badai CLI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

# Project root (one level above backend/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
BADAI_CLI = str(PROJECT_ROOT / "bin" / "badai.js")


def _run_badai(*args: str, cwd: str | Path | None = None) -> subprocess.CompletedProcess:
    """Run a badai CLI command via node bin/badai.js."""
    cmd = ["node", BADAI_CLI, *args]
    result = subprocess.run(
        cmd,
        cwd=cwd or PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        shell=(sys.platform == "win32"),
    )
    return result


def badai_render(config_path: str, output_dir: str | None = None) -> str:
    """Render slides. Returns output directory path."""
    args = ["render", config_path, "--no-eval"]
    if output_dir:
        args.extend(["-o", output_dir])
    result = _run_badai(*args)
    if result.returncode != 0:
        raise RuntimeError(f"badai render failed:\n{result.stderr}\n{result.stdout}")

    # Determine output dir
    if output_dir:
        resolved = output_dir
    else:
        config_dir = str(Path(config_path).parent)
        resolved = str(Path(config_dir) / "output")
    if not Path(resolved).exists():
        raise FileNotFoundError(
            f"Render output directory not found: {resolved}. "
            f"CLI stdout: {result.stdout[:200]}"
        )
    return resolved


def badai_check(config_path: str) -> dict:
    """Run pre-render validation. Returns parsed issues."""
    result = _run_badai("check", config_path, "--json")
    return {
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def badai_quality(config_path: str) -> dict:
    """Run quality check + score. Returns score data."""
    result = _run_badai("quality", config_path)
    if result.returncode != 0:
        raise RuntimeError(f"badai quality failed:\n{result.stderr}\n{result.stdout}")

    # Read generated quality_score.json
    config_dir = Path(config_path).parent
    score_path = config_dir / "quality_score.json"
    if not score_path.exists():
        score_path = config_dir / "output" / "quality_score.json"
    if score_path.exists():
        return json.loads(score_path.read_text(encoding="utf-8"))
    raise FileNotFoundError(
        f"quality_score.json not found in {config_dir} or {config_dir / 'output'}. "
        f"CLI stdout: {result.stdout[:200]}"
    )


def badai_validate(config_path: str) -> dict:
    """Run JSON schema validation."""
    result = _run_badai("validate", config_path)
    return {
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def collect_slide_paths(output_dir: str) -> list[str]:
    """Collect rendered PNG paths from output directory."""
    out = Path(output_dir)
    if not out.exists():
        return []
    pngs = sorted(out.glob("slide-*.png"))
    return [str(p) for p in pngs]
