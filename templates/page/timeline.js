const { wrapHtml, getWatermark } = require('../core/shared');

function timelineVertical(data, theme, config) {
  const accentColor = data.accentColor || 'var(--accent)';
  const items = (data.items || []).map((item, i) => {
    const text = typeof item === 'string' ? item : (item.text || item);
    const time = typeof item === 'string' ? '' : (item.time || '');
    const isLast = i === (data.items || []).length - 1;
    return `
    <div class="row">
      <div class="track">
        <div class="dot-ring"><div class="dot"></div></div>
        ${!isLast ? '<div class="line"></div>' : ''}
      </div>
      <div class="card">
        ${time ? `<div class="time">${time}</div>` : ''}
        <div class="text">${text}</div>
      </div>
    </div>`;
  }).join('');
  const css = `
    body { justify-content: flex-start; }
    .title { position: absolute; top: 110px; left: 60px; right: 60px; font-size: 52px; font-weight: 900; text-align: left; color: var(--accent); }
    .timeline { margin-top: 190px; width: 100%; position: relative; }
    .row { display: flex; gap: 20px; }
    .track { display: flex; flex-direction: column; align-items: center; width: 28px; flex-shrink: 0; }
    .dot-ring { width: 22px; height: 22px; border-radius: 50%; border: 3px solid ${accentColor}; display: flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 18px; }
    .dot { width: 10px; height: 10px; border-radius: 50%; background: ${accentColor}; }
    .line { width: 3px; flex: 1; background: ${accentColor}; opacity: 0.2; margin: 4px 0; }
    .card { flex: 1; background: var(--card-bg); border-radius: 16px; padding: 22px 26px; margin-bottom: 14px; }
    .time { font-size: 28px; color: ${accentColor}; margin-bottom: 8px; font-weight: 700; text-transform: uppercase; letter-spacing: 1px; }
    .text { font-size: 36px; line-height: 1.55; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="title">${data.title || ''}</div>
    <div class="timeline">${items}</div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function flowProcess(data, theme, config) {
  const accentColor = data.accentColor || 'var(--accent)';
  const steps = (data.steps || []).map((s, i) => `
    <div class="step">
      <div class="left">
        <div class="num">${i + 1}</div>
        ${i < (data.steps || []).length - 1 ? '<div class="line"></div>' : ''}
      </div>
      <div class="card">
        <div class="text">${s}</div>
      </div>
    </div>
  `).join('');
  const css = `
    .title { font-size: 52px; font-weight: 900; text-align: left; margin-bottom: 30px; color: var(--text); width: 100%; }
    .flow { width: 100%; }
    .step { display: flex; gap: 20px; }
    .left { display: flex; flex-direction: column; align-items: center; width: 48px; flex-shrink: 0; }
    .num { width: 48px; height: 48px; border-radius: 50%; background: ${accentColor}; color: #fff; display: flex; align-items: center; justify-content: center; font-weight: 900; font-size: 26px; flex-shrink: 0; }
    .line { width: 3px; flex: 1; background: ${accentColor}; opacity: 0.3; margin: 4px 0; }
    .card { flex: 1; background: var(--card-bg); border-radius: 16px; padding: 22px 26px; margin-bottom: 14px; }
    .text { font-size: 34px; line-height: 1.6; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="title">${data.title || ''}</div>
    <div class="flow">${steps}</div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

module.exports = { timelineVertical, flowProcess };
