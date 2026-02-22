const cover = require('./page/cover');
const text = require('./page/text');
const list = require('./page/list');
const compare = require('./page/compare');
const timeline = require('./page/timeline');
const kpi = require('./page/kpi');
const quote = require('./page/quote');
const qa = require('./page/qa');

/* ── 旧名 → 新名 别名映射（兼容 1-2 版本后移除） ── */
const ALIASES = {
  'cover.pill_center': 'cover.glow',
  'hero.one_liner': 'text.hero',
  'focus.single_card': 'text.focus',
  'insight.callout': 'text.insight',
  'list.step_cards': 'list.steps',
  'list.step_list': 'list.numbered',
  'pros.cons': 'compare.pros_cons',
  'flow.process': 'timeline.flow',
  'summary.cta': 'ending.cta',
};

function renderByType(slide, theme, configDir, config) {
  const type = ALIASES[slide.type] || slide.type;

  switch (type) {
    case 'cover.hero':
      return cover.coverHero(slide, theme, config);
    case 'cover.glow':
      return cover.coverPillCenter(slide, theme, config);

    case 'quote.card':
      return quote.quoteCard(slide, theme, config);

    case 'text.hero':
      return text.heroOneLiner(slide, theme, config);
    case 'divider.section':
      return text.dividerSection(slide, theme, config);
    case 'text.block':
      return text.textBlock(slide, theme, config);
    case 'text.zebra':
      return text.textZebra(slide, theme, config);
    case 'text.focus':
      return text.focusSingleCard(slide, theme, config);
    case 'text.insight':
      return text.insightCallout(slide, theme, config);

    case 'list.standard':
      return list.listStandard(slide, theme, config);
    case 'list.cards':
      return list.listCards(slide, theme, config);
    case 'list.checklist':
      return list.listChecklist(slide, theme, config);
    case 'list.steps':
      return list.listStepCards(slide, theme, config);
    case 'list.numbered':
      return list.stepList(slide, theme, config);

    case 'compare.split':
      return compare.compareSplit(slide, theme, config, configDir);
    case 'compare.stack':
      return compare.compareStack(slide, theme, config, configDir);
    case 'compare.pros_cons':
      return compare.prosCons(slide, theme, config);

    case 'timeline.vertical':
      return timeline.timelineVertical(slide, theme, config);
    case 'timeline.flow':
      return timeline.flowProcess(slide, theme, config);

    case 'kpi.stat':
      return kpi.kpiStat(slide, theme, config);

    case 'qa.bubble':
      return qa.qaBubble(slide, theme, config);
    case 'ending.cta':
      return qa.summaryCta(slide, theme, config);

    default:
      return null;
  }
}

module.exports = { renderByType, ALIASES };
