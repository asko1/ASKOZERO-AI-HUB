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
    '/usr/local/lib/node_modules/typescript', '/usr/lib/node_modules/typescript',
    process.env.APPDATA ? path.join(process.env.APPDATA, 'npm', 'node_modules', 'typescript') : '',
    process.env.ProgramFiles ? path.join(process.env.ProgramFiles, 'nodejs', 'node_modules', 'typescript') : '',
  ].filter(Boolean);
  for (const candidate of candidates) { try { return require(candidate); } catch (_) {} }
  throw new Error('TypeScript compiler API is unavailable.');
}

const root = path.resolve(__dirname, '..');
const ts = loadTypeScript();
const source = fs.readFileSync(path.join(root, 'src', 'asko_protector.ts'), 'utf8');
const output = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, strict: true },
  reportDiagnostics: true,
});
const diagnostics = (output.diagnostics || []).filter(item => item.category === ts.DiagnosticCategory.Error);
assert.equal(diagnostics.length, 0, diagnostics.map(item => ts.flattenDiagnosticMessageText(item.messageText, '\n')).join('\n'));
const moduleObject = { exports: {} };
vm.runInNewContext(output.outputText, { module: moduleObject, exports: moduleObject.exports, Set, Promise });
const { evaluateProtectorAction, requestProtectorApproval } = moduleObject.exports;

async function main() {
  const actions = [
    'clear_cache', 'delete_generated_media', 'clear_activity_log', 'start_training',
    'send_files_to_remote_endpoint', 'run_media_workflow', 'enable_training_data_collection',
  ];
  for (const action of actions) {
    const policy = evaluateProtectorAction(action);
    assert.ok(['elevated', 'high'].includes(policy.risk), `${action}: risk must be explicit`);
    assert.equal(policy.requiresConfirmation, true, `${action}: sensitive action requires its existing approval`);
  }

  let resolvePrompt;
  let promptCalls = 0;
  const prompt = () => {
    promptCalls += 1;
    return new Promise(resolve => { resolvePrompt = resolve; });
  };
  const first = requestProtectorApproval('delete_generated_media', prompt, 'image:2');
  const duplicate = await requestProtectorApproval('delete_generated_media', prompt, 'image:2');
  assert.equal(duplicate, false, 'duplicate click must not open another prompt');
  assert.equal(promptCalls, 1, 'only one prompt may be open for one action/scope');
  resolvePrompt(true);
  assert.equal(await first, true, 'the first user decision must be preserved');

  const differentScope = await requestProtectorApproval('delete_generated_media', async () => true, 'video:1');
  assert.equal(differentScope, true, 'different actions/scopes must remain independently available');
  const repeatAfterClose = await requestProtectorApproval('delete_generated_media', async () => true, 'image:2');
  assert.equal(repeatAfterClose, true, 'a completed prompt must not permanently block later user actions');

  let failedPromptCalls = 0;
  await assert.rejects(() => requestProtectorApproval('clear_cache', async () => {
    failedPromptCalls += 1;
    throw new Error('prompt failure');
  }, 'workspace-cache'));
  const retryAfterFailure = await requestProtectorApproval('clear_cache', async () => {
    failedPromptCalls += 1;
    return true;
  }, 'workspace-cache');
  assert.equal(retryAfterFailure, true, 'failed confirmation must release its duplicate-click lock');
  assert.equal(failedPromptCalls, 2);

  process.stdout.write('ASKO PROTECTOR contract passed: 7 action policies, duplicate prompt coalescing, independent scopes, retry after close/failure.\n');
}

main().catch(error => {
  process.stderr.write(`${error.stack || error}\n`);
  process.exitCode = 1;
});
