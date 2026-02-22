const { wrapHtml, getWatermark } = require('../core/shared');

function qaBubble(data, theme, config) {
  const pairs = data.items || [{ question: data.question || '', answer: data.answer || '' }];
  const bubbles = pairs.map(p => {
    const q = p.question || p.q || '';
    const a = p.answer || p.a || '';
    return `
      <div class="bubble">
        <div class="q">Q: ${q}</div>
        <div class="a">A: ${a}</div>
      </div>
    `;
  }).join('');
  const css = `
    body { justify-content: center; }
    .title { font-size: 50px; font-weight: 800; text-align: left; margin-bottom: 28px; color: var(--text); width: 100%; }
    .bubbles { width: 100%; }
    .bubble { width: 100%; background: var(--card-bg); border-radius: 20px; padding: 28px 30px; margin-bottom: 18px; box-sizing: border-box; }
    .bubble:last-child { margin-bottom: 0; }
    .q { font-size: 38px; font-weight: 800; margin-bottom: 14px; color: var(--accent); }
    .a { font-size: 34px; line-height: 1.6; color: var(--text-muted); }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    ${data.title ? `<div class="title">${data.title}</div>` : ''}
    <div class="bubbles">${bubbles}</div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function summaryCta(data, theme, config) {
  const summaryPlain = !!data.summaryPlain;
  const headerFontSize = Number(data.headerFontSize || 64);
  const summaryFontSize = Number(data.summaryFontSize || (summaryPlain ? 44 : 38));
  const metaFontSize = Number(data.metaFontSize || 34);
  const ctaFontSize = Number(data.ctaFontSize || 38);
  const accentColor = data.accentColor || 'var(--accent)';
  const css = `
    body { justify-content: center; padding: 80px 60px; }
    .deco-line { position: absolute; top: 80px; left: 60px; width: 60px; height: 6px; background: ${accentColor}; border-radius: 6px; }
    .header { font-size: ${headerFontSize}px; font-weight: 900; color: var(--text); text-align: left; width: 100%; margin-bottom: 36px; line-height: 1.2; }
    .summary { background: ${summaryPlain ? 'transparent' : 'var(--card-bg)'}; border-radius: 20px; padding: ${summaryPlain ? '0' : '40px 44px'}; font-size: ${summaryFontSize}px; line-height: 1.65; text-align: left; width: 100%; box-sizing: border-box; margin-bottom: 20px; }
    .meta { background: var(--card-bg); border-radius: 16px; padding: 26px 32px; font-size: ${metaFontSize}px; line-height: 1.7; color: var(--text); text-align: left; width: 100%; box-sizing: border-box; margin-bottom: 20px; border-left: 5px solid ${accentColor}; }
    .cta { background: linear-gradient(135deg, #ff6b6b, #ff9f7f); padding: 30px 36px; border-radius: 18px; text-align: center; font-size: ${ctaFontSize}px; font-weight: 900; width: 100%; box-sizing: border-box; color: #fff; }
    .footer { position: absolute; bottom: 50px; left: 60px; right: 60px; text-align: center; font-size: 24px; color: var(--text-muted); }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="deco-line"></div>
    ${data.title ? `<div class="header">${data.title}</div>` : ''}
    ${data.summary ? `<div class="summary">${data.summary}</div>` : ''}
    ${data.meta ? `<div class="meta">${data.meta}</div>` : ''}
    ${data.cta ? `<div class="cta">${data.cta}</div>` : ''}
    ${data.footer ? `<div class="footer">${data.footer}</div>` : ''}
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

module.exports = { qaBubble, summaryCta };
