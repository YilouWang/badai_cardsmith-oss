# badai_cardsmith

> **AI Agent?** This README is for humans. Your operating guide is **`.agent.md`** — read that instead.
> Quick command cheat sheet: `skill.md`. Codebase architecture: `CLAUDE.md`.

**Badai Cardsmith** 是一个开源的社交媒体图文生成工具，主要面向小红书等平台的多图轮播场景。

输入一段文案或一个 Notion 页面链接，它会自动完成内容拆解、模板选择、排版生成、AI 配图、渲染出图的全流程，输出 9 张 1080x1440 的 PNG 图片。底层由 Python（LangGraph 编排 + Gemini 大模型）和 Node.js（Puppeteer 渲染 + 20 套 HTML 模板）两层构成。

与一般"生成即结束"的工具不同，它内置了一套质量闭环：Puppeteer 对每张图做 DOM 级分析，按 13 条规则打分（溢出、字号、间距、留白等），低于 80 分自动重试并将扣分原因反馈给大模型修正。渲染前还有契约检查节点做 schema 校验和语义容量检查，尽量在渲染前拦截问题。

流程中设有 4 个人机协作节点，用户可以在大纲、排版、配图、终审环节介入反馈，也可以全部跳过让管线自动跑完。每个节点配有一个 clarify 模块，用大模型把模糊反馈翻译成精确指令。

项目还提供了一套学习机制：每次运行的指标和用户评分写入 JSONL 日志，积累足够数据后可通过 Ridge 回归校准评分权重，让机器打分逐渐贴近你的审美偏好。

支持 Streamlit 可视化界面操作，也支持纯 CLI + JSON 的方式供 AI Agent 直接调用。MIT 协议，开箱即用。

---

## 核心特性

### 质量闭环
```
文案 → 大纲 → 填充 → 排版 → AI生图 → 契约检查 → 渲染 → 评分 ──→ 完成
        ↑       ↑      ↑                  │                │
        └───────└──────└── 自动重试或用户反馈 ──────────────┘
```
基于 Puppeteer 的 DOM 分析，按 13 条规则对每页打分 0-100（字号、间距、溢出、重叠、留白）。低于 80 分？自动重试并反馈扣分问题。**契约检查节点**在渲染前验证 config（JSON schema + 语义容量检查），提前拦截错误 —— 最大重试后未解决的问题会写入质量报告，绝不静默吞掉。**AI 生图失败**会在每页明确标记而非隐藏。用户可在终审时选择：批准 / 重做排版 / 重做文案 —— **clarify LLM** 将模糊反馈转化为精准指令。

### 学习系统
```
pipeline 运行 → score_breakdown (每页原始指标) → feedback.jsonl
                                                       ↓
人类评分 (1-5 星 + 标签) ──────────────────────→ feedback.jsonl
                                                       ↓
calibrate.py (Ridge 回归) → weights/v1.json → score.js 读取新权重
```
每次运行都会将每页原始指标（溢出数、最小字号、留白比等）和 **prompt 版本号** 写入 append-only JSONL 事件流。在 Streamlit UI 中打分。积累 10+ 条评分数据后，`calibrate.py` 通过 Ridge 回归对齐机器分与人类评分 —— 同时内置 Goodhart 防护，确保安全关键规则（字号下限、安全区）永不放松。Prompt 版本追踪让你能关联质量变化与具体 prompt 修改。

### 20 套 HTML 模板
8 大类 —— 封面、文本、列表、对比、时间线、KPI、引用、结尾 —— 每类多种变体。纯 HTML/CSS，可读可扩展。

### 设计令牌（唯一真相源）
`templates/core/tokens.js` 是画布尺寸、字号范围、间距、安全区和布局约束的唯一真相源。Puppeteer 渲染器（视口）、质量评分器（分析 + 扣分）、模板基础样式（body CSS）均从此文件读取。新增模板应引用 token 值而非硬编码。

### 人机协作 (HITL)
4 个可选审核节点，基于 LangGraph `interrupt()`，每个节点后跟一个 **clarify 节点**（LLM 反馈精炼器）：

| 节点 | 时机 | 审核内容 | 重做目标 |
|---|---|---|---|
| hitl_1 | 大纲+填充后 | 页面大纲（含模板选择） | → 重新大纲+填充 |
| hitl_2 | 排版后 | config/排版 | → 重新排版 |
| hitl_3 | AI生图后 | AI 生成的图片 (Gemini) | → 重新生图 |
| hitl_4 | 渲染+评分后 | 渲染图片 + 质量分数 | → 重新大纲 / 重新排版 |

