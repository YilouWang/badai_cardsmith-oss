const { wrapHtml, getWatermark } = require('../core/shared');

function listStandard(data, theme, config) {
  const items = (data.items || []).map(item => {
    if (typeof item === 'string') return `<div class="item"><span class="icon">🔹</span> ${item}</div>`;
    return `<div class="item"><span class="icon">${item.icon || '🔹'}</span> ${item.text || item}</div>`;
  }).join('');
  const css = `
    .title { font-size: 52px; font-weight: 800; text-align: center; margin-bottom: 70px; color: var(--accent); }
    .list-box { width: 100%; }
    .item { background: var(--card-bg); border-left: 6px solid var(--accent); padding: 30px 40px; margin-bottom: 25px; font-size: 36px; border-radius: 15px; display: flex; align-items: center; gap: 15px; }
    .icon { font-size: 38px; flex-shrink: 0; }
    .conclusion { margin-top: 50px; font-size: 36px; text-align: center; color: var(--accent-strong); line-height: 1.6; font-weight: 600; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="title">${data.title || ''}</div>
    <div class="list-box">${items}</div>
    ${data.conclusion ? `<div class="conclusion">${data.conclusion}</div>` : ''}
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function listCards(data, theme, config) {
  const columns = data.columns || 2;
  const dense = !!data.dense;
  const cards = (data.items || []).map(item => {
    const text = typeof item === 'string' ? item : (item.text || item);
    const icon = typeof item === 'string' ? '✨' : (item.icon || '✨');
    return `
    <div class="card">
      <div class="icon">${icon}</div>
      <div class="text">${text}</div>
    </div>
  `;}).join('');
  const css = `
    .title { font-size: 50px; font-weight: 800; text-align: center; margin-bottom: 40px; color: var(--accent); }
    .grid { display: grid; grid-template-columns: ${columns === 1 ? '1fr' : '1fr 1fr'}; gap: 24px; width: 100%; }
    .card { background: var(--card-bg); border-radius: 22px; padding: ${dense ? '20px' : '28px'}; min-height: ${dense ? '140px' : '180px'}; }
    .icon { font-size: ${dense ? '32px' : '40px'}; margin-bottom: 12px; }
    .text { font-size: ${dense ? '26px' : '30px'}; line-height: 1.6; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="title">${data.title || ''}</div>
    <div class="grid">${cards}</div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function listChecklist(data, theme, config) {
  const items = (data.items || []).map(item => `
    <div class="row"><span class="check">✅</span><span class="text">${item}</span></div>
  `).join('');
  const css = `
    .title { font-size: 52px; font-weight: 800; text-align: center; margin-bottom: 50px; color: var(--accent); }
    .row { display: flex; align-items: center; gap: 16px; font-size: 36px; margin-bottom: 22px; }
    .check { font-size: 36px; }
    .text { flex: 1; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="title">${data.title || ''}</div>
    <div class="list">${items}</div>
    ${data.conclusion ? `<div class="conclusion">${data.conclusion}</div>` : ''}
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function listStepCards(data, theme, config) {
  const dense = !!data.dense;
  const titleColor = data.titleColor || 'var(--text)';
  const titleFontSize = Number(data.titleFontSize || 52);
  const labelColor = data.labelColor || 'var(--accent)';
  const labelFontSize = Number(data.labelFontSize || (dense ? 28 : 32));
  const textFontSize = Number(data.textFontSize || (dense ? 30 : 36));
  const cards = (data.items || []).map(item => {
    const text = typeof item === 'string' ? item : (item.text || item);
    const label = typeof item === 'string' ? '' : (item.label || '');
    return `
    <div class="card">
      <div class="label">${label}</div>
      <div class="text">${text}</div>
    </div>
  `;}).join('');
  const css = `
    .title { font-size: ${titleFontSize}px; font-weight: 900; color: ${titleColor}; width: 100%; text-align: left; margin-bottom: 24px; }
    .stack { width: 100%; }
    .card { background: var(--card-bg); border-radius: 16px; padding: ${dense ? '18px 22px' : '24px 28px'}; margin-bottom: ${dense ? '12px' : '16px'}; }
    .label { font-size: ${labelFontSize}px; color: ${labelColor}; margin-bottom: 8px; font-weight: 800; }
    .text { font-size: ${textFontSize}px; line-height: 1.58; color: var(--text); }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    ${data.title ? `<div class="title">${data.title}</div>` : ''}
    <div class="stack">${cards}</div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function stepList(data, theme, config) {
  const dense = !!data.dense;
  const variant = data.variant || 'circle';
  const accentColor = data.accentColor || 'var(--accent)';
  const numRadius = variant === 'square' ? '10px' : '50%';
  const items = (data.items || []).map((t, i) => `
    <div class="row">
      <div class="num">${i + 1}</div>
      <div class="text">${t}</div>
    </div>
  `).join('');
  const css = `
    .title { font-size: 56px; font-weight: 900; text-align: left; width: 100%; margin-bottom: 28px; color: var(--text); }
    .list { width: 100%; }
    .row { display: flex; align-items: flex-start; gap: 18px; margin-bottom: ${dense ? '14px' : '18px'}; background: var(--card-bg); border-radius: 16px; padding: ${dense ? '18px 22px' : '22px 26px'}; }
    .num { width: 44px; height: 44px; border-radius: ${numRadius}; background: ${accentColor}; display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 26px; color: #fff; flex-shrink: 0; }
    .text { font-size: ${dense ? '32px' : '36px'}; color: var(--text); line-height: 1.6; flex: 1; }
    .note { margin-top: 14px; text-align: center; font-size: 28px; color: var(--text-muted); }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    ${data.title ? `<div class="title">${data.title}</div>` : ''}
    <div class="list">${items}</div>
    ${data.note ? `<div class="note">${data.note}</div>` : ''}
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

module.exports = {
  listStandard,
  listCards,
  listChecklist,
  listStepCards,
  stepList
};
