const fs = require('fs');
const path = require('path');
const { getPackageRoot } = require('./cli/utils');

function parseEnvLine(line) {
  const match = line.match(/^\s*([A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*(.*)\s*$/);
  if (!match) return null;
  let value = match[2] || '';
  if (
    (value.startsWith('"') && value.endsWith('"')) ||
    (value.startsWith("'") && value.endsWith("'"))
  ) {
    value = value.slice(1, -1);
  }
  value = value.replace(/\\n/g, '\n');
  return { key: match[1], value };
}

function loadEnvFile(filePath) {
  if (!fs.existsSync(filePath)) return false;
  const content = fs.readFileSync(filePath, 'utf-8');
  const lines = content.split(/\r?\n/);
  for (const line of lines) {
    if (!line || line.trim().startsWith('#')) continue;
    const parsed = parseEnvLine(line);
    if (!parsed) continue;
    if (!process.env[parsed.key]) {
      process.env[parsed.key] = parsed.value;
    }
  }
  return true;
}

function loadDotEnv(rootDir = getPackageRoot()) {
  const candidates = [];
  const cwd = process.cwd();
  if (cwd) candidates.push(path.join(cwd, '.env'));
  if (rootDir && rootDir !== cwd) candidates.push(path.join(rootDir, '.env'));
  const seen = new Set();
  for (const filePath of candidates) {
    if (seen.has(filePath)) continue;
    seen.add(filePath);
    loadEnvFile(filePath);
  }
}

module.exports = { loadDotEnv };
