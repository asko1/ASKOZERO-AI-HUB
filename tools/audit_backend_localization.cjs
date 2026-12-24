#!/usr/bin/env node
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');
const ts = read('src/worker_messages.ts');
const py = read('python/az_worker.py');
const rust = read('src-tauri/src/tasks.rs');
const app = read('src/App.tsx');
const frontendErrors = read('src/backend_errors.ts');
const rustErrors = read('src-tauri/src/error.rs');
const errors = [];
// Keep stable backend error identifiers synchronized across all three runtimes.
const frontendErrorBlock = frontendErrors.match(/export type BackendErrorCode\s*=([\s\S]*?);/);
const frontendErrorCodes = new Set((frontendErrorBlock?.[1] || '').match(/\"[a-z_]+\"/g)?.map(x => x.slice(1, -1)) || []);
const rustErrorBlock = rustErrors.match(/pub\(crate\) fn as_str\(self\) -> &'static str\s*\{\s*match self \{([\s\S]*?)\n        \}/);
const rustErrorCodes = new Set(((rustErrorBlock?.[1] || '').match(/=> \"[a-z_]+\"/g) || []).map(x => x.match(/\"([a-z_]+)\"/)[1]));
const pythonErrorAllowList = py.match(/WORKER_ERROR_CODES\s*=\s*frozenset\(\{([\s\S]*?)\}\)/) || py.match(/allowed\s*=\s*\{([\s\S]*?)\n        \}/);
const pythonErrorCodes = new Set(((pythonErrorAllowList?.[1] || '').match(/\"[a-z_]+\"/g) || []).map(x => x.slice(1, -1)));
const sort = (set) => [...set].sort();
const same = (a, b) => JSON.stringify(sort(a)) === JSON.stringify(sort(b));
if (!frontendErrorBlock) errors.push('Frontend BackendErrorCode union not found');
if (!rustErrorBlock) errors.push('Rust AppErrorCode::as_str mapping not found');
if (!pythonErrorAllowList) errors.push('Python worker error allow-list not found');
if (!same(frontendErrorCodes, rustErrorCodes)) errors.push('Frontend/Rust backend error code mismatch: ' + JSON.stringify({ frontendOnly: sort([...frontendErrorCodes].filter(x => !rustErrorCodes.has(x))), rustOnly: sort([...rustErrorCodes].filter(x => !frontendErrorCodes.has(x))) }));
if (!same(frontendErrorCodes, pythonErrorCodes)) errors.push('Frontend/Python backend error code mismatch: ' + JSON.stringify({ frontendOnly: sort([...frontendErrorCodes].filter(x => !pythonErrorCodes.has(x))), pythonOnly: sort([...pythonErrorCodes].filter(x => !frontendErrorCodes.has(x))) }));
const tsBlock = ts.match(/export type WorkerMessageKey\s*=([\s\S]*?);/);
if (!tsBlock) errors.push('WorkerMessageKey union not found');
const tsKeys = new Set((tsBlock?.[1] || '').match(/"[A-Za-z][A-Za-z0-9]*"/g)?.map(x => x.slice(1, -1)) || []);
const pyBlock = py.match(/_WORKER_MESSAGE_KEYS\s*=\s*frozenset\(\{([\s\S]*?)\}\)/);
if (!pyBlock) errors.push('Python worker allow-list not found');
const pyKeys = new Set(((pyBlock?.[1] || '').match(/"[A-Za-z][A-Za-z0-9]*"/g) || []).map(x => x.slice(1, -1)));
const rustBlock = rust.match(/fn supported_worker_message_key\(key: &str\) -> bool\s*\{\s*matches!\(key,([\s\S]*?)\)\s*\}/);
if (!rustBlock) errors.push('Rust journal allow-list not found');
const rustKeys = new Set(((rustBlock?.[1] || '').match(/"[A-Za-z][A-Za-z0-9]*"/g) || []).map(x => x.slice(1, -1)));
if (!same(tsKeys, pyKeys)) errors.push('TypeScript/Python key mismatch: ' + JSON.stringify({ tsOnly: sort([...tsKeys].filter(x => !pyKeys.has(x))), pythonOnly: sort([...pyKeys].filter(x => !tsKeys.has(x))) }));
if (!same(tsKeys, rustKeys)) errors.push('TypeScript/Rust key mismatch: ' + JSON.stringify({ tsOnly: sort([...tsKeys].filter(x => !rustKeys.has(x))), rustOnly: sort([...rustKeys].filter(x => !tsKeys.has(x))) }));
for (const key of ['videoTaskQueued','audioTaskQueued']) {
  if (!py.includes(`messageKey="${key}"`)) errors.push(`Python worker does not emit localized ${key}`);
}
if (!py.includes('record["errorNamespace"] = "askozero.worker-error"') || !py.includes('record["errorCode"] = code')) errors.push('Python worker failure envelope is not enforced');
if (!rust.includes('native_journal_message_key(task_type, status)')) errors.push('Native Rust journal events are not mapped to localized message keys');
if (!rust.includes('message_namespace: "askozero.worker-message"') || !rust.includes('message_key: "taskStarted"')) errors.push('Native task-start event lacks the versioned message contract');
if (!app.includes('localizedWorkerMessage ?? (entry.errorCode')) errors.push('Journal UI does not prioritize localized event messages');
if (errors.length) {
  process.stderr.write(errors.map(x => `FAIL: ${x}`).join('\n') + '\n');
  process.exit(1);
}
process.stdout.write(`Backend localization contracts passed (${tsKeys.size} worker-message keys and ${frontendErrorCodes.size} stable error codes synchronized across TypeScript, Python and Rust; error envelopes and native journal mappings verified).\n`);
