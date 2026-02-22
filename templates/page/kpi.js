const { wrapHtml, getWatermark } = require('../core/shared');

function kpiStat(data, theme, config) {
  const css = `
    .kpi { text-align: center; }
    .number { font-size: 160px; font-weight: 900; color: var(--accent-strong); }
    .label { font-size: 40px; margin-top: 10px; }
    .desc { margin-top: 30px; font-size: 40px; color: var(--text-muted); line-height: 1.6; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="kpi">
      <div class="number">${data.number || ''}</div>
      <div class="label">${data.label || ''}</div>
      ${data.desc ? `<div class="desc">${data.desc}</div>` : ''}
    </div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

module.exports = { kpiStat };
