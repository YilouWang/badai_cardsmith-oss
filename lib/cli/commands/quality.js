const fs = require('fs');
const { resolveConfigTarget } = require('../utils');
const { evaluateConfig } = require('../../quality/evaluate');

async function qualityCommand(targetPath) {
  if (!targetPath) {
    throw new Error('Please provide a config file or a rednote folder.');
  }
  const { configFile } = resolveConfigTarget(targetPath);
  if (!fs.existsSync(configFile)) {
    throw new Error(`Config not found: ${configFile}`);
  }

  const result = await evaluateConfig(configFile);
  console.log(`Quality report: ${result.qualityPath}`);
  console.log(`Quality score: ${result.scoreMdPath} (${result.overallScore}, ${result.grade})`);
}

module.exports = qualityCommand;
