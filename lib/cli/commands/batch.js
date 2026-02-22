const fs = require('fs');
const path = require('path');
const { renderSlides } = require('../../render');
const { isDir, readJson, resolveOutputDir, ensureDir } = require('../utils');

function resolveBatchOutputDir(configPath, outBase) {
  if (!outBase) return resolveOutputDir(configPath);
  const base = path.isAbsolute(outBase) ? outBase : path.resolve(process.cwd(), outBase);
  const name = path.basename(configPath, path.extname(configPath));
  return path.join(base, name);
}

function getBatchTargets(inputPath) {
  const fullPath = path.resolve(process.cwd(), inputPath);
  if (isDir(fullPath)) {
    return fs
      .readdirSync(fullPath)
      .filter(file => file.endsWith('.json'))
      .map(file => path.join(fullPath, file))
      .sort();
  }

  if (!fs.existsSync(fullPath)) {
    throw new Error(`Batch input not found: ${fullPath}`);
  }

  const data = readJson(fullPath);
  if (Array.isArray(data)) {
    return data.map(entry => path.resolve(path.dirname(fullPath), entry));
  }

  if (data && Array.isArray(data.configs)) {
    return data.configs.map(entry => path.resolve(path.dirname(fullPath), entry));
  }

  return [fullPath];
}

async function batchCommand(inputPath, options) {
  if (!inputPath) {
    throw new Error('Please provide a config file, a batch list, or a directory.');
  }

  const targets = getBatchTargets(inputPath);
  if (targets.length === 0) {
    console.log('No JSON configs found to render.');
    return;
  }

  for (const configPath of targets) {
    if (!fs.existsSync(configPath)) {
      console.warn(`Skipping missing config: ${configPath}`);
      continue;
    }
    const outputDir = resolveBatchOutputDir(configPath, options.out);
    ensureDir(outputDir);
    await renderSlides(configPath, { outputDir });
  }
}

module.exports = batchCommand;
