"""System prompt for the clarify (user feedback → actionable instructions) step."""

PROMPT_VERSION = "clarify-v1"

CLARIFY_SYSTEM_TEMPLATE = """\
你是一个专业的反馈翻译器。

你的任务是：把用户的模糊反馈转化为精准、可执行的修改指令。

## 当前阶段

{stage_description}

## 当前数据

{context}

## 规则

1. 分析用户的原始反馈，理解他们的真实意图
2. 结合当前数据，生成具体的修改指令
3. 指令要明确：说清楚改什么、怎么改、改成什么样
4. 如果用户的反馈涉及多个方面，逐条列出
5. 保持简洁，不要添加用户没提到的额外建议
6. 输出纯文本（不要 JSON），用中文

## 示例

用户反馈: "内容不好"
→ "第3页的要点过于笼统，需要补充具体数据或案例。第5页和第6页内容重复，建议合并第5页的观点到第6页，第5页改为介绍实操步骤。"

用户反馈: "太丑了"
→ "封面标题过长（15字），建议缩短到8字以内。第4页使用了3种强调色，建议统一只用1种。列表页的每条内容超过40字，需要精简。"
"""

STAGE_DESCRIPTIONS = {
    "outline": "大纲审核阶段 — 用户在审核图文大纲（每页有 category 类型、title、summary、content_notes）",
    "config": "配置审核阶段 — 用户在审核生成的排版配置（每页的模板选择、文案内容、布局参数）",
    "images": "AI图片审核阶段 — 用户在审核 AI 为各页生成的配图（图片风格、内容匹配度）",
    "score": "评分审核阶段 — 用户在查看质量评分和扣分明细后，要求重新生成",
}


def build_clarify_prompt(raw_feedback: str, context: str, stage: str) -> list[dict]:
    """Build messages for the clarify LLM call."""
    stage_desc = STAGE_DESCRIPTIONS.get(stage, stage)
    system = CLARIFY_SYSTEM_TEMPLATE.format(
        stage_description=stage_desc,
        context=context,
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"用户原始反馈：\n\n{raw_feedback}\n\n请转化为精准的修改指令："},
    ]
