const fs = require('fs');
const path = require('path');

function getPackageRoot() {
  return path.resolve(__dirname, '..', '..');
}

function ensureDir(dirPath) {
  fs.mkdirSync(dirPath, { recursive: true });
}

function readJson(filePath) {
  return JSON.parse(fs.readFileSync(filePath, 'utf-8'));
}

function writeJson(filePath, data) {
  const content = JSON.stringify(data, null, 2);
  fs.writeFileSync(filePath, `${content}\n`, 'utf-8');
}

function copyFile(src, dst) {
  ensureDir(path.dirname(dst));
  fs.copyFileSync(src, dst);
}

function isDir(filePath) {
  return fs.existsSync(filePath) && fs.statSync(filePath).isDirectory();
}

function resolveConfigTarget(inputPath) {
  const fullPath = path.resolve(process.cwd(), inputPath);
  if (isDir(fullPath)) {
    return {
      configFile: path.join(fullPath, 'config.json'),
      baseDir: fullPath
    };
  }
  return {
    configFile: fullPath,
    baseDir: path.dirname(fullPath)
  };
}

function resolveOutputDir(configFile, outArg) {
  const configDir = path.dirname(configFile);
  if (!outArg) return path.join(configDir, 'output');
  return path.isAbsolute(outArg) ? outArg : path.resolve(configDir, outArg);
}

function pad2(num) {
  return String(num).padStart(2, '0');
}

function dateStamp() {
  const now = new Date();
  return `${now.getFullYear()}-${pad2(now.getMonth() + 1)}-${pad2(now.getDate())}`;
}

function timeStamp() {
  const now = new Date();
  return `${now.getFullYear()}${pad2(now.getMonth() + 1)}${pad2(now.getDate())}-${pad2(now.getHours())}${pad2(now.getMinutes())}`;
}

function ensureDatePrefix(title) {
  const pattern = /^\d{4}-\d{2}-\d{2}-/;
  if (pattern.test(title)) return title;
  return `${dateStamp()}-${title}`;
}

function getSeriesDefaults() {
  return { theme: 'productivity', badge: '✨ Badai', watermark: '🐙 Badai' };
}

module.exports = {
  getPackageRoot,
  ensureDir,
  readJson,
  writeJson,
  copyFile,
  isDir,
  resolveConfigTarget,
  resolveOutputDir,
  dateStamp,
  timeStamp,
  ensureDatePrefix,
  getSeriesDefaults
};
