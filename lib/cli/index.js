const { Command } = require('commander');
const pkg = require('../../package.json');

const initCommand = require('./commands/init');
const newCommand = require('./commands/new');
const renderCommand = require('./commands/render');
const batchCommand = require('./commands/batch');
const validateCommand = require('./commands/validate');
const qualityCommand = require('./commands/quality');
const feedbackCommand = require('./commands/feedback');
const imageCommand = require('./commands/image');
const checkCommand = require('./commands/check');
const notionSyncCommand = require('./commands/notion_sync');

function createCli() {
  const program = new Command();

  program
    .name('badai')
    .description('Badai slide generator CLI')
    .version(pkg.version || '0.0.0');

  program
    .command('init')
    .description('Initialize config.user.json with a demo config')
    .option('-c, --config <path>', 'Output config file path')
    .option('-t, --template <path>', 'Template config file path')
    .option('-f, --force', 'Overwrite existing config')
    .action((options) => {
      initCommand(options);
    });

  program
    .command('new <series> <title>')
    .description('Create a rednote folder with config.json and output/')
    .option('-c, --category <name>', 'Category folder name', '推文')
    .option('-t, --template <path>', 'Template config file path')
    .option('--theme <name>', 'Override theme')
    .option('--badge <text>', 'Override badge text')
    .option('--watermark <text>', 'Override watermark text')
    .option('-f, --force', 'Overwrite existing config')
    .action((series, title, options) => {
      newCommand(series, title, options);
    });

  program
    .command('render <path>')
    .description('Render a config file or a rednote folder')
    .option('-o, --out <path>', 'Output directory')
    .option('--no-eval', 'Skip auto quality scoring after render')
    .action((targetPath, options) => {
      renderCommand(targetPath, options).catch((err) => {
        console.error(err.message || err);
        process.exit(1);
      });
    });

  program
    .command('batch <path>')
    .description('Render a directory of configs or a batch list')
    .option('-o, --out <path>', 'Base output directory')
    .action((targetPath, options) => {
      batchCommand(targetPath, options).catch((err) => {
        console.error(err.message || err);
        process.exit(1);
      });
    });

  program
    .command('validate <config>')
    .description('Validate config against schema')
    .action((configPath) => {
      try {
        validateCommand(configPath);
      } catch (err) {
        console.error(err.message || err);
        process.exit(1);
      }
    });

  program
    .command('quality <path>')
    .description('Generate quality report and score for a config or rednote folder')
    .action((targetPath) => {
      qualityCommand(targetPath).catch((err) => {
        console.error(err.message || err);
        process.exit(1);
      });
    });

  program
    .command('score <path>')
    .description('Alias for quality — run quality check and generate quality_score.md/json')
    .action((targetPath) => {
      qualityCommand(targetPath).catch((err) => {
        console.error(err.message || err);
        process.exit(1);
      });
    });

  program
    .command('feedback <text>')
    .description('Record user feedback for learn log')
    .option('-p, --path <path>', 'Config or rednote folder path')
    .action((text, options) => {
      try {
        feedbackCommand(text, options);
      } catch (err) {
        console.error(err.message || err);
        process.exit(1);
      }
    });

  program
    .command('check <path>')
    .description('Pre-render config validation: check items capacity, text length, template usage')
    .option('--json', 'Output machine-readable JSON (for pipeline contract node)')
    .action((targetPath, options) => {
      try {
        checkCommand(targetPath, options);
      } catch (err) {
        console.error(err.message || err);
        process.exit(1);
      }
    });

  program
    .command('image <prompt>')
    .description('Generate an AI image with Gemini and save to assets')
    .option('-p, --path <path>', 'Config or rednote folder path')
    .option('-s, --slide <number>', 'Slide number to replace')
    .option('-t, --template <type>', 'Template type (text.showcase|text.split|text.hero_caption)', 'text.showcase')
    .option('--title <text>', 'Slide title')
    .option('--caption <text>', 'Slide caption')
    .option('--bullet <text>', 'Add bullet for text.split', (value, prev) => prev.concat([value]), [])
    .option('-o, --out <path>', 'Output file path or directory')
    .option('--name <filename>', 'Output file name when --out is a directory')
    .option('--model <name>', 'Gemini image model', 'gemini-3-pro-image-preview')
    .option('--aspect <ratio>', 'Aspect ratio (e.g. 1:1, 3:4, 9:16)', '3:4')
    .option('--size <size>', 'Image size (1K, 2K, 4K)', '2K')
    .option('--api-key <key>', 'Gemini API key (overrides .env)')
    .action((prompt, options) => {
      imageCommand(prompt, options).catch((err) => {
        console.error(err.message || err);
        process.exit(1);
      });
    });

  program
    .command('notion-sync <path>')
    .description('Sync a rednote/config entry to a Notion database or page')
    .option('--database-id <id>', 'Notion database/page id (or NOTION_DATABASE_ID)')
    .option('--api-key <key>', 'Notion API key (or NOTION_API_KEY)')
    .option('--title <text>', 'Override title written to Notion')
    .option('--title-prop <name>', 'Force title property name in the database')
    .option('--status <text>', 'Set status/select value if database has Status property')
    .option('--no-children', 'Do not append default summary bullet blocks')
    .option('--dry-run', 'Print request payload only (still validates database access)')
    .action((targetPath, options) => {
      notionSyncCommand(targetPath, options).catch((err) => {
        console.error(err.message || err);
        process.exit(1);
      });
    });

  return program;
}

module.exports = { createCli };
