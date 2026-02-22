"""Pipeline logging utility — timestamps, flush, step banners.

Supports optional tee to a UTF-8 log file via init_log_file().
"""

from __future__ import annotations

import io
import sys
import time
from datetime import datetime
from pathlib import Path

_start_time: float | None = None
_log_file: io.TextIOWrapper | None = None

# Set to False to suppress LLM prompt/response dumps
VERBOSE_LLM: bool = True


def init_log_file(path: str | Path, append: bool = False):
    """Open a UTF-8 log file. All subsequent log/print calls will also write here."""
    global _log_file
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if append else "w"
    _log_file = open(p, mode, encoding="utf-8", buffering=1)  # line-buffered


def close_log_file():
    """Close the log file if open."""
    global _log_file
    if _log_file:
        _log_file.close()
        _log_file = None


def _out(text: str):
    """Write to stdout + log file, with flush."""
    print(text, flush=True)
    if _log_file:
        _log_file.write(text + "\n")
        _log_file.flush()


def _elapsed() -> str:
    """Return elapsed time since pipeline start."""
    global _start_time
    if _start_time is None:
        _start_time = time.time()
    secs = time.time() - _start_time
    if secs < 60:
        return f"{secs:.1f}s"
    mins = int(secs // 60)
    remaining = secs - mins * 60
    return f"{mins}m{remaining:.0f}s"


def _ts() -> str:
    """Return current time string."""
    return datetime.now().strftime("%H:%M:%S")


def log(tag: str, msg: str = "", **kwargs):
    """Print a tagged log line with timestamp, auto-flush."""
    prefix = f"[{_ts()}|{_elapsed()}] [{tag}]"
    if msg:
        _out(f"{prefix} {msg}")
    else:
        _out(prefix)


def step_banner(step_name: str, description: str = ""):
    """Print a big banner for a pipeline step."""
    global _start_time
    if _start_time is None:
        _start_time = time.time()
    width = 60
    _out("")
    _out("=" * width)
    ts = _ts()
    elapsed = _elapsed()
    header = f"  STEP: {step_name}"
    if description:
        header += f" -- {description}"
    _out(f"  [{ts} | elapsed {elapsed}]")
    _out(header)
    _out("=" * width)


def sub_banner(title: str):
    """Print a smaller separator within a step."""
    _out(f"\n  -- {title} --")


def data_preview(tag: str, label: str, data, max_lines: int = 10):
    """Print a preview of structured data."""
    if isinstance(data, str):
        lines = data.split("\n")
        for line in lines[:max_lines]:
            _out(f"  [{tag}] | {line[:120]}")
        if len(lines) > max_lines:
            _out(f"  [{tag}] | ... ({len(lines)} lines total)")
    elif isinstance(data, list):
        for i, item in enumerate(data[:max_lines]):
            if isinstance(item, dict):
                summary = " | ".join(f"{k}={v}" for k, v in list(item.items())[:5])
                _out(f"  [{tag}] | {i+1}. {summary[:120]}")
            else:
                _out(f"  [{tag}] | {i+1}. {str(item)[:120]}")
        if len(data) > max_lines:
            _out(f"  [{tag}] | ... ({len(data)} items total)")
    elif isinstance(data, dict):
        for k, v in list(data.items())[:max_lines]:
            val_str = str(v)[:100]
            _out(f"  [{tag}] | {k}: {val_str}")


def dump_messages(tag: str, messages: list[dict], label: str = ""):
    """Dump LLM prompt messages to log (if VERBOSE_LLM is True)."""
    if not VERBOSE_LLM:
        return
    sub_banner(f"{tag} Prompt" + (f" -- {label}" if label else ""))
    for msg in messages:
        role = msg["role"]
        content = msg["content"]
        _out(f"  [{role}] ({len(content)} chars):")
        lines = content.split("\n")
        for line in lines:
            _out(f"  | {line}")
        _out("")


def dump_llm_response(tag: str, raw_text: str, label: str = ""):
    """Dump raw LLM response text to log (if VERBOSE_LLM is True)."""
    if not VERBOSE_LLM:
        return
    sub_banner(f"{tag} LLM Response" + (f" -- {label}" if label else ""))
    lines = raw_text.split("\n")
    for line in lines:
        _out(f"  > {line}")
    _out("")


def done(tag: str, msg: str = "done"):
    """Mark step completion."""
    _out(f"  [{_ts()}|{_elapsed()}] [{tag}] [OK] {msg}")


def warn(tag: str, msg: str):
    """Print a warning."""
    _out(f"  [{_ts()}|{_elapsed()}] [{tag}] [WARN] {msg}")


def error(tag: str, msg: str):
    """Print an error."""
    _out(f"  [{_ts()}|{_elapsed()}] [{tag}] [ERR] {msg}")
