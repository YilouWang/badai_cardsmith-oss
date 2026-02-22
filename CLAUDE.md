# CLAUDE.md - Badai Cardsmith

> **Agent operating guide** (commands, HITL workflow, template constraints): see `.agent.md`
> This file covers **architecture and implementation details** for code contributors.

## Project Overview
AI-powered carousel/slide generator for social media (Xiaohongshu/RED). Dual-layer: Node.js CLI for rendering + Python LangGraph backend for AI-driven content generation with quality feedback loop.

## Architecture

### Node.js CLI (`bin/badai.js` -> `lib/cli/index.js`)
- **Rendering**: `lib/render.js` — Puppeteer-based PNG renderer (1080x1440, 2x DPI)
- **Templates**: `templates/` — 20 template types in `templates/page/*.js`, routed via `templates/index.js`, metadata in `templates/registry.js`
- **Quality**: `lib/quality/` — evaluate.js (Puppeteer visual analysis), score.js (scoring/grading)
- **Validation**: `lib/compose/validate_config.js` — AJV schema validation + template capacity checks
- **Schema**: `schema/config.schema.json` — JSON Schema for config format
- **Image styling**: Templates read `data.imageStyle` (maxW, maxH, radius, marginTop, opacity, overlay) from config. See `_illCss()` in `templates/page/text.js`.

### Python Backend (`backend/`)
- **Entry**: `backend/run.py` — CLI for LangGraph pipeline (auto mode, `--skip-hitl all`)
- **Step driver**: `backend/step_driver.py` — HITL step-by-step mode with SqliteSaver persistence
- **Pipeline** (`backend/badai_flow/graph.py`): 20 nodes
  ```
  notion_read → outline → fill → hitl_1 →(clarify_1→ outline | compose)
  → compose → contract →(fail→ compose | pass→ hitl_2)
  → hitl_2 →(clarify_2→ compose | image_spec)
  → image_spec → image_gen → hitl_3 →(clarify_3→ image_spec | image_adapt)
  → image_adapt → render → score → llm_score → hitl_4 →(approve→ learn_log→END | clarify_4→ outline|compose)
  ```
- **Clarify nodes**: Each HITL node has a paired clarify node that uses LLM to translate raw user feedback into precise, actionable instructions
- **Image pipeline**: 3 nodes — `image_spec.py` (LLM designs prompts), `image_gen.py` (Gemini API generates), `image_adapt.py` (multimodal LLM adjusts config for visual harmony)
- **LLM**: Gemini 2.5 Flash via `langchain-google-genai`
- **Contract**: `nodes/contract.py` — Pre-render validation via `badai validate` + `badai check`, max 2 retries. Runs BEFORE hitl_2 to avoid wasting approved images on schema errors.
- **Bridge**: `cli_bridge.py` calls Node.js CLI (`badai render`, `badai score`, `badai validate`, `badai check`) as subprocess
- **Registry**: `registry_loader.py` extracts templates/registry.js as JSON, caches in `registry_cache.json`
- **Logging**: `log.py` with timestamped log files in `logs/` dir. `VERBOSE_LLM=True` dumps full prompts/responses. Resume appends to same log file.

### Data Flow
```
Raw Text → outline (LLM: categories) → fill (LLM: templates + content, batch) → page_outline
→ compose (LLM: styling, per-slide) → contract (validate) → config.json
→ image_spec (LLM: design prompts) → image_gen (Gemini API) → AI images
→ image_adapt (multimodal LLM: adjust config imageStyle for images) → render (Puppeteer) → PNG slides
→ score (machine rules) → llm_score (multimodal LLM evaluation) → user review → learn_log → END
```

### Three-Layer Scoring & Feedback Loop
Pipeline uses three complementary scoring layers:

| Layer | Who | What it Sees | Cost |
|-------|-----|-------------|------|
| **Machine Score** | `score.js` rules | Pixel metrics: overflow, font size, blank ratio, template monotony | 0 |
| **LLM Score** | `llm_score` node | All rendered PNGs: visual harmony, narrative flow, diversity, density | ~0.02$/call |
| **User Score** | Human rating (1-5) | Everything — ground truth, but sparse and slow | Most expensive |

**Feedback loop**:
- Machine + LLM scores are recorded per run in `feedback/feedback.jsonl`
- User scores (via Streamlit UI) calibrate the other two layers:
  - `calibrate.py`: Ridge regression adjusts machine score weights from user ratings
  - `feedback_digest.py`: Aggregates patterns into prompt-injectable digests (<500 tokens each)
- `feedback_digest` is injected into outline/fill/compose/llm_score prompts, giving the pipeline memory
- Digest is cached with fingerprint; invalidates when feedback.jsonl changes

**Cross-slide scoring rules** (in `score.js`):
- `templateMonotony`: Same template type >3 times → penalty (per_item: 4, cap: 15)
- `consecutiveDupe`: Adjacent slides same type → penalty (per_item: 5, cap: 15)
- Applied after per-slide scores, subtracted from overall average

## Key Directories
- `series/` — Series positioning guides (productivity.md)
- `themes/` — Design token JSON files (productivity.json)
- `configs/` — Config files, `config.demo.json` is the demo config
- `docs/` — CONFIG_SPEC.md, TEMPLATES_PARAMS.md, QUALITY_RULES.md
- `logs/` — Timestamped pipeline logs (pipeline_YYYYMMDD_HHMMSS.log)
- `feedback/` — feedback.jsonl event stream (run records + human ratings), digest_cache.json

## Dependencies
- **Node.js**: commander, puppeteer, ajv
- **Python**: langgraph>=0.4, langchain-google-genai>=2.1, pydantic>=2.0, streamlit>=1.30, requests

## Important Notes
- `render.js` lives at `lib/render.js` (moved from root). CLI commands reference it via `require('../../render')`.
- `package.json` main is `lib/render.js`, scripts.render is `node lib/render.js`
- Only one series/theme: `productivity`
- `.env` must be created from `.env.example` — never commit `.env`
- Quality scoring: A(90+), B(80-89), C(70-79), D(60-69), F(<60). Pipeline retries if < 80.
- Fill node uses batch mode: single LLM call for all slides, with selective retry for validation failures.
- Contract runs before hitl_2 (not after images), preventing wasted image generation on schema errors.
- image_adapt uses multimodal LLM (base64 images in HumanMessage content parts) to set imageStyle params.
- llm_score uses multimodal LLM (all rendered PNGs as base64) for semantic quality evaluation (6 dimensions).
- feedback_digest.py aggregates feedback.jsonl into concise summaries injected into LLM prompts; cached via md5 fingerprint.
- Step driver uses SqliteSaver for checkpoint persistence. Logs go to `logs/` with timestamps, append on resume.