可用 `--skip-hitl` 跳过任意或全部节点。

### 评分权重
评分规则存储在 `lib/quality/weights/active.json`，不是硬编码。校准产生版本化的权重文件（`v0.json`、`v1.json`...），支持回滚。评分引擎启动时读取 `active.json`。

### Notion 集成
直接从 Notion 页面读取文案。以 Notion 为内容来源。

---

## 两种使用方式

### 给人用：Streamlit UI

运行 `streamlit run app.py` — 可视化界面，粘贴文案或 Notion URL，选主题，勾选要审核的节点，点击运行。每个 HITL 节点会暂停并展示当前输出，你可以批准或输入反馈。最终渲染完成后看到幻灯片、质量分数和反馈评分表单（1-5 星 + 标签）。全程点击操作。

### 给 Agent 用：CLI + 结构化 I/O

把项目 clone 到你的 AI 编程 Agent 工作区（Claude Code、Codex、Cursor 等），让 Agent 来驱动：

```bash
# Agent 运行完整管线
python backend/run.py --text "..." --series productivity --skip-hitl all

# 或使用底层 CLI 工具
node bin/badai.js render <config>     # 渲染 → PNG
node bin/badai.js score <config>      # 评分 → JSON 输出到 stdout
node bin/badai.js validate <config>   # schema 校验 → JSON 输出到 stdout
node bin/badai.js check <config>      # 语义容量检查 → JSON 输出到 stdout
```

每个命令读 JSON、写 JSON。Agent 可以：运行管线、从 stdout 读取质量分数、检查 `quality_score.json` 查看每页扣分明细、编辑 `config.json` 修复问题、重新渲染、循环迭代 —— 不需要浏览器或 GUI。HITL 节点变成可选；**Agent 本身就是 human in the loop**。

---

## 快速开始

### 前置要求
- Node.js >= 18
- Python >= 3.11
- Gemini API key

### 安装

```bash
git clone https://github.com/nicyou/badai_cardsmith.git
cd badai_cardsmith

npm install
pip install -e backend/
```

### 配置

```bash
cp .env.example .env
# 填入你的 API key：
#   GEMINI_API_KEY=your_key_here
#   NOTION_API_KEY=ntn_xxx          (可选)
```

### 运行

```bash
# 全自动 — 生成、评分、低于80分自动重试
python backend/run.py --text "你的文案" --series productivity --skip-hitl all

# 从 Notion 读取
python backend/run.py --notion-page "https://notion.so/your-page-id" --series productivity --skip-hitl all

# 带人工审核（每个节点暂停）
python backend/run.py --text "你的文案" --series productivity

# Streamlit UI（含反馈评分表单）
python -m streamlit run app.py
```

### 评分与校准

```bash
# 跑完 pipeline 后，在 Streamlit UI 中给输出打分（1-5 星 + 标签）
# 或继续跑更多文案积累数据

# 积累 10+ 条评分后：
pip install scikit-learn scipy          # 一次性安装
python backend/calibrate.py             # 拟合权重，输出 v1.json
python backend/calibrate.py --dry-run   # 只看报告，不写文件
python backend/calibrate.py --eval      # Spearman 相关系数对比
python backend/calibrate.py --rollback v0  # 回滚校准
```

### 命令行工具

```bash
node bin/badai.js render configs/config.demo.json      # 渲染
node bin/badai.js validate configs/config.demo.json    # schema 校验
node bin/badai.js check configs/config.demo.json       # 语义容量检查
node bin/badai.js quality configs/config.demo.json     # 质量分析
node bin/badai.js score configs/config.demo.json       # 评分报告
```

---

## 架构

