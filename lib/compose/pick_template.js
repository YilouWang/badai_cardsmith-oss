/**
 * 模板推荐 — 根据内容特征选择最合适的模板
 *
 * 供 Agent 和 compose 命令使用。
 */

const registry = require('../../templates/registry');

/**
 * 对比模板自动选择
 *
 * @param {string[]} leftItems  — 左侧条目文本
 * @param {string[]} rightItems — 右侧条目文本
 * @returns {string} 推荐的模板 type
 */
function pickCompareTemplate(leftItems, rightItems) {
  const maxLeft = Math.max(...leftItems.map(t => t.length), 0);
  const maxRight = Math.max(...rightItems.map(t => t.length), 0);
  const leftCount = leftItems.length;
  const rightCount = rightItems.length;

  // 任一侧最长文本 > 26 字 → 上下布局
  if (maxLeft > 26 || maxRight > 26) return 'compare.stack';
  // 任一侧超过 5 条 → 上下布局
  if (leftCount > 5 || rightCount > 5) return 'compare.stack';
  // 两侧差异太大 → 上下布局
  if (Math.abs(leftCount - rightCount) > 2) return 'compare.stack';
  // 否则左右布局
  return 'compare.split';
}

/**
 * 列表类模板自动选择
 *
 * @param {object} opts
 * @param {number} opts.itemCount      — 条目数量
 * @param {number} opts.maxTextLength  — 最长条目字数
 * @param {boolean} opts.hasSubtitle   — 条目是否有子标题/标签
 * @param {string} [opts.prefer]       — 偏好风格: 'cards' | 'steps' | 'checklist' | null
 * @returns {string[]} 推荐模板（按适合度排序，最多 3 个）
 */
function pickListTemplate(opts) {
  const { itemCount, maxTextLength, hasSubtitle, prefer } = opts;
  const candidates = [];

  for (const [type, meta] of Object.entries(registry)) {
    if (meta.category !== 'list') continue;

    let score = 0;

    // 容量匹配
    if (meta.maxItems) {
      if (itemCount <= meta.maxItems) {
        score += 10;
        // 利用率越高越好（避免放 2 条进 maxItems=8 的模板）
        const utilization = itemCount / meta.maxItems;
        score += Math.round(utilization * 5);
      } else {
        score -= 20; // 超限
      }
    }

    // 文字密度匹配
    if (meta.maxItemTextChars) {
      if (maxTextLength <= meta.maxItemTextChars) {
        score += 5;
      } else {
        score -= 10;
      }
    }

    // 子标题需求
    if (hasSubtitle && (type.includes('definition') || type.includes('section') || type.includes('step_cards') || type.includes('category'))) {
      score += 8;
    }

    // 偏好匹配
    if (prefer === 'cards' && type.includes('card')) score += 5;
    if (prefer === 'steps' && (type.includes('step') || type.includes('numbered'))) score += 5;
    if (prefer === 'checklist' && type.includes('check')) score += 5;

    candidates.push({ type, score, meta });
  }

  // 按分数排序，取前 3
  candidates.sort((a, b) => b.score - a.score);
  return candidates.slice(0, 3).map(c => c.type);
}

/**
 * 通用模板推荐入口
 *
 * @param {object} opts
 * @param {string} opts.category — 'cover' | 'list' | 'compare' | 'timeline' | 'text' | 'kpi' | 'ending' | 'image'
 * @param {object} opts.content  — 内容特征
 * @returns {string[]} 推荐模板列表
 */
function pickTemplate(opts) {
  const { category, content } = opts;

  switch (category) {
    case 'compare': {
      const left = content.leftItems || [];
      const right = content.rightItems || [];
      return [pickCompareTemplate(left, right)];
    }

    case 'list': {
      return pickListTemplate({
        itemCount: content.itemCount || 0,
        maxTextLength: content.maxTextLength || 0,
        hasSubtitle: !!content.hasSubtitle,
        prefer: content.prefer || null,
      });
    }

    default: {
      // 其他类别：返回该类别所有模板
      const matches = [];
      for (const [type, meta] of Object.entries(registry)) {
        if (meta.category === category) matches.push(type);
      }
      return matches;
    }
  }
}

module.exports = { pickTemplate, pickCompareTemplate, pickListTemplate };
