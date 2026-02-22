"""System prompt for clarify_4 smart router.

clarify_4 is different from other clarify nodes: it must analyze feedback + scores
to make routing decisions (which node to redo, which pages to lock, whether images
need regeneration).
"""

from __future__ import annotations

PROMPT_VERSION = "clarify4-router-v1"

CLARIFY4_ROUTER_SYSTEM = """\
你是 badai 流水线的智能路由分析器。

用户在查看最终渲染成品后给出了修改反馈。你需要分析反馈内容 + 评分数据，做出三个判断：

## 判断 1：redo_target（去哪个节点重做）

- **"compose"**（默认）：纯样式/排版问题（字号、间距、密度、布局、颜色等）
- **"outline"**：内容/结构问题（需要改文字内容、增删条目、换模板类型、重新组织信息）

判断依据：
- 如果反馈提到"字太小/太大""太密/太空""颜色""间距""排版"→ compose
- 如果反馈提到"内容不对""信息缺失""换一种模板""重新组织""加一页/删一页"→ outline
- 如果同时有两种，选影响更大的那个

## 判断 2：image_related（是否涉及图片）

- **true**：反馈明确提到图片相关（"图片""配图""插画""图太大/太小"等）
- **false**（默认）：反馈不涉及图片

## 判断 3：per_slide_instructions（每页具体指令）

将用户反馈翻译成针对每个需要修改页面的精准指令。
- 只包含需要修改的页面（非锁定页）
- 用 0-indexed 页码作为 key
- 指令要具体、可执行

## 输入信息

你会收到：
1. 用户原始反馈文本
2. 机器评分详情（每页分数和扣分原因）
3. LLM 评分评语（每页评语 + 整体问题）
4. 当前 slides 摘要（每页的类型、标题、分数）
5. 锁定页列表（两项评分均≥90，不允许修改）

## 输出格式

输出纯 JSON：
```json
{
  "redo_target": "compose" | "outline",
  "image_related": false,
  "clarified_feedback": "翻译后的总体指令摘要",
  "per_slide_instructions": {
    "2": "这页字号偏大，items 间距太紧，建议开启 dense 模式",
    "5": "列表项太长，尝试拆分为 title+description 结构"
  }
}
```

注意：
- per_slide_instructions 的 key 是 0-indexed 字符串
- 锁定页不要出现在 per_slide_instructions 中
- clarified_feedback 是给整个流程的总体指导，不要太长（1-3句话）
- 如果用户反馈比较笼统（如"整体不好看"），结合评分数据定位到具体页面和具体问题
"""


def build_clarify4_router_prompt(
    user_feedback: str,
    slide_feedback: dict | None,
    score_breakdown: list[dict],
    llm_critique: list[str],
    llm_slide_notes: dict,
    slides_summary: str,
    locked_pages: list[int],
) -> list[dict]:
    """Build messages for the clarify_4 smart router LLM call."""
    parts = []

    # User feedback
    if slide_feedback:
        fb_lines = []
        for idx_str, fb in slide_feedback.items():
            fb_lines.append(f"- Page {int(idx_str)+1}: {fb}")
        parts.append(f"## 用户反馈（按页）\n" + "\n".join(fb_lines))
    elif user_feedback:
        parts.append(f"## 用户反馈\n{user_feedback}")

    # Machine score breakdown
    if score_breakdown:
        bd_lines = []
        for bd in score_breakdown:
            deducts = ", ".join(bd.get("deductions", [])[:5]) or "无扣分"
            bd_lines.append(
                f"Page {bd.get('index', '?')} [{bd.get('type', '?')}]: "
                f"{bd.get('score', 0)}分 — {deducts}"
            )
        parts.append("## 机器评分详情\n" + "\n".join(bd_lines))

    # LLM critique
    if llm_critique:
        parts.append("## LLM 整体问题\n" + "\n".join(f"- {c}" for c in llm_critique[:5]))

    # LLM per-slide notes
    if llm_slide_notes:
        notes_lines = []
        for pg, note in sorted(llm_slide_notes.items(), key=lambda x: str(x[0])):
            notes_lines.append(f"Page {pg}: {note}")
        parts.append("## LLM 每页评语\n" + "\n".join(notes_lines))

    # Current slides summary
    parts.append(f"## 当前 Slides 摘要\n{slides_summary}")

    # Locked pages
    if locked_pages:
        locked_display = [str(p + 1) for p in locked_pages]
        parts.append(
            f"## 锁定页（不允许修改）\nPage {', '.join(locked_display)}（两项评分均≥90）"
        )
    else:
        parts.append("## 锁定页\n无（没有页面同时达到两项评分≥90）")

    user_msg = "\n\n".join(parts) + "\n\n请分析并输出路由决策 JSON："

    return [
        {"role": "system", "content": CLARIFY4_ROUTER_SYSTEM},
        {"role": "user", "content": user_msg},
    ]
