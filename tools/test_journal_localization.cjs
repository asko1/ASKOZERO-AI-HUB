#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
function loadTypeScript() {
  try { return require('typescript'); } catch (_) { /* resolve global Node installation */ }
  const candidates = [
    path.resolve(path.dirname(process.execPath), '..', 'lib', 'node_modules', 'typescript'),
    path.resolve(path.dirname(process.execPath), '..', 'node_modules', 'typescript'),
  ];
  for (const candidate of candidates) { try { return require(candidate); } catch (_) { /* try next */ } }
  throw new Error('TypeScript compiler API is unavailable.');
}
const root = path.resolve(__dirname, '..');
const ts = loadTypeScript();
const source = fs.readFileSync(path.join(root, 'src', 'journal_localization.ts'), 'utf8');
const result = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, strict: true }, reportDiagnostics: true });
const errors = (result.diagnostics || []).filter(item => item.category === ts.DiagnosticCategory.Error);
assert.equal(errors.length, 0, errors.map(item => ts.flattenDiagnosticMessageText(item.messageText, '\n')).join('\n'));
const moduleObject = { exports: {} };
vm.runInNewContext(result.outputText, { module: moduleObject, exports: moduleObject.exports, Object, Map });
const { getJournalCopy, getJournalStatusLabel, getJournalTaskLabel, getJournalEventFallback } = moduleObject.exports;
const locales = ['en', 'zh', 'hi', 'es', 'ar', 'fr', 'bn', 'pt', 'id', 'ur', 'ru', 'de', 'ja', 'pcm', 'arz'];
const english = getJournalCopy('en');
const keys = Object.keys(english);
assert.equal(keys.length, 47, 'Unexpected journal catalog size');
for (const locale of locales) {
  const copy = getJournalCopy(locale);
  for (const key of keys) assert.ok(typeof copy[key] === 'string' && copy[key].trim().length > 1, `${locale}.${key} is missing`);
  const placeholders = (copy.clearSuccess.match(/\{[a-zA-Z][a-zA-Z0-9_]*\}/g) || []).sort();
  assert.deepEqual(placeholders, ['{count}'], `${locale}.clearSuccess placeholder mismatch`);
}
assert.equal(getJournalCopy('unknown').event, english.event);
assert.equal(getJournalStatusLabel('running', english), english.runningStatus);
assert.equal(getJournalStatusLabel('cancelled', english), english.cancelledStatus);
assert.equal(getJournalTaskLabel('image_generation', english), english.imageTask);
assert.equal(getJournalTaskLabel('training', english), english.trainingTask);
assert.equal(getJournalTaskLabel('audio_generation', english), english.audioTask);
assert.equal(getJournalTaskLabel('unknown_internal_task', english), english.otherTask);
assert.equal(getJournalEventFallback('warning', english), english.eventWarningFallback);
assert.equal(getJournalEventFallback('error', english), english.eventErrorFallback);
assert.equal(getJournalStatusLabel('completed', english), english.successStatus);
process.stdout.write(`Journal localization passed (${locales.length} locales, ${keys.length} keys, status/task labels and placeholders).[0m\n`);
