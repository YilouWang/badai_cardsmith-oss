# 模板参数说明表

## 封面类（Cover）
适用模板：`cover.hero` `cover.glow`

可用参数（可选）：
- `align`: `left` / `center`
- `titleScale`: 1.0 ~ 1.3（标题缩放）
- `subtitleScale`: 1.0 ~ 1.3（副标题缩放）
- `badgeStyle`: `gradient` / `solid` / `outline`（仅 cover.hero）
- `pillStyle`: `solid` / `outline`（仅 cover.glow）
- `pillTone`: `neutral` / `blue` / `red` / `green`（仅 cover.glow）

示例：
```json
{
  "type": "cover.hero",
  "title": "标题",
  "subtitle": "副标题",
  "align": "left",
  "titleScale": 1.15,
  "badgeStyle": "outline"
}
```

---

## Step / 分段类
适用模板：`list.steps` `list.numbered` `timeline.flow`

可用参数（可选）：
- `dense`: `true/false`（更紧凑）
- `numberStyle`: `circle` / `square`（仅 list.numbered）

示例：
```json
{
  "type": "list.steps",
  "title": "步骤",
  "dense": true,
  "items": [
    {"label": "a", "text": "步骤 1"},
    {"label": "b", "text": "步骤 2"}
  ]
}
```

---

## 卡片堆叠类
适用模板：`list.cards`

可用参数（可选）：
- `columns`: `1` / `2`（卡片列数）
- `dense`: `true/false`

示例：
```json
{
  "type": "list.cards",
  "title": "卡片矩阵",
  "columns": 2,
  "dense": true,
  "items": [
    {"icon": "✨", "text": "卡片 1"},
    {"icon": "⚡", "text": "卡片 2"}
  ]
}
```

---

## 居中卡片类
适用模板：`text.focus`

可用参数（可选）：
- `size`: `sm` / `md` / `lg`

示例：
```json
{
  "type": "text.focus",
  "top": "提示",
  "text": "居中强调内容",
  "size": "lg"
}
```

---

## 文本类
适用模板：`text.hero` `divider.section` `text.block` `text.zebra` `text.insight`

- `text.hero`：大字金句，单行标题
- `divider.section`：章节分隔页，短标题
- `text.block`：长段落正文（`paragraphs` 数组，最多 3 段）
- `text.zebra`：交替大小字文本（`lines` 数组）
- `text.insight`：洞察引用（`quote` + `bullets` 数组）

示例：
```json
{
  "type": "text.block",
  "title": "为什么效率很重要",
  "paragraphs": [
    "第一段内容。",
    "第二段内容。",
    "第三段内容。"
  ]
}
```

---

## 列表类
适用模板：`list.standard` `list.checklist`

- `list.standard`：带图标列表（`items` 数组，每项含 `icon` + `text`）
- `list.checklist`：勾选清单（`items` 字符串数组）

示例：
```json
{
  "type": "list.standard",
  "title": "关键要点",
  "items": [
    {"icon": "📝", "text": "写作和内容创作"},
    {"icon": "💻", "text": "编程和代码审查"}
  ]
}
```

---

## 对比类（Compare）
适用模板：`compare.split` `compare.stack` `compare.pros_cons`

- `compare.split`：左右对比（短文本，每条 ≤26 字，超长自动降级为 stack 布局）
- `compare.stack`：上下堆叠对比（长文本，每条 ≤40 字）
- `compare.pros_cons`：优缺点分析

示例：
```json
{
  "type": "compare.split",
  "title": "传统 vs AI 驱动",
  "leftTitle": "传统方式",
  "rightTitle": "AI 驱动",
  "left": ["手动搜集资料", "逐字撰写文档"],
  "right": ["AI 自动检索", "AI 生成初稿"]
}
```

---

## 时间线类（Timeline）
适用模板：`timeline.vertical` `timeline.flow`

- `timeline.vertical`：垂直时间线（`items` 数组，每项含 `time` + `text`）
- `timeline.flow`：流程步骤（`steps` 字符串数组）

示例：
```json
{
  "type": "timeline.flow",
  "title": "内容创作流程",
  "steps": ["确定选题", "生成大纲", "逐段扩写", "视觉设计", "质量审核"]
}
```

---

## KPI 数据类
适用模板：`kpi.stat`

参数：
- `number`（必填）：大数字
- `label`：指标名称
- `desc`：描述

示例：
```json
{
  "type": "kpi.stat",
  "number": "3.2×",
  "label": "效率提升倍数",
  "desc": "使用 AI 工作流后的平均生产力提升"
}
```

---

## 引用类（Quote）
适用模板：`quote.card`

参数：
- `title`（必填）：引用标题
- `text`：引用正文

示例：
```json
{
  "type": "quote.card",
  "title": "名言金句"
}
```

---

## 问答类（QA）
适用模板：`qa.bubble`

参数：
- `question`：问题
- `answer`：回答

示例：
```json
{
  "type": "qa.bubble",
  "question": "AI 能完全取代人类创作吗？",
  "answer": "AI 是协作工具，人类的判断力和创造力不可替代。"
}
```

---

## 结尾类（Ending）
适用模板：`ending.cta`

参数：
- `title`（必填）：结尾标题
- `summary`：总结文本
- `cta`：号召行动按钮文本

示例：
```json
{
  "type": "ending.cta",
  "title": "开始你的 AI 效率之旅",
  "summary": "AI 时代已经到来。与其担忧被取代，不如主动拥抱变化。",
  "cta": "立即开始 →"
}
```
