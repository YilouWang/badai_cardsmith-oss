const fs = require('fs');
const { resolveConfigTarget } = require('../utils');
const { validateConfig } = require('../../compose/validate_config');
const { suggestFixes } = require('../../compose/fix_config');

function checkCommand(targetPath, options = {}) {
  if (!targetPath) {
    throw new Error('Please provide a config file or a rednote folder.');
  }
  const { configFile } = resolveConfigTarget(targetPath);
  if (!fs.existsSync(configFile)) {
    throw new Error(`Config not found: ${configFile}`);
  }

  const config = JSON.parse(fs.readFileSync(configFile, 'utf-8'));
  const result = validateConfig(config);

  // Machine-readable JSON output for contract node
  if (options.json) {
    console.log(JSON.stringify(result));
    if (!result.valid) process.exit(1);
    return;
  }

  if (result.issues.length === 0) {
    console.log('✓ Config passes all checks.');
    return;
  }

  console.log(`\nConfig check: ${result.errors} error(s), ${result.warnings} warning(s)\n`);

  for (const issue of result.issues) {
    const prefix = issue.severity === 'error' ? '✗' : '⚠';
    const slideInfo = issue.slide ? `[slide ${issue.slide}]` : '[global]';
    console.log(`  ${prefix} ${slideInfo} ${issue.message}`);
  }

  // 生成修复建议
  const fixes = suggestFixes(result.issues);
  if (fixes.length > 0) {
    console.log('\n--- Suggested Fixes ---\n');
    for (const fix of fixes) {
      const slideInfo = fix.slide ? `[slide ${fix.slide}]` : '[global]';
      console.log(`  ${slideInfo} ${fix.problem}`);
      for (const s of fix.suggestions) {
        console.log(`    → ${s.description}`);
        if (s.alternatives) {
          console.log(`      alternatives: ${s.alternatives.join(', ')}`);
        }
      }
    }
  }

  if (!result.valid) {
    console.log('\n⚠ Config has errors that may cause rendering issues.');
    process.exit(1);
  }
}

module.exports = checkCommand;
