/**
 * Design Tokens — 全局排版常量（Single Source of Truth）
 *
 * 消费方：
 *   - lib/quality/check.js  — DOM 分析时传入 safeArea / canvas / fontSize.floor
 *   - lib/quality/score.js  — 评分时读取 fontSize.floor / spacing / layout 阈值
 *   - lib/render.js         — Puppeteer viewport 尺寸
 *   - templates/core/shared.js — body width/height CSS
 *
 * 模板 templates/page/*.js 目前仍直接写 px 值。
 * 新增模板时应引用 tokens 导出的 default 值；
 * 现有模板可逐步迁移，但不影响评分正确性——
 * 评分只看 floor / min / max 边界，模板在范围内自由取值。
 */

module.exports = {
  /* ── 字号层级 ── */
  fontSize: {
    pageTitle:    { min: 46, default: 52, max: 64 },
    sectionTitle: { min: 34, default: 40, max: 46 },
    body:         { min: 28, default: 32, max: 38 },
    caption:      { min: 24, default: 26, max: 30 },
    floor:        24,   // 绝对底线，低于此值一律扣分
  },

  /* ── 间距 ── */
  spacing: {
    titleToBody:  { min: 30, default: 40, max: 70 },
    itemGap:      { min: 12, default: 18, max: 26 },
  },

  /* ── 画布安全区（内容不得侵入） ── */
  safeArea: {
    top:    100,
    bottom: 80,
    left:   60,
    right:  60,
  },

  /* ── 颜色层级 ── */
  color: {
    pageTitle:    'var(--text)',
    sectionTitle: 'var(--accent)',
    body:         'var(--text)',
    caption:      'var(--text-muted)',
  },

  /* ── 画布尺寸 ── */
  canvas: { width: 1080, height: 1440 },

  /* ── 排版约束 ── */
  layout: {
    maxSameTemplate: 3,       // 同模板最多出现次数
    blankRatioThreshold: 0.4, // 默认留白阈值（被 blankByDensity 覆盖）
    blankByDensity: {         // 按 textDensity 分级的留白阈值
      low:    0.65,           // 封面、大字金句、KPI 等——留白即设计
      medium: 0.50,           // 中等密度——适度留白
      high:   0.35,           // 高密度列表——留白过多说明内容不足
    },
    orphanCharMin: 2,         // 最后一行至少 2 个字（1 个字视为孤字）
  },
};
