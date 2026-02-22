const path = require('path');
const fs = require('fs');
const { pathToFileURL } = require('url');
const tokens = require('./tokens');

const THEME_PRESETS = {
  octo: {
    bg: 'linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%)',
    text: '#ffffff',
    textMuted: 'rgba(255,255,255,0.7)',
    accent: '#4facfe',
    accentStrong: '#ff6b6b',
    cardBg: 'rgba(255,255,255,0.08)'
  }
};

const THEMES_DIR = path.join(__dirname, '..', '..', 'themes');

function loadThemeByName(name) {
  if (!name) return null;
  const filePath = path.join(THEMES_DIR, `${name}.json`);
  if (!fs.existsSync(filePath)) return null;
  try {
    const raw = fs.readFileSync(filePath, 'utf-8');
    return JSON.parse(raw);
  } catch (err) {
    console.warn(`⚠ Failed to load theme: ${filePath}`);
    return null;
  }
}

function resolveTheme(theme) {
  if (!theme) return THEME_PRESETS.octo;
  if (typeof theme === 'string') {
    return loadThemeByName(theme) || THEME_PRESETS[theme] || THEME_PRESETS.octo;
  }
  return { ...THEME_PRESETS.octo, ...theme };
}

function buildThemeCss(theme) {
  const t = resolveTheme(theme);
  return `
    :root {
      --bg: ${t.bg};
      --text: ${t.text};
      --text-muted: ${t.textMuted};
      --accent: ${t.accent};
      --accent-strong: ${t.accentStrong};
      --card-bg: ${t.cardBg};
    }
  `;
}

function baseStyles(theme) {
  return `
    ${buildThemeCss(theme)}
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
      width: ${tokens.canvas.width}px;
      height: ${tokens.canvas.height}px;
      background: var(--bg);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
      font-size: 28px;
      color: var(--text);
      display: flex;
      flex-direction: column;
      justify-content: center;
      align-items: center;
      padding: 80px 60px;
      position: relative;
    }
    .page-num {
      position: absolute;
      top: 50px;
      right: 60px;
      font-size: 28px;
      color: var(--text-muted);
    }
    .watermark {
      position: absolute;
      bottom: 40px;
      right: 50px;
      font-size: 32px;
      opacity: 0.6;
    }
  `;
}

function wrapHtml(theme, bodyCss, bodyHtml) {
  return `<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    ${baseStyles(theme)}
    ${bodyCss}
  </style>
</head>
<body>
  ${bodyHtml}
</body>
</html>`;
}

function resolveImageSrc(imagePath, configDir) {
  if (!imagePath) return '';
  if (/^data:|^https?:|^file:/.test(imagePath)) return imagePath;
  const absPath = path.isAbsolute(imagePath)
    ? imagePath
    : path.join(configDir, imagePath);
  try {
    const ext = path.extname(absPath).toLowerCase();
    const mime = ext === '.jpg' || ext === '.jpeg'
      ? 'image/jpeg'
      : ext === '.webp'
        ? 'image/webp'
        : ext === '.svg'
          ? 'image/svg+xml'
          : 'image/png';
    const buf = fs.readFileSync(absPath);
    return `data:${mime};base64,${buf.toString('base64')}`;
  } catch (err) {
    return pathToFileURL(absPath).href;
  }
}

function getSeries(slide, config) {
  return slide.series || config.series || '🐙 章鱼有话说';
}

function getBadge(slide, config) {
  return slide.badge || config.badge || '';
}

function getWatermark(slide, config) {
  return slide.watermark || config.watermark || '🐙 八带';
}

module.exports = {
  baseStyles,
  wrapHtml,
  resolveImageSrc,
  getSeries,
  getBadge,
  getWatermark
};
