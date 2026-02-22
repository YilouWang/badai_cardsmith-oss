const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer');
const { renderByType } = require('../../templates');
const tokens = require('../../templates/core/tokens');

function getExecutablePath(config) {
  if (config && config.chromePath) return config.chromePath;
  if (process.env.CHROME_PATH) return process.env.CHROME_PATH;
  return undefined;
}

function getLaunchOptions(config) {
  const headless = typeof config.headless === 'boolean' ? config.headless : true;
  const executablePath = getExecutablePath(config);
  return {
    headless,
    executablePath,
    dumpio: !!config.dumpio,
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--disable-dev-shm-usage',
      '--disable-gpu',
      '--no-first-run',
      '--no-default-browser-check'
    ]
  };
}

function resolveOutputPath(configFile, baseDir) {
  if (path.basename(configFile) === 'config.json') {
    return path.join(baseDir, 'quality_report.json');
  }
  return path.join(baseDir, 'output', 'quality_report.json');
}

async function analyzeSlide(page) {
  const safeArea = tokens.safeArea;
  const canvas = tokens.canvas;
  const fontFloor = tokens.fontSize.floor;
  const orphanCharMin = tokens.layout.orphanCharMin;

  return page.evaluate((safeArea, canvas, fontFloor, orphanCharMin) => {
    const width = canvas.width;
    const height = canvas.height;
    const rootStyle = getComputedStyle(document.documentElement);
    const accent = rootStyle.getPropertyValue('--accent').trim();
    const accentStrong = rootStyle.getPropertyValue('--accent-strong').trim();

    const toRgb = (value) => {
      const el = document.createElement('span');
      el.style.color = value;
      document.body.appendChild(el);
      const rgb = getComputedStyle(el).color;
      el.remove();
      return rgb;
    };

    const accentRgb = accent ? toRgb(accent) : '';
    const accentStrongRgb = accentStrong ? toRgb(accentStrong) : '';

    let smallTextCount = 0;
    let minFontSize = Infinity;
    let overflowCount = 0;
    let accentCount = 0;
    let totalText = 0;

    // 收集可见内容元素（排除 page-num 和 watermark）
    const contentElements = [];

    const elements = Array.from(document.querySelectorAll('body *'));
    for (const el of elements) {
      if (el.classList.contains('page-num') || el.classList.contains('watermark')) continue;
      const style = getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') continue;
      const text = (el.textContent || '').trim();
      if (!text) continue;

      const fontSize = parseFloat(style.fontSize || '0');
      if (!Number.isNaN(fontSize)) {
        minFontSize = Math.min(minFontSize, fontSize);
        if (fontSize < fontFloor) smallTextCount += 1;
      }

      const rect = el.getBoundingClientRect();
      if (rect.right > width + 1 || rect.bottom > height + 1 || rect.left < -1 || rect.top < -1) {
        overflowCount += 1;
      }

      const color = style.color.trim();
      if (color && (color === accentRgb || color === accentStrongRgb)) {
        accentCount += 1;
      }

      totalText += 1;
      contentElements.push({ el, rect, className: el.className || el.tagName });
    }

    /* ── 新增检测 1: 安全区违规 ── */
    const safeAreaViolations = [];
    // 只检测 body 的直接子元素（顶层块）
    const topLevelEls = Array.from(document.querySelectorAll('body > *'));
    for (const el of topLevelEls) {
      if (el.classList.contains('page-num') || el.classList.contains('watermark')) continue;
      const style = getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') continue;
      if (style.position === 'absolute' || style.position === 'fixed') continue; // 绝对定位元素单独处理
      const rect = el.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) continue;

      if (rect.top < safeArea.top) {
        safeAreaViolations.push({ el: el.className || el.tagName, side: 'top', distance: Math.round(rect.top) });
      }
      if (rect.bottom > height - safeArea.bottom) {
        safeAreaViolations.push({ el: el.className || el.tagName, side: 'bottom', distance: Math.round(height - rect.bottom) });
      }
      if (rect.left < safeArea.left - 1) {
        safeAreaViolations.push({ el: el.className || el.tagName, side: 'left', distance: Math.round(rect.left) });
      }
      if (rect.right > width - safeArea.right + 1) {
        safeAreaViolations.push({ el: el.className || el.tagName, side: 'right', distance: Math.round(width - rect.right) });
      }
    }

    /* ── 新增检测 2: 标题-正文间距 ── */
    let titleBodyGap = -1;
    const titleEl = document.querySelector('.title, .header, [class*="title"], [class*="header"]');
    if (titleEl) {
      // 找标题之后的第一个非空兄弟元素
      let sibling = titleEl.nextElementSibling;
      while (sibling && (sibling.classList.contains('page-num') || sibling.classList.contains('watermark'))) {
        sibling = sibling.nextElementSibling;
      }
      if (sibling) {
        const titleRect = titleEl.getBoundingClientRect();
        const siblingRect = sibling.getBoundingClientRect();
        titleBodyGap = Math.round(siblingRect.top - titleRect.bottom);
      }
    }

    /* ── 新增检测 3: 元素遮挡 ── */
    const overlaps = [];
    // 只检测 body 的直接子元素之间的遮挡
    const visibleTopLevel = topLevelEls.filter(el => {
      if (el.classList.contains('page-num') || el.classList.contains('watermark')) return false;
      const s = getComputedStyle(el);
      if (s.display === 'none' || s.visibility === 'hidden' || s.opacity === '0') return false;
      if (s.position === 'absolute' || s.position === 'fixed') return false;
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0;
    });
    for (let i = 0; i < visibleTopLevel.length; i++) {
      for (let j = i + 1; j < visibleTopLevel.length; j++) {
        const a = visibleTopLevel[i].getBoundingClientRect();
        const b = visibleTopLevel[j].getBoundingClientRect();
        if (a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top) {
          overlaps.push({
            elA: visibleTopLevel[i].className || visibleTopLevel[i].tagName,
            elB: visibleTopLevel[j].className || visibleTopLevel[j].tagName,
          });
        }
      }
    }

    /* ── 新增检测 4: 孤字检测 ── */
    const orphanChars = [];
    // 检查所有叶子文本节点的最后一行字数
    const textEls = Array.from(document.querySelectorAll('body *')).filter(el => {
      if (el.classList.contains('page-num') || el.classList.contains('watermark')) return false;
      if (el.children.length > 0) return false; // 只检测叶子元素
      const s = getComputedStyle(el);
      if (s.display === 'none' || s.visibility === 'hidden') return false;
      const t = (el.textContent || '').trim();
      return t.length > 3; // 太短的文本不检测
    });
    for (const el of textEls) {
      try {
        const range = document.createRange();
        range.selectNodeContents(el);
        const rects = Array.from(range.getClientRects());
        if (rects.length > 1) {
          const lastRect = rects[rects.length - 1];
          const fontSize = parseFloat(getComputedStyle(el).fontSize);
          // 粗略估算最后一行字数：最后一行宽度 / 单字宽度
          const estimatedChars = Math.round(lastRect.width / fontSize);
          if (estimatedChars < orphanCharMin) {
            orphanChars.push({
              el: el.className || el.tagName,
              lastLineChars: estimatedChars,
              text: (el.textContent || '').trim().slice(0, 20),
            });
          }
        }
      } catch (e) {
        // getClientRects 可能在某些元素上失败
      }
    }

    /* ── 新增检测 5: 留白检测 ── */
    let blankRatio = 0;
    if (contentElements.length > 0) {
      let contentTop = height;
      let contentBottom = 0;
      let contentLeft = width;
      let contentRight = 0;
      for (const item of contentElements) {
        const r = item.rect;
        if (r.width === 0 || r.height === 0) continue;
        contentTop = Math.min(contentTop, r.top);
        contentBottom = Math.max(contentBottom, r.bottom);
        contentLeft = Math.min(contentLeft, r.left);
        contentRight = Math.max(contentRight, r.right);
      }
      const contentArea = (contentRight - contentLeft) * (contentBottom - contentTop);
      const canvasArea = width * height;
      blankRatio = canvasArea > 0 ? Math.round((1 - contentArea / canvasArea) * 100) / 100 : 0;
    }

    return {
      minFontSize: Number.isFinite(minFontSize) ? minFontSize : 0,
      smallTextCount,
      overflowCount,
      accentCount,
      totalText,
      // 新增
      safeAreaViolations,
      titleBodyGap,
      overlaps,
      orphanChars,
      blankRatio,
    };
  }, safeArea, canvas, fontFloor, orphanCharMin);
}

