"""LangGraph state schema for the badai pipeline."""

from __future__ import annotations

from typing import TypedDict


class BadaiState(TypedDict, total=False):
    # ── Input ──
    raw_text: str
    series: str
    notion_page_id: str  # optional: read from / write back to Notion

    # ── Outline (Step 1: category selection) ──
    category_outline: list[dict]  # [{page, category, title, summary, content_notes}]

    # ── Fill (Step 2: template selection + content) ──
    page_outline: list[dict]  # [{page, type, title, ...template-specific fields}]

    # ── Compose ──
    config: dict
    config_path: str

    # ── Image Pipeline ──
    ai_image_specs: list[dict]   # [{slide_index, prompt, pageNum}] from image_spec
    ai_image_paths: list[str]    # AI-generated image file paths
    ai_image_prompts: list[str]  # prompts used for each AI image

    # ── Contract (pre-render validation) ──
    contract_issues: list[str]  # errors from schema + semantic validation
    contract_retries: int       # how many times contract→compose has looped

    # ── Render ──
    output_dir: str
    slide_paths: list[str]

    # ── Score (machine) ──
    quality_score: int
    quality_grade: str
    quality_issues: list[str]
    score_breakdown: list[dict]  # per-slide: {index, type, score, deductions, metrics}

    # ── Score (LLM) ──
    llm_score: int              # 0-100 overall from multimodal LLM
    llm_grade: str              # same grading scale as machine
    llm_dimensions: dict        # {dim_name: {score, note}}
    llm_critique: list[str]     # top_issues list from LLM
    llm_slide_notes: dict       # {page_num_str: note} per-slide LLM评语
    llm_slide_scores: dict      # {page_num_str: int} per-slide LLM score 0-100

    # ── Learn ──
    run_id: str  # unique ID for feedback tracking

    # ── Selective Editing (approved snapshots) ──
    approved_page_outline: list[dict]   # hitl_1 snapshot for fill merge
    approved_image_specs: list[dict]    # hitl_3 snapshot for image reuse

    # ── Control ──
    iteration: int
    max_iterations: int
    human_feedback: str | None  # routing signal; paired with slide_feedback for per-slide feedback
    slide_feedback: dict  # per-slide feedback: {slide_index: "feedback text"}
    skip_hitl: list[str]
    redo_target: str | None  # "outline" | "compose" — set by clarify_4 smart router
    locked_pages: list[int]  # 0-indexed page indices locked (both scores ≥90)
    skip_image_pipeline: bool  # True = skip image_spec/gen/adapt on hitl_4 redo
