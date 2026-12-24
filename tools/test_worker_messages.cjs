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
const source = fs.readFileSync(path.join(root, 'src', 'worker_messages.ts'), 'utf8');
const result = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, strict: true }, reportDiagnostics: true });
const errors = (result.diagnostics || []).filter(item => item.category === ts.DiagnosticCategory.Error);
assert.equal(errors.length, 0, errors.map(item => ts.flattenDiagnosticMessageText(item.messageText, '\n')).join('\n'));
const moduleObject = { exports: {} };
vm.runInNewContext(result.outputText, { module: moduleObject, exports: moduleObject.exports, Object, Map, Set, Number, Math });
const { formatWorkerMessage, getWorkerMessage, getWorkerJournalMessage, getWorkerUiCopy } = moduleObject.exports;
const locales = ['en', 'zh', 'hi', 'es', 'ar', 'fr', 'bn', 'pt', 'id', 'ur', 'ru', 'de', 'ja', 'pcm', 'arz'];
const keys = ['preparingFrame','generatingFrame','uploadingImage','uploadingVideo','uploadingAudio','submittingVideoWorkflow','videoWorkflowRunning','submittingAudioWorkflow','trainingProgress','trainingStep','trainingEpoch','trainingScriptStarted','trainingNativeEngineLaunching','taskStarted','taskFinished','taskCancelled','taskFailed','managedServerStopped','managedServerOomUnloaded','serverMonitorFailed','workerOutputReadFailed','voiceTaskStarted','voiceTaskCompleted','voiceTaskFailed','serverStarted','serverStopped','serverCatalogAvailable','serverCatalogEmpty','serverCatalogCheckFailed','serverOperationFailed','serverSettingsPending','runtimeGenerationVerified','runtimeGenerationFailed','frameCreated','partialFrameBatch','noFramesCreated','videoTaskQueued','audioTaskQueued','diagnosticFileCleanupFailed','imageVramFallback','imageVramFallbackSuccess'];
for (const locale of locales) {
  const ui = getWorkerUiCopy(locale);
  for (const [key, value] of Object.entries(ui)) assert.ok(typeof value === 'string' && value.trim().length > 2, `${locale}.ui.${key} is missing`);
  for (const key of keys) {
    const value = formatWorkerMessage(key, locale, 2, 8);
    assert.ok(typeof value === 'string' && value.trim().length > 2, `${locale}.${key} is missing`);
    if (['preparingFrame','generatingFrame','trainingStep','trainingEpoch','frameCreated','partialFrameBatch','imageVramFallback','imageVramFallbackSuccess'].includes(key)) {
      assert.ok(value.includes('2') && value.includes('8'), `${locale}.${key} placeholders were not formatted`);
      assert.ok(!value.includes('{a}') && !value.includes('{b}'), `${locale}.${key} retained placeholders`);
    }
  }
}
assert.equal(getWorkerMessage({messageNamespace:'askozero.worker-message',messageVersion:1,messageKey:'trainingStep',messageValueA:2,messageValueB:8}, 'ru'), 'Шаг обучения 2 из 8');
assert.equal(getWorkerMessage({messageNamespace:'askozero.worker-message',messageVersion:1,messageKey:'trainingNativeEngineLaunching'}, 'zh'), '外部工具输出：正在启动 ASKOZERO Native Trainer…');
assert.equal(getWorkerMessage({messageNamespace:'askozero.worker-message',messageVersion:1,messageKey:'trainingNativeEngineLaunching'}, 'ru'), 'Вывод внешнего инструмента: Запуск ASKOZERO Native Trainer…');
assert.equal(getWorkerMessage({messageNamespace:'other',messageVersion:1,messageKey:'trainingStep'}, 'ru'), null);
assert.equal(getWorkerMessage({messageNamespace:'askozero.worker-message',messageVersion:2,messageKey:'trainingStep'}, 'ru'), null);
assert.equal(getWorkerMessage({messageNamespace:'askozero.worker-message',messageVersion:1,messageKey:'../../bad'}, 'ru'), null);
assert.equal(getWorkerJournalMessage({messageKey:'taskStarted'}, 'ru'), 'Задача запущена');
assert.equal(getWorkerJournalMessage({messageKey:'managedServerStopped'}, 'ru'), 'Управляемый сервер моделей неожиданно остановился');
assert.equal(getWorkerJournalMessage({messageKey:'managedServerOomUnloaded'}, 'ru'), 'Локальный сервер модели выгружен после нехватки памяти. Уменьшите контекст или число слоёв GPU перед повторным запуском.');
assert.equal(getWorkerJournalMessage({messageKey:'serverStarted'}, 'ru'), 'Управляемый сервер моделей запущен');
assert.equal(getWorkerJournalMessage({messageKey:'voiceTaskCompleted'}, 'ru'), 'Голосовая задача завершена');
assert.equal(getWorkerJournalMessage({messageKey:'taskFinished'}, 'ru'), 'Задача завершена');
assert.equal(getWorkerJournalMessage({messageKey:'taskFinished'}, 'unknown-locale'), 'Task completed');
assert.equal(keys.length, 41);
process.stdout.write(`Worker message localization passed (${locales.length} locales, ${keys.length} worker keys, status UI and contract guards).\n`);
