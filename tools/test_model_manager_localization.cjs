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
    process.env.APPDATA ? path.join(process.env.APPDATA, 'npm', 'node_modules', 'typescript') : '',
  ].filter(Boolean);
  for (const candidate of candidates) { try { return require(candidate); } catch (_) { /* try next */ } }
  throw new Error('TypeScript compiler API is unavailable.');
}
const root = path.resolve(__dirname, '..');
const ts = loadTypeScript();
const source = fs.readFileSync(path.join(root, 'src', 'model_manager_localization.ts'), 'utf8');
const result = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, strict: true }, reportDiagnostics: true });
const errors = (result.diagnostics || []).filter(item => item.category === ts.DiagnosticCategory.Error);
assert.equal(errors.length, 0, errors.map(item => ts.flattenDiagnosticMessageText(item.messageText, '\n')).join('\n'));
const moduleObject = { exports: {} };
vm.runInNewContext(result.outputText, { module: moduleObject, exports: moduleObject.exports, Object });
const { getModelManagerCopy } = moduleObject.exports;
const locales = ['en', 'zh', 'hi', 'es', 'ar', 'fr', 'bn', 'pt', 'id', 'ur', 'ru', 'de', 'ja', 'pcm', 'arz'];
const keys = ['title', 'description', 'scan', 'scanning', 'chooseFolder', 'count', 'empty', 'scanFailed', 'useForProfile', 'noProfile', 'notVerified', 'modified', 'selectedRoots', 'runtimeTest', 'runtimeTesting', 'runtimeVerified', 'runtimeTestFailed', 'runtimeTestHint', 'saveBeforeRuntimeTest'];
for (const locale of locales) {
  const copy = getModelManagerCopy(locale);
  for (const key of keys) assert.ok(typeof copy[key] === 'string' && copy[key].trim().length > 2, `${locale}.${key} is missing`);
}
assert.equal(getModelManagerCopy('unsupported-locale').title, getModelManagerCopy('en').title);
process.stdout.write(`Model Manager localization passed (${locales.length} locales, ${keys.length} keys).\n`);