```
┌─────────────────────────────────────────────────────────────────┐
│  Python 后端 (LangGraph, 20 节点)                                 │
│                                                                  │
│  notion读取 → 大纲 → 填充 → hitl_1 → 排版 → 契约检查 → hitl_2     │
│  → 图片设计 → AI生图 → hitl_3 → 图片适配 → 渲染                    │
│  → 机器评分 → LLM评分 → hitl_4 → 学习日志 → 结束                   │
│  或 → clarify → 重新大纲/排版 (重做)                               │
│                                                                  │
│  三步生成：大纲(类别) → 填充(模板+内容,批量) → 排版(样式)           │
│  契约检查在 hitl_2 之前校验 config                                  │
│  三层评分：机器规则 → LLM多模态 → 用户评分                          │
│  每个 hitl 后跟 clarify 节点 (LLM 反馈精炼器)                      │
│  skip-hitl 模式下低于 80 分自动重试                                 │
│  learn_log 写入 feedback.jsonl 供校准使用                           │
└──────────────┬──────────────────────────────────────────────────┘
               │ subprocess (仅渲染+评分)
┌──────────────▼──────────────────────────────────────────────────┐
│  Node.js 引擎                                                    │
│                                                                  │
│  20 套 HTML 模板 → Puppeteer 渲染 → PNG                           │
│  config 校验 → 质量分析 → 评分                                     │
│  从 lib/quality/weights/active.json 读取权重                       │
└─────────────────────────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────────┐
│  校准回路                                                        │
│                                                                  │
│  feedback.jsonl (运行指标 + 人类评分)                              │
│  → calibrate.py (Ridge 回归 + Goodhart 防护)                      │
│  → weights/vN.json → active.json → score.js                      │
└─────────────────────────────────────────────────────────────────┘
```

| 层 | 技术 | 职责 |
|---|---|---|
| 编排 | LangGraph (Python) | 流程控制、HITL、clarify、状态管理 |
| LLM | Gemini 2.5 Flash | 文案分析、config 生成、反馈精炼、质量评估 |
| AI 生图 | Gemini API (Python) | 图片设计(image_spec) → 生成(image_gen) → 适配(image_adapt) |
| 渲染 | Puppeteer (Node.js) | HTML → PNG，1080x1440 @2x |
| 质量 | 机器规则 + LLM多模态 + 外部权重 | 三层评分，0-100 |
| 校准 | scikit-learn (Python) | Ridge 回归拟合人类反馈，约束化权重更新 |
| 模板 | 纯 HTML/CSS | 20 套模板 + 设计令牌 |
| 内容来源 | Notion API | 读取输入文案 |

---

## 项目结构

```
badai_cardsmith/
├── app.py                   Streamlit UI（pipeline + 反馈评分）
├── bin/badai.js              CLI 入口
├── lib/
│   ├── render.js             Puppeteer 渲染引擎
│   ├── cli/                  CLI 命令
│   ├── compose/              Config 校验与修复
│   └── quality/
│       ├── evaluate.js       DOM 分析 (Puppeteer)
│       ├── score.js          评分引擎（读取 weights/）
│       └── weights/          评分权重配置
│           ├── v0.json       基线权重（永不修改）
│           └── active.json   当前权重（校准时更新）
├── templates/
│   ├── registry.js           20 个模板及元数据
│   ├── core/                 共享 HTML + 设计令牌
│   └── page/                 模板实现 (8 大类)
├── backend/
│   ├── run.py                Pipeline CLI 入口
│   ├── step_driver.py        HITL 步进模式 (SqliteSaver)
│   ├── calibrate.py          权重校准脚本
│   └── badai_flow/
│       ├── graph.py          LangGraph pipeline (20 节点)
│       ├── state.py          Pipeline 状态定义
│       ├── log.py            统一日志模块
│       ├── feedback.py       Append-only JSONL 事件流
│       ├── feedback_digest.py  反馈摘要聚合（注入 LLM prompts）
│       ├── nodes/            outline, fill, compose, contract, clarify (x4),
│       │                     image_spec, image_gen, image_adapt,
│       │                     render, score, llm_score, review (HITL x4), learn_log
│       └── prompts/          LLM 节点系统提示词（带版本追踪）
├── configs/                  示例配置
├── series/                   系列定位文档
├── themes/                   设计令牌 + 品牌信息
├── schema/                   Config JSON Schema
└── docs/                     CONFIG_SPEC, TEMPLATES_PARAMS, QUALITY_RULES
```

---

## 评分规则

13 条每页扣分规则 + 2 条跨页规则，100 分制：

| 维度 | 规则 | 上限 |
|---|---|---|
| 布局 | overflow, safeArea, overlap | -50 |
| 字号 | minFont_floor (-25), minFont_low (-12), smallText | -20 |
| 强调色 | noAccent (-6), accentOveruse | -12 |
| 间距 | titleBodyClose (-10), titleBodyFar (-5) | — |
| 排版 | orphan | -15 |
| 留白 | blank (-10) | — |
| **跨页** | templateMonotony (-4/excess, cap -15), consecutiveDupe (-5/pair, cap -15) | -30 |

