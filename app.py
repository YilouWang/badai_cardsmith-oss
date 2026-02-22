"""Badai Cardsmith — Streamlit UI for the LangGraph pipeline."""

from __future__ import annotations

import io
import json
import os
import sys
import zipfile
from pathlib import Path
from uuid import uuid4

# Fix Windows encoding: ensure stdout/stderr handle Chinese characters
os.environ.setdefault("PYTHONUTF8", "1")
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st
from langgraph.types import Command

# Ensure backend package is importable (badai_flow lives in backend/)
_PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(_PROJECT_ROOT / "backend"))

# Load .env from project root (same logic as run.py)
_env_path = _PROJECT_ROOT / ".env"
if _env_path.exists():
    for _line in _env_path.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#"):
            continue
        if "=" in _line:
            _k, _, _v = _line.partition("=")
            os.environ.setdefault(_k.strip(), _v.strip())

from badai_flow.graph import build_graph  # noqa: E402
from badai_flow.feedback import append_feedback_event, REASON_TAGS  # noqa: E402

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
ALL_HITL = ["hitl_1", "hitl_2", "hitl_3", "hitl_4"]
HITL_LABELS = {
    "hitl_1": "大纲审核 (Outline)",
    "hitl_2": "配置审核 (Config)",
    "hitl_3": "AI图片审核 (Images)",
    "hitl_4": "评分审核 (Score)",
}
STAGE_ORDER = [
    "outline", "fill", "hitl_1", "compose", "hitl_2",
    "image_gen", "hitl_3", "render", "score", "llm_score", "hitl_4", "done",
]

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Badai Cardsmith", page_icon="🎴", layout="wide")

# ---------------------------------------------------------------------------
# Session state init
# ---------------------------------------------------------------------------
if "phase" not in st.session_state:
    st.session_state.phase = "idle"  # idle | running | hitl_waiting | done
    st.session_state.graph = None
    st.session_state.thread = None
    st.session_state.hitl_data = None
    st.session_state.final_state = None
    st.session_state.current_stage = None
    st.session_state.error = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _init_graph():
    """Create graph + thread for a new run."""
    st.session_state.graph = build_graph()
    st.session_state.thread = {"configurable": {"thread_id": str(uuid4())}}
    st.session_state.hitl_data = None
    st.session_state.final_state = None
    st.session_state.error = None


def _run_step(initial_state: dict | None = None):
    """Invoke the graph (first time or resume) and update session state."""
    graph = st.session_state.graph
    thread = st.session_state.thread
    config = {**thread, "recursion_limit": 50}

    try:
        if initial_state is not None:
            graph.invoke(initial_state, config)
        else:
            feedback = st.session_state.get("user_feedback", "approve")
            graph.invoke(Command(resume=feedback), config)

        # Check state after invoke
        state_snapshot = graph.get_state(thread)
        if not state_snapshot.next:
            st.session_state.phase = "done"
            st.session_state.final_state = state_snapshot.values
            st.session_state.current_stage = "done"
        else:
            # Pipeline paused at HITL
            tasks = state_snapshot.tasks or []
            if tasks and getattr(tasks[0], "interrupts", None):
                payload = tasks[0].interrupts[0].value
                st.session_state.phase = "hitl_waiting"
                st.session_state.hitl_data = payload
                st.session_state.current_stage = payload.get("stage", "")
            else:
                st.session_state.phase = "done"
                st.session_state.final_state = state_snapshot.values
    except Exception as e:
        st.session_state.phase = "idle"
        st.session_state.error = str(e)


def _get_current_values() -> dict:
    """Get latest state values from graph checkpoint."""
    if st.session_state.graph and st.session_state.thread:
        snap = st.session_state.graph.get_state(st.session_state.thread)
        if snap:
            return snap.values
    return {}


