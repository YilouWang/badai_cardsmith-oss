"""System prompt for the fill (category outline → template-specific content) step.

Batch mode: one LLM call fills ALL slides at once.
Template ref docs are appended at the end as a lookup reference.
"""

PROMPT_VERSION = "fill-v4-batch"

FILL_BATCH_SYSTEM = """\
你是 badai 内容填充器。

输入：完整的页面大纲（所有页的 category + title + summary + content_notes）。
任务：为每一页选择最合适的具体模板，按模板字段格式填充完整内容。

## 关键规则

1. **type 必须精确**：type 必须是模板参考中列出的 ID（如 cover.hero、list.blocks），禁止自造名字
2. **填必填字段**：模板标注"必填"的字段必须全部填写，不能为空
3. **遵守限制**：条目数（最多 N 项）、字数限制必须严格遵守
4. **忠于大纲**：内容必须忠实于大纲的 title/summary/content_notes，只允许为适配模板格式做微调，不可改变原意。人名、产品名、数字等事实信息必须与原文一致，禁止替换或编造
5. **content_notes 是指引**：按 content_notes 的指示决定内容结构和要点数量
6. **每页独立选模板**：根据每页的 category，从该类别的模板中选择最合适的

## 系列信息

{series_info}

## 完整大纲（{total_pages} 页）

{outline_json}

{quality_feedback}

{feedback_digest}

## 输出格式

输出纯 JSON 数组，每个元素对应一页，包含 page、type（模板ID）、title、以及该模板要求的所有内容字段：

```json
[
  {{
    "page": 1,
    "type": "cover.hero",
    "title": "标题",
    "subtitle": "副标题"
  }},
  {{
    "page": 2,
    "type": "list.blocks",
    "title": "标题",
    "blocks": [...]
  }}
]
```

## 模板参考（按 category 查阅，选模板时请对照）

{all_refs}
"""


def build_fill_batch_prompt(
    category_outline: list[dict],
    all_refs: str,
    series_info: str,
    quality_issues: list[str] | None = None,
    failed_slides: list[dict] | None = None,
    prev_output: list[dict] | None = None,
    feedback_digest: str = "",
) -> list[dict]:
    """Build messages for batch-filling all slides in one LLM call.

    If failed_slides is provided, this is a retry — only ask LLM to fix
    the failed ones while keeping the rest unchanged.
    """
    import json

    outline_json = json.dumps(category_outline, ensure_ascii=False, indent=2)
    total_pages = len(category_outline)

    quality_feedback = ""
    if quality_issues:
        quality_feedback = (
            "## 上一轮质量问题（请在本轮修复）\n\n"
            + "\n".join(f"- {issue}" for issue in quality_issues)
        )

    digest_block = ""
    if feedback_digest:
        digest_block = (
            "## 历史反馈总结（请参考避免重复问题）\n\n" + feedback_digest
        )

    system = FILL_BATCH_SYSTEM.format(
        series_info=series_info,
        outline_json=outline_json,
        total_pages=total_pages,
        all_refs=all_refs,
        quality_feedback=quality_feedback,
        feedback_digest=digest_block,
    )

    messages = [{"role": "system", "content": system}]

    if failed_slides and prev_output:
        # Retry mode: show previous output + errors, ask to fix only failed ones
        messages.append({
            "role": "user",
            "content": "请为所有页面选择具体模板并填充完整内容：",
        })
        messages.append({
            "role": "assistant",
            "content": json.dumps(prev_output, ensure_ascii=False, indent=2),
        })

        error_lines = []
        for fs in failed_slides:
            page_num = fs["page"]
            errors = fs["errors"]
            error_lines.append(f"- Page {page_num}: {'; '.join(errors)}")

        messages.append({
            "role": "user",
            "content": (
                "以下页面校验失败，请修正这些页面（其余页面保持不变）：\n"
                + "\n".join(error_lines)
                + "\n\n请输出完整的 JSON 数组（包含所有页面，修正失败的部分）。"
            ),
        })
    else:
        messages.append({
            "role": "user",
            "content": "请为所有页面选择具体模板并填充完整内容：",
        })

    return messages
