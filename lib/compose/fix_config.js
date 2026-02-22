/**
 * Config 修复建议（仅输出建议，不自动修改 config）
 *
 * 基于 validate_config 的 issues，给出具体的修复方案。
 * 第一版只做建议，不自动执行，避免破坏叙事顺序和系列一致性。
 */

const registry = require('../../templates/registry');

/**
 * 根据类别查找替代模板
 */
function findAlternatives(currentType, category, constraints) {
  const alternatives = [];
  for (const [type, meta] of Object.entries(registry)) {
    if (type === currentType) continue;
    if (meta.category !== category) continue;
    // 如果有 items 数量限制，推荐容量更大的
    if (constraints.minItems && meta.maxItems && meta.maxItems < constraints.minItems) continue;
    // 如果有文本长度限制，推荐承载更多文字的
    if (constraints.minTextChars && meta.maxItemTextChars && meta.maxItemTextChars < constraints.minTextChars) continue;
    alternatives.push({ type, ...meta });
  }
  return alternatives;
}

/**
 * 为每个 issue 生成具体修复建议
 */
function suggestFixes(issues) {
  const fixes = [];

  for (const issue of issues) {
    const fix = {
      slide: issue.slide,
      type: issue.type,
      rule: issue.rule,
      problem: issue.message,
    };

    switch (issue.rule) {
      case 'items_overflow': {
        const meta = registry[issue.type] || {};
        const maxItems = meta.maxItems || 5;
        // 建议 1: 拆分
        fix.suggestions = [
          {
            action: 'split',
            description: `将 ${meta.listField || 'items'} 拆为两页，每页不超过 ${maxItems} 条`,
          },
        ];
        // 建议 2: 换模板
        const alts = findAlternatives(issue.type, meta.category || 'list', {
          minItems: (meta.maxItems || 5) + 1,
        });
        if (alts.length > 0) {
          fix.suggestions.push({
            action: 'switch_template',
            description: `换用容量更大的模板`,
            alternatives: alts.map(a => a.type),
          });
        }
        break;
      }

      case 'left_items_overflow':
      case 'right_items_overflow': {
        fix.suggestions = [
          {
            action: 'switch_template',
            description: `换用 compare.stack（上下布局，每侧可容纳更多条目）`,
            alternatives: ['compare.stack'],
          },
          {
            action: 'reduce',
            description: `减少该侧条目数`,
          },
        ];
        break;
      }

      case 'item_text_too_long': {
        const meta = registry[issue.type] || {};
        fix.suggestions = [
          {
            action: 'shorten',
            description: `精简该条文案至 ${meta.maxItemTextChars || 30} 字以内`,
          },
        ];
        // 推荐高密度模板
        const alts = findAlternatives(issue.type, meta.category || 'list', {
          minTextChars: (meta.maxItemTextChars || 30) + 1,
        });
        if (alts.length > 0) {
          fix.suggestions.push({
            action: 'switch_template',
            description: `换用可承载更多文字的模板`,
            alternatives: alts.map(a => a.type),
          });
        }
        break;
      }

      case 'suggest_stack_layout': {
        fix.suggestions = [
          {
            action: 'switch_template',
            description: `文本较长，建议换用上下布局的对比模板`,
            alternatives: ['compare.stack', 'compare.soft'],
          },
        ];
        break;
      }

      case 'title_too_long': {
        fix.suggestions = [
          {
            action: 'shorten',
            description: `精简标题，或使用 titleScale 参数缩小字号`,
          },
        ];
        break;
      }

      case 'template_overuse': {
        const meta = registry[issue.type] || {};
        const alts = findAlternatives(issue.type, meta.category || 'list', {});
        fix.suggestions = [
          {
            action: 'diversify',
            description: `同模板使用过多，替换部分页面为同类模板`,
            alternatives: alts.slice(0, 5).map(a => a.type),
          },
        ];
        break;
      }

      default: {
        fix.suggestions = [{ action: 'manual', description: issue.suggestion || '请手动检查' }];
      }
    }

    fixes.push(fix);
  }

  return fixes;
}

module.exports = { suggestFixes, findAlternatives };
