const fs = require('fs');
const { renderSlides } = require('../../render');
const { resolveConfigTarget, resolveOutputDir } = require('../utils');
const { evaluateConfig } = require('../../quality/evaluate');
const { validateConfig } = require('../../compose/validate_config');

async function renderCommand(targetPath, options) {
  if (!targetPath) {
    throw new Error('Please provide a config file or a rednote folder.');
  }
  const { configFile } = resolveConfigTarget(targetPath);
  if (!fs.existsSync(configFile)) {
    throw new Error(`Config not found: ${configFile}`);
  }

  // Pre-render validation (warning-only, never blocks)
  try {
    const config = JSON.parse(fs.readFileSync(configFile, 'utf-8'));
    const check = validateConfig(config);
    if (check.issues.length > 0) {
      console.log(`\n⚠ Pre-render check: ${check.errors} error(s), ${check.warnings} warning(s)`);
      for (const issue of check.issues) {
        const prefix = issue.severity === 'error' ? '✗' : '⚠';
        const slideInfo = issue.slide ? `[slide ${issue.slide}]` : '[global]';
        console.log(`  ${prefix} ${slideInfo} ${issue.message}`);
      }
      console.log('');
    }
  } catch (err) {
    console.warn(`⚠ Pre-render validation failed: ${err.message || err}`);
  }

  const outputDir = resolveOutputDir(configFile, options.out);
  await renderSlides(configFile, { outputDir });

  // Auto self-evaluation after each render run unless explicitly disabled.
  if (!options || options.eval !== false) {
    try {
      const result = await evaluateConfig(configFile);
      console.log(`Quality report: ${result.qualityPath}`);
      console.log(`Quality score: ${result.scoreMdPath} (${result.overallScore}, ${result.grade})`);
    } catch (err) {
      console.warn(`Auto quality evaluation failed: ${err.message || err}`);
    }
  }
}

module.exports = renderCommand;
