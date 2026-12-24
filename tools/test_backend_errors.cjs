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
const compilerOptions = { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, strict: true };
function compileModule(name) {
  const source = fs.readFileSync(path.join(root, 'src', name), 'utf8');
  const output = ts.transpileModule(source, { compilerOptions, reportDiagnostics: true });
  const errors = (output.diagnostics || []).filter(item => item.category === ts.DiagnosticCategory.Error);
  assert.equal(errors.length, 0, `${name}: ${errors.map(item => ts.flattenDiagnosticMessageText(item.messageText, '\n')).join('\n')}`);
  return output.outputText;
}
const workerProtocolModule = { exports: {} };
vm.runInNewContext(compileModule('worker_protocol.ts'), {
  module: workerProtocolModule, exports: workerProtocolModule.exports,
  Set, JSON, Number, Object, String,
});
const moduleObject = { exports: {} };
vm.runInNewContext(compileModule('backend_errors.ts'), {
  module: moduleObject, exports: moduleObject.exports,
  require: (name) => name === './worker_protocol' ? workerProtocolModule.exports : (() => { throw new Error(`Unexpected module ${name}`); })(),
  Set, JSON, Error, String, Object, Number, RegExp,
});
const { getBackendErrorMessage, getBackendErrorMessageForCode, getBackendErrorDetail, getBackendErrorMessageWithDetail, getWorkerEventErrorMessage, getTaskEventErrorMessage } = moduleObject.exports;
assert.equal(typeof getBackendErrorMessage, 'function');
assert.equal(typeof getBackendErrorMessageForCode, 'function');
assert.equal(typeof getWorkerEventErrorMessage, 'function');
assert.equal(typeof getTaskEventErrorMessage, 'function');
assert.equal(typeof getBackendErrorDetail, 'function');
assert.equal(typeof getBackendErrorMessageWithDetail, 'function');

const locales = ['en', 'zh', 'hi', 'es', 'ar', 'fr', 'bn', 'pt', 'id', 'ur', 'ru', 'de', 'ja', 'pcm', 'arz'];
const codes = ['invalid_input', 'not_found', 'unsupported', 'permission_denied', 'read_failed', 'write_failed', 'corrupt_data', 'network_unavailable', 'timeout', 'already_running', 'resource_exhausted', 'scan_limit_exceeded', 'rate_limited', 'dependency_missing', 'process_failed', 'unsafe_path', 'unknown'];
for (const locale of locales) {
  for (const code of codes) {
    const message = getBackendErrorMessage(`ASKOZERO_ERROR:${JSON.stringify({ namespace: 'askozero.command-error', version: 1, code })}`, locale);
    assert.equal(typeof message, 'string', `${locale}/${code}`);
    assert.ok(message.trim().length > 8, `${locale}/${code} must have useful text`);
  }
}

assert.match(getBackendErrorMessage('Профиль не найден: secret-profile-id', 'ru'), /Не удалось найти/);
assert.match(getBackendErrorMessage('Не удалось найти запрошенный файл, модель, профиль или ресурс.', 'ru'), /Не удалось найти запрошенный файл, модель, профиль или ресурс/);
assert.match(getBackendErrorMessage('The requested model could not be found.', 'ru'), /Не удалось найти запрошенный файл, модель, профиль или ресурс/);
assert.match(getBackendErrorMessage('Connection refused at http://127.0.0.1:11434', 'de'), /Dienst ist nicht erreichbar/);
assert.match(getBackendErrorMessage('Не удалось связаться с endpoint при тестовой генерации', 'ru'), /Не удалось подключиться к сервису/);
assert.match(getBackendErrorMessage('Модель не вернула текстовый ответ. Генерация не подтверждена.', 'ru'), /Рабочий процесс|worker|движок/);
assert.match(getBackendErrorMessage('Endpoint профиля вернул HTTP 401', 'ru'), /Доступ запрещён/);
assert.match(getBackendErrorMessage('Endpoint профиля вернул HTTP 503', 'ru'), /Не удалось подключиться/);
assert.match(getBackendErrorMessage('Endpoint профиля вернул HTTP 429', 'ru'), /Сервис получил слишком много запросов/);
assert.match(getBackendErrorMessageForCode('rate_limited', 'ru'), /квота использования/);
assert.match(getBackendErrorMessageForCode('resource_exhausted', 'ru'), /Недостаточно доступной памяти/);
assert.match(getBackendErrorMessageForCode('scan_limit_exceeded', 'ru'), /слишком много объектов.*Выберите более узкую папку/);
assert.match(getBackendErrorMessage('ASKOZERO_ERROR:{"namespace":"askozero.command-error","version":1,"code":"not_found"}', 'en'), /could not be found/);
assert.match(getBackendErrorMessage('ASKOZERO_ERROR:{"namespace":"askozero.command-error","version":2,"code":"not_found"}', 'en'), /unexpected error/);
assert.match(getBackendErrorMessage('some raw token=super-secret-value', 'ru'), /непредвиденная ошибка/);
assert.doesNotMatch(getBackendErrorMessage('some raw token=super-secret-value', 'ru'), /super-secret-value/);
assert.match(getBackendErrorMessage('permission denied', 'unknown-locale'), /Access was denied/);
assert.match(getBackendErrorMessageForCode('resource_exhausted', 'ru'), /Недостаточно доступной памяти/);
assert.match(getBackendErrorMessageForCode('scan_limit_exceeded', 'ru'), /слишком много объектов.*Выберите более узкую папку/);
assert.match(getBackendErrorMessageForCode('dependency_missing', 'de'), /Komponente oder ein Python-Paket fehlt/);
const detailedError = `ASKOZERO_ERROR:${JSON.stringify({ namespace: 'askozero.command-error', version: 1, code: 'process_failed', detail: 'llama-server exited with code 1; Authorization: Bearer top-secret-token; api_key=private-value' })}`;
assert.match(getBackendErrorMessageWithDetail(detailedError, 'en'), /worker or engine process failed.*llama-server exited with code 1/i);
assert.doesNotMatch(getBackendErrorMessageWithDetail(detailedError, 'en'), /top-secret-token|private-value/);
const duplicatedInvalidInput = `ASKOZERO_ERROR:${JSON.stringify({ namespace: 'askozero.command-error', version: 1, code: 'invalid_input', detail: 'Some information is invalid. Check the entered values and try again.' })}`;
assert.equal(getBackendErrorMessageWithDetail(duplicatedInvalidInput, 'en'), getBackendErrorMessageForCode('invalid_input', 'en'));
const duplicatedRussianInvalidInput = `ASKOZERO_ERROR:${JSON.stringify({ namespace: 'askozero.command-error', version: 1, code: 'invalid_input', detail: 'Некоторые данные заполнены неверно. Проверьте значения и повторите попытку.' })}`;
assert.equal(getBackendErrorMessageWithDetail(duplicatedRussianInvalidInput, 'ru'), getBackendErrorMessageForCode('invalid_input', 'ru'));
assert.equal(getBackendErrorDetail('ASKOZERO_ERROR:{bad json}'), '');
assert.ok(getBackendErrorDetail('plain technical failure').length <= 420);

