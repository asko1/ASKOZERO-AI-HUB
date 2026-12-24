# Build 84 R7 — Native Trainer launch localization

## Scope

- Replaced the hard-coded Russian Native Trainer launch line in `python/training_runtime.py` with the stable `trainingNativeEngineLaunching` worker-message key.
- `python/az_worker.py` now preserves recognized worker-message keys when forwarding structured training log events.
- The message is rendered through the existing `askozero.worker-message` v1 catalog in all 15 supported locales. Simplified Chinese renders `外部工具输出：正在启动 ASKOZERO Native Trainer…`; Russian renders `Вывод внешнего инструмента: Запуск ASKOZERO Native Trainer…`.
- Synchronized the 39-key allow-list across TypeScript, Python and Rust.
- Added regression coverage for the Native Trainer launch event and Chinese/Russian rendered strings.

## Verification

- Python test suite: **454 passed, 38 subtests passed**.
- Node.js contract suites: **11/11 passed**.
- Backend localization contract: **39 worker-message keys and 16 error codes** synchronized across TypeScript, Python and Rust.
- Worker-message localization: **15 locales, 39 keys** passed.
- Python `compileall`: passed.
- Full UI locale audit had passed before this worker-message-only change; the worker-message and backend contract audits were rerun after it.

## Not verified in this environment

- Rust/Cargo compilation.
- Full `tsc` type-check and Vite production build.
- Windows PyInstaller/Tauri Release build and runtime display on an actual Chinese Windows installation.

## Runtime behavior

The Native Trainer launch line is now a structured message key rather than Russian text emitted by Python. The UI supplies the localized text. Arbitrary output produced by third-party training scripts remains technical output and is not translated.
