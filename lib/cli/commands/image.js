const fs = require('fs');
const path = require('path');
const { generateGeminiImage } = require('../../image/gemini');
const { ensureDir, resolveConfigTarget, readJson, writeJson, timeStamp } = require('../utils');

function normalizeOutPath(outArg, baseDir, name) {
  if (!outArg) {
    return path.join(baseDir, 'assets', name);
  }
  const resolved = path.isAbsolute(outArg) ? outArg : path.resolve(baseDir, outArg);
  if (fs.existsSync(resolved) && fs.statSync(resolved).isDirectory()) {
    return path.join(resolved, name);
  }
  if (outArg.endsWith('/') || outArg.endsWith(path.sep)) {
    return path.join(resolved, name);
  }
  return resolved;
}

function toRelativeIfInside(targetPath, baseDir) {
  const rel = path.relative(baseDir, targetPath);
  if (!rel.startsWith('..') && !path.isAbsolute(rel)) {
    return rel.split(path.sep).join('/');
  }
  return targetPath;
}

function buildSlidePayload(current, options, imagePath) {
  const payload = {
    type: options.template || current.type || 'text.showcase',
    pageNum: current.pageNum,
    imagePath
  };
  const title = options.title || current.title;
  const caption = options.caption || current.caption;
  const bullets = options.bullets && options.bullets.length ? options.bullets : current.bullets;
  if (title) payload.title = title;
  if (caption) payload.caption = caption;
  if (bullets && bullets.length) payload.bullets = bullets;
  return payload;
}

async function imageCommand(prompt, options) {
  if (!prompt) throw new Error('Please provide an image prompt.');

  const target = options.path ? resolveConfigTarget(options.path) : null;
  const baseDir = target ? target.baseDir : process.cwd();
  ensureDir(baseDir);

  const name = options.name || `ai-${timeStamp()}`;
  const outPath = normalizeOutPath(options.out, baseDir, name);

  const model = options.model;
  const imageSize = model && model.startsWith('gemini-2.5-flash-image')
    ? undefined
    : options.size;

  const { outPath: savedPath } = await generateGeminiImage({
    prompt,
    outPath,
    model,
    apiKey: options.apiKey,
    aspectRatio: options.aspect,
    imageSize
  });

  console.log(`Image saved: ${savedPath}`);

  if (target && options.slide) {
    if (!fs.existsSync(target.configFile)) {
      throw new Error(`Config not found: ${target.configFile}`);
    }
    const config = readJson(target.configFile);
    if (!Array.isArray(config.slides) || config.slides.length === 0) {
      throw new Error('Config has no slides to update.');
    }
    const slideIndex = Number(options.slide) - 1;
    if (!Number.isInteger(slideIndex) || slideIndex < 0 || slideIndex >= config.slides.length) {
      throw new Error(`Slide index out of range: ${options.slide}`);
    }
    const current = config.slides[slideIndex] || {};
    const relativePath = toRelativeIfInside(savedPath, target.baseDir);
    config.slides[slideIndex] = buildSlidePayload(current, options, relativePath);
    writeJson(target.configFile, config);
    console.log(`Slide ${options.slide} updated: ${target.configFile}`);
  }
}

module.exports = imageCommand;