assert.match(getBackendErrorMessageForCode('dependency_missing', 'ru'), /Не найден необходимый компонент или пакет Python\. Установите недостающую зависимость и повторите попытку\./);
assert.match(getBackendErrorMessage('ModuleNotFoundError: No module named \'numpy\'', 'ru'), /Не найден необходимый компонент или пакет Python/);
assert.match(getBackendErrorMessage('ImportError: missing dependency', 'ru'), /Не найден необходимый компонент или пакет Python/);
assert.match(getBackendErrorMessage('Отсутствует необходимый компонент или пакет Python. Установите и повторите попытку.', 'ru'), /Не найден необходимый компонент или пакет Python/);
assert.match(getBackendErrorMessage('В выбранной папке найдены веса в нескольких отдельных каталогах. Укажите файл модели или папку одного набора весов.', 'ru'), /Некоторые данные заполнены неверно/);
assert.match(getBackendErrorMessage('Набор файлов модели неполный или содержит повторяющиеся части.', 'ru'), /Некоторые данные заполнены неверно/);
assert.match(getBackendErrorMessage('Multiple model variants were found in the selected directory.', 'en'), /Some information is invalid/);
assert.match(getBackendErrorMessageForCode('network_unavailable', 'ru'), /адрес конечной точки/);
assert.match(getBackendErrorMessageForCode('process_failed', 'ru'), /Рабочий процесс или вычислительный модуль/);
assert.match(getBackendErrorMessage('ASKO PROTECTOR остановил операцию: unsafe path', 'ru'), /ASKO PROTECTOR остановил операцию/);
assert.match(getBackendErrorMessageForCode('unsafe_path', 'de'), /ASKO PROTECTOR hat diesen Vorgang blockiert/);
assert.equal(getWorkerEventErrorMessage({ protocolNamespace: 'askozero.worker', protocolVersion: 1, requestId: 'r1', workerId: 'w1', timestampMs: 1, type: 'error', errorNamespace: 'askozero.worker-error', errorVersion: 1, errorCode: 'process_failed' }, 'en'), getBackendErrorMessageForCode('process_failed', 'en'));
assert.equal(getWorkerEventErrorMessage({ errorNamespace: 'askozero.worker-error', errorVersion: 1, errorCode: 'process_failed' }, 'en'), null);
assert.equal(getWorkerEventErrorMessage({ errorNamespace: 'other', errorVersion: 1, errorCode: 'process_failed' }, 'en'), null);
assert.equal(getTaskEventErrorMessage({ errorNamespace: 'askozero.journal-error', errorVersion: 1, errorCode: 'permission_denied' }, 'en'), getBackendErrorMessageForCode('permission_denied', 'en'));
assert.equal(getTaskEventErrorMessage({ errorNamespace: 'askozero.journal-error', errorVersion: 2, errorCode: 'permission_denied' }, 'en'), null);

process.stdout.write(`Backend error localization contract passed (${locales.length} locales, ${codes.length} codes, legacy classification and safe fallback).\n`);
