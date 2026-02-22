"""System prompt for the compose (outline → config.json) step.

Per-slide mode: each slide is styled independently.
Compose adds style parameters and may make minor text structure adjustments
(splitting paragraphs, restructuring items) for better layout — but never
deletes, rewrites, or fabricates content.
"""

from __future__ import annotations

import json

PROMPT_VERSION = "compose-v2"


# ── Per-slide compose prompt ──

COMPOSE_SLIDE_SYSTEM = """\
你是 badai 排版参数调优器，同时具备平面设计美学素养。

输入：一页已选好模板、已填好内容的大纲。
任务：为这页添加样式参数，输出完整的 slide JSON。如果分析后认为该页适合配图，添加 imagePrompt 字段。

## 关键规则：内容以保留为主

**核心内容不能改**：不能删减、改写、编造信息。原文的意思和信息量必须完整保留。

**允许为排版做小幅文本调整**：
- 一段长文拆成 2-3 段（如 body → blocks），让排版更透气
- 一个长条目拆成 title + description 结构
- 微调标点、换行位置，让文本在卡片中更好看
- 这些都是**排版驱动的微调**，不是改内容

**绝对不能做的**：
- 删除或缩写原文信息
- 自己编造新内容
- 改变 type 字段

你负责：
1. 添加 pageNum
2. 添加样式参数（字号、颜色、间距、dense、columns 等）
3. 如有需要，对文本结构做排版驱动的微调（拆段、拆条目等）
4. 判断是否需要配图，如需要则添加 imagePrompt

## 排版美学原则

在选择样式参数时，请遵循以下设计原则：

### 信息密度
- **留白即设计**：不要试图填满每一寸空间。适当的留白让内容更易读、更高级
- 内容少（≤3 条）的页面：放大字号、增加间距，让内容"呼吸"
- 内容多（≥6 条）的页面：开启 dense/compact，适当缩小字号，但不能小于可读下限

### 字号层次
- 保持清晰的视觉层级：标题 > 副标题 > 正文 > 辅助信息
- 同一页面最多 3 个字号层级，过多层级会显得混乱
- 标题字号和正文字号的比例建议在 1.5x-2x 之间

### 色彩克制
- tone 参数谨慎使用：neutral 是最安全的选择，彩色 tone 只在内容语义强烈时使用
- 同一系列保持色调一致性，不要每页都换 tone
- 强调色（accent）用于关键信息，不要滥用

### 视觉节奏
- 连续多页相同模板类型时，通过参数变化制造节奏感（如交替 columns 1/2）
- 密集内容页之后适合跟一个视觉留白页（如 quote 或简短的 text）
- 封面和结尾页应该有更大的视觉冲击力（更大字号、更简洁的布局）

## 可用样式参数

当前模板的可用样式参数会在下方「当前模板信息」中动态给出（styleParams 字段）。
没有 styleParams 的模板只需设 pageNum，不要添加额外参数。

## 参数使用指南

- **dense/compact**: 条目数 ≥ 5 时推荐 true
- **columns: 2**: 条目短（≤15字）且 ≥ 4 项时推荐
- **字号参数**: 一般不需要改，除非内容特别长需要缩小，或内容很短可以放大
- **tone**: 根据内容情感选择（neutral=默认, blue=科技/冷静, red=警告/重要, green=积极/成功）
- 大多数模板不需要额外参数，直接输出原 JSON + pageNum 即可

## 图片建议（imagePrompt）— 按需、克制

图片是**可选的美学增强**，不是必须的。默认不加图，只在确实能提升视觉效果时才添加 `imagePrompt`。

**硬性限制：整套 slides 最多 2 张插图**（成本考量）。只挑最值得配图的 1-2 页。{image_budget_note}

**支持插图的模板**：{illustration_types}
图片会渲染为内容区域附近的装饰性插图。

### 什么时候加图（例外情况）

- 支持插图的模板内容较少，留白面积大（>50%），一张小插图能平衡版面
- 内容偏抽象，配图能辅助理解
- 用户反馈明确建议加图

### 什么时候不加图（常态）

- 内容已经充实，不需要图片填充
- 结构化内容为主的页面（列表≥5条、对比、时间线等）
- 不支持插图的模板（加了也不会渲染）
- 拿不准的时候，不加

`imagePrompt` 是给下游图片生成节点的**创意方向建议**（1-2句话），描述希望配什么样的图。

示例：`"imagePrompt": "极简风格的科技感抽象插画，蓝紫色调，柔和光影"`

## 输出格式

输出纯 JSON 对象：原 slide 内容 + pageNum + 你添加的样式参数 + 可选的 imagePrompt。

{quality_feedback}

{feedback_digest}

## 系列信息

{series_info}
"""


