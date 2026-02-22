"""Image adapt node: LLM sees generated images and adjusts config for visual harmony.

Step 3 of the image pipeline. Multimodal LLM receives actual images + slide configs,
outputs imageStyle adjustments for each slide with an image.
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from badai_flow.llm import get_llm
from badai_flow.log import step_banner, log, done, warn, dump_messages, dump_llm_response
from badai_flow.prompts.image_adapt_system import IMAGE_ADAPT_SYSTEM
from badai_flow.state import BadaiState


def _image_to_base64(path: str) -> tuple[str, str]:
    """Read image file and return (base64_data, mime_type)."""
    p = Path(path)
    data = base64.b64encode(p.read_bytes()).decode("utf-8")
    if p.suffix.lower() in (".jpg", ".jpeg"):
        mime = "image/jpeg"
    else:
        mime = "image/png"
    return data, mime


def image_adapt_node(state: BadaiState) -> dict:
    """Adjust slide configs based on actual generated images.

    Uses multimodal LLM to see each image + its slide config,
    then sets imageStyle params for proper visual integration.
    """
    if state.get("skip_image_pipeline"):
        log("image_adapt", "SKIPPED (no image changes needed on this redo)")
        return {}

    config = state.get("config", {})
    config_path = state.get("config_path", "")
    image_paths = state.get("ai_image_paths", [])

    slides = config.get("slides", [])

    # Find slides that have imagePath
    image_slides = []
    for i, slide in enumerate(slides):
        img_path = slide.get("imagePath")
        if img_path and Path(img_path).exists():
            image_slides.append((i, slide, img_path))

    step_banner("image_adapt", f"Adapting config for {len(image_slides)} slides with images")

    if not image_slides:
        log("image_adapt", "No slides with images — skipping")
        return {}

    # Build multimodal message with all images + their slide configs
    llm = get_llm()

    # For langchain-google-genai multimodal, we use HumanMessage with content list
    from langchain_core.messages import HumanMessage, SystemMessage

    content_parts = []
    for i, slide, img_path in image_slides:
        page_num = slide.get("page", i + 1)
        slide_json = json.dumps(slide, ensure_ascii=False, indent=2)

        content_parts.append({
            "type": "text",
            "text": f"\n## Page {page_num} ({slide.get('type', '?')})\n\nSlide config:\n```json\n{slide_json}\n```\n\n图片：",
        })

        try:
            b64_data, mime = _image_to_base64(img_path)
            content_parts.append({
                "type": "image_url",
                "image_url": {"url": f"data:{mime};base64,{b64_data}"},
            })
            log("image_adapt", f"Page {page_num}: loaded image ({Path(img_path).name})")
        except Exception as e:
            warn("image_adapt", f"Page {page_num}: could not load image — {e}")
            content_parts.append({
                "type": "text",
                "text": f"（图片加载失败: {e}）",
            })

    content_parts.append({
        "type": "text",
        "text": "\n请输出 imageStyle 调整 JSON：",
    })

    messages = [
        SystemMessage(content=IMAGE_ADAPT_SYSTEM),
        HumanMessage(content=content_parts),
    ]

    # Log (text parts only for the dump)
    text_for_log = "\n".join(
        p["text"] for p in content_parts if p.get("type") == "text"
    )
    dump_messages("image_adapt", [
        {"role": "system", "content": IMAGE_ADAPT_SYSTEM},
        {"role": "user", "content": f"[multimodal: {len(image_slides)} images]\n{text_for_log}"},
    ])

    log("image_adapt", "Calling multimodal LLM...")
    resp = llm.invoke(messages)
    content = resp.content
    if isinstance(content, list):
        content = "".join(
            p.get("text", "") if isinstance(p, dict) else str(p) for p in content
        )
    text = content.strip()
    dump_llm_response("image_adapt", text)

    # Parse JSON response
    m = re.match(r"^```\w*\s*\n(.*?)```\s*$", text, re.DOTALL)
    if m:
        text = m.group(1).strip()

    try:
        adjustments = json.loads(text)
    except json.JSONDecodeError:
        # LLM may use unquoted integer keys like {4: {...}} — fix them
        fixed = re.sub(r'(?<=[{,])\s*(\d+)\s*:', r' "\1":', text)
        try:
            adjustments = json.loads(fixed)
            log("image_adapt", "Fixed unquoted integer keys in JSON response")
        except json.JSONDecodeError as e2:
            warn("image_adapt", f"Could not parse LLM response as JSON: {e2}")
            warn("image_adapt", f"Raw: {text[:300]}")
            return {}

    # Apply adjustments to config
    updated_config = json.loads(json.dumps(config))
    applied = 0
    for page_key, style in adjustments.items():
        page_num = int(page_key)
        # Find slide by page number
        for slide in updated_config["slides"]:
            if slide.get("page") == page_num:
                slide["imageStyle"] = style
                applied += 1
                log("image_adapt", f"Page {page_num}: set imageStyle = {json.dumps(style, ensure_ascii=False)}")
                break

    # Write updated config
    if config_path and applied > 0:
        Path(config_path).write_text(
            json.dumps(updated_config, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    done("image_adapt", f"Applied imageStyle to {applied} slides")
    return {"config": updated_config}
