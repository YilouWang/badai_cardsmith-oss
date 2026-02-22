"""Step-by-step pipeline driver for agent HITL testing.

Usage:
  python backend/step_driver.py start --notion-page <url> --series ai_event
  python backend/step_driver.py resume --response approve
  python backend/step_driver.py resume --response "feedback text here"
  python backend/step_driver.py resume --response-file hitl_response.json
  python backend/step_driver.py status

State is persisted via SqliteSaver (checkpoint DB) between steps.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Fix Windows console encoding
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

_BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_BACKEND_DIR))
_PROJECT_ROOT = _BACKEND_DIR.parent

# Load .env
env_path = _PROJECT_ROOT / ".env"
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip("'\"")
        if key and value and key not in os.environ:
            os.environ[key] = value

from langgraph.types import Command
from langgraph.checkpoint.sqlite import SqliteSaver
from badai_flow.graph import build_graph
from badai_flow.state import BadaiState

DB_PATH = str(_PROJECT_ROOT / ".step_driver.db")
LOG_DIR = _PROJECT_ROOT / "logs"

# Track current run's log file
_LOG_FILE_PATH: Path | None = None
# Track current thread (set by start/resume based on page id)
_THREAD_ID: str | None = None


def _get_log_file(new_run: bool = False) -> Path:
    """Get log file path. Creates timestamped file for new runs, reuses for resumes."""
    global _LOG_FILE_PATH
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    if new_run:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        _LOG_FILE_PATH = LOG_DIR / f"pipeline_{ts}.log"
        # Also write a "latest" symlink-like marker
        (LOG_DIR / ".latest").write_text(str(_LOG_FILE_PATH), encoding="utf-8")
        return _LOG_FILE_PATH

    # Resume: find the latest log file
    marker = LOG_DIR / ".latest"
    if marker.exists():
        _LOG_FILE_PATH = Path(marker.read_text(encoding="utf-8").strip())
    else:
        # Fallback: just use a generic name
        _LOG_FILE_PATH = LOG_DIR / "pipeline.log"
    return _LOG_FILE_PATH
def _thread_config() -> dict:
    """Return LangGraph config with current thread_id."""
    tid = _THREAD_ID or "step-driver"
    return {"configurable": {"thread_id": tid}, "recursion_limit": 50}


THREAD_META_PATH = _PROJECT_ROOT / ".step_driver_threads.json"


def _save_thread_meta(thread_id: str, log_file: str, notion_url: str):
    """Persist thread metadata so resume can find the right thread."""
    meta = {}
    if THREAD_META_PATH.exists():
        meta = json.loads(THREAD_META_PATH.read_text(encoding="utf-8"))
    meta[thread_id] = {
        "log_file": log_file,
        "notion_url": notion_url,
        "started": datetime.now().isoformat(),
    }
    THREAD_META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_thread_meta(thread_id: str) -> dict | None:
    """Load metadata for a specific thread."""
    if not THREAD_META_PATH.exists():
        return None
    meta = json.loads(THREAD_META_PATH.read_text(encoding="utf-8"))
    return meta.get(thread_id)


def _show_all_threads():
    """List all known threads and their status."""
    if not THREAD_META_PATH.exists():
        print("No active sessions.")
        return
    meta = json.loads(THREAD_META_PATH.read_text(encoding="utf-8"))
    if not meta:
        print("No active sessions.")
        return

    graph = _get_graph()
    print(f"\nActive threads ({len(meta)}):")
    print("-" * 60)
    for tid, info in meta.items():
        state = graph.get_state({"configurable": {"thread_id": tid}})
        waiting = state.next if state and state.next else None
        status = f"waiting at {waiting}" if waiting else "completed"
        url = info.get("notion_url", "?")
        # Show short page title from URL
        print(f"  {tid}")
        print(f"    URL: {url}")
        print(f"    Status: {status}")
        print(f"    Started: {info.get('started', '?')}")
    print("-" * 60)


def _resolve_thread(args) -> str | None:
    """Resolve which thread to operate on. Returns thread_id or None."""
    # Explicit --thread flag
    if hasattr(args, "thread") and args.thread:
        return args.thread

    # If only one active thread with pending interrupt, use it
    if not THREAD_META_PATH.exists():
        print("ERROR: No thread metadata. Run 'start' first.")
        return None
    meta = json.loads(THREAD_META_PATH.read_text(encoding="utf-8"))
    if not meta:
        print("ERROR: No active threads. Run 'start' first.")
        return None

    # Find threads with pending interrupts
    graph = _get_graph()
    pending = []
    for tid in meta:
        state = graph.get_state({"configurable": {"thread_id": tid}})
        if state and state.next:
            pending.append(tid)

    if len(pending) == 1:
        print(f"[Driver] Auto-selected thread: {pending[0]}")
        return pending[0]
    elif len(pending) == 0:
        print("ERROR: No threads have pending interrupts.")
        return None
    else:
        print(f"ERROR: Multiple threads have pending interrupts. Use --thread to specify:")
        for tid in pending:
            url = meta[tid].get("notion_url", "?")
            print(f"  --thread {tid}  ({url})")
        return None


def _get_saver():
    """Create a persistent SqliteSaver checkpointer."""
    import sqlite3
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    return SqliteSaver(conn)


def _get_graph():
    """Build graph with persistent SqliteSaver checkpointer."""
    return build_graph(checkpointer=_get_saver())


def _build_initial_state(series: str, notion_page: str = "", raw_text: str = "") -> BadaiState:
    notion_page_id = ""
    if notion_page:
        from badai_flow.notion_client import extract_page_id
        notion_page_id = extract_page_id(notion_page)
    return {
        "raw_text": raw_text,
        "notion_page_id": notion_page_id,
        "series": series,
        "skip_hitl": [],  # HITL active — we control it
        "max_iterations": 3,
        "iteration": 0,
        "human_feedback": None,
        "slide_feedback": {},
        "category_outline": [],
        "page_outline": [],
        "config": {},
        "config_path": "",
        "output_dir": "",
        "slide_paths": [],
        "ai_image_specs": [],
        "ai_image_paths": [],
        "ai_image_prompts": [],
        "redo_target": None,
        "quality_score": 0,
        "quality_grade": "",
        "quality_issues": [],
        "score_breakdown": [],
        "run_id": "",
    }


def _print_state_summary(state_values):
    """Print a summary of current pipeline state."""
    print("\n" + "=" * 60)
    print("CURRENT STATE SUMMARY")
    print("=" * 60)
    if state_values.get("category_outline"):
        print(f"\nCategory Outline ({len(state_values['category_outline'])} pages):")
        for c in state_values["category_outline"]:
            print(f"  Page {c.get('page', '?')}: {c.get('category', '?')} — {c.get('title', '')}")
    if state_values.get("page_outline"):
        print(f"\nPage Outline ({len(state_values['page_outline'])} pages):")
        for p in state_values["page_outline"]:
            print(f"  Page {p.get('page', '?')}: [{p.get('type', '?')}] {p.get('title', '')}")
            body = p.get("body")
            if body and isinstance(body, list):
                for item in body[:3]:
                    print(f"    - {str(item)[:80]}")
                if len(body) > 3:
                    print(f"    ... ({len(body)} items total)")
            elif body and isinstance(body, str):
                print(f"    {body[:120]}")
    if state_values.get("config"):
        slides = state_values["config"].get("slides", [])
        print(f"\nConfig ({len(slides)} slides):")
        for s in slides:
            print(f"  [{s.get('pageNum', '?')}] {s.get('type', '?')}: {s.get('title', '')}")
    if state_values.get("ai_image_paths"):
        print(f"\nAI Images ({len(state_values['ai_image_paths'])}):")
        for i, p in enumerate(state_values["ai_image_paths"]):
            prompt = state_values.get("ai_image_prompts", [])[i][:80] if i < len(state_values.get("ai_image_prompts", [])) else "?"
            print(f"  {i+1}. {p}")
            print(f"     prompt: {prompt}")
    if state_values.get("quality_score"):
        print(f"\nQuality: {state_values['quality_score']} ({state_values.get('quality_grade', '?')})")
        for issue in state_values.get("quality_issues", [])[:10]:
            print(f"  - {issue}")
    if state_values.get("slide_paths"):
        print(f"\nRendered: {len(state_values['slide_paths'])} slides in {state_values.get('output_dir', '?')}")
    print("=" * 60)


def cmd_start(args):
    """Start a new pipeline run."""
    global _THREAD_ID
    from badai_flow.log import init_log_file

    # Resolve input: --text supports @filepath syntax
    raw_text = ""
    notion_page = args.notion_page or ""
    if args.text:
        if args.text.startswith("@"):
            text_path = Path(args.text[1:])
            if not text_path.exists():
                print(f"Error: file not found: {text_path}")
                return
            raw_text = text_path.read_text(encoding="utf-8")
        else:
            raw_text = args.text

    # Derive thread_id
    if notion_page:
        from badai_flow.notion_client import extract_page_id
        page_id = extract_page_id(notion_page)
        _THREAD_ID = f"page-{page_id}"
    else:
        import hashlib
        text_hash = hashlib.md5(raw_text[:200].encode()).hexdigest()[:8]
        _THREAD_ID = f"text-{text_hash}"

    log_file = _get_log_file(new_run=True)
    init_log_file(log_file)

    # Persist thread_id → log_file mapping so resume can find it
    source = notion_page or f"text ({len(raw_text)} chars)"
    _save_thread_meta(_THREAD_ID, str(log_file), source)

    print(f"Starting pipeline...")
    print(f"  Input:  {'Notion: ' + notion_page if notion_page else 'text (' + str(len(raw_text)) + ' chars)'}")
    print(f"  Series: {args.series}")
    print(f"  Thread: {_THREAD_ID}")
    print(f"  Log file: {log_file}")

    initial_state = _build_initial_state(args.series, notion_page=notion_page, raw_text=raw_text)
    graph = _get_graph()
    config = _thread_config()

    # Run until first interrupt
    graph.invoke(initial_state, config)

    # Check state
    state = graph.get_state(config)
    if not state or not state.next:
        print("\nPipeline completed without any HITL stops!")
        _print_state_summary(state.values if state else {})
        return

    # There's an interrupt — show it
    _show_interrupt(state)
    print(f"\n[Driver] State saved to {DB_PATH} (thread: {_THREAD_ID}). Use 'resume' command to continue.")


def cmd_resume(args):
    """Resume from an interrupt with a response."""
    global _THREAD_ID
    from badai_flow.log import init_log_file

    if not Path(DB_PATH).exists():
        print("ERROR: No saved state. Run 'start' first.")
        sys.exit(1)

    # Resolve thread_id: explicit --thread, or auto-detect from active threads
    _THREAD_ID = _resolve_thread(args)
    if not _THREAD_ID:
        sys.exit(1)

    meta = _load_thread_meta(_THREAD_ID)
    if meta and meta.get("log_file"):
        _LOG_FILE_PATH_override = Path(meta["log_file"])
        init_log_file(_LOG_FILE_PATH_override, append=True)
    else:
        log_file = _get_log_file(new_run=False)
        init_log_file(log_file, append=True)

    graph = _get_graph()
    config = _thread_config()

    # Parse response
    if args.response_file:
        response = json.loads(Path(args.response_file).read_text(encoding="utf-8"))
    elif args.response:
        response = args.response
    else:
        response = "approve"

    print(f"\n[Driver] Resuming thread {_THREAD_ID} with: {json.dumps(response, ensure_ascii=False) if isinstance(response, dict) else response}")

    # Resume
    graph.invoke(Command(resume=response), config)

    # Check state
    state = graph.get_state(config)
    if not state or not state.next:
        print("\n" + "=" * 60)
        print("PIPELINE COMPLETE!")
        _print_state_summary(state.values if state else {})
        return

    # Another interrupt
    _show_interrupt(state)
    print(f"\n[Driver] State saved. Use 'resume' to continue.")


def cmd_status(args):
    """Show current state without resuming."""
    global _THREAD_ID
    if not Path(DB_PATH).exists():
        print("No active session.")
        return

    # If --thread given, show that one; otherwise list all active threads
    if hasattr(args, "thread") and args.thread:
        _THREAD_ID = args.thread
        graph = _get_graph()
        state = graph.get_state(_thread_config())
        if state:
            _print_state_summary(state.values)
            if state.next:
                print(f"\nWaiting at: {state.next}")
        else:
            print(f"No state for thread {_THREAD_ID}.")
    else:
        _show_all_threads()


def cmd_dump(args):
    """Dump full state as JSON for review."""
    global _THREAD_ID
    if not Path(DB_PATH).exists():
        print("No active session.")
        return

    _THREAD_ID = _resolve_thread(args)
    if not _THREAD_ID:
        sys.exit(1)

    graph = _get_graph()
    state = graph.get_state(_thread_config())
    if state:
        field = args.field
        if field and field in state.values:
            data = state.values[field]
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            out = {}
            for k, v in state.values.items():
                try:
                    json.dumps(v, ensure_ascii=False)
                    out[k] = v
                except (TypeError, ValueError):
                    out[k] = str(v)
            print(json.dumps(out, ensure_ascii=False, indent=2))


def _show_interrupt(state):
    """Display interrupt details."""
    _print_state_summary(state.values)

    print(f"\n{'*' * 60}")
    print(f"HITL INTERRUPT — Waiting at: {state.next}")
    print(f"{'*' * 60}")

    for task in state.tasks:
        for intr in getattr(task, "interrupts", []):
            payload = intr.value if hasattr(intr, "value") else intr
            if isinstance(payload, dict):
                stage = payload.get("stage", "?")
                message = payload.get("message", "")
                print(f"\nStage: {stage}")
                print(f"{message}")
                data = payload.get("data")
                if data:
                    print(f"\n[Data preview]:")
                    print(json.dumps(data, ensure_ascii=False, indent=2)[:3000])
            else:
                print(f"\n{payload}")


def main():
    parser = argparse.ArgumentParser(description="Step-by-step pipeline driver")
    sub = parser.add_subparsers(dest="cmd")

    p_start = sub.add_parser("start")
    p_start_input = p_start.add_mutually_exclusive_group(required=True)
    p_start_input.add_argument("--notion-page", help="Notion page URL or ID")
    p_start_input.add_argument("--text", help="Raw text content (inline or @filepath)")
    p_start.add_argument("--series", default="ai_event")

    p_resume = sub.add_parser("resume")
    p_resume.add_argument("--response", default="approve")
    p_resume.add_argument("--response-file", default=None)
    p_resume.add_argument("--thread", default=None, help="Thread ID (auto-detected if only one active)")

    p_status = sub.add_parser("status")
    p_status.add_argument("--thread", default=None, help="Thread ID (lists all if omitted)")

    p_dump = sub.add_parser("dump")
    p_dump.add_argument("--field", default=None)
    p_dump.add_argument("--thread", default=None, help="Thread ID (auto-detected if only one active)")

    args = parser.parse_args()

    if args.cmd == "start":
        cmd_start(args)
    elif args.cmd == "resume":
        cmd_resume(args)
    elif args.cmd == "status":
        cmd_status(args)
    elif args.cmd == "dump":
        cmd_dump(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
