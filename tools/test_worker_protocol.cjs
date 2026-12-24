#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function loadTypeScript() {
  try { return require('typescript'); } catch (_) { /* try common global locations */ }
  const candidates = [
    path.resolve(path.dirname(process.execPath), '..', 'lib', 'node_modules', 'typescript'),
    path.resolve(path.dirname(process.execPath), '..', 'node_modules', 'typescript'),
    process.env.APPDATA ? path.join(process.env.APPDATA, 'npm', 'node_modules', 'typescript') : '',
    process.env.ProgramFiles ? path.join(process.env.ProgramFiles, 'nodejs', 'node_modules', 'typescript') : '',
  ].filter(Boolean);
  for (const candidate of candidates) {
    try { return require(candidate); } catch (_) { /* try next */ }
  }
  throw new Error('TypeScript compiler API is unavailable.');
}

const root = path.resolve(__dirname, '..');
const ts = loadTypeScript();
const source = fs.readFileSync(path.join(root, 'src', 'worker_protocol.ts'), 'utf8');
const output = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, strict: true },
  reportDiagnostics: true,
});
const errors = (output.diagnostics || []).filter(item => item.category === ts.DiagnosticCategory.Error);
assert.equal(errors.length, 0, errors.map(item => ts.flattenDiagnosticMessageText(item.messageText, '\n')).join('\n'));
const moduleObject = { exports: {} };
vm.runInNewContext(output.outputText, {
  module: moduleObject, exports: moduleObject.exports,
  Set, JSON, Number, Object, String,
});
const { isWorkerEnvelope, parseWorkerStatusEvent } = moduleObject.exports;
const envelope = {
  protocolNamespace: 'askozero.worker', protocolVersion: 1,
  requestId: 'request-1', workerId: 'worker-1', timestampMs: 1, type: 'log',
};
assert.equal(isWorkerEnvelope(envelope), true);
assert.equal(isWorkerEnvelope(envelope, 'request-1'), true);
assert.equal(isWorkerEnvelope(envelope, 'request-2'), false);
assert.equal(isWorkerEnvelope({ ...envelope, protocolVersion: 2 }), false);
assert.equal(isWorkerEnvelope({ ...envelope, timestampMs: -1 }), false);
assert.equal(parseWorkerStatusEvent({
  eventNamespace: 'askozero.worker-lifecycle', eventVersion: 1,
  taskId: 'request-1', taskType: 'training', requestId: 'request-1',
  status: 'ready', pid: 123, workerId: 'worker-1',
}).status, 'ready');
assert.equal(parseWorkerStatusEvent({
  eventNamespace: 'askozero.worker-lifecycle', eventVersion: 1,
  taskId: 'request-1', taskType: 'training', requestId: 'other',
  status: 'ready', pid: 123,
}), null);
assert.equal(parseWorkerStatusEvent({
  eventNamespace: 'askozero.worker-lifecycle', eventVersion: 1,
  taskId: 'request-1', taskType: 'training', requestId: 'request-1',
  status: 'unknown', pid: 123,
}), null);
process.stdout.write('Worker protocol TypeScript runtime contract passed (envelope, correlation and lifecycle validation).\n');
