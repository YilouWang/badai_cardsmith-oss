"""Entry point for the badai LangGraph pipeline."""

from __future__ import annotations

import argparse
import io
import os
import sys
from pathlib import Path

# Fix Windows console encoding for CJK characters
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# Ensure the backend package is importable
_BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_BACKEND_DIR))
_PROJECT_ROOT = _BACKEND_DIR.parent


def _load_dotenv():
    """Load .env from project root (simple key=value parser)."""
    env_path = _PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'\"")
        if key and value and key not in os.environ:
            os.environ[key] = value


_load_dotenv()

from langgraph.types import Command  # noqa: E402

from badai_flow.graph import build_graph  # noqa: E402
from badai_flow.state import BadaiState  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Badai slide generator — LangGraph pipeline")
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument("--text", help="Raw copy/text to convert into slides")
    input_group.add_argument("--notion-page", help="Notion page URL or ID to read content from")
    parser.add_argument("--series", default="productivity", help="Series name (default: productivity)")
    parser.add_argument("--skip-hitl", default="", help="Comma-separated HITL stages to skip (hitl_1,hitl_2,hitl_3,hitl_4) or 'all'")
    parser.add_argument("--max-iterations", type=int, default=3, help="Max quality-improvement iterations (default: 3)")
    parser.add_argument("--api-key", default="", help="Gemini API key (overrides GEMINI_API_KEY env)")
    args = parser.parse_args()

    # Set API key if provided
    if args.api_key:
        os.environ["GEMINI_API_KEY"] = args.api_key

    # Parse skip_hitl
    skip_hitl = []
    if args.skip_hitl:
        if args.skip_hitl.strip().lower() == "all":
            skip_hitl = ["all"]
        else:
            skip_hitl = [s.strip() for s in args.skip_hitl.split(",")]

    # Resolve input source
    notion_page_id = ""
    raw_text = args.text or ""
    if args.notion_page:
        from badai_flow.notion_client import extract_page_id
        notion_page_id = extract_page_id(args.notion_page)
        print(f"  Input: Notion page {notion_page_id}")

    # Build initial state
    initial_state: BadaiState = {
        "raw_text": raw_text,
        "notion_page_id": notion_page_id,
        "series": args.series,
        "skip_hitl": skip_hitl,
        "max_iterations": args.max_iterations,
        "iteration": 0,
        "human_feedback": None,
        "slide_feedback": {},
        "category_outline": [],
        "page_outline": [],
        "config": {},
        "config_path": "",
        "output_dir": "",
        "slide_paths": [],
        "ai_image_paths": [],
        "ai_image_prompts": [],
        "redo_target": None,
        "quality_score": 0,
        "quality_grade": "",
        "quality_issues": [],
        "score_breakdown": [],
        "run_id": "",
    }

    print(f"Starting badai pipeline...")
    print(f"  Input:  {'Notion page' if notion_page_id else 'text (' + str(len(raw_text)) + ' chars)'}")
    print(f"  Series: {args.series}")
    print(f"  HITL: {'all skipped' if 'all' in skip_hitl else ('active: ' + ', '.join(f'hitl_{i}' for i in range(1,5) if f'hitl_{i}' not in skip_hitl) or 'all active')}")
    print()

    graph = build_graph()

    # Run the graph
    thread = {"configurable": {"thread_id": "badai-run"}}
    config = {"recursion_limit": 50, **thread}

    if "all" in skip_hitl:
        # No HITL — run straight through (still need thread for checkpointer)
        result = graph.invoke(initial_state, config)
    else:
        # With HITL — invoke, then loop on interrupts
        result = _run_with_hitl(graph, initial_state, config, thread)

    # Print final results
    print("\n" + "=" * 50)
    print("Pipeline complete!")
    print(f"  Config: {result.get('config_path', 'N/A')}")
    print(f"  Output: {result.get('output_dir', 'N/A')}")
    print(f"  Slides: {len(result.get('slide_paths', []))}")
    print(f"  Score:  {result.get('quality_score', 'N/A')} ({result.get('quality_grade', 'N/A')})")
    print(f"  Iterations: {result.get('iteration', 0)}")


def _run_with_hitl(graph, initial_state, config, thread):
    """Run graph with HITL interrupt/resume loop."""
    # First invocation
    graph.invoke(initial_state, config)

    while True:
        state = graph.get_state(thread)
        if not state or not state.next:
            # Graph finished
            return state.values if state else {}

        # There's a pending interrupt — show it to the user
        interrupts = state.tasks
        for task in interrupts:
            for intr in getattr(task, "interrupts", []):
                payload = intr.value if hasattr(intr, "value") else intr
                if isinstance(payload, dict) and "message" in payload:
                    print(f"\n--- HITL: {payload.get('stage', '?')} ---")
                    print(payload["message"])
                else:
                    print(f"\n--- HITL Pause ---")
                    print(f"  {payload}")

        feedback = input("\nYour feedback (Enter to approve): ").strip()

        if not feedback or feedback.lower() in ("ok", "approve", "y", "yes"):
            resume_value = "approve"
        else:
            resume_value = feedback

        # Resume with Command
        graph.invoke(Command(resume=resume_value), config)


if __name__ == "__main__":
    main()
