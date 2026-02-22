"""LLM score node: multimodal quality evaluation of rendered slides.

Sends all rendered PNGs to Gemini for semantic quality assessment.
Complements the rule-based machine score with visual/narrative evaluation.
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from badai_flow.llm import get_llm
from badai_flow.log import step_banner, log, done, warn, dump_messages, dump_llm_response
from badai_flow.prompts.llm_score_system import LLM_SCORE_SYSTEM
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


def _grade_from_score(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def llm_score_node(state: BadaiState) -> dict:
    """Evaluate rendered slides using multimodal LLM.

    Reads all slide PNGs + machine score breakdown, sends to Gemini,
    returns structured quality assessment with per-dimension scores.
    """
    slide_paths = state.get("slide_paths", [])
    score_breakdown = state.get("score_breakdown", [])
    config = state.get("config", {})
    machine_score = state.get("quality_score", 0)
    machine_grade = state.get("quality_grade", "?")

    step_banner("llm_score", f"LLM quality evaluation ({len(slide_paths)} slides)")

    if not slide_paths:
        warn("llm_score", "No slide images found — skipping LLM evaluation")
        return {}

    # Build feedback digest (will be empty string if no data)
    digest_text = ""
    try:
        from badai_flow.feedback_digest import get_digest
        digest = get_digest()
        digest_text = digest.get("llm_score", "")
    except (ImportError, Exception) as e:
        log("llm_score", f"Feedback digest unavailable: {e}")

    # Format system prompt
    system_content = LLM_SCORE_SYSTEM.replace("{feedback_digest}", digest_text)

    # Build multimodal content parts
    from langchain_core.messages import HumanMessage, SystemMessage

    content_parts = []

    # Template types summary
    template_types = [s.get("type", "?") for s in config.get("slides", [])]
    content_parts.append({
        "type": "text",
        "text": f"## 模板类型列表\n{', '.join(template_types)}\n\n"
               f"## 机器打分：{machine_score}/100 ({machine_grade})\n",
    })

    # Machine score breakdown
    if score_breakdown:
        breakdown_lines = []
        for bd in score_breakdown:
            deducts = ", ".join(bd.get("deductions", [])[:3]) or "无扣分"
            breakdown_lines.append(
                f"Page {bd.get('index', '?')} [{bd.get('type', '?')}]: "
                f"{bd.get('score', 0)}分 ({deducts})"
            )
        content_parts.append({
            "type": "text",
            "text": "### 每页机器打分\n" + "\n".join(breakdown_lines) + "\n\n",
        })

    # Slide images
    content_parts.append({
        "type": "text",
        "text": "## 渲染成品图\n以下是所有页面的渲染图片，按页码顺序排列：\n",
    })

    loaded_count = 0
    for i, img_path in enumerate(slide_paths):
        page_num = i + 1
        slide_type = template_types[i] if i < len(template_types) else "?"

        content_parts.append({
            "type": "text",
            "text": f"\n### Page {page_num} ({slide_type})\n",
        })

        try:
            b64_data, mime = _image_to_base64(img_path)
            content_parts.append({
                "type": "image_url",
                "image_url": {"url": f"data:{mime};base64,{b64_data}"},
            })
            loaded_count += 1
        except Exception as e:
            warn("llm_score", f"Page {page_num}: could not load image — {e}")
            content_parts.append({
                "type": "text",
                "text": f"（图片加载失败: {e}）\n",
            })

    content_parts.append({
        "type": "text",
        "text": "\n请对这组轮播进行综合质量评估，输出 JSON：",
    })

    log("llm_score", f"Loaded {loaded_count}/{len(slide_paths)} images")

    messages = [
        SystemMessage(content=system_content),
        HumanMessage(content=content_parts),
    ]

    # Log (text parts only)
    text_for_log = "\n".join(
        p["text"] for p in content_parts if p.get("type") == "text"
    )
    dump_messages("llm_score", [
        {"role": "system", "content": system_content},
        {"role": "user", "content": f"[multimodal: {loaded_count} images]\n{text_for_log}"},
    ])

    log("llm_score", "Calling multimodal LLM...")
    llm = get_llm()
    resp = llm.invoke(messages)

    content = resp.content
    if isinstance(content, list):
        content = "".join(
            p.get("text", "") if isinstance(p, dict) else str(p) for p in content
        )
    text = content.strip()
    dump_llm_response("llm_score", text)

    # Parse JSON response
    m = re.match(r"^```\w*\s*\n(.*?)```\s*$", text, re.DOTALL)
    if m:
        text = m.group(1).strip()

    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        # Fix unquoted integer keys
        fixed = re.sub(r'(?<=[{,])\s*(\d+)\s*:', r' "\1":', text)
        try:
            result = json.loads(fixed)
            log("llm_score", "Fixed unquoted keys in JSON response")
        except json.JSONDecodeError as e2:
            warn("llm_score", f"Could not parse LLM response as JSON: {e2}")
            warn("llm_score", f"Raw: {text[:300]}")
            return {}

    # Extract fields
    llm_overall = int(result.get("overall_score", 0))
    llm_overall = max(0, min(100, llm_overall))
    llm_grade = _grade_from_score(llm_overall)
    dimensions = result.get("dimensions", {})
    slide_scores = result.get("slide_scores", {})
    slide_notes = result.get("slide_notes", {})
    top_issues = result.get("top_issues", [])

    # Print results
    print(flush=True)
    bar = "█" * (llm_overall // 5) + "░" * (20 - llm_overall // 5)
    print(f"  LLM SCORE: {llm_overall}/100 ({llm_grade})  [{bar}]", flush=True)

    divergence = abs(llm_overall - machine_score)
    if divergence > 10:
        print(f"  ⚠ Divergence: machine={machine_score} vs llm={llm_overall} (Δ{divergence})", flush=True)

    print(flush=True)
    print("  Dimensions:", flush=True)
    for dim_name, dim_data in dimensions.items():
        if isinstance(dim_data, dict):
            ds = dim_data.get("score", 0)
            dn = dim_data.get("note", "")
            dim_bar = "█" * (ds // 5) + "░" * (20 - ds // 5)
            print(f"    {dim_name}: {ds} [{dim_bar}] {dn}", flush=True)

    if top_issues:
        print(f"\n  Top issues:", flush=True)
        for issue in top_issues[:3]:
            print(f"    - {issue}", flush=True)

    if slide_notes:
        print(f"\n  Slide notes:", flush=True)
        for pg, note in sorted(slide_notes.items(), key=lambda x: str(x[0])):
            print(f"    Page {pg}: {note}", flush=True)

    done("llm_score", f"LLM Score: {llm_overall} ({llm_grade})")

    return {
        "llm_score": llm_overall,
        "llm_grade": llm_grade,
        "llm_dimensions": dimensions,
        "llm_critique": top_issues,
        "llm_slide_notes": slide_notes,
        "llm_slide_scores": slide_scores,
    }
