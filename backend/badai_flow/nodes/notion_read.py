"""Notion read node: fetch page content as pipeline input."""

from __future__ import annotations

from badai_flow.log import step_banner, log, data_preview, done
from badai_flow.notion_client import read_page_content
from badai_flow.state import BadaiState


def notion_read_node(state: BadaiState) -> dict:
    """Read content from a Notion page and set as raw_text."""
    notion_page_id = state.get("notion_page_id", "")
    if not notion_page_id:
        raw = state.get("raw_text", "")
        step_banner("notion_read", "Using raw text input")
        log("notion_read", f"Raw text: {len(raw)} chars")
        data_preview("notion_read", "content", raw, max_lines=5)
        return {}

    step_banner("notion_read", "Fetching Notion page")
    log("notion_read", f"Page ID: {notion_page_id}")
    log("notion_read", "Calling Notion API...")

    page_data = read_page_content(notion_page_id)

    title = page_data["title"]
    content = page_data["content"]

    if not content.strip():
        raise ValueError(f"Notion page '{title}' has no text content")

    raw_text = f"{title}\n\n{content}" if title else content
    log("notion_read", f"Title: {title}")
    log("notion_read", f"Content: {len(content)} chars, {len(content.splitlines())} lines")
    data_preview("notion_read", "content", content, max_lines=8)
    done("notion_read", f"Loaded '{title}' ({len(content)} chars)")

    return {"raw_text": raw_text}
