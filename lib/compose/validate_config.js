/**
 * Config 语义校验（渲染前）
 *
 * 不是 JSON Schema 校验（那个已有），而是基于 registry 的容量/合规性检查。
 * 返回 issues 列表，不修改 config。
 */

const registry = require('../../templates/registry');
const tokens = require('../../templates/core/tokens');

/**
 * 检测单个 slide 的容量问题
 */
function validateSlide(slide, index) {
  const issues = [];
  const type = slide.type;
  const meta = registry[type];

  if (!meta) {
    // registry 里没有的模板跳过（不阻断）
    return issues;
  }

  // 确定列表字段名和数据
  const listField = meta.listField || 'items';
  const listData = slide[listField];

  // 检测 items 数量
  if (meta.maxItems && Array.isArray(listData) && listData.length > meta.maxItems) {
    issues.push({
      slide: index + 1,
      type,
      severity: 'error',
      rule: 'items_overflow',
      message: `${listField} 有 ${listData.length} 条，模板 ${type} 最多支持 ${meta.maxItems} 条`,
      suggestion: `拆分为多页，或换用容量更大的模板`,
    });
  }

  // 检测 compare 类模板的双侧 items
  if (meta.maxItemsPerSide) {
    const left = slide.left;
    const right = slide.right;
    if (Array.isArray(left) && left.length > meta.maxItemsPerSide) {
      issues.push({
        slide: index + 1,
        type,
        severity: 'error',
        rule: 'left_items_overflow',
        message: `left 有 ${left.length} 条，模板 ${type} 每侧最多 ${meta.maxItemsPerSide} 条`,
        suggestion: `减少条目或换用 compare.stack`,
      });
    }
    if (Array.isArray(right) && right.length > meta.maxItemsPerSide) {
      issues.push({
        slide: index + 1,
        type,
        severity: 'error',
        rule: 'right_items_overflow',
        message: `right 有 ${right.length} 条，模板 ${type} 每侧最多 ${meta.maxItemsPerSide} 条`,
        suggestion: `减少条目或换用 compare.stack`,
      });
    }
  }

  // 检测单条目文本长度
  if (meta.maxItemTextChars && Array.isArray(listData)) {
    for (let i = 0; i < listData.length; i++) {
      const item = listData[i];
      const text = typeof item === 'string' ? item : (item.text || item.desc || item.name || '');
      if (text.length > meta.maxItemTextChars) {
        issues.push({
          slide: index + 1,
          type,
          severity: 'warning',
          rule: 'item_text_too_long',
          message: `${listField}[${i}] 有 ${text.length} 字，模板建议不超过 ${meta.maxItemTextChars} 字`,
          suggestion: `精简文案或换用文字密度更高的模板`,
        });
      }
    }
  }

  // 检测对比模板单侧文本长度（用于自动切 stack 建议）
  if (meta.autoStackThreshold) {
    const checkSide = (sideData, sideName) => {
      if (!Array.isArray(sideData)) return;
      for (const item of sideData) {
        const text = typeof item === 'string' ? item : (item.text || '');
        if (text.length > meta.autoStackThreshold) {
          issues.push({
            slide: index + 1,
            type,
            severity: 'warning',
            rule: 'suggest_stack_layout',
            message: `${sideName} 有单条超过 ${meta.autoStackThreshold} 字，建议使用上下布局`,
            suggestion: `换用 compare.stack 或 compare.soft`,
          });
          return; // 只报一次
        }
      }
    };
    checkSide(slide.left, 'left');
    checkSide(slide.right, 'right');
  }

  // 检测标题长度
  if (meta.maxTitleChars && slide.title && slide.title.length > meta.maxTitleChars) {
    issues.push({
      slide: index + 1,
      type,
      severity: 'warning',
      rule: 'title_too_long',
      message: `标题 ${slide.title.length} 字，模板建议不超过 ${meta.maxTitleChars} 字`,
      suggestion: `精简标题`,
    });
  }

  return issues;
}

/**
 * 校验整个 config
 */
function validateConfig(config) {
  const slides = config.slides || [];
  const issues = [];

  // 逐 slide 校验
  for (let i = 0; i < slides.length; i++) {
    issues.push(...validateSlide(slides[i], i));
  }

  // 同模板使用频率
  const typeCounts = {};
  for (const slide of slides) {
    typeCounts[slide.type] = (typeCounts[slide.type] || 0) + 1;
  }
  for (const [type, count] of Object.entries(typeCounts)) {
    if (count > tokens.layout.maxSameTemplate) {
      issues.push({
        slide: null,
        type,
        severity: 'warning',
        rule: 'template_overuse',
        message: `模板 ${type} 使用了 ${count} 次，建议不超过 ${tokens.layout.maxSameTemplate} 次`,
        suggestion: `换用同类别的其他模板增加多样性`,
      });
    }
  }

  // 按 severity 排序：error 在前
  issues.sort((a, b) => {
    if (a.severity === 'error' && b.severity !== 'error') return -1;
    if (a.severity !== 'error' && b.severity === 'error') return 1;
    return (a.slide || 0) - (b.slide || 0);
  });

  return {
    valid: issues.filter(i => i.severity === 'error').length === 0,
    errors: issues.filter(i => i.severity === 'error').length,
    warnings: issues.filter(i => i.severity === 'warning').length,
    issues,
  };
}

module.exports = { validateConfig, validateSlide };
