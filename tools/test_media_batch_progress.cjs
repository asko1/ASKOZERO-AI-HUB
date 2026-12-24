#!/usr/bin/env node
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');
const fail = (message) => { throw new Error(`[media batch progress] ${message}`); };
const app = read('src/App.tsx');
const worker = read('python/az_worker.py');
const locales = read('src/ui_localization.ts');
if (!app.includes('ui.mediaImageBatchProgress')) fail('Image task progress must show the localized generated/total count.');
if (!app.includes('imageGenerationCreated') || !app.includes('imageGenerationTotal')) fail('The displayed count must use successful outputs and the request-time total.');
if (!app.includes('taskProgress[activeTaskId] ?? 0')) fail('The percentage must come from the Worker batch progress, not the output count.');
if (!app.includes('Math.max(0, Math.min(100, taskProgress[activeTaskId] ?? 0))')) fail('Image batch percentage and progress bar must be bounded to 0–100 percent.');
if (!app.includes('Math.max(0, Math.min(100, rawProgress))')) fail('Incoming Worker progress must be clamped to 0–100.');
if (!worker.includes('def _image_batch_progress(') || !worker.includes('math.isfinite(raw_fraction)')) fail('Worker overall progress must be finite and bounded.');
if (!worker.includes('completed=index + 1, created=success_count, total=count')) fail('Worker must report completed attempts separately from successful image count.');
if (!locales.includes('mediaImageBatchProgress:')) fail('The generated/total string must exist in the full locale table.');
process.stdout.write('Media Studio generated/total count, request-time total and bounded percentage contracts passed.\n');