def _make_zip(slide_paths: list[str]) -> bytes:
    """Create a ZIP archive from slide PNG files."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in slide_paths:
            if os.path.isfile(p):
                zf.write(p, os.path.basename(p))
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("🎴 Badai Cardsmith")
    st.caption("AI-powered carousel generator")
    st.divider()

    input_mode = st.radio("输入方式", ["文本输入", "Notion URL"], horizontal=True)

    if input_mode == "文本输入":
        raw_text = st.text_area("输入内容", height=150, placeholder="例如：AI工具让你的生产力飙升10倍")
        notion_url = ""
    else:
        raw_text = ""
        notion_url = st.text_input(
            "Notion 页面 URL",
            placeholder="https://www.notion.so/Page-Title-30bf59b1960781e58565c81fa32bdc76",
            help="需要 .env 中配置 NOTION_API_KEY，且页面已连接 Integration",
        )

    series = st.selectbox(
        "主题 / Theme",
        options=["ai_event", "productivity"],
        format_func=lambda x: {"ai_event": "🐙 AI 大事件", "productivity": "⚡ 十倍生产力"}[x],
    )
    max_iter = st.slider("最大迭代次数", 1, 5, 3)

    enabled_hitl = st.multiselect(
        "启用 HITL 审核点",
        options=ALL_HITL,
        format_func=lambda x: HITL_LABELS[x],
        default=[],
        help="不选 = 全自动，选中 = 在该阶段暂停等待你审核",
    )

    st.divider()

    has_input = bool(raw_text.strip()) or bool(notion_url.strip())
    can_start = has_input and st.session_state.phase in ("idle", "done")
    if st.button("🚀 开始生成", type="primary", disabled=not can_start, use_container_width=True):
        # Extract Notion page ID from URL if provided
        notion_page_id = ""
        if notion_url.strip():
            from badai_flow.notion_client import extract_page_id
            try:
                notion_page_id = extract_page_id(notion_url.strip())
            except ValueError as e:
                st.error(f"无法解析 Notion URL: {e}")
                st.stop()

        _init_graph()
        skip_hitl = [h for h in ALL_HITL if h not in enabled_hitl]
        initial = {
            "raw_text": raw_text.strip(),
            "series": series,
            "notion_page_id": notion_page_id,
            "skip_hitl": skip_hitl,
            "max_iterations": max_iter,
            "iteration": 0,
            "human_feedback": None,
            "slide_feedback": {},
            "redo_target": None,
            "category_outline": [],
            "page_outline": [],
            "config": {},
            "config_path": "",
            "output_dir": "",
            "slide_paths": [],
            "ai_image_paths": [],
            "ai_image_prompts": [],
            "quality_score": 0,
            "quality_grade": "",
            "quality_issues": [],
            "score_breakdown": [],
            "run_id": "",
        }
        st.session_state.phase = "running"
        st.session_state.feedback_submitted = False
        _run_step(initial_state=initial)
        st.rerun()

    if st.session_state.phase not in ("idle",):
        if st.button("🔄 重新开始", use_container_width=True):
            st.session_state.phase = "idle"
            st.session_state.graph = None
            st.rerun()


# ---------------------------------------------------------------------------
# Progress bar
# ---------------------------------------------------------------------------
def _render_progress():
    stage = st.session_state.current_stage or ""
    labels = ["大纲", "填充内容", "大纲审核", "生成配置", "配置审核", "AI生图", "图片审核", "渲染", "评分", "评分审核", "完成"]
    idx = STAGE_ORDER.index(stage) if stage in STAGE_ORDER else 0
    progress = (idx + 1) / len(STAGE_ORDER)
    st.progress(progress, text=f"Pipeline: {labels[idx] if idx < len(labels) else stage}")


# ---------------------------------------------------------------------------
# Per-slide feedback collector
# ---------------------------------------------------------------------------
def _collect_per_slide_feedback(items: list, label_fn, detail_fn=None) -> dict:
    """Render per-item expanders with feedback inputs.

    Returns {index_str: feedback_text} for items that have feedback.
    """
    feedbacks = {}
    for i, item in enumerate(items):
        label = label_fn(i, item)
        with st.expander(label, expanded=False):
            if detail_fn:
                detail_fn(i, item)
            fb = st.text_input(
                "反馈 (留空 = OK)",
                key=f"slide_fb_{i}",
                placeholder="例如: 太挤了 / 换个模板 / 很好",
            )
            if fb and fb.strip():
                feedbacks[str(i)] = fb.strip()
    return feedbacks


# ---------------------------------------------------------------------------
# Main area
# ---------------------------------------------------------------------------
if st.session_state.error:
    st.error(f"Error: {st.session_state.error}")

if st.session_state.phase == "idle":
    st.markdown("### 欢迎使用 Badai Cardsmith")
    st.markdown(
        "在左侧输入内容、选择系列，点击 **开始生成** 即可。\n\n"
        "- **不选 HITL** → 全自动一波生成\n"
        "- **选中 HITL 审核点** → Pipeline 会在对应阶段暂停，等你审核后继续"
    )

elif st.session_state.phase == "running":
    _render_progress()
    st.info("Pipeline 运行中...")

elif st.session_state.phase == "hitl_waiting":
    _render_progress()
    data = st.session_state.hitl_data
    stage = data.get("stage", "")
    values = _get_current_values()

    st.markdown(f"### 🔍 审核: {HITL_LABELS.get(stage, stage)}")
    st.caption("点开每张卡片查看详情，在需要修改的卡片下写反馈。留空 = 满意。")

    # ── hitl_1: Page Outline (after fill) — per-slide feedback ──
    if stage == "hitl_1":
        outline = data.get("data", [])
        if outline:
            series_name = values.get("series", "?")
            st.markdown(f"**Theme:** `{series_name}`  |  **Slides:** {len(outline)}")

            def _outline_label(i, p):
                pn = p.get("page", i + 1)
                total = len(outline)
                stype = p.get("type", "?")
                title = p.get("title", "")
                # Count content items
                for field in ("items", "blocks", "sections", "rows", "paragraphs",
                              "lines", "strips", "levels", "bullets", "steps", "nodes",
                              "left", "right", "pros", "cons"):
                    val = p.get(field)
                    if val and isinstance(val, list):
                        return f"[{pn}/{total}] {stype} | {title} ({len(val)} items)"
                return f"[{pn}/{total}] {stype} | {title}"

            def _outline_detail(i, p):
                st.markdown(f"**模板:** `{p.get('type', '?')}`")
                title = p.get("title", "")
                if title:
                    st.markdown(f"**标题:** {title}")
                # Show all meaningful fields
                for key in ("subtitle", "question", "answer", "summary", "quote",
                            "text", "body", "formula", "cta", "note", "foot",
                            "banner", "desc", "pill", "bgWord", "flowline"):
                    val = p.get(key)
                    if val and isinstance(val, str):
                        st.markdown(f"**{key}:** {val}")
                # Show list content fields
                for field in ("items", "blocks", "sections", "rows", "paragraphs",
                              "lines", "strips", "levels", "bullets", "steps",
                              "nodes", "tags"):
                    val = p.get(field)
                    if val and isinstance(val, list):
                        for item in val:
                            if isinstance(item, dict):
                                text = item.get("text", item.get("desc", item.get("name", str(item))))
                                label = item.get("icon", item.get("tag", item.get("label", item.get("time", item.get("term", "")))))
                                st.markdown(f"- {label} {text}" if label else f"- {text}")
                            else:
                                st.markdown(f"- {item}")
                # Show compare fields
                for side in ("left", "right", "pros", "cons"):
                    val = p.get(side)
                    if val and isinstance(val, list):
                        side_title = p.get(f"{side}Title", side)
                        st.markdown(f"**{side_title}:**")
                        for item in val:
                            st.markdown(f"- {item}")

            with st.form("hitl_form", clear_on_submit=True):
                sf = _collect_per_slide_feedback(outline, _outline_label, _outline_detail)
                col1, col2 = st.columns(2)
                approve = col1.form_submit_button("✅ 全部通过", type="primary", use_container_width=True)
                send_fb = col2.form_submit_button("💬 提交反馈", use_container_width=True)

                if approve or send_fb:
                    if approve or not sf:
                        st.session_state.user_feedback = "approve"
                    else:
                        st.session_state.user_feedback = {"slide_feedback": sf}
                    st.session_state.phase = "running"
                    _run_step()
                    st.rerun()

    # ── hitl_2: Config — show config.json + per-slide feedback ──
    elif stage == "hitl_2":
        config = values.get("config", {})
        slides = config.get("slides", [])
        config_path = values.get("config_path", "")

        st.markdown(f"**Theme:** `{config.get('theme', '?')}`  |  **Slides:** {len(slides)}")
        if config_path:
            st.caption(f"📄 `{config_path}`")

        # Show full config.json (the main content at this stage)
        st.json(config)

        with st.form("hitl_form", clear_on_submit=True):
            feedback = st.text_area(
                "反馈（可按 slide 编号说明，留空 = 通过）",
                height=100,
                placeholder="例如: slide 3 太挤了 / slide 7 换个模板 / 整体配色不好",
            )

            col1, col2 = st.columns(2)
            approve = col1.form_submit_button("✅ 全部通过", type="primary", use_container_width=True)
            send_fb = col2.form_submit_button("💬 提交反馈", use_container_width=True)

            if approve or send_fb:
                if approve or not feedback.strip():
                    st.session_state.user_feedback = "approve"
                else:
                    st.session_state.user_feedback = {"feedback": feedback.strip()}
                st.session_state.phase = "running"
                _run_step()
                st.rerun()

    # ── hitl_3: AI-generated images ──
    elif stage == "hitl_3":
        image_paths = values.get("ai_image_paths", [])
        image_prompts = values.get("ai_image_prompts", [])
        if image_paths:
            cols = st.columns(min(len(image_paths), 3))
            for i, path in enumerate(image_paths):
                with cols[i % 3]:
                    if os.path.isfile(path):
                        caption = f"Image {i + 1}"
                        if i < len(image_prompts):
                            caption += f": {image_prompts[i][:40]}..."
                        st.image(path, caption=caption, use_container_width=True)
                    else:
                        st.warning(f"File not found: {path}")
        else:
            st.info("No AI images generated (no slides required images)")

        st.divider()
        with st.form("hitl_form", clear_on_submit=True):
            feedback = st.text_area("反馈（留空 = 通过）", height=80)
            col1, col2 = st.columns(2)
            approve = col1.form_submit_button("✅ 通过", type="primary", use_container_width=True)
            send_fb = col2.form_submit_button("💬 发送反馈", use_container_width=True)

            if approve or send_fb:
                st.session_state.user_feedback = feedback.strip() if send_fb and feedback.strip() else "approve"
                st.session_state.phase = "running"
                _run_step()
                st.rerun()

    # ── hitl_4: Score — per-slide feedback with rendered images ──
    elif stage == "hitl_4":
        score = values.get("quality_score", 0)
        grade = values.get("quality_grade", "?")
        issues = values.get("quality_issues", [])
        iteration = values.get("iteration", 0)
        breakdown = values.get("score_breakdown", [])
        slide_paths = values.get("slide_paths", [])
        config = values.get("config", {})
        slides = config.get("slides", [])

        llm_score_val = values.get("llm_score")
        llm_grade_val = values.get("llm_grade", "?")
        llm_dimensions = values.get("llm_dimensions", {})
        llm_critique = values.get("llm_critique", [])

        if llm_score_val is not None:
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Machine Score", f"{score}/100")
            col2.metric("LLM Score", f"{llm_score_val}/100")
            col3.metric("Grade", f"{grade} / {llm_grade_val}")
            col4.metric("Iteration", iteration)
            divergence = abs(score - llm_score_val)
            if divergence > 10:
                st.warning(f"Machine 和 LLM 评分差异较大 (Δ{divergence})，请重点关注 LLM 指出的问题。")
        else:
            col1, col2, col3 = st.columns(3)
            col1.metric("Quality Score", f"{score}/100")
            col2.metric("Grade", grade)
            col3.metric("Iteration", iteration)

        # LLM evaluation details
        if llm_dimensions:
            with st.expander("LLM 评估维度", expanded=False):
                dim_cols = st.columns(3)
                dim_names_cn = {
                    "visual_harmony": "视觉和谐",
                    "narrative_flow": "叙事节奏",
                    "template_diversity": "模板多样性",
                    "content_density": "内容密度",
                    "readability": "可读性",
                    "overall_impression": "整体印象",
                }
                for idx_d, (dim_key, dim_data) in enumerate(llm_dimensions.items()):
                    if isinstance(dim_data, dict):
                        cn_name = dim_names_cn.get(dim_key, dim_key)
                        dim_score = dim_data.get("score", 0)
                        dim_note = dim_data.get("note", "")
                        with dim_cols[idx_d % 3]:
                            st.metric(cn_name, f"{dim_score}")
                            if dim_note:
                                st.caption(dim_note)
        if llm_critique:
            with st.expander("LLM 主要问题", expanded=True):
                for issue in llm_critique:
                    st.markdown(f"- {issue}")

        num_slides = max(len(slides), len(slide_paths))
        with st.form("hitl_form"):
            # Per-slide review with rendered images
            for i in range(num_slides):
                slide = slides[i] if i < len(slides) else {}
                bd = breakdown[i] if i < len(breakdown) else {}
                slide_score = bd.get("score", "?")
                deductions = bd.get("deductions", [])
                title = slide.get("title", "")
                stype = slide.get("type", "?")

                label = f"Slide {i+1}: {stype} | {title} — Score: {slide_score}"
                with st.expander(label, expanded=(slide_score != "?" and slide_score < 80)):
                    img_col, info_col = st.columns([1, 1])
                    with img_col:
                        if i < len(slide_paths) and os.path.isfile(slide_paths[i]):
                            st.image(slide_paths[i], use_container_width=True)
                    with info_col:
                        if deductions:
                            st.markdown("**扣分:**")
                            for d in deductions:
                                st.markdown(f"- {d}")
                        else:
                            st.markdown("No issues")

                    st.text_input(
                        "反馈 (留空 = OK)",
                        key=f"slide_fb_{i}",
                        placeholder="例如: 太挤了 / 字太小 / 很好",
                    )

            # Collect feedback from form inputs
            col1, col2, col3 = st.columns(3)
            approve = col1.form_submit_button("✅ Approve", type="primary", use_container_width=True)
            redo_layout = col2.form_submit_button("🔄 重做排版", use_container_width=True)
            redo_text = col3.form_submit_button("📝 重做文案", use_container_width=True)

            if approve or redo_layout or redo_text:
                # Collect per-slide feedback (read before rerun clears form state)
                sf = {}
                for i in range(num_slides):
                    fb = st.session_state.get(f"slide_fb_{i}", "")
                    if fb and fb.strip():
                        sf[str(i)] = fb.strip()

                if approve:
                    st.session_state.user_feedback = "approve"
                elif redo_layout:
                    if sf:
                        st.session_state.user_feedback = {
                            "action": "redo_layout",
                            "slide_feedback": sf,
                        }
                    else:
                        st.session_state.user_feedback = {
                            "action": "redo_layout",
                            "feedback": "重新优化排版",
                        }
                else:
                    if sf:
                        st.session_state.user_feedback = {
                            "action": "redo_text",
                            "slide_feedback": sf,
                        }
                    else:
                        st.session_state.user_feedback = {
                            "action": "redo_text",
                            "feedback": "重新优化文案",
                        }

                st.session_state.phase = "running"
                _run_step()
                st.rerun()

elif st.session_state.phase == "done":
    values = st.session_state.final_state or {}
    _render_progress()

    st.markdown("### ✅ 生成完成!")

    # Score summary
    score = values.get("quality_score", 0)
    grade = values.get("quality_grade", "?")
    iteration = values.get("iteration", 0)
    llm_score_done = values.get("llm_score")
    llm_grade_done = values.get("llm_grade", "?")

    if llm_score_done is not None:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Machine Score", f"{score}/100")
        col2.metric("LLM Score", f"{llm_score_done}/100")
        col3.metric("Grade", f"{grade} / {llm_grade_done}")
        col4.metric("Iterations", iteration)
    else:
        col1, col2, col3 = st.columns(3)
        col1.metric("Quality Score", f"{score}/100")
        col2.metric("Grade", grade)
        col3.metric("Iterations", iteration)

    # Slides gallery
    slide_paths = values.get("slide_paths", [])
    if slide_paths:
        st.markdown("---")
        st.markdown("### 🖼️ Slides")
        cols = st.columns(min(len(slide_paths), 3))
        for i, path in enumerate(slide_paths):
            with cols[i % 3]:
                if os.path.isfile(path):
                    st.image(path, caption=f"Slide {i + 1}", use_container_width=True)

    # Quality issues
    issues = values.get("quality_issues", [])
    if issues:
        with st.expander(f"扣分明细 ({len(issues)} issues)"):
            for iss in issues:
                st.markdown(f"- {iss}")

    # ── Human feedback form ──
    run_id = values.get("run_id", "")
    if run_id:
        st.markdown("---")
        st.markdown("### 📊 评价本次生成")

        # Initialize feedback_submitted state
        if "feedback_submitted" not in st.session_state:
            st.session_state.feedback_submitted = False

        if st.session_state.feedback_submitted:
            st.success("反馈已保存! 感谢你的评价。")
        else:
            TAG_LABELS = {
                "too_small_text": "字太小",
                "too_crowded": "太拥挤",
                "too_empty": "太空",
                "bad_hierarchy": "层次差",
                "bad_alignment": "对齐差",
                "color_not_harmonious": "配色差",
                "no_focus": "没有视觉焦点",
                "good_balance": "平衡好",
                "good_readability": "可读性好",
                "good_visual_impact": "视觉冲击力强",
            }
            with st.form("feedback_form"):
                rating = st.slider("评分 (1=很差, 5=很好)", 1, 5, 3)
                tags = st.multiselect(
                    "原因标签 (可多选)",
                    options=REASON_TAGS,
                    format_func=lambda x: f"{TAG_LABELS.get(x, x)} ({x})",
                )
                note = st.text_area("备注 (可选)", height=60, placeholder="例如: 第3页太挤了")
                submitted = st.form_submit_button("💾 提交反馈", use_container_width=True)

                if submitted:
                    append_feedback_event(run_id, rating, tags, note.strip())
                    st.session_state.feedback_submitted = True
                    st.rerun()

    # Downloads
    st.markdown("---")
    st.markdown("### 📥 下载")
    dl_col1, dl_col2 = st.columns(2)

    config_path = values.get("config_path", "")
    if config_path and os.path.isfile(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            config_json = f.read()
        dl_col1.download_button(
            "⬇️ config.json",
            data=config_json,
            file_name="config.json",
            mime="application/json",
            use_container_width=True,
        )

    if slide_paths:
        zip_bytes = _make_zip(slide_paths)
        dl_col2.download_button(
            f"⬇️ Slides ZIP ({len(slide_paths)} files)",
            data=zip_bytes,
            file_name="slides.zip",
            mime="application/zip",
            use_container_width=True,
        )
