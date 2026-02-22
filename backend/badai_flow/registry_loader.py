"""Extract template registry metadata from Node.js into JSON."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CACHE_PATH = Path(__file__).resolve().parent.parent / "registry_cache.json"


def extract_registry() -> dict:
    """Run node to dump registry.js as JSON."""
    script = "console.log(JSON.stringify(require('./templates/registry')))"
    result = subprocess.run(
        ["node", "-e", script],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=10,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Failed to extract registry:\n{result.stderr}")
    return json.loads(result.stdout)


def load_registry(refresh: bool = False) -> dict:
    """Load registry from cache, or extract fresh if needed.

    Auto-invalidates cache when templates/registry.js is newer than cache file.
    """
    registry_src = PROJECT_ROOT / "templates" / "registry.js"
    if not refresh and CACHE_PATH.exists():
        # Invalidate cache if registry source is newer
        if registry_src.exists() and registry_src.stat().st_mtime > CACHE_PATH.stat().st_mtime:
            print("[registry] Cache stale (registry.js newer), refreshing...")
        else:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    data = extract_registry()
    CACHE_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data


def load_series(series_name: str) -> str:
    """Load a series markdown file."""
    series_path = PROJECT_ROOT / "series" / f"{series_name}.md"
    if not series_path.exists():
        available = [p.stem for p in (PROJECT_ROOT / "series").glob("*.md")]
        raise FileNotFoundError(
            f"Series '{series_name}' not found. Available: {available}"
        )
    return series_path.read_text(encoding="utf-8")


if __name__ == "__main__":
    data = load_registry(refresh=True)
    print(f"Extracted {len(data)} templates -> {CACHE_PATH}")
