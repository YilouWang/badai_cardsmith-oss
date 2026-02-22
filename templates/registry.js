/**
 * Template Registry — 模板注册表
 *
 * 每个模板的容量上限、适用场景、约束条件。
 * compose 层用它选模板，validate 用它拦截超限，Agent 用它查询能力。
 *
 * 字段说明：
 *   category        — 模板分类
 *   maxItems        — items/sections/blocks 等列表字段的最大条目数
 *   maxItemTextChars — 单条目文本最大字符数（中文字符）
 *   maxTitleChars   — 标题最大字符数
 *   textDensity     — 文字密度 low / medium / high
 *   bestFor         — 适用场景描述
 *   avoid           — 不适用场景
 *   listField       — 列表字段名（默认 'items'，部分模板用 sections/blocks/levels 等）
 */

module.exports = {

  /* ── Cover 封面 ── */

  'cover.hero': {
    category: 'cover',
    maxTitleChars: 18,
    maxSubtitleChars: 30,
    textDensity: 'low',
    bestFor: ['通用封面', '大标题'],
  },
  'cover.glow': {
    category: 'cover',
    maxTitleChars: 20,
    maxSubtitleChars: 30,
    textDensity: 'low',
    bestFor: ['系列封面', '带标签封面'],
  },

  /* ── Quote ── */

  'quote.card': {
    category: 'quote',
    maxTitleChars: 30,
    textDensity: 'low',
    bestFor: ['金句', '名言'],
  },

  /* ── Text 文本 ── */

  'text.hero': {
    category: 'text',
    maxTitleChars: 10,
    textDensity: 'low',
    bestFor: ['大字金句', '一句话主题'],
  },
  'divider.section': {
    category: 'text',
    maxTitleChars: 8,
    textDensity: 'low',
    bestFor: ['章节分隔页'],
  },
  'text.block': {
    category: 'text',
    maxItems: 3,
    maxItemTextChars: 60,
    listField: 'paragraphs',
    textDensity: 'high',
    bestFor: ['长段落正文', '详细说明'],
  },
  'text.zebra': {
    category: 'text',
    maxItems: 6,
    listField: 'lines',
    textDensity: 'medium',
    bestFor: ['交替大小字', '节奏感文本'],
  },
  'text.focus': {
    category: 'text',
    maxItemTextChars: 80,
    textDensity: 'medium',
    bestFor: ['单条重点', '聚焦说明'],
  },
  'text.insight': {
    category: 'text',
    maxItems: 4,
    listField: 'bullets',
    textDensity: 'medium',
    bestFor: ['洞察引用', '带引言的分析'],
  },

  /* ── List 列表 ── */

  'list.standard': {
    category: 'list',
    maxItems: 6,
    maxItemTextChars: 30,
    textDensity: 'medium',
    bestFor: ['带图标列表', '标准要点'],
  },
  'list.cards': {
    category: 'list',
    maxItems: 6,
    maxItemTextChars: 30,
    textDensity: 'medium',
    bestFor: ['卡片网格', '功能展示'],
  },
  'list.checklist': {
    category: 'list',
    maxItems: 7,
    maxItemTextChars: 28,
    textDensity: 'medium',
    bestFor: ['清单', '待办事项'],
  },
  'list.steps': {
    category: 'list',
    maxItems: 5,
    maxItemTextChars: 40,
    textDensity: 'medium',
    bestFor: ['步骤卡片', '流程分步'],
  },
  'list.numbered': {
    category: 'list',
    maxItems: 8,
    maxItemTextChars: 30,
    textDensity: 'medium',
    bestFor: ['编号步骤', '简洁流程'],
  },

  /* ── Compare 对比 ── */

  'compare.split': {
    category: 'compare',
    maxItemsPerSide: 5,
    maxItemTextChars: 26,
    autoStackThreshold: 26,
    textDensity: 'medium',
    bestFor: ['左右对比', 'A vs B（短文本）'],
    avoid: ['单侧超过5条', '每条超过26字'],
  },
  'compare.stack': {
    category: 'compare',
    maxItemsPerSide: 8,
    maxItemTextChars: 40,
    textDensity: 'high',
    bestFor: ['上下对比', '长文本对比'],
  },
  'compare.pros_cons': {
    category: 'compare',
    maxItemsPerSide: 5,
    maxItemTextChars: 30,
    textDensity: 'medium',
    bestFor: ['优缺点', '利弊分析'],
  },

  /* ── Timeline 时间线 ── */

  'timeline.vertical': {
    category: 'timeline',
    maxItems: 6,
    maxItemTextChars: 35,
    textDensity: 'medium',
    bestFor: ['垂直时间线', '事件序列'],
  },
  'timeline.flow': {
    category: 'timeline',
    maxItems: 5,
    listField: 'steps',
    maxItemTextChars: 30,
    textDensity: 'medium',
    bestFor: ['流程步骤', '操作流程'],
  },

  /* ── KPI 数据 ── */

  'kpi.stat': {
    category: 'kpi',
    textDensity: 'low',
    bestFor: ['单个大数字', '核心指标'],
  },

  /* ── QA 问答 ── */

  'qa.bubble': {
    category: 'qa',
    maxItemTextChars: 50,
    textDensity: 'medium',
    bestFor: ['问答气泡', 'FAQ'],
  },

  /* ── Ending 结尾 ── */

  'ending.cta': {
    category: 'ending',
    textDensity: 'medium',
    bestFor: ['总结页', '号召行动', '尾页'],
  },
};
