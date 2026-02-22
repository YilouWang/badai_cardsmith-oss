#!/usr/bin/env node

const { createCli } = require('../lib/cli');

process.on('unhandledRejection', (err) => {
  console.error(err);
  process.exit(1);
});

createCli().parse(process.argv);
