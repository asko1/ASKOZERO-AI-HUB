#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
function loadTypeScript() {
  try { return require('typescript'); } catch (_) {}
  const candidates = [
    path.resolve(path.dirname(process.execPath), '..', 'lib', 'node_modules', 'typescript'),
    path.resolve(path.dirname(process.execPath), '..', 'node_modules', 'typescript'),
    process.env.APPDATA ? path.join(process.env.APPDATA, 'npm', 'node_modules', 'typescript') : '',
    process.env.ProgramFiles ? path.join(process.env.ProgramFiles, 'nodejs', 'node_modules', 'typescript') : '',
  ].filter(Boolean);
  for (const candidate of candidates) { try { return require(candidate); } catch (_) {} }
  throw new Error('TypeScript compiler API is unavailable.');
}
const root = path.resolve(__dirname, '..');
const ts = loadTypeScript();
const source = fs.readFileSync(path.join(root, 'src', 'assistant_prompt_localization.ts'), 'utf8');
const output = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, strict: true }, reportDiagnostics: true });
const errors = (output.diagnostics || []).filter(x => x.category === ts.DiagnosticCategory.Error);
assert.equal(errors.length, 0, errors.map(x => ts.flattenDiagnosticMessageText(x.messageText, '\n')).join('\n'));
const moduleObject = { exports: {} };
vm.runInNewContext(output.outputText, { module: moduleObject, exports: moduleObject.exports, Map });
const api = moduleObject.exports;
const locales = ['en','zh','hi','es','ar','fr','bn','pt','id','ur','ru','de','ja','pcm','arz'];
for (const locale of locales) {
  const prompt = api.getAssistantPromptForLanguage(api.DEFAULT_ASSISTANT_PROMPT_RU, locale);
  assert.ok(typeof prompt === 'string' && prompt.trim().length > 50, `missing default prompt: ${locale}`);
  const synthesis = api.getSynthesisCopy(locale);
  assert.equal(synthesis.perspectives.length, 3);
  assert.ok(synthesis.finalInstruction.length > 50 && synthesis.independentAnalysis.length > 15 && synthesis.modelUnavailable.length > 20);
}
const custom = 'My custom instructions\nKeep this exact wording.';
assert.equal(api.getAssistantPromptForLanguage(custom, 'fr'), custom);
assert.equal(api.getAssistantPromptForLanguage(api.LEGACY_ASSISTANT_PROMPT_RU, 'de'), api.getAssistantPromptForLanguage(api.DEFAULT_ASSISTANT_PROMPT_RU, 'de'));
assert.equal(api.getAssistantPromptForLanguage(api.DEFAULT_ASSISTANT_PROMPT_RU, 'unknown'), api.getAssistantPromptForLanguage(api.DEFAULT_ASSISTANT_PROMPT_RU, 'en'));
process.stdout.write(`Assistant prompt localization passed (${locales.length} locales; prompt, synthesis and custom-prompt preservation).\n`);
