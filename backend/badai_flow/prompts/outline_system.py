"""System prompt for the outline (text → category outline) step.

Step 1 of progressive disclosure: pick category per page, no template details.
"""

from __future__ import annotations

from collections import Counter

PROMPT_VERSION = "outline-v2"

# Category descriptions — what each category is for (brief, human-written)
CATEGORY_DESCRIPTIONS: dict[str, str] = {
    "cover": "封面：大标题+副标题，第一印象",
    "text": "文本/引言/高亮：段落、金句、提示卡片、展示页",
    "list": "列表/卡片/步骤：多条要点、分类卡片、网格",
    "compare": "对比/正反面：两列对比、优缺点",
    "timeline": "时间线/流程：按时间或步骤排列",
    "kpi": "数据展示：关键数字、统计面板",
    "quote": "引用：名人名言、金句卡片",
    "ending": "结尾：总结页、CTA行动号召、问答气泡、对话卡片",
}


def _build_category_table(registry: dict) -> str:
    """Build the category table dynamically from registry."""
    counts: Counter[str] = Counter()
    for meta in registry.values():
        cat = meta.get("category", "")
        if cat:
            counts[cat] += 1

    # Ordered by the canonical description list; unknown categories appended
    ordered_cats = list(CATEGORY_DESCRIPTIONS.keys())
    for cat in counts:
        if cat not in ordered_cats:
            ordered_cats.append(cat)

    lines = ["| 类型 | 模板数 | 说明 |", "|------|--------|------|"]
    for cat in ordered_cats:
        n = counts.get(cat, 0)
        desc = CATEGORY_DESCRIPTIONS.get(cat, cat)
        lines.append(f"| {cat} | {n} | {desc} |")
    return "\n".join(lines)


OUTLINE_SYSTEM_TEMPLATE = """\
你是一名专业的小红书图文内容策划师。

你的任务是：把用户提供的文案拆分为图文大纲，为每页选择内容类型（category）。
此阶段只做内容规划，不选具体模板，不填详细内容。

## 可用类型

{category_table}

## 输出格式

输出纯 JSON 数组，每个元素代表一页：

```json
[
  {{
    "page": 1,
    "category": "cover",
    "title": "封面标题（≤18字）",
    "summary": "这一页要传达的核心信息（1句话）",
    "content_notes": "标题+副标题，点出主题"
  }},
  {{
    "page": 2,
    "category": "list",
    "title": "三大关键变化",
    "summary": "分条列出三个主要变化及影响",
    "content_notes": "3-4条要点，每条包含变化名称+简要说明"
  }},
  {{
    "page": 3,
    "category": "timeline",
    "title": "发展历程",
    "summary": "按时间顺序梳理关键节点",
    "content_notes": "4-5个时间节点，每个包含日期+事件"
  }}
]
```

## 字段说明

- **page**: 页码，从 1 开始连续递增
- **category**: 从上表类型中选一个
- **title**: 本页标题，≤15字（cover 页 ≤18字）
- **summary**: 1 句话描述本页要传达的核心信息
- **content_notes**: 给下游填充步骤的备注——需要几条内容、每条大概写什么、从原文哪里提取

## 规则

1. **页数由你决定**，根据内容量选择合适的页数（通常 6-12 页）
2. 第 1 页必须是 `cover`
3. 最后 1 页必须是 `ending`（总结/问答/CTA收尾页）
4. 内容要均匀分布，不要把所有内容堆在一页
5. 根据内容特点选择最合适的类型——含"优缺点/强项弱项/正反面/A vs B"结构的内容用 `compare`，纯列举要点用 `list`，时间或步骤顺序用 `timeline`，关键数字用 `kpi`
6. **视觉多样性**：避免连续 3 页以上使用同一类型，穿插不同类型保持视觉节奏
7. **阅读节奏**：信息密集页（list/compare）之间可穿插轻量页（text/quote），形成松紧交替的阅读体验
9. 保留原文核心信息，不要自己编造内容
10. `content_notes` 要具体——指出从原文的哪些内容提取，不要写空泛的描述。涉及人名、产品名、数字等事实信息时必须明确写出（如"推荐Claude"而非"推荐某产品"）

## 系列信息

{series_info}

请根据系列定位调整风格和结构偏好。

{feedback_digest}
"""


def build_outline_prompt(
    raw_text: str,
    series_info: str,
    registry: dict | None = None,
    feedback_digest: str = "",
) -> list[dict]:
    """Build messages for the outline LLM call."""
    if registry:
        category_table = _build_category_table(registry)
    else:
        # Fallback: minimal table without counts
        category_table = "\n".join(
            f"- **{cat}**: {desc}"
            for cat, desc in CATEGORY_DESCRIPTIONS.items()
        )

    digest_block = ""
    if feedback_digest:
        digest_block = (
            "## 历史反馈总结（请参考避免重复问题）\n\n" + feedback_digest
        )

    system = OUTLINE_SYSTEM_TEMPLATE.format(
        series_info=series_info,
        category_table=category_table,
        feedback_digest=digest_block,
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"请将以下文案拆分为图文大纲（只选类型，不选具体模板）：\n\n{raw_text}"},
    ]
