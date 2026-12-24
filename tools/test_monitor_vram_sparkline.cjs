#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const app = fs.readFileSync(path.join(root, 'src', 'App.tsx'), 'utf8');
const css = fs.readFileSync(path.join(root, 'src', 'styles.css'), 'utf8');
const match = app.match(/function getVramSparklinePoints\(history: readonly SystemMetrics\[\]\): string \{[\s\S]*?\n\}/);
assert.ok(match, 'VRAM sparkline helper must exist');

// Strip only the two TypeScript-only annotations so the real helper body can
// be executed directly by Node without requiring the React build toolchain.
const runnable = match[0]
  .replace('function getVramSparklinePoints(history: readonly SystemMetrics[]): string', 'function getVramSparklinePoints(history)')
  .replace('(sample): sample is { index: number; usedMb: number; totalMb: number | null } =>', '(sample) =>')
  .replace(/ as number/g, '');
const getPoints = vm.runInNewContext(`${runnable}; getVramSparklinePoints`);

const unknownCapacity = [
  { vramUsedMb: 1820, vramTotalMb: null },
  { vramUsedMb: 1880, vramTotalMb: null },
  { vramUsedMb: 1840, vramTotalMb: null },
  { vramUsedMb: 1920, vramTotalMb: null },
];
const unknownPoints = getPoints(unknownCapacity).split(' ').map((point) => point.split(',').map(Number));
assert.equal(unknownPoints.length, unknownCapacity.length);
const unknownYs = unknownPoints.map((point) => point[1]);
assert.ok(Math.max(...unknownYs) - Math.min(...unknownYs) > 8, 'unknown-capacity VRAM samples must use a visible auto-scaled vertical range');
assert.ok(Math.min(...unknownYs) > 0 && Math.max(...unknownYs) < 27, 'auto-scaled line must retain top/bottom padding');

const knownCapacity = getPoints([
  { vramUsedMb: 4096, vramTotalMb: 8192 },
  { vramUsedMb: 2048, vramTotalMb: 8192 },
]).split(' ').map((point) => Number(point.split(',')[1]));
assert.equal(knownCapacity[0], 14.5, 'known capacity must preserve true percent geometry');
assert.equal(knownCapacity[1], 20.75);

const stablePoints = getPoints([
  { vramUsedMb: 1900, vramTotalMb: null },
  { vramUsedMb: 1900, vramTotalMb: null },
]).split(' ').map((point) => Number(point.split(',')[1]));
assert.deepEqual(stablePoints, [14, 14], 'constant memory usage should produce a centered flat line, not a false zero baseline');

assert.ok(css.includes('.monitor-sparkline { height: 28px; margin-top: auto;'), 'all metric sparklines must share a bottom-aligned chart slot');
process.stdout.write('VRAM sparkline contract tests passed (unknown capacity, known capacity, stable samples, shared alignment).\n');