async function runQualityCheck(configFile) {
  if (!fs.existsSync(configFile)) {
    throw new Error(`Config not found: ${configFile}`);
  }
  const config = JSON.parse(fs.readFileSync(configFile, 'utf-8'));
  const slides = Array.isArray(config.slides) ? config.slides : [];
  const configDir = path.dirname(configFile);

  const browser = await puppeteer.launch(getLaunchOptions(config));
  const page = await browser.newPage();
  await page.setViewport({ width: tokens.canvas.width, height: tokens.canvas.height, deviceScaleFactor: 2 });

  const waitUntil = config.waitUntil || 'load';
  const timeout = typeof config.renderTimeout === 'number' ? config.renderTimeout : 60000;

  const results = [];
  for (const [index, slide] of slides.entries()) {
    const theme = slide.theme || config.theme;
    const html = renderByType(slide, theme, configDir, config);
    if (!html) {
      results.push({
        index: index + 1,
        type: slide.type || '(unknown)',
        warnings: ['unknown template type'],
        metrics: {}
      });
      continue;
    }

    await page.setContent(html, { waitUntil, timeout });
    const metrics = await analyzeSlide(page);
    const warnings = [];
    if (metrics.smallTextCount > 0) warnings.push('font too small');
    if (metrics.overflowCount > 0) warnings.push('text overflow');
    if (metrics.accentCount > 12) warnings.push('too many accent colors');
    // 新增 warnings
    if (metrics.safeAreaViolations.length > 0) warnings.push('safe area violation');
    if (metrics.titleBodyGap >= 0 && metrics.titleBodyGap < tokens.spacing.titleToBody.min) warnings.push('title-body too close');
    if (metrics.titleBodyGap > tokens.spacing.titleToBody.max) warnings.push('title-body too far');
    if (metrics.overlaps.length > 0) warnings.push('element overlap');
    if (metrics.orphanChars.length > 0) warnings.push('orphan character');
    if (metrics.blankRatio > tokens.layout.blankRatioThreshold) warnings.push('excessive blank space');

    results.push({
      index: index + 1,
      type: slide.type || '(unknown)',
      warnings,
      metrics
    });
  }

  await browser.close();

  const report = {
    generatedAt: new Date().toISOString(),
    configFile,
    slides: results
  };

  const outputPath = resolveOutputPath(configFile, path.dirname(configFile));
  fs.mkdirSync(path.dirname(outputPath), { recursive: true });
  fs.writeFileSync(outputPath, JSON.stringify(report, null, 2), 'utf-8');

  return outputPath;
}

module.exports = { runQualityCheck };
