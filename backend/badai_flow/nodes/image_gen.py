"""Image generation node: pure API calls to generate images from specs.

Step 2 of the image pipeline. Takes ai_image_specs from image_spec node,
calls Gemini Image API for each, saves images to disk.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

import requests

from badai_flow.log import step_banner, log, done, warn, error
from badai_flow.state import BadaiState

GEMINI_IMAGE_MODEL = "gemini-3-pro-image-preview"


def _get_api_key() -> str:
    """Get Gemini API key from environment."""
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY", "")
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY or GOOGLE_API_KEY environment variable")
    return key


def _generate_image(prompt: str, output_path: str, api_key: str) -> str:
    """Call Gemini Image API to generate an image and save it."""
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_IMAGE_MODEL}:generateContent"
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["TEXT", "IMAGE"],
        },
    }
    resp = requests.post(
        endpoint,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        json=body,
        timeout=120,
    )
    resp.raise_for_status()

    payload = resp.json()
    for candidate in payload.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                mime = inline.get("mimeType", inline.get("mime_type", "image/png"))
                ext = "jpg" if "jpeg" in mime else "png"
                if not output_path.endswith(f".{ext}"):
                    output_path = f"{output_path}.{ext}"
                img_bytes = base64.b64decode(inline["data"])
                Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                Path(output_path).write_bytes(img_bytes)
                return output_path

    raise RuntimeError("Gemini API response did not include image data")


def image_gen_node(state: BadaiState) -> dict:
    """Generate images from specs via Gemini Image API.

    Reads ai_image_specs, calls API for each, stores results.
    """
    if state.get("skip_image_pipeline"):
        log("image_gen", "SKIPPED (no image changes needed on this redo)")
        return {}

    specs = state.get("ai_image_specs", [])
    config_path = state.get("config_path", "")
    config = state.get("config", {})
    output_dir = str(Path(config_path).parent) if config_path else "rednotes/output"

    api_key = _get_api_key()

    # Selective editing: reuse existing images for unchanged specs
    approved_specs = state.get("approved_image_specs", []) or []
    approved_prompts = {s["slide_index"]: s.get("prompt", "") for s in approved_specs}
    slides = config.get("slides", [])

    step_banner("image_gen", f"Generating {len(specs)} images via Gemini API")

    image_paths: list[str] = []
    image_prompts: list[str] = []
    slide_image_map: dict[int, str] = {}
    failed_indices: list[int] = []

    for spec in specs:
        idx = spec["slide_index"]
        prompt = spec["prompt"]

        # Reuse existing image if prompt unchanged and file exists
        existing_path = slides[idx].get("imagePath", "") if idx < len(slides) else ""
        if prompt == approved_prompts.get(idx, "") and existing_path and Path(existing_path).exists():
            log("image_gen", f"Slide {idx+1}: REUSING existing image → {Path(existing_path).name}")
            slide_image_map[idx] = existing_path
            image_paths.append(existing_path)
            image_prompts.append(prompt)
            continue

        log("image_gen", f"Slide {idx+1}: generating image...")
        log("image_gen", f"  Prompt: {prompt[:150]}...")

        out_path = str(Path(output_dir) / f"ai_image_{idx+1}")
        try:
            saved = _generate_image(prompt, out_path, api_key)
            image_paths.append(saved)
            image_prompts.append(prompt)
            slide_image_map[idx] = saved
            done("image_gen", f"Slide {idx+1}: generated → {Path(saved).name}")
        except Exception as e:
            error("image_gen", f"Slide {idx+1}: generation failed — {e}")
            failed_indices.append(idx)

    # Write image paths into config
    updated_config = json.loads(json.dumps(config))
    for idx, img_path in slide_image_map.items():
        updated_config["slides"][idx]["imagePath"] = img_path

    # Mark failures
    image_gen_failures: list[str] = []
    for idx in failed_indices:
        if idx < len(updated_config["slides"]):
            slide = updated_config["slides"][idx]
            slide["_imageGenFailed"] = "generation error"
            image_gen_failures.append(
                f"Slide {idx+1} ({slide.get('type', '?')}): image generation failed"
            )

    # Write updated config
    if config_path:
        Path(config_path).write_text(
            json.dumps(updated_config, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    done("image_gen", f"{len(slide_image_map)} images generated, {len(failed_indices)} failed")

    existing_issues = state.get("quality_issues") or []
    return {
        "config": updated_config,
        "ai_image_paths": image_paths,
        "ai_image_prompts": image_prompts,
        "quality_issues": existing_issues + image_gen_failures,
        "human_feedback": None,
    }
