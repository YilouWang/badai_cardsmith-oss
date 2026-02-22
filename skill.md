# skill.md — Quick Reference Card

> **First time here?** Read `.agent.md` first — it's the full agent operating guide
> with HITL workflow, template constraints, scoring details, and feedback examples.
>
> This file is a condensed cheat sheet. Use it for quick command/format lookup
> after you've read `.agent.md` once.

## Commands

```bash
# Auto mode (no human review)
python backend/run.py --text "文案" --series productivity --skip-hitl all

# HITL step mode
python backend/step_driver.py start --notion-page "<url>" --series productivity
python backend/step_driver.py status
python backend/step_driver.py resume --response approve
python backend/step_driver.py resume --response "页5太空了"
python backend/step_driver.py resume --response-file fb.json
python backend/step_driver.py dump --field config

# Node.js CLI
node bin/badai.js render <config>
node bin/badai.js score <config>
node bin/badai.js validate <config>

# Calibration
python backend/calibrate.py --dry-run
```

## Pipeline (20 nodes)

```
notion_read → outline → fill → hitl_1 → compose → contract → hitl_2
→ image_spec → image_gen → hitl_3 → image_adapt → render
→ score → llm_score → hitl_4 → learn_log → END
```

## HITL Quick Reference

| HITL | Reviews | Can Change | Cannot Change |
|------|---------|-----------|---------------|
| hitl_1 | page_outline | Template type, content, flow | Styling (not yet) |
| hitl_2 | config.json | dense/columns/font/tone/imagePrompt | Template type, content text |
| hitl_3 | AI images | Image style/mood | Slide content/layout |
| hitl_4 | PNGs + scores | Route to outline OR compose | Direct config edit |

## Feedback Formats

```bash
# Text
--response "页3列表太少"

# Per-slide JSON
{"slide_feedback": {"2": "太空了", "6": "加配图"}}

# hitl_4 route to outline
{"action": "redo_text", "feedback": "页5和页6合并"}
```

## Key Constraints

- **9 slides** per carousel, **1080x1440** @2x
- **Max 2 AI images** per carousel
- **cover.hero cannot have images** — use cover.image instead (hitl_1 only)
- Series: `productivity`
- Score < 80 → auto-retry
- Grades: A(90+) B(80+) C(70+) D(60+) F(<60)
