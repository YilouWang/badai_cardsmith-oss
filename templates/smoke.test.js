/**
 * Smoke test — 验证全部 20 个模板类型不抛错、输出合法 HTML
 *
 * 用法: node templates/smoke.test.js
 */

const assert = require('assert');
const path = require('path');
const { renderByType } = require('./index');

const THEME = 'productivity';
const CONFIG_DIR = path.resolve(__dirname, 'demo');
const CONFIG = { theme: THEME, watermark: '🐙 Badai', badge: '⚡ 测试' };

const FIXTURES = {
  /* ── Cover 封面 ── */
  'cover.hero':          { title: '测试封面', subtitle: '副标题' },
  'cover.glow':          { title: '标签封面', pill: '系列' },

  /* ── Quote 引用 ── */
  'quote.card':          { quote: '这是一句名言', author: '作者' },

  /* ── Text 文本 ── */
  'text.hero':           { title: '大字金句' },
  'divider.section':     { title: '章节分隔' },
  'text.block':          { title: '段落正文', paragraphs: ['第一段内容', '第二段内容'] },
  'text.zebra':          { title: '交替文本', lines: ['大字行', '小字行', '大字行二'] },
  'text.focus':          { text: '这是单条重点内容' },
  'text.insight':        { quote: '洞察引用文本', bullets: ['分析一', '分析二'] },

  /* ── List 列表 ── */
  'list.standard':       { title: '标准列表', items: [{ icon: '🔹', text: '条目一' }, { icon: '🔹', text: '条目二' }] },
  'list.cards':          { title: '卡片网格', items: [{ icon: '✨', text: '功能一' }, { icon: '✨', text: '功能二' }] },
  'list.checklist':      { title: '清单', items: ['待办一', '待办二', '待办三'] },
  'list.steps':          { title: '步骤卡片', items: [{ label: 'Step 1', text: '第一步' }, { label: 'Step 2', text: '第二步' }] },
  'list.numbered':       { title: '编号步骤', items: ['第一步', '第二步', '第三步'] },

  /* ── Compare 对比 ── */
  'compare.split':       { title: '左右对比', leftTitle: 'A方案', rightTitle: 'B方案', left: ['优点一', '优点二'], right: ['缺点一', '缺点二'] },
  'compare.stack':       { title: '上下对比', leftTitle: '旧方案', rightTitle: '新方案', left: ['旧特征一'], right: ['新特征一'] },
  'compare.pros_cons':   { title: '优缺点分析', pros: ['优点一', '优点二'], cons: ['缺点一', '缺点二'] },

  /* ── Timeline 时间线 ── */
  'timeline.vertical':   { title: '垂直时间线', items: [{ time: '2024', text: '事件一' }, { time: '2025', text: '事件二' }] },
  'timeline.flow':       { title: '流程步骤', steps: ['准备', '执行', '验证'] },

  /* ── KPI 数据 ── */
  'kpi.stat':            { number: '99%', label: '准确率', desc: '模型在测试集上的表现' },

  /* ── QA 问答 ── */
  'qa.bubble':           { title: '常见问题', question: '这是什么？', answer: '这是模板测试' },

  /* ── Ending 结尾 ── */
  'ending.cta':          { title: '总结', summary: '感谢阅读，这是总结内容', cta: '立即关注' },
};

/* ── Alias 兼容性测试 ── */
const ALIAS_FIXTURES = {
  'cover.pill_center':   { title: '别名封面', pill: '系列' },
  'hero.one_liner':      { title: '别名金句' },
  'focus.single_card':   { text: '别名重点' },
  'summary.cta':         { title: '别名总结', summary: '别名内容', cta: '关注' },
  'pros.cons':           { title: '别名对比', pros: ['优'], cons: ['缺'] },
  'flow.process':        { title: '别名流程', steps: ['步骤一'] },
  'list.step_cards':     { title: '别名步骤', items: [{ label: 'S1', text: '步骤' }] },
  'list.step_list':      { title: '别名编号', items: ['条目一'] },
  'insight.callout':     { quote: '别名洞察', bullets: ['分析'] },
};

let passed = 0;
let failed = 0;
const errors = [];

const types = Object.keys(FIXTURES);
const aliasTypes = Object.keys(ALIAS_FIXTURES);
const total = types.length + aliasTypes.length;

console.log(`Running smoke tests for ${types.length} template types + ${aliasTypes.length} aliases...\n`);

for (const type of types) {
  const slide = { type, pageNum: '1/1', ...FIXTURES[type] };
  try {
    const html = renderByType(slide, THEME, CONFIG_DIR, CONFIG);
    assert.ok(typeof html === 'string' && html.length > 0, `${type}: returned empty or non-string`);
    assert.ok(html.includes('class="watermark"'), `${type}: missing watermark`);
    assert.ok(html.includes('class="page-num"'), `${type}: missing page-num`);
    passed++;
    process.stdout.write(`  PASS  ${type}\n`);
  } catch (err) {
    failed++;
    errors.push({ type, message: err.message });
    process.stdout.write(`  FAIL  ${type}: ${err.message}\n`);
  }
}

console.log('\nAlias tests:');
for (const type of aliasTypes) {
  const slide = { type, pageNum: '1/1', ...ALIAS_FIXTURES[type] };
  try {
    const html = renderByType(slide, THEME, CONFIG_DIR, CONFIG);
    assert.ok(typeof html === 'string' && html.length > 0, `${type} (alias): returned empty or non-string`);
    passed++;
    process.stdout.write(`  PASS  ${type} (alias)\n`);
  } catch (err) {
    failed++;
    errors.push({ type: `${type} (alias)`, message: err.message });
    process.stdout.write(`  FAIL  ${type} (alias): ${err.message}\n`);
  }
}

console.log(`\n${'='.repeat(50)}`);
console.log(`Results: ${passed} passed, ${failed} failed, ${total} total`);
if (errors.length) {
  console.log('\nFailures:');
  errors.forEach(e => console.log(`  - ${e.type}: ${e.message}`));
  process.exit(1);
}
