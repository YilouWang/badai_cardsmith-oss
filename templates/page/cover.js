const { wrapHtml, getSeries, getBadge, getWatermark } = require('../core/shared');

function coverHero(data, theme, config) {
  const isLarge = data.variant === 'large';
  const titleScale = typeof data.titleScale === 'number' ? data.titleScale : 1;
  const subtitleScale = typeof data.subtitleScale === 'number' ? data.subtitleScale : 1;
  const titleSize = Math.round((isLarge ? 112 : 78) * titleScale);
  const subtitleSize = Math.round((isLarge ? 50 : 38) * subtitleScale);
  const badgeSize = isLarge ? 36 : 28;
  const badgePad = isLarge ? '18px 40px' : '14px 30px';
  const padding = isLarge ? '90px 60px' : '90px 70px';
  const align = data.align === 'left' ? 'left' : 'center';
  const badgeStyle = data.badgeStyle || 'gradient';

  const css = `
    body { padding: ${padding}; }
    .content { display: flex; flex-direction: column; align-items: ${align === 'left' ? 'flex-start' : 'center'}; width: 100%; }
    .series-badge {
      position: absolute;
      top: 50px;
      left: 60px;
      font-size: ${isLarge ? 28 : 24}px;
      color: var(--text-muted);
    }
    .badge {
      background: ${badgeStyle === 'gradient' ? 'linear-gradient(135deg, #e94560, #ff6b6b)' : 'rgba(255,255,255,0.12)'};
      border: ${badgeStyle === 'outline' ? '1px solid rgba(255,255,255,0.5)' : 'none'};
      padding: ${badgePad};
      border-radius: 35px;
      font-size: ${badgeSize}px;
      font-weight: 600;
      margin-bottom: ${isLarge ? 60 : 50}px;
    }
    .main-title {
      font-size: ${titleSize}px;
      font-weight: 900;
      text-align: ${align};
      line-height: ${isLarge ? 1.25 : 1.3};
      margin-bottom: ${isLarge ? 50 : 40}px;
      color: var(--text);
      letter-spacing: ${isLarge ? 2 : 0}px;
    }
    .subtitle {
      font-size: ${subtitleSize}px;
      color: var(--text-muted);
      text-align: ${align};
      line-height: 1.6;
    }
    .xhs-id {
      position: absolute;
      bottom: 40px;
      left: 50%;
      transform: translateX(-50%);
      font-size: 24px;
      color: var(--text-muted);
    }
  `;

  const html = `
    <div class="series-badge">${getSeries(data, config)}</div>
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="content">
      ${getBadge(data, config) ? `<div class="badge">${getBadge(data, config)}</div>` : ''}
      <div class="main-title">${data.title || ''}</div>
      <div class="subtitle">${data.subtitle || ''}</div>
    </div>
    <div class="watermark">${getWatermark(data, config)}</div>
    ${data.xhsId ? `<div class="xhs-id">小红书号：${data.xhsId}</div>` : ''}
  `;

  return wrapHtml(theme, css, html);
}

function coverPillCenter(data, theme, config) {
  const titleScale = typeof data.titleScale === 'number' ? data.titleScale : 1;
  const align = data.align === 'left' ? 'left' : 'center';
  const pillStyle = data.pillStyle || 'solid';
  const pillTone = data.pillTone || 'neutral';
  const glowColor = data.glowColor || 'rgba(155, 81, 224, 0.30)';
  const pillBg = {
    neutral: 'var(--card-bg)',
    blue: 'rgba(120,140,255,0.18)',
    red: 'rgba(255,120,120,0.18)',
    green: 'rgba(120,255,200,0.18)'
  }[pillTone] || 'var(--card-bg)';
  const css = `
    body { overflow: hidden; }
    .glow-left {
      position: absolute;
      width: 800px;
      height: 800px;
      left: -300px;
      top: -300px;
      border-radius: 50%;
      background: radial-gradient(circle, ${glowColor} 0%, transparent 70%);
      pointer-events: none;
      z-index: 0;
    }
    .glow-right {
      position: absolute;
      width: 600px;
      height: 600px;
      right: -200px;
      bottom: -200px;
      border-radius: 50%;
      background: radial-gradient(circle, rgba(120,140,255,0.2) 0%, transparent 70%);
      pointer-events: none;
      z-index: 0;
    }
    .series-badge {
      position: absolute;
      top: 50px;
      left: 60px;
      font-size: 28px;
      color: var(--text);
      font-weight: 800;
      z-index: 2;
    }
    .badge { display: inline-block; padding: 14px 30px; border-radius: 999px; background: rgba(255, 107, 107, 0.2); border: 1px solid rgba(255,107,107,0.5); font-size: 30px; font-weight: 700; margin-bottom: 36px; }
    .title { font-size: ${Math.round(78 * titleScale)}px; font-weight: 900; line-height: 1.25; text-align: ${align}; }
    .subtitle { margin-top: 24px; text-align: ${align}; font-size: 40px; color: var(--text-muted); }
    .divider { width: 60px; height: 5px; background: linear-gradient(90deg, var(--accent), var(--accent-strong)); border-radius: 5px; margin: 30px ${align === 'left' ? '0' : 'auto'}; }
    .pill { margin-top: 20px; background: ${pillBg}; padding: 16px 28px; border-radius: 999px; display: inline-block; font-size: 32px; border: ${pillStyle === 'outline' ? '1px solid rgba(120,140,255,0.4)' : 'none'}; }
    .center { text-align: ${align}; position: relative; z-index: 1; }
  `;
  const html = `
    <div class="glow-left"></div>
    <div class="glow-right"></div>
    <div class="series-badge">${getSeries(data, config)}</div>
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="center">
      ${getBadge(data, config) ? `<div class="badge">${getBadge(data, config)}</div>` : ''}
      <div class="title">${data.title || ''}</div>
      <div class="divider"></div>
      ${data.subtitle ? `<div class="subtitle">${data.subtitle}</div>` : ''}
      ${data.pill ? `<div class="pill">${data.pill}</div>` : ''}
    </div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

module.exports = {
  coverHero,
  coverPillCenter
};
