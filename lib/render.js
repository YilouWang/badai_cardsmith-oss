/**
 * 小红书图片生成器 - 渲染入口
 * 模板拆分到 templates/ 目录
 */

const puppeteer = require('puppeteer');
const path = require('path');
const fs = require('fs');

const { renderByType } = require('../templates');
const tokens = require('../templates/core/tokens');

function getExecutablePath(config) {
  if (config && config.chromePath) return config.chromePath;
  if (process.env.CHROME_PATH) return process.env.CHROME_PATH;
  return undefined; // 让 Puppeteer 自己决定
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

function ensureSlides(config) {
  if (!config || !Array.isArray(config.slides)) {
    throw new Error('Config must include slides array.');
  }
}

function resolveOutputDir(configFile, outArg) {
  const configDir = path.dirname(configFile);
  if (!outArg) return path.join(configDir, 'output');
  return path.isAbsolute(outArg) ? outArg : path.resolve(configDir, outArg);
}

function getArgValue(flag) {
  const idx = process.argv.indexOf(flag);
  if (idx === -1) return null;
  return process.argv[idx + 1] || null;
}

async function renderSlides(configFile, options = {}) {
  if (!fs.existsSync(configFile)) {
    throw new Error(`Config file not found: ${configFile}`);
  }
  const config = JSON.parse(fs.readFileSync(configFile, 'utf-8'));
  ensureSlides(config);

  const configDir = path.dirname(configFile);
  const outputDir = resolveOutputDir(configFile, options.outputDir || getArgValue('--out'));
  const browser = await puppeteer.launch(getLaunchOptions(config));
  const page = await browser.newPage();
  await page.setViewport({ width: tokens.canvas.width, height: tokens.canvas.height, deviceScaleFactor: 2 });

  if (!fs.existsSync(outputDir)) {
    fs.mkdirSync(outputDir, { recursive: true });
  }

  for (const [index, slide] of config.slides.entries()) {
    const theme = slide.theme || config.theme;
    const html = renderByType(slide, theme, configDir, config);

    if (!html) {
      console.log(`⚠ Unknown type: ${slide.type}`);
      continue;
    }

    const slideNum = String(index + 1).padStart(2, '0');
    const outputFile = path.join(outputDir, `slide-${slideNum}.png`);

    const waitUntil = config.waitUntil || 'load';
    const timeout = typeof config.renderTimeout === 'number' ? config.renderTimeout : 60000;

    console.log(`Rendering slide ${slideNum} (${slide.type})...`);
    await page.setContent(html, { waitUntil, timeout });
    await page.screenshot({ path: outputFile, type: 'png' });
    console.log(`✓ ${outputFile}`);
  }

  await browser.close();
  console.log('\n✨ All slides rendered!');
}

if (require.main === module) {
  const configFile = process.argv[2] || path.join(__dirname, '..', 'configs', 'config.demo.json');
  renderSlides(configFile).catch(console.error);
}

module.exports = { renderSlides };
