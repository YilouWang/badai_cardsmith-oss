const fs = require('fs');
const path = require('path');
const {
  getPackageRoot,
  ensureDir,
  copyFile,
  readJson,
  writeJson,
  ensureDatePrefix,
  getSeriesDefaults
} = require('../utils');

function shouldReplaceTitle(title) {
  if (!title) return true;
  return /标题|未命名/.test(title);
}

function newCommand(series, title, options) {
  const cwd = process.cwd();
  const category = options.category || '推文';
  const folderTitle = ensureDatePrefix(title);

  const targetDir = path.join(cwd, 'rednotes', category, series, folderTitle);
  const configPath = path.join(targetDir, 'config.json');
  const outputDir = path.join(targetDir, 'output');

  if (fs.existsSync(configPath) && !options.force) {
    throw new Error(`Config already exists: ${configPath} (use --force to overwrite)`);
  }

  const template = options.template
    ? path.resolve(cwd, options.template)
    : path.join(getPackageRoot(), 'configs', 'config.demo.json');

  if (!fs.existsSync(template)) {
    throw new Error(`Template config not found: ${template}`);
  }

  ensureDir(targetDir);
  copyFile(template, configPath);

  const config = readJson(configPath);
  const defaults = getSeriesDefaults(series);

  config.theme = options.theme || defaults.theme;
  config.badge = options.badge || defaults.badge;
  config.watermark = options.watermark || defaults.watermark;
  config.series = series;

  if (Array.isArray(config.slides) && config.slides.length > 0) {
    const first = config.slides[0];
    if (first && typeof first === 'object' && shouldReplaceTitle(first.title)) {
      first.title = title;
    }
  }

  writeJson(configPath, config);
  ensureDir(outputDir);

  console.log('Created:');
  console.log(`  ${targetDir}`);
  console.log(`  ${configPath}`);
  console.log(`  ${outputDir}`);
  console.log('Defaults:');
  console.log(`  theme=${config.theme}`);
  console.log(`  badge=${config.badge}`);
  console.log(`  watermark=${config.watermark}`);
}

module.exports = newCommand;
