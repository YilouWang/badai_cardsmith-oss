"""Render node: call badai CLI to render slides."""

from __future__ import annotations

from badai_flow.cli_bridge import badai_render, collect_slide_paths
from badai_flow.log import step_banner, log, done
from badai_flow.state import BadaiState


def render_node(state: BadaiState) -> dict:
    """Render config.json into PNG slides via badai CLI."""
    config_path = state["config_path"]

    step_banner("render", "Rendering slides via Puppeteer")
    log("render", f"Config: {config_path}")
    log("render", "Launching Puppeteer renderer...")

    output_dir = badai_render(config_path)
    slide_paths = collect_slide_paths(output_dir)

    done("render", f"{len(slide_paths)} slides → {output_dir}")
    for i, p in enumerate(slide_paths):
        log("render", f"  slide-{i+1:02d}.png")

    return {
        "output_dir": output_dir,
        "slide_paths": slide_paths,
    }
