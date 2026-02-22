const { runQualityCheck } = require('./check');
const { scoreQualityReport } = require('./score');

async function evaluateConfig(configFile) {
  const qualityPath = await runQualityCheck(configFile);
  const score = scoreQualityReport(configFile, qualityPath);
  return {
    qualityPath,
    scoreJsonPath: score.jsonPath,
    scoreMdPath: score.mdPath,
    overallScore: score.overallScore,
    grade: score.grade
  };
}

module.exports = { evaluateConfig };
