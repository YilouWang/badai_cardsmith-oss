const fs = require('fs');
const path = require('path');
const { resolveConfigTarget, ensureDir, getPackageRoot, readJson, writeJson } = require('../utils');

function loadFeedback(filePath) {
  if (!fs.existsSync(filePath)) return [];
  try {
    const data = JSON.parse(fs.readFileSync(filePath, 'utf-8'));
    return Array.isArray(data) ? data : [];
  } catch (err) {
    return [];
  }
}

function feedbackCommand(text, options) {
  if (!text) {
    throw new Error('Please provide feedback text.');
  }

  const baseDir = options.path
    ? resolveConfigTarget(options.path).baseDir
    : getPackageRoot();

  ensureDir(baseDir);
  const feedbackPath = path.join(baseDir, 'feedback.json');

  const entry = {
    time: new Date().toISOString(),
    text: text.trim()
  };

  const feedback = loadFeedback(feedbackPath);
  feedback.push(entry);
  writeJson(feedbackPath, feedback);

  console.log(`Feedback saved: ${feedbackPath}`);
}

module.exports = feedbackCommand;
