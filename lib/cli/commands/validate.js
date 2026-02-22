const fs = require('fs');
const path = require('path');
const Ajv = require('ajv');

function validateCommand(configPath) {
  if (!configPath) {
    throw new Error('Please provide a config file to validate.');
  }

  const fullPath = path.resolve(process.cwd(), configPath);
  if (!fs.existsSync(fullPath)) {
    throw new Error(`Config not found: ${fullPath}`);
  }

  const schemaPath = path.resolve(__dirname, '..', '..', '..', 'schema', 'config.schema.json');
  if (!fs.existsSync(schemaPath)) {
    throw new Error(`Schema not found: ${schemaPath}`);
  }

  const schema = JSON.parse(fs.readFileSync(schemaPath, 'utf-8'));
  const data = JSON.parse(fs.readFileSync(fullPath, 'utf-8'));

  const ajv = new Ajv({ allErrors: true, strict: false });
  const validate = ajv.compile(schema);
  const valid = validate(data);

  if (valid) {
    console.log('✓ Config is valid.');
    return;
  }

  console.error('✗ Config is invalid:');
  for (const err of validate.errors || []) {
    const pathInfo = err.instancePath || '(root)';
    console.error(`  ${pathInfo} ${err.message}`);
  }
  process.exit(1);
}

module.exports = validateCommand;
