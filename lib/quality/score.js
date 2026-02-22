const fs = require('fs');
const path = require('path');
const tokens = require('../../templates/core/tokens');
const registry = require('../../templates/registry');

/* ── Load weights (active.json → fallback to built-in v0) ── */
const WEIGHTS_PATH = path.join(__dirname, 'weights', 'active.json');

const DEFAULT_WEIGHTS = {
  version: 'v0',
  rules: {
    overflow:       { base: 25, per_item: 5, cap: 45 },
    safeArea:       { per_item: 5, cap: 15 },
    overlap:        { per_item: 15, cap: 30 },
    layout_group_cap: 50,
    minFont_floor:  { penalty: 25 },
    minFont_low:    { penalty: 12 },
    smallText:      { per_item: 2, cap: 20 },
    noAccent:       { penalty: 6 },
    accentOveruse:  { base: 2, cap: 12 },
    titleBodyClose: { penalty: 10 },
    titleBodyFar:   { penalty: 5 },
    orphan:         { per_item: 8, cap: 15 },
    blank:          { penalty: 10 },
    templateMonotony: { per_item: 4, cap: 15 },
    consecutiveDupe:  { per_item: 5, cap: 15 }
  }
};

function loadWeights() {
  try {
    if (fs.existsSync(WEIGHTS_PATH)) {
      return JSON.parse(fs.readFileSync(WEIGHTS_PATH, 'utf-8'));
    }
  } catch (e) {
    // Fall through to defaults
  }
  return DEFAULT_WEIGHTS;
}

const W = loadWeights();
const R = W.rules;

function resolveQualityPath(configFile) {
  const baseDir = path.dirname(configFile);
  if (path.basename(configFile) === 'config.json') {
    return path.join(baseDir, 'quality_report.json');
  }
  return path.join(baseDir, 'output', 'quality_report.json');
}

function resolveScorePaths(configFile) {
  const baseDir = path.dirname(configFile);
  if (path.basename(configFile) === 'config.json') {
    return {
      jsonPath: path.join(baseDir, 'quality_score.json'),
      mdPath: path.join(baseDir, 'quality_score.md')
    };
  }
  return {
    jsonPath: path.join(baseDir, 'output', 'quality_score.json'),
    mdPath: path.join(baseDir, 'output', 'quality_score.md')
  };
}

function clampScore(num) {
  return Math.max(0, Math.min(100, Math.round(num)));
}

function scoreSlide(slide) {
  const metrics = slide.metrics || {};
  let score = 100;
  const deductions = [];

  const minFont = Number(metrics.minFontSize || 0);
  const smallTextCount = Number(metrics.smallTextCount || 0);
  const overflowCount = Number(metrics.overflowCount || 0);
  const accentCount = Number(metrics.accentCount || 0);

  // Extended metrics (backwards compat: missing = no penalty)
  const safeAreaViolations = Array.isArray(metrics.safeAreaViolations) ? metrics.safeAreaViolations : [];
  const titleBodyGap = typeof metrics.titleBodyGap === 'number' ? metrics.titleBodyGap : -1;
  const overlaps = Array.isArray(metrics.overlaps) ? metrics.overlaps : [];
  const orphanChars = Array.isArray(metrics.orphanChars) ? metrics.orphanChars : [];
  const blankRatio = typeof metrics.blankRatio === 'number' ? metrics.blankRatio : 0;

  /* ── Layout group: overflow / safeArea / overlap — capped ── */
  let layoutPenalty = 0;

  if (overflowCount > 0) {
    const d = Math.min(R.overflow.cap, R.overflow.base + overflowCount * R.overflow.per_item);
    layoutPenalty += d;
    deductions.push(`overflow(${overflowCount}): -${d}`);
  }

  // Safe area: only when no overflow (avoid double penalty)
  if (safeAreaViolations.length > 0 && overflowCount === 0) {
    const d = Math.min(R.safeArea.cap, safeAreaViolations.length * R.safeArea.per_item);
    layoutPenalty += d;
    deductions.push(`safeArea(${safeAreaViolations.length}): -${d}`);
  }

  // Overlaps: only when no overflow
  if (overlaps.length > 0 && overflowCount === 0) {
    const d = Math.min(R.overlap.cap, overlaps.length * R.overlap.per_item);
    layoutPenalty += d;
    deductions.push(`overlap(${overlaps.length}): -${d}`);
  }

  // Layout group cap
  score -= Math.min(R.layout_group_cap, layoutPenalty);

  /* ── Font size group ── */
  const fontFloor = tokens.fontSize.floor;
  if (minFont > 0 && minFont < fontFloor) {
    score -= R.minFont_floor.penalty;
    deductions.push(`minFont<${fontFloor}(${minFont.toFixed(1)}): -${R.minFont_floor.penalty}`);
  } else if (minFont > 0 && minFont < 28) {
    score -= R.minFont_low.penalty;
    deductions.push(`minFont<28(${minFont.toFixed(1)}): -${R.minFont_low.penalty}`);
  }

  if (smallTextCount > 0) {
    const d = Math.min(R.smallText.cap, smallTextCount * R.smallText.per_item);
    score -= d;
    deductions.push(`smallText(${smallTextCount}): -${d}`);
  }

  /* ── Accent color group ── */
  if (accentCount === 0) {
    score -= R.noAccent.penalty;
    deductions.push(`noAccent: -${R.noAccent.penalty}`);
  } else if (accentCount > 16) {
    const d = Math.min(R.accentOveruse.cap, Math.max(R.accentOveruse.base, accentCount - 16));
    score -= d;
    deductions.push(`accentOveruse(${accentCount}): -${d}`);
  }

  /* ── Spacing group ── */
  if (titleBodyGap >= 0 && titleBodyGap < tokens.spacing.titleToBody.min) {
    score -= R.titleBodyClose.penalty;
    deductions.push(`titleBodyClose(${titleBodyGap}px): -${R.titleBodyClose.penalty}`);
  } else if (titleBodyGap > tokens.spacing.titleToBody.max) {
    score -= R.titleBodyFar.penalty;
    deductions.push(`titleBodyFar(${titleBodyGap}px): -${R.titleBodyFar.penalty}`);
  }

  /* ── Typography details group ── */
  if (orphanChars.length > 0) {
    const d = Math.min(R.orphan.cap, orphanChars.length * R.orphan.per_item);
    score -= d;
    deductions.push(`orphan(${orphanChars.length}): -${d}`);
  }

  /* ── Blank space group (per-template density) ── */
  const density = (registry[slide.type] || {}).textDensity || 'medium';
  const blankThresholds = tokens.layout.blankByDensity || {};
  const blankThreshold = blankThresholds[density] || tokens.layout.blankRatioThreshold;
  if (blankRatio > blankThreshold) {
    score -= R.blank.penalty;
    deductions.push(`blank(${(blankRatio * 100).toFixed(0)}%>${Math.round(blankThreshold*100)}%): -${R.blank.penalty}`);
  }

  return {
    index: slide.index,
    type: slide.type,
    score: clampScore(score),
    deductions
  };
}

