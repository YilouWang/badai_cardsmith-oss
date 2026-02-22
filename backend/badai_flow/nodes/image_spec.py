"""Image spec node: LLM designs detailed image prompts for slides that need images.

Step 1 of the image pipeline. Reads config slides with imagePrompt hints,
uses LLM to craft refined generation prompts with size, style, and composition details.
"""

from __future__ import annotations

import json

from badai_flow.llm import get_llm
from badai_flow.log import step_banner, log, done, warn, error, dump_messages, dump_llm_response
from badai_flow.prompts.image_spec_system import build_image_spec_prompt
from badai_flow.registry_loader import load_series
from badai_flow.state import BadaiState

MAX_IMAGE_SPEC = 3  # max images to spec per run


def image_spec_node(state: BadaiState) -> dict:
    """Analyze slides needing images and craft detailed generation prompts.

    For each slide with imagePrompt:
    1. LLM sees slide state + compose's creative hint + series info
    2. Outputs a refined, detailed prompt for Gemini Image API

    Stores specs in ai_image_specs: [{slide_index, prompt, pageNum}]
    """
    if state.get("skip_image_pipeline"):
        log("image_spec", "SKIPPED (no image changes needed on this redo)")
        return {}

    config = state.get("config", {})
    series = state.get("series", "ai_event")
    feedback = state.get("human_feedback")

    try:
        series_info = load_series(series)
    except FileNotFoundError:
        series_info = f"系列: {series}"

    slides = config.get("slides", [])
    needs_image = [i for i, s in enumerate(slides) if s.get("imagePrompt")]

    step_banner("image_spec", f"{len(needs_image)} slides need AI images (max {MAX_IMAGE_SPEC})")
    if feedback and feedback.strip():
        log("image_spec", f"With feedback: {feedback[:150]}...")

    # Selective editing: reuse approved specs for unchanged slides
    approved_specs = state.get("approved_image_specs", []) or []
    approved_by_slide = {s["slide_index"]: s for s in approved_specs}

    llm = get_llm()
    specs: list[dict] = []

    for idx in needs_image:
        if len(specs) >= MAX_IMAGE_SPEC:
            warn("image_spec", f"Slide {idx+1}: SKIPPED (max {MAX_IMAGE_SPEC} reached)")
            continue

        slide = slides[idx]
        image_hint = slide.get("imagePrompt", "")

        # Reuse approved spec if hint unchanged (no feedback targeting this slide)
        if idx in approved_by_slide:
            old_spec = approved_by_slide[idx]
            if old_spec.get("image_hint", "") == image_hint:
                specs.append(old_spec)
                log("image_spec", f"Slide {idx+1}: REUSED approved spec (hint unchanged)")
                continue

        log("image_spec", f"Slide {idx+1}: [{slide.get('type', '?')}] hint='{image_hint[:80]}'")

        messages = build_image_spec_prompt(slide, image_hint, series_info, feedback)
        dump_messages("image_spec", messages, label=f"Slide {idx+1}")

        try:
            resp = llm.invoke(messages)
            content = resp.content
            if isinstance(content, list):
                content = "".join(
                    p.get("text", "") if isinstance(p, dict) else str(p) for p in content
                )
            refined_prompt = content.strip()
            dump_llm_response("image_spec", refined_prompt, label=f"Slide {idx+1}")

            # Strip markdown fences
            if refined_prompt.startswith("```"):
                refined_prompt = refined_prompt.split("\n", 1)[1] if "\n" in refined_prompt else refined_prompt[3:]
                if refined_prompt.endswith("```"):
                    refined_prompt = refined_prompt[:-3]
                refined_prompt = refined_prompt.strip()

            specs.append({
                "slide_index": idx,
                "prompt": refined_prompt,
                "pageNum": slide.get("pageNum", f"{idx+1}"),
                "image_hint": image_hint,  # store for future reuse comparison
            })
            done("image_spec", f"Slide {idx+1}: spec ready ({len(refined_prompt)} chars)")
        except Exception as e:
            error("image_spec", f"Slide {idx+1}: LLM spec failed — {e}")

    done("image_spec", f"{len(specs)} image specs created")
    return {
        "ai_image_specs": specs,
        "human_feedback": None,
    }
