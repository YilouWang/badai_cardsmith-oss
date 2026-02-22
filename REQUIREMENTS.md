# Requirements

## Prerequisites

| Tool | Version | Check |
|------|---------|-------|
| Node.js | >= 18 | `node -v` |
| Python | >= 3.11 | `python --version` |
| Git | any | `git --version` |

## Node.js Dependencies

```bash
npm install
```

Installs: `puppeteer`, `commander`, `ajv` (see `package.json`).

Puppeteer will automatically download a Chromium binary on first install.

## Python Backend

### Core (pipeline only)

```bash
pip install -e backend/
```

Installs: `langgraph`, `langchain-google-genai`, `pydantic`, `requests`.

### Streamlit UI (optional)

```bash
pip install -e "backend/[ui]"
```

### Development tools (optional)

```bash
pip install -e "backend/[dev]"
```

Installs: `pytest`, `ruff`.

### Score calibration (optional)

```bash
pip install -e "backend/[learn]"
```

Installs: `scikit-learn`, `scipy`.

### Install everything

```bash
pip install -e "backend/[ui,dev,learn]"
```

## Environment Variables

Copy `.env.example` to `.env` and fill in your keys:

```bash
cp .env.example .env
```

| Variable | Required | Description |
|----------|----------|-------------|
| `GEMINI_API_KEY` | Yes | Google Gemini API key for LLM and image generation |
| `NOTION_API_KEY` | No | Notion API key (only if using Notion as content source) |
| `NOTION_PAGE_ID` | No | Notion page ID to read from |

## Verify Installation

```bash
# Node.js CLI
node bin/badai.js --help

# Template smoke test
npm test

# Python backend
python backend/run.py --help

# Python tests (requires dev extras)
cd backend && pytest
```
