const fs = require('fs');
const path = require('path');
const {
  getPackageRoot,
  copyFile,
  ensureDir
} = require('../utils');

function initCommand(options) {
  const cwd = process.cwd();
  const targetConfig = path.resolve(cwd, options.config || 'config.user.json');
  if (fs.existsSync(targetConfig) && !options.force) {
    throw new Error(`Config already exists: ${targetConfig} (use --force to overwrite)`);
  }

  const template = options.template
    ? path.resolve(cwd, options.template)
    : path.join(getPackageRoot(), 'configs', 'config.demo.json');

  if (!fs.existsSync(template)) {
    throw new Error(`Template config not found: ${template}`);
  }

  copyFile(template, targetConfig);
  ensureDir(path.join(path.dirname(targetConfig), 'output'));

  console.log('Initialized:');
  console.log(`  ${targetConfig}`);
  console.log(`  ${path.join(path.dirname(targetConfig), 'output')}`);
}

module.exports = initCommand;