/* ── Series-level rules: cross-slide penalties ── */
function scoreSeriesRules(config) {
  const types = (config.slides || []).map(s => s.type || '');
  const deductions = [];

  // Rule 1: templateMonotony — same type appears >3 times
  if (R.templateMonotony) {
    const typeCounts = {};
    for (const t of types) typeCounts[t] = (typeCounts[t] || 0) + 1;
    for (const [t, count] of Object.entries(typeCounts)) {
      if (count > 3) {
        const d = Math.min(R.templateMonotony.cap, (count - 3) * R.templateMonotony.per_item);
        deductions.push({ rule: 'templateMonotony', detail: `${t}×${count}`, penalty: d });
      }
    }
  }

  // Rule 2: consecutiveDupe — adjacent slides same type
  if (R.consecutiveDupe) {
    let dupeCount = 0;
    for (let i = 1; i < types.length; i++) {
      if (types[i] === types[i - 1]) dupeCount++;
    }
    if (dupeCount > 0) {
      const d = Math.min(R.consecutiveDupe.cap, dupeCount * R.consecutiveDupe.per_item);
      deductions.push({ rule: 'consecutiveDupe', detail: `${dupeCount} pairs`, penalty: d });
    }
  }

  const totalPenalty = deductions.reduce((s, d) => s + d.penalty, 0);
  return { deductions, totalPenalty };
}

function gradeFromScore(score) {
  if (score >= 90) return 'A';
  if (score >= 80) return 'B';
  if (score >= 70) return 'C';
  if (score >= 60) return 'D';
  return 'F';
}

function buildMarkdown(result) {
  const lines = [
    '# Quality Score',
    '',
    `- Overall Score: ${result.overallScore} (${result.grade})`,
    `- Weights: ${W.version}`,
    `- Generated At: ${result.generatedAt}`,
    `- Config: ${result.configFile}`,
    '',
    '## Slide Scores'
  ];

  for (const slide of result.slides) {
    const detail = slide.deductions.length ? slide.deductions.join(', ') : 'no deductions';
    lines.push(`- [${slide.index}] ${slide.type}: ${slide.score} (${detail})`);
  }

  if (result.seriesDeductions && result.seriesDeductions.length > 0) {
    lines.push('', '## Series Rules');
    lines.push(`- Series Penalty: -${result.seriesPenalty}`);
    for (const d of result.seriesDeductions) {
      lines.push(`- ${d.rule}: ${d.detail} (-${d.penalty})`);
    }
  }

  lines.push('', '## Self Evaluation');
  lines.push(...result.selfEvaluation.map((x) => `- ${x}`));

  return `${lines.join('\n')}\n`;
}

