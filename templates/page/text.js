const { wrapHtml, getWatermark } = require('../core/shared');

function heroOneLiner(data, theme, config) {
  const css = `
    body { align-items: center; padding: 90px 70px; overflow: hidden; }
    .bg-word {
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      font-size: 260px;
      font-weight: 900;
      color: var(--accent);
      opacity: 0.15;
      letter-spacing: 8px;
      white-space: nowrap;
      pointer-events: none;
      text-transform: uppercase;
    }
    .deco-line {
      width: 80px;
      height: 6px;
      background: linear-gradient(90deg, var(--accent), var(--accent-strong));
      border-radius: 6px;
      margin-bottom: 36px;
    }
    .line {
      font-size: 100px;
      font-weight: 900;
      text-align: center;
      line-height: 1.15;
      letter-spacing: 2px;
      max-width: 900px;
      position: relative;
      z-index: 1;
    }
    .sub { margin-top: 30px; font-size: 36px; color: var(--text-muted); text-align: center; position: relative; z-index: 1; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    ${data.bgWord ? `<div class="bg-word">${data.bgWord}</div>` : ''}
    <div class="deco-line"></div>
    <div class="line">${data.title || ''}</div>
    ${data.subtitle ? `<div class="sub">${data.subtitle}</div>` : ''}
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function dividerSection(data, theme, config) {
  const accentColor = data.accentColor || 'var(--accent)';
  const css = `
    .divider { width: 100%; text-align: center; }
    .label { display: inline-block; padding: 14px 30px; background: ${accentColor}; color: #fff; border-radius: 12px; font-weight: 700; font-size: 30px; margin-bottom: 40px; }
    .deco { width: 50px; height: 5px; background: ${accentColor}; margin: 0 auto 30px; border-radius: 5px; }
    .title { font-size: 88px; font-weight: 900; line-height: 1.15; }
    .subtitle { margin-top: 22px; font-size: 40px; color: var(--text-muted); line-height: 1.4; }
    .line { width: 50%; height: 4px; background: ${accentColor}; margin: 40px auto 0; border-radius: 4px; opacity: 0.4; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="divider">
      ${data.label ? `<div class="label">${data.label}</div>` : '<div class="deco"></div>'}
      <div class="title">${data.title || ''}</div>
      ${data.subtitle ? `<div class="subtitle">${data.subtitle}</div>` : ''}
      <div class="line"></div>
    </div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function textBlock(data, theme, config) {
  const isMulti = data.variant === 'multi';
  const cardColor = data.cardColor || 'var(--card-bg)';
  const paragraphs = (data.paragraphs || []).map(p => `<div class="para">${p}</div>`).join('');
  const blocks = (data.blocks || []).map(b => `<div class="block">${b}</div>`).join('');
  const css = `
    body { justify-content: flex-start; }
    .title { position: absolute; top: 110px; left: 60px; right: 60px; font-size: 64px; font-weight: 900; text-align: left; color: var(--accent); }
    .content-wrap { margin-top: 170px; flex: 1; width: 100%; display: flex; flex-direction: column; justify-content: center; }
    .content { width: 100%; background: ${cardColor}; border-radius: 30px; padding: 60px 68px; }
    .para { font-size: 46px; line-height: 1.7; margin-bottom: 24px; }
    .para:last-child { margin-bottom: 0; }
    .conclusion { font-size: 50px; font-weight: 800; text-align: left; color: var(--accent-strong); line-height: 1.6; margin-top: 44px; }
    .blocks { width: 100%; display: grid; grid-template-columns: 1fr 1fr; gap: 30px; }
    .block { background: var(--card-bg); border-radius: 22px; padding: 34px; font-size: 40px; line-height: 1.6; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="title">${data.title || ''}</div>
    <div class="content-wrap">
      ${isMulti ? `<div class="blocks">${blocks}</div>` : `<div class="content">${paragraphs}</div>`}
      ${data.conclusion ? `<div class="conclusion">${data.conclusion}</div>` : ''}
    </div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function textZebra(data, theme, config) {
  const scale = typeof data.fontScale === 'number' ? data.fontScale : 1;
  const bigSize = Math.round(52 * scale);
  const smallSize = Math.round(34 * scale);
  const titleSize = Math.round(56 * scale);
  const lines = (data.lines || data.paragraphs || []).map((t, i) => {
    const isEven = i % 2 === 0;
    return `
    <div class="card ${isEven ? 'big' : 'small'}">
      <div class="idx">${String(i + 1).padStart(2, '0')}</div>
      <div class="body">${t}</div>
    </div>`;
  }).join('');
  const css = `
    body { justify-content: flex-start; }
    .title { position: absolute; top: 110px; left: 60px; right: 60px; font-size: ${titleSize}px; font-weight: 900; text-align: left; color: var(--accent); }
    .zebra { margin-top: 180px; width: 100%; display: flex; flex-direction: column; gap: 14px; }
    .card { display: flex; align-items: flex-start; gap: 18px; border-radius: 18px; padding: 26px 30px; }
    .card.big { background: var(--card-bg); }
    .card.small { background: var(--card-bg); opacity: 0.7; }
    .idx { font-size: 28px; font-weight: 900; color: var(--accent); opacity: 0.5; flex-shrink: 0; margin-top: 4px; }
    .card.big .body { font-size: ${bigSize}px; font-weight: 800; line-height: 1.5; color: var(--text); }
    .card.small .body { font-size: ${smallSize}px; font-weight: 700; line-height: 1.6; color: var(--text-muted); }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="title">${data.title || ''}</div>
    <div class="zebra">${lines}</div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function focusSingleCard(data, theme, config) {
  const size = data.size || 'md';
  const sizeMap = { sm: 0.85, md: 1, lg: 1.15 };
  const scale = sizeMap[size] || 1;
  const tone = data.tone || 'neutral';
  const toneBg = {
    neutral: 'var(--card-bg)',
    blue: 'rgba(120,140,255,0.18)',
    red: 'rgba(255,120,120,0.18)',
    green: 'rgba(120,255,200,0.18)'
  }[tone] || 'var(--card-bg)';
  const bg = data.cardColor || toneBg;
  const items = data.items || (data.text ? [data.text] : []);
  const cards = items.map(t => `<div class="card">${t}</div>`).join('');
  const css = `
    body { justify-content: flex-start; }
    .title { position: absolute; top: 110px; left: 60px; right: 60px; font-size: ${Math.round(56 * scale)}px; font-weight: 900; text-align: left; color: var(--accent); }
    .stack { margin-top: ${data.title ? '200px' : '0'}; width: 100%; flex: 1; display: flex; flex-direction: column; justify-content: center; }
    .card { width: ${Math.round(90 * scale)}%; margin: 0 auto ${items.length > 1 ? '18px' : '0'}; background: ${bg}; border-radius: 22px; padding: ${Math.round(44 * scale)}px; text-align: center; font-size: ${Math.round(42 * scale)}px; line-height: 1.6; box-shadow: 0 20px 60px rgba(0,0,0,0.12); border-left: 6px solid var(--accent); }
    .card:last-child { margin-bottom: 0; }
    .foot { margin-top: 20px; text-align: center; font-size: 30px; color: var(--text-muted); }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    ${data.title ? `<div class="title">${data.title}</div>` : ''}
    <div class="stack">${cards}</div>
    ${data.foot ? `<div class="foot">${data.foot}</div>` : ''}
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function insightCallout(data, theme, config) {
  const bullets = (data.bullets || []).map(t => `
    <div class="bullet">
      <div class="bullet-marker">▸</div>
      <div class="bullet-text">${t}</div>
    </div>`).join('');
  const css = `
    body { justify-content: flex-start; }
    .header { position: absolute; top: 110px; left: 60px; right: 60px; font-size: 52px; font-weight: 900; color: var(--accent); text-align: left; }
    .content { margin-top: 200px; width: 100%; flex: 1; display: flex; flex-direction: column; justify-content: center; }
    .quote { width: 100%; background: var(--card-bg); border-radius: 20px; padding: 32px 36px; font-size: 40px; line-height: 1.6; font-weight: 600; border-left: 6px solid var(--accent); position: relative; }
    .quote::before { content: '\\201C'; position: absolute; top: -10px; left: 16px; font-size: 80px; color: var(--accent); opacity: 0.3; font-family: Georgia, serif; }
    .bullets { margin-top: 24px; width: 100%; display: flex; flex-direction: column; gap: 12px; }
    .bullet { display: flex; align-items: flex-start; gap: 14px; padding: 14px 18px; background: var(--card-bg); border-radius: 12px; }
    .bullet-marker { color: var(--accent); font-size: 28px; flex-shrink: 0; margin-top: 6px; }
    .bullet-text { font-size: 36px; line-height: 1.55; color: var(--text); }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    ${data.title ? `<div class="header">${data.title}</div>` : ''}
    <div class="content">
      <div class="quote">${data.quote || ''}</div>
      <div class="bullets">${bullets}</div>
    </div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

module.exports = {
  heroOneLiner,
  dividerSection,
  textBlock,
  textZebra,
  focusSingleCard,
  insightCallout
};
