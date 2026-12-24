#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const root = path.resolve(__dirname, '..');
const toolDirectory = __dirname;
const tests = fs.readdirSync(toolDirectory)
  .filter((name) => /^test_[a-z0-9_]+\.cjs$/i.test(name))
  .sort((left, right) => left.localeCompare(right));

if (tests.length === 0) {
  process.stderr.write('No Node.js contract tests were found in tools/.\n');
  process.exit(1);
}

process.stdout.write(`Running ${tests.length} Node.js contract suites...\n`);
for (const name of tests) {
  process.stdout.write(`\n[${name}]\n`);
  const result = spawnSync(process.execPath, [path.join(toolDirectory, name)], {
    cwd: root,
    env: process.env,
    stdio: 'inherit',
    windowsHide: true,
  });

  if (result.error) {
    process.stderr.write(`${name} could not be started: ${result.error.message}\n`);
    process.exit(1);
  }
  if (result.status !== 0) {
    process.stderr.write(`${name} failed with exit code ${result.status ?? 'unknown'}.\n`);
    process.exit(result.status || 1);
  }
}

process.stdout.write(`\nAll ${tests.length} Node.js contract suites passed.\n`);