等级：**A** (90+), **B** (80-89), **C** (70-79), **D** (60-69), **F** (<60)

所有扣分值可通过 `weights/active.json` 配置。

---

## 添加模板

1. 在 `templates/page/*.js` 中新建模板函数
2. 在 `templates/registry.js` 注册，填写元数据（`maxItems`、`textDensity`、`bestFor`）
3. 质量评分器和 LLM 生成器会自动识别新模板

---

## 路线图

- **更多模板** — 社区贡献新模板和变体
- **多 Agent 内容生产** — 规划 Agent 分解选题，子 Agent 搜集资料、生产内容，再输入当前 pipeline
- **多模型支持** — 节点级别的 LLM 供应商抽象，可在 Gemini、OpenAI、Claude 间切换
- **模板进化** — 从高分模式中自动生成新模板

---

## 许可证

MIT

---
---

# badai_cardsmith (English)

**The only open-source carousel generator that learns from your taste.**

20 templates. Three-layer scoring. Iterative refinement. Human feedback. Weight calibration.

---

## What is this?

badai_cardsmith turns raw text into publish-ready social media carousels (Xiaohongshu / Instagram / LinkedIn). Unlike other generators that produce output and call it done, cardsmith **scores every render, iterates until quality passes, collects your feedback, and calibrates its scoring to match your aesthetic preferences**.

The more you use it, the smarter it gets.

## Features

### Quality Loop
```
text → outline → fill → compose → contract → image pipeline → render → score ──→ done
         ↑         ↑       ↑                      │                     │
         └─────────└───────└── auto-retry or user feedback ──────────────┘
```
Puppeteer-based DOM analysis scores each slide 0-100 across 13 rules (font size, spacing, overflow, overlap, blank area). Below 80? Auto-retry with issue feedback. A **contract node** validates config before rendering (JSON schema + semantic capacity checks), catching errors early — unresolved issues after max retries are surfaced in the quality report, never silently swallowed. **Image generation failures** are explicitly marked per-slide rather than hidden. At the final review, users can approve, redo layout, or redo text — a **clarify LLM** translates vague feedback into precise instructions.

### Learning System
```
pipeline run → score_breakdown (per-slide metrics) → feedback.jsonl
                                                          ↓
human rating (1-5 stars + tags) ─────────────────→ feedback.jsonl
                                                          ↓
calibrate.py (Ridge regression) → weights/v1.json → score.js reads new weights
```
Every run logs per-slide raw metrics (overflow count, min font size, blank ratio, etc.) and **prompt versions** to an append-only JSONL event stream. Rate the output in the Streamlit UI. After 10+ rated runs, `calibrate.py` fits a Ridge regression to align machine scores with your ratings — with Goodhart protection so safety-critical rules (font floors, safe areas) never get relaxed. Prompt version tracking lets you correlate quality changes with specific prompt edits.

### 20 HTML Templates
8 categories — cover, text, list, compare, timeline, kpi, quote, ending — each with multiple variants. Pure HTML/CSS, easy to read and extend.

### Design Tokens (Single Source of Truth)
`templates/core/tokens.js` is the single source of truth for canvas size, font size ranges, spacing, safe areas, and layout constraints. It is consumed by the Puppeteer renderer (viewport), quality scorer (analysis + penalties), and template base styles (body CSS). New templates should import token values instead of hardcoding.

### Human-in-the-Loop
4 optional checkpoints powered by LangGraph `interrupt()`, each backed by a **clarify node** that refines raw feedback into actionable instructions:

| Checkpoint | When | What you review | Redo target |
|---|---|---|---|
| hitl_1 | After outline + fill | Page outline with templates | → outline + fill |
| hitl_2 | After compose | Generated config/layout | → compose |
| hitl_3 | After image_gen | AI-generated images (Gemini) | → image_gen |
| hitl_4 | After render + score | Rendered PNGs + quality score | → outline or compose |

Skip any or all with `--skip-hitl`.

### Scoring Weights
Scoring rules live in `lib/quality/weights/active.json` — not hardcoded. Calibration produces versioned weight files (`v0.json`, `v1.json`, ...) with rollback support. The scoring engine reads `active.json` at startup.