def build_compose_slide_prompt(
    page_outline: dict,
    page_num: str,
    registry: dict,
    series_info: str,
    quality_issues: list[str] | None = None,
    illustration_types: list[str] | None = None,
    image_budget: int = 0,
    feedback_digest: str = "",
) -> list[dict]:
    """Build messages for styling a single slide."""
    quality_feedback = ""
    if quality_issues:
        # Separate machine deductions from user feedback
        machine_issues = [i for i in quality_issues if not i.startswith("用户反馈:")]
        user_issues = [i.removeprefix("用户反馈:").strip() for i in quality_issues if i.startswith("用户反馈:")]

        parts = []
        if machine_issues:
            parts.append(
                "## 本页上一轮质量扣分（请通过调整样式参数修复）\n\n"
                + "\n".join(f"- {issue}" for issue in machine_issues)
                + "\n\n**重要**：修复时只调整样式参数（字号、间距、dense 等），"
                "不要更换模板类型（type 字段）。如果已有 imagePath，必须保留。"
            )
        if user_issues:
            parts.append(
                "## 用户反馈（请尽力满足，允许排版驱动的文本调整）\n\n"
                + "\n".join(f"- {fb}" for fb in user_issues)
                + "\n\n**允许的操作**：调整样式参数、拆分/合并条目、微调文本结构。"
                "\n**不允许**：删除信息、编造内容、更换模板类型（type 字段）。"
            )
        quality_feedback = "\n\n".join(parts)

    ill_types_str = ", ".join(illustration_types) if illustration_types else "（无）"

    if image_budget <= 0:
        budget_note = "\n当前剩余图片额度：0 —— **不要添加 imagePrompt**。"
    else:
        budget_note = f"\n当前剩余图片额度：{image_budget}。只在真正值得时使用。"

    digest_block = ""
    if feedback_digest:
        digest_block = (
            "## 历史反馈总结（请参考避免重复问题）\n\n" + feedback_digest
        )

    system = COMPOSE_SLIDE_SYSTEM.format(
        series_info=series_info,
        quality_feedback=quality_feedback,
        illustration_types=ill_types_str,
        image_budget_note=budget_note,
        feedback_digest=digest_block,
    )

    # Inject current slide's registry metadata so LLM knows template capabilities
    slide_type = page_outline.get("type", "")
    reg_meta = registry.get(slide_type)
    if reg_meta:
        meta_lines = [f"## 当前模板信息：{slide_type}"]
        if reg_meta.get("bestFor"):
            meta_lines.append(f"- 适用场景：{', '.join(reg_meta['bestFor'])}")
        if reg_meta.get("textDensity"):
            meta_lines.append(f"- 文字密度：{reg_meta['textDensity']}")
        if reg_meta.get("maxItems"):
            meta_lines.append(f"- 最大条目数：{reg_meta['maxItems']}")
        if reg_meta.get("maxItemTextChars"):
            meta_lines.append(f"- 单条目最大字符：{reg_meta['maxItemTextChars']}")
        if reg_meta.get("maxTitleChars"):
            meta_lines.append(f"- 标题最大字符：{reg_meta['maxTitleChars']}")
        if reg_meta.get("listField"):
            meta_lines.append(f"- 列表字段名：{reg_meta['listField']}")
        if reg_meta.get("styleParams"):
            meta_lines.append(f"- 可用样式参数：{', '.join(reg_meta['styleParams'])}")
        else:
            meta_lines.append("- 可用样式参数：无（只需设 pageNum）")
        ill = reg_meta.get("illustration")
        if ill:
            meta_lines.append(
                f"- 插图支持：是（位置={ill.get('position', 'bottom-center')}，"
                f"最大宽度={ill.get('maxWidth', '55%')}，最大高度={ill.get('maxHeight', '300px')}）"
            )
        else:
            meta_lines.append("- 插图支持：否（不要添加 imagePrompt）")
        system += "\n\n" + "\n".join(meta_lines)

    user_msg = (
        f"请为以下 slide 添加样式参数（pageNum = \"{page_num}\"）：\n\n"
        + json.dumps(page_outline, indent=2, ensure_ascii=False)
    )

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user_msg},
    ]
