"""Notion API client for reading page content and writing back results."""

from __future__ import annotations

import json
import os
import re
import urllib.request
import urllib.error

NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


def _get_token() -> str:
    token = os.environ.get("NOTION_API_KEY") or os.environ.get("NOTION_TOKEN", "")
    if not token:
        raise RuntimeError("Set NOTION_API_KEY or NOTION_TOKEN environment variable")
    return token


def _get_page_id() -> str:
    page_id = os.environ.get("NOTION_PAGE_ID") or os.environ.get("NOTION_DATABASE_ID", "")
    if not page_id:
        raise RuntimeError("Set NOTION_PAGE_ID environment variable")
    return page_id


def _notion_request(method: str, endpoint: str, body: dict | None = None, token: str | None = None) -> dict:
    """Make a Notion API request using urllib (no extra dependencies)."""
    token = token or _get_token()
    url = f"{NOTION_API_BASE}{endpoint}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }
    data = json.dumps(body).encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Notion API {e.code}: {error_body}") from e


def extract_page_id(url_or_id: str) -> str:
    """Extract a Notion page ID from a URL or raw ID string."""
    # Already a UUID-ish string
    clean = url_or_id.strip().replace("-", "")
    if re.match(r"^[0-9a-f]{32}$", clean):
        return url_or_id.strip()

    # Notion URL: https://www.notion.so/workspace/Page-Title-<32hex>
    # or https://www.notion.so/<32hex>
    m = re.search(r"([0-9a-f]{32})", url_or_id.replace("-", ""))
    if m:
        raw = m.group(1)
        # Re-insert dashes: 8-4-4-4-12
        return f"{raw[:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:]}"

    raise ValueError(f"Cannot extract Notion page ID from: {url_or_id}")


def _extract_text_from_rich_text(rich_text_list: list) -> str:
    """Extract plain text from Notion rich_text array."""
    return "".join(item.get("plain_text", "") for item in rich_text_list)


def _extract_text_from_block(block: dict) -> str:
    """Extract plain text from a single Notion block."""
    block_type = block.get("type", "")
    block_data = block.get(block_type, {})

    if not block_data:
        return ""

    # Most text blocks have a rich_text field
    rich_text = block_data.get("rich_text", [])
    if rich_text:
        return _extract_text_from_rich_text(rich_text)

    # Table rows, child pages, etc.
    if block_type == "child_page":
        return block_data.get("title", "")

    return ""


def read_page_content(page_id: str) -> dict:
    """Read a Notion page's title and body text.

    Returns:
        {"title": str, "content": str, "page_id": str}
    """
    page_id = extract_page_id(page_id)
    token = _get_token()

    # 1. Get page metadata (title)
    page = _notion_request("GET", f"/pages/{page_id}", token=token)
    title = ""
    props = page.get("properties", {})
    for prop in props.values():
        if prop.get("type") == "title":
            title = _extract_text_from_rich_text(prop.get("title", []))
            break

    # 2. Get page blocks (content)
    blocks = []
    cursor = None
    while True:
        endpoint = f"/blocks/{page_id}/children?page_size=100"
        if cursor:
            endpoint += f"&start_cursor={cursor}"
        result = _notion_request("GET", endpoint, token=token)
        blocks.extend(result.get("results", []))
        if not result.get("has_more"):
            break
        cursor = result.get("next_cursor")

    # 3. Extract text from blocks
    lines = []
    for block in blocks:
        text = _extract_text_from_block(block)
        if text.strip():
            lines.append(text.strip())

    content = "\n".join(lines)

    return {
        "title": title,
        "content": content,
        "page_id": page_id,
    }


def append_blocks(page_id: str, blocks: list[dict]) -> dict:
    """Append child blocks to a Notion page."""
    page_id = extract_page_id(page_id)
    return _notion_request("PATCH", f"/blocks/{page_id}/children", body={"children": blocks})


def _rich_text(text: str, bold: bool = False) -> dict:
    """Build a Notion rich_text object."""
    rt: dict = {"type": "text", "text": {"content": text}}
    if bold:
        rt["annotations"] = {"bold": True}
    return rt


def write_back_results(page_id: str, score: int, grade: str, config_path: str, slide_count: int) -> dict:
    """Write pipeline results back to the Notion page by appending blocks.

    Appends a divider + results summary as blocks under the page.
    """
    from datetime import datetime

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    blocks = [
        {"type": "divider", "divider": {}},
        {
            "type": "heading_3",
            "heading_3": {
                "rich_text": [_rich_text(f"Badai Pipeline Results — {timestamp}")]
            },
        },
        {
            "type": "bulleted_list_item",
            "bulleted_list_item": {
                "rich_text": [
                    _rich_text("Quality Score: ", bold=True),
                    _rich_text(f"{score}/100 ({grade})"),
                ]
            },
        },
        {
            "type": "bulleted_list_item",
            "bulleted_list_item": {
                "rich_text": [
                    _rich_text("Slides: ", bold=True),
                    _rich_text(str(slide_count)),
                ]
            },
        },
        {
            "type": "bulleted_list_item",
            "bulleted_list_item": {
                "rich_text": [
                    _rich_text("Config: ", bold=True),
                    _rich_text(config_path or "N/A"),
                ]
            },
        },
    ]

    return append_blocks(page_id, blocks)