### Notion Integration
Read content directly from a Notion page. Use Notion as your content source.

---

## Two Ways to Use

### For Humans: Streamlit UI

Launch `streamlit run app.py` — a visual interface where you paste text or a Notion URL, pick a theme, toggle which checkpoints to review, and click Run. At each HITL checkpoint the pipeline pauses and shows you the current output; you approve or type feedback. After the final render you see the slides, the quality score, and a feedback form (1-5 stars + tags). Everything is point-and-click.

### For Agents: CLI + structured I/O

Clone the repo into your AI coding agent's workspace (Claude Code, Codex, Cursor, etc.) and let the agent drive:

```bash
# The agent runs the full pipeline
python backend/run.py --text "..." --series productivity --skip-hitl all

# Or uses the low-level CLI tools
node bin/badai.js render <config>     # render slides → PNG
node bin/badai.js score <config>      # score → JSON to stdout
node bin/badai.js validate <config>   # schema validation → JSON to stdout
node bin/badai.js check <config>      # semantic capacity check → JSON to stdout
```

Every command reads JSON and writes JSON. An agent can: run the pipeline, read the quality score from stdout, inspect `quality_score.json` for per-slide breakdown, edit `config.json` to fix issues, re-render, and iterate — all without a browser or GUI. The HITL checkpoints become optional; the agent *is* the human in the loop.

---

## Quick Start

### Prerequisites
- Node.js >= 18
- Python >= 3.11
- A Gemini API key

### Install

```bash
git clone https://github.com/nicyou/badai_cardsmith.git
cd badai_cardsmith

npm install
pip install -e backend/
```

### Configure

```bash
cp .env.example .env
# Fill in your keys:
#   GEMINI_API_KEY=your_key_here
#   NOTION_API_KEY=ntn_xxx          (optional)
```

### Run

```bash
# Full auto — generates, scores, auto-retries if < 80
python backend/run.py --text "Your article text" --series productivity --skip-hitl all

# From Notion
python backend/run.py --notion-page "https://notion.so/your-page-id" --series productivity --skip-hitl all

# With human review at every checkpoint
python backend/run.py --text "Your article text" --series productivity

# Streamlit UI (includes feedback rating form)
python -m streamlit run app.py
```

### Rate & Calibrate

```bash
# After running the pipeline, rate outputs in the Streamlit UI (1-5 stars + tags)
# Or run more pipelines to accumulate data

# When you have 10+ rated runs:
pip install scikit-learn scipy          # one-time
python backend/calibrate.py             # fit weights, write v1.json
python backend/calibrate.py --dry-run   # preview only
python backend/calibrate.py --eval      # Spearman correlation report
python backend/calibrate.py --rollback v0  # undo calibration
```

### CLI Tools

```bash
node bin/badai.js render configs/config.demo.json      # Render slides
node bin/badai.js validate configs/config.demo.json    # Schema validation
node bin/badai.js check configs/config.demo.json       # Semantic capacity check
node bin/badai.js quality configs/config.demo.json     # Analyze quality
node bin/badai.js score configs/config.demo.json       # Score report
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│  Python Backend (LangGraph, 20 nodes)                            │
│                                                                  │
│  notion_read → outline → fill → hitl_1 → compose → contract     │
│  → hitl_2 → image_spec → image_gen → hitl_3 → image_adapt       │
│  → render → score → llm_score → hitl_4 → learn_log → END        │
│  or → clarify → outline/compose (redo)                           │
│                                                                  │
│  3-step generation: outline (categories) → fill (templates,      │
│    batch) → compose (styling)                                    │
│  Contract validates config BEFORE hitl_2 and image generation    │
│  3-node image pipeline: spec → gen → adapt                       │
│  Three-layer scoring: machine → LLM multimodal → user           │
│  Each hitl has a paired clarify node (LLM feedback refiner)      │
│  Auto-retry when score < 80 in skip-hitl mode                    │
│  learn_log writes to feedback.jsonl for calibration              │
└──────────────┬──────────────────────────────────────────────────┘
               │ subprocess (render + score only)
┌──────────────▼──────────────────────────────────────────────────┐
│  Node.js Engine                                                  │
│                                                                  │
│  20 HTML templates → Puppeteer render → PNG                      │
│  config validation → quality analysis → scoring                  │
│  Reads weights from lib/quality/weights/active.json              │
└─────────────────────────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────────┐
│  Calibration Loop                                                │
│                                                                  │
│  feedback.jsonl (run metrics + human ratings)                    │
│  → calibrate.py (Ridge regression + Goodhart protection)         │
│  → weights/vN.json → active.json → score.js                     │
└─────────────────────────────────────────────────────────────────┘
```