function buildSelfEvaluation(result) {
  const lowSlides = result.slides.filter((s) => s.score < 80);
  const hasOverflow = result.slides.some((s) => s.deductions.some((d) => d.startsWith('overflow(')));
  const hasSmallFont = result.slides.some((s) => s.deductions.some((d) => d.startsWith('minFont<')));
  const hasAccentIssue = result.slides.some((s) => s.deductions.some((d) => d.includes('accent')));
  const hasSafeArea = result.slides.some((s) => s.deductions.some((d) => d.startsWith('safeArea(')));
  const hasOverlap = result.slides.some((s) => s.deductions.some((d) => d.startsWith('overlap(')));
  const hasOrphan = result.slides.some((s) => s.deductions.some((d) => d.startsWith('orphan(')));
  const hasBlank = result.slides.some((s) => s.deductions.some((d) => d.startsWith('blank(')));
  const hasTitleGap = result.slides.some((s) => s.deductions.some((d) => d.startsWith('titleBody')));
  const notes = [];

  if (result.overallScore >= 90) {
    notes.push('Layout quality is publish-ready under current rules.');
  } else if (result.overallScore >= 80) {
    notes.push('Quality is acceptable with minor polish needed.');
  } else {
    notes.push('Quality is below target and needs revision before publish.');
  }

  if (hasOverflow) notes.push('Detected overflow risk; prioritize spacing or text splitting.');
  if (hasSmallFont) notes.push('Detected small font risk; increase text size or reduce density.');
  if (hasAccentIssue) notes.push('Accent usage is imbalanced on some slides.');
  if (hasSafeArea) notes.push('Content too close to canvas edge; increase padding.');
  if (hasOverlap) notes.push('Elements overlapping; adjust spacing or reduce content.');
  if (hasOrphan) notes.push('Orphan characters detected; adjust text or letter-spacing.');
  if (hasBlank) notes.push('Excessive blank space; consider adding content or image fill.');
  if (hasTitleGap) notes.push('Title-body spacing is off; adjust margin between title and content.');
  if (lowSlides.length > 0) notes.push(`Low-score slides: ${lowSlides.map((s) => s.index).join(', ')}.`);

  // Series-level deductions
  const seriesDeductions = result.seriesDeductions || [];
  const hasMonotony = seriesDeductions.some(d => d.rule === 'templateMonotony');
  const hasConsecutive = seriesDeductions.some(d => d.rule === 'consecutiveDupe');
  if (hasMonotony) notes.push('Template monotony detected; use more diverse template types across slides.');
  if (hasConsecutive) notes.push('Consecutive duplicate templates; avoid placing same template type back-to-back.');

  if (!hasOverflow && !hasSmallFont && !hasAccentIssue && !hasSafeArea && !hasOverlap && !hasOrphan && !hasBlank && !hasTitleGap && !hasMonotony && !hasConsecutive) {
    notes.push('No critical typography or layout issues detected.');
  }

  return notes;
}

function scoreQualityReport(configFile, qualityReportPath) {
  const qualityPath = qualityReportPath || resolveQualityPath(configFile);
  if (!fs.existsSync(qualityPath)) {
    throw new Error(`Quality report not found: ${qualityPath}`);
  }

  const report = JSON.parse(fs.readFileSync(qualityPath, 'utf-8'));
  const slideScores = (report.slides || []).map(scoreSlide);
  const slideAvg = slideScores.length
    ? slideScores.reduce((sum, s) => sum + s.score, 0) / slideScores.length
    : 0;

  // Series-level rules: read config to get template types
  let seriesResult = { deductions: [], totalPenalty: 0 };
  try {
    const config = JSON.parse(fs.readFileSync(configFile, 'utf-8'));
    seriesResult = scoreSeriesRules(config);
  } catch (e) {
    // Config read failed — skip series rules
  }

  const overallScore = clampScore(slideAvg - seriesResult.totalPenalty);
  const grade = gradeFromScore(overallScore);
  const selfEvaluation = buildSelfEvaluation({
    slides: slideScores,
    overallScore,
    seriesDeductions: seriesResult.deductions
  });
  const { jsonPath, mdPath } = resolveScorePaths(configFile);

  const result = {
    generatedAt: new Date().toISOString(),
    configFile,
    qualityReport: qualityPath,
    weightsVersion: W.version,
    overallScore,
    grade,
    slides: slideScores,
    seriesDeductions: seriesResult.deductions,
    seriesPenalty: seriesResult.totalPenalty,
    selfEvaluation
  };

  fs.mkdirSync(path.dirname(jsonPath), { recursive: true });
  fs.writeFileSync(jsonPath, JSON.stringify(result, null, 2), 'utf-8');
  fs.writeFileSync(mdPath, buildMarkdown(result), 'utf-8');

  return { ...result, jsonPath, mdPath };
}

module.exports = {
  scoreQualityReport,
  resolveQualityPath,
  resolveScorePaths
};
