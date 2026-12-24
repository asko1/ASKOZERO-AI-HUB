# Встроенный QA Pipeline ASKOZERO

QA Pipeline — внутренняя инфраструктура качества, а не отдельная пользовательская вкладка и не ручной «тестовый режим».

## Runtime QA

При инициализации состояния приложения выполняются короткие недеструктивные проверки:

- доступность каталога данных приложения и каталога конфигурации;
- читаемость основного и резервного JSON конфигов и корректность формы истории чатов;
- доступность каталога диагностики и исполняемого файла приложения.

Отчёт версии схемы 2 сохраняется в `AppData/ASKOZERO AI Hub/diagnostics/qa_latest.json`. Существующие файлы конфигурации и истории не перезаписываются и не удаляются диагностикой. Размеры JSON-файлов и отчёта ограничены до чтения.

Подсистемы публикуют события через общий ограниченный реестр. Хранятся последние 200 уникальных наблюдений; повторное одинаковое наблюдение обновляет `lastSeen`, а не засоряет журнал. Сообщения ограничены по длине. Текущие источники событий — сетевые endpoints, генерация, задачи и медиа/обработчики.

## Что означает подтверждение модели

Статусы нельзя объединять в один зелёный индикатор:

1. `Available` — тип адаптера известен приложению.
2. `Reachable` — endpoint ответил на запрос проверки.
3. `Catalog Available` — endpoint вернул корректный каталог моделей.
4. `Model Listed` — выбранный идентификатор присутствует в полученном каталоге.
5. `Model Loaded` — сервер подтвердил загрузку модели отдельным поддержанным сигналом.
6. `Generation Verified` — ASKOZERO получил непустой завершённый ответ. Для потоков проверяется терминальный маркер (`[DONE]` или `done=true`).

Первые четыре состояния не означают, что веса загружены в память. В текущей реализации `Model Loaded` остаётся `not_verified`, когда сервер не предоставляет отдельный достоверный сигнал. Фактическая генерация подтверждается только после завершённого ответа.

## Development QA

`BUILD_TEST.bat` и `BUILD_RELEASE.bat` запускают полный набор `pytest` тестов проекта и compatibility backend, аудит локализации и дополнительные Node.js contract tests для backend-ошибок, нормализации счётчиков сообщений и обнаружения моделей. GitHub Actions выполняет те же дополнительные Node.js контракты, frontend build, Cargo tests и target-specific `cargo check`; локальная сборка также зависит от наличия установленных npm/Rust/MSVC компонентов. `BUILD_RELEASE.bat` выполняет проверки до формирования release bundle.

Release QA также обязан подтвердить на Windows:

- MSVC/Rust target и Cargo tests;
- TypeScript typecheck + Vite production build;
- PyInstaller worker bundle и ресурсы Tauri;
- NSIS installer и portable archive;
- чистую установку и обновление поверх предыдущей версии;
- сохранность настроек, чатов и локальных моделей;
- smoke tests для всех основных адаптеров и реальной генерации.

Эти последние проверки требуют Windows-среды, зависимостей и реальных серверов/оборудования. Статические source-contract tests не заменяют их.


## Development Build 6 — CI parity

The Windows validation workflow now installs `test-requirements.txt`, runs both complete pytest suites, performs the localization audit, builds the frontend, and executes Rust tests plus a Windows MSVC target check. This corrects the earlier CI gap where `unittest discover` did not collect the pytest-style function tests. CI configuration changes are source-reviewed here; a successful remote GitHub Actions run has not been observed from this environment.


### Source-level guard when Rust toolchain is unavailable

The Python regression suite includes a lightweight Rust delimiter scanner (`tools/check_rust_delimiters.py`) covering the Tauri source files and `build.rs`. It skips comments and string/character literals and catches unbalanced delimiters, but it does not parse Rust types or prove the code compiles. `cargo test` and Windows-targeted `cargo check` remain mandatory in CI and before release.


### Managed process failure propagation

Unexpected exits and process errors from the ASKOZERO-managed llama-server are also recorded in the shared Runtime QA registry. The watcher preserves the existing process/task diagnostics path; the QA record is additional structured evidence shown through the existing diagnostics surface, not a new QA screen. Event categories normalize generation and training tasks separately from media tasks (including speech input/output).


## Sensitive data in runtime diagnostics — Development Build 7

Runtime QA events, process-journal entries and Python-worker event payloads are sanitized before they are cached, persisted as JSONL, or emitted to the frontend. Sanitization recursively covers worker JSON string fields and stderr diagnostics, including URL user-info, bearer and Basic authorization credentials, API keys, access tokens, passwords, client secrets, signatures, cookies and session identifiers. Diagnostic messages remain bounded to 2,000 characters. The sanitizer operates on a copy, so it does not mutate task results or user configuration. Managed `llama-server` stdout/stderr is still redirected directly to its dedicated `llama-*.log` file and is outside this pass; that file remains a separate security/log-retention task. Rust unit tests cover credential redaction in diagnostic strings and nested worker payloads; Cargo execution remains a Windows/CI verification requirement.


## Development Build 27 — regression prevention

- Monitoring tests cover worker telemetry isolation, fallback validation, bounded process execution, React effect overlap prevention, and the four-column topbar layout contract.
- Model Hub and profile tests ensure a fresh install has no default provider/model, while loading a saved configuration never clears previously stored user model or engine paths.
- Tauri command registration is checked against actual `#[tauri::command]` declarations before the release build.
- Windows-only runtime verification remains mandatory for CPU/GPU telemetry, Tauri process lifetime, rendering, installer and upgrade behavior.


## Complete Node.js contract coverage — Development Build 30

The common `tools/run_node_contract_tests.cjs` runner discovers and executes every `tools/test_*.cjs` suite in a deterministic order. Both `BUILD_TEST.bat` and `BUILD_RELEASE.bat`, as well as the Windows CI workflow, also execute `tools/audit_backend_localization.cjs` to compare stable error and worker-message contracts across TypeScript, Python and Rust. The strict UI localization audit is now used by the developer build as well as the release/CI gates. Adding a new `test_*.cjs` file automatically includes it in those gates.