| Layer | Tech | Role |
|---|---|---|
| Orchestration | LangGraph (Python) | Pipeline flow, HITL, clarify, state management |
| LLM | Gemini 2.5 Flash | Text analysis, config generation, feedback clarification, quality evaluation |
| Image Pipeline | Gemini API (Python) | image_spec (design) → image_gen (generate) → image_adapt (fit to layout) |
| Rendering | Puppeteer (Node.js) | HTML → PNG at 1080x1440 @2x |
| Quality | Machine rules + LLM multimodal + external weights | Three-layer scoring, 0-100 |
| Calibration | scikit-learn (Python) | Ridge regression on human feedback, constrained weight updates |
| Templates | Pure HTML/CSS | 20 templates with design tokens |
| Content Source | Notion API | Read input content |

---

## Project Structure

```
badai_cardsmith/
├── app.py                   Streamlit UI (pipeline + feedback rating)
├── bin/badai.js              CLI entry point
├── lib/
│   ├── render.js             Puppeteer rendering engine
│   ├── cli/                  CLI commands
│   ├── compose/              Config validation & fixing
│   └── quality/
│       ├── evaluate.js       DOM analysis (Puppeteer)
│       ├── score.js          Scoring engine (reads weights/)
│       └── weights/          Scoring weight configs
│           ├── v0.json       Baseline weights (never modified)
│           └── active.json   Current weights (updated by calibration)
├── templates/
│   ├── registry.js           20 templates with metadata
│   ├── core/                 Shared HTML + design tokens
│   └── page/                 Template implementations (8 categories)
├── backend/
│   ├── run.py                Pipeline CLI entry point
│   ├── step_driver.py        HITL step driver (SqliteSaver)
│   ├── calibrate.py          Weight calibration script
│   └── badai_flow/
│       ├── graph.py          LangGraph pipeline (20 nodes)
│       ├── state.py          Pipeline state schema
│       ├── log.py            Unified logging module
│       ├── feedback.py       Append-only JSONL event stream
│       ├── feedback_digest.py  Feedback aggregation into prompt digests
│       ├── nodes/            outline, fill, compose, contract, clarify (x4),
│       │                     image_spec, image_gen, image_adapt,
│       │                     render, score, llm_score, review (HITL x4), learn_log
│       └── prompts/          System prompts for LLM nodes (version-tracked)
├── configs/                  Demo config
├── series/                   Series positioning guides
├── themes/                   Design tokens + branding
├── schema/                   Config JSON schema
└── docs/                     CONFIG_SPEC, TEMPLATES_PARAMS, QUALITY_RULES
```

---

## Scoring Rules

13 per-slide deduction rules + 2 cross-slide rules, 100-point base:

| Group | Rules | Cap |
|---|---|---|
| Layout | overflow, safeArea, overlap | -50 |
| Font Size | minFont_floor (-25), minFont_low (-12), smallText | -20 |
| Accent Color | noAccent (-6), accentOveruse | -12 |
| Spacing | titleBodyClose (-10), titleBodyFar (-5) | — |
| Typography | orphan | -15 |
| Blank Space | blank (-10) | — |
| **Cross-slide** | templateMonotony (-4/excess, cap -15), consecutiveDupe (-5/pair, cap -15) | -30 |

Grades: **A** (90+), **B** (80-89), **C** (70-79), **D** (60-69), **F** (<60)

All penalty values are configurable via `weights/active.json`.

---

## Adding Templates

1. Create a new function in `templates/page/*.js`
2. Register it in `templates/registry.js` with metadata (`maxItems`, `textDensity`, `bestFor`)
3. Quality scorer and LLM composer pick it up automatically

---

## Roadmap

- **More Templates** — Community-contributed templates and variants
- **Multi-Agent Content Pipeline** — Plan agent decomposes a topic, sub-agents research and produce content, feeding into the current pipeline
- **Multi-LLM Support** — Provider abstraction to swap between Gemini, OpenAI, and Claude per node
- **Template Evolution** — Auto-generate new templates from high-scoring patterns

---

## License

MIT
