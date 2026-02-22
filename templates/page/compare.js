const { wrapHtml, getWatermark, resolveImageSrc } = require('../core/shared');

function stripHtml(input) {
  return String(input || '').replace(/<[^>]*>/g, '');
}

function estimateTitleLines(title) {
  const parts = String(title || '').split('<br>');
  let lines = 0;
  for (const part of parts) {
    const len = stripHtml(part).trim().length;
    lines += Math.max(1, Math.ceil(len / 18));
  }
  return Math.max(1, lines);
}

function contentTopByTitle(title) {
  return 140 + estimateTitleLines(title) * 72;
}

function shouldUseStackLayout(data) {
  if (data.layout === 'stack' || data.autoLayout === 'stack') return true;
  if (data.autoLayout === 'side') return false;
  const items = [...(data.left || []), ...(data.right || [])];
  if (!items.length) return false;
  const longest = items.reduce((max, item) => Math.max(max, stripHtml(item).length), 0);
  return longest > 26 || items.length > 8;
}

function buildBullets(items) {
  return (items || []).map((t) => `<div class="bullet">${t}</div>`).join('');
}

function compareStack(data, theme, config, configDir) {
  const left = buildBullets(data.left);
  const right = buildBullets(data.right);
  const leftIcon = data.leftIcon ? `<img class="icon" src="${resolveImageSrc(data.leftIcon, configDir)}" />` : '';
  const rightIcon = data.rightIcon ? `<img class="icon" src="${resolveImageSrc(data.rightIcon, configDir)}" />` : '';
  const titleColor = data.titleColor || 'var(--text)';
  const top = contentTopByTitle(data.title);
  const css = `
    body { justify-content: flex-start; }
    .title { position: absolute; top: 110px; left: 60px; right: 60px; font-size: 64px; font-weight: 900; text-align: left; color: ${titleColor}; line-height: 1.2; }
    .stack-wrap { margin-top: ${top}px; flex: 1; width: 100%; display: flex; flex-direction: column; justify-content: flex-start; }
    .section { background: var(--card-bg); border-radius: 22px; padding: 30px; margin-bottom: 18px; }
    .section h3 { font-size: 40px; margin-bottom: 12px; color: var(--accent); }
    .icon { width: 120px; height: 120px; object-fit: contain; display: block; margin: 0 0 12px; }
    .bullet { font-size: 36px; line-height: 1.6; margin-bottom: 10px; }
    .foot { margin-top: 8px; text-align: center; font-size: 34px; font-weight: 700; color: var(--accent-strong); }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="title">${data.title || ''}</div>
    <div class="stack-wrap">
      <div class="section">
        <h3>${data.leftTitle || 'A'}</h3>
        ${leftIcon}
        ${left}
      </div>
      <div class="section">
        <h3>${data.rightTitle || 'B'}</h3>
        ${rightIcon}
        ${right}
      </div>
      ${data.foot ? `<div class="foot">${data.foot}</div>` : ''}
    </div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function compareSplit(data, theme, config, configDir) {
  if (shouldUseStackLayout(data)) {
    return compareStack(data, theme, config, configDir);
  }

  const left = buildBullets(data.left);
  const right = buildBullets(data.right);
  const leftIcon = data.leftIcon ? `<img class="icon" src="${resolveImageSrc(data.leftIcon, configDir)}" />` : '';
  const rightIcon = data.rightIcon ? `<img class="icon" src="${resolveImageSrc(data.rightIcon, configDir)}" />` : '';
  const titleColor = data.titleColor || 'var(--text)';
  const top = contentTopByTitle(data.title);
  const footImage = data.footImage ? resolveImageSrc(data.footImage, configDir) : '';
  const footImageWidth = Number(data.footImageWidth || 360);
  const hasFootImage = !!footImage;
  const padBottom = typeof data.padBottom === 'number' ? data.padBottom : null;
  const footImageMaxHeight = Number(data.footImageMaxHeight || 280);
  const footFontSize = Number(data.footFontSize || 30);
  const keepFootBottom = data.keepFootBottom === true;
  const colMinHeight = Number(data.colMinHeight || (data.foot && !hasFootImage ? 560 : 0));
  const css = `
    body { justify-content: flex-start; ${padBottom !== null ? `padding-bottom: ${padBottom}px;` : ''} }
    .title { position: absolute; top: 110px; left: 60px; right: 60px; font-size: 64px; font-weight: 900; text-align: left; color: ${titleColor}; line-height: 1.2; }
    .cols-wrap { margin-top: ${top}px; flex: ${hasFootImage || !keepFootBottom ? '0 0 auto' : '1'}; width: 100%; display: flex; align-items: flex-start; }
    .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 28px; width: 100%; }
    .col { background: var(--card-bg); border-radius: 22px; padding: ${hasFootImage ? '24px' : '32px'}; ${colMinHeight > 0 ? `min-height: ${colMinHeight}px;` : ''} }
    .icon { width: 120px; height: 120px; object-fit: contain; display: block; margin: 0 auto 12px; }
    .col h3 { font-size: 40px; margin-bottom: 16px; color: var(--accent); }
    .bullet { font-size: ${hasFootImage ? '32px' : '36px'}; line-height: 1.5; margin-bottom: ${hasFootImage ? '8px' : '12px'}; }
    .foot-image-wrap { width: 100%; display: flex; justify-content: center; margin-top: 8px; }
    .foot-image { width: ${footImageWidth}px; max-height: ${footImageMaxHeight}px; object-fit: contain; border-radius: 18px; box-shadow: 0 16px 42px rgba(0,0,0,0.22); }
    .foot { margin-top: 14px; text-align: center; font-size: ${footFontSize}px; font-weight: 800; color: var(--accent-strong); line-height: 1.25; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="title">${data.title || ''}</div>
    <div class="cols-wrap">
      <div class="cols">
        <div class="col"><h3>${data.leftTitle || 'A'}</h3>${leftIcon}${left}</div>
        <div class="col"><h3>${data.rightTitle || 'B'}</h3>${rightIcon}${right}</div>
      </div>
    </div>
    ${footImage ? `<div class="foot-image-wrap"><img class="foot-image" src="${footImage}" /></div>` : ''}
    ${data.foot ? `<div class="foot">${data.foot}</div>` : ''}
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

function prosCons(data, theme, config) {
  const pros = buildBullets(data.pros);
  const cons = buildBullets(data.cons);
  const css = `
    body { justify-content: flex-start; }
    .title { position: absolute; top: 110px; left: 60px; right: 60px; font-size: 64px; font-weight: 900; text-align: left; color: var(--text); line-height: 1.2; }
    .cols-wrap { margin-top: 210px; flex: 1; width: 100%; display: flex; align-items: center; }
    .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 26px; width: 100%; }
    .col { background: var(--card-bg); border-radius: 22px; padding: 32px; }
    .col h3 { font-size: 42px; margin-bottom: 18px; }
    .pros h3 { color: #4caf50; }
    .cons h3 { color: #ff6b6b; }
    .bullet { font-size: 38px; line-height: 1.7; margin-bottom: 16px; }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="title">${data.title || ''}</div>
    <div class="cols-wrap">
      <div class="cols">
        <div class="col pros"><h3>${data.prosLabel || '好处'}</h3>${pros}</div>
        <div class="col cons"><h3>${data.consLabel || '风险'}</h3>${cons}</div>
      </div>
    </div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

module.exports = { compareSplit, compareStack, prosCons };
