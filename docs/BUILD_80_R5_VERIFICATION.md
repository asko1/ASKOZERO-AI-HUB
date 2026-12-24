# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 80 R5

## Scope

R5 addresses the repeated Native Trainer `global_step` failure by correcting the Debug Worker source-selection path. It also improves the training log panel and removes redundant controls that only affected the transient preview list.

## Changes

1. `src-tauri/src/tasks.rs`
   - Added ordered Worker script candidate selection.
   - Debug builds prefer `<project-root>/python/az_worker.py` over a potentially stale Tauri resource copy under `src-tauri/target/debug/python`.
   - Release continues to use only the bundled PyInstaller Worker through `worker_command_parts`.
   - Added Rust unit tests for Debug source-first and resource-first fallback ordering.

2. `python/native_lora_trainer.py`
   - Retains the R4 fix: `global_step = 0` is initialized before the resume-checkpoint branch; a saved value overrides it only when a valid resume state exists.

3. `src/App.tsx`, `src/ui_localization.ts`, `src/styles.css`
   - Training log is a full-width panel below the training controls/status area.
   - Collapsed view shows the latest 8 lines; expanded view shows the bounded 300-entry buffer.
   - Follow-tail is enabled while the user is at the bottom; scrolling upward disables auto-follow until the user expands again.
   - Multi-line error details/tracebacks preserve line breaks.
   - Added expand/collapse labels for all 15 application languages.
   - Removed the transient-only clear action and the duplicate full-journal shortcut from the log panel. The main process-journal entry point remains.
   - Consecutive identical log lines are suppressed; the in-memory buffer remains capped at 300 entries.
   - Image-preview errors now use a notification instead of appearing in the training log.

## Checks completed in the build environment

- Python test suite: **413 passed, 38 subtests passed**.
- Python compile checks: passed for Worker, training runtime, and Native Trainer.
- Strict localization audit: **15 locales**, 848 UI message keys per locale, zero unused UI keys.
- Project hygiene audit: passed.
- Worker protocol audit: passed; IPC v1 synchronized across Rust, TypeScript, and Python.
- Localization catalog typecheck: passed.
- Node.js contract suites: **11/11 passed**.
- TypeScript/JSX syntax transpilation for `src/App.tsx` and `src/ui_localization.ts`: passed.

## Not verified here

- Rust compilation and Rust unit tests: this environment has no Cargo/Rust toolchain.
- Full `npm run build`: project React/Tauri dependencies are not installed in this environment. The command stopped with missing-module errors (for example `react` and `@tauri-apps/api`).
- Windows PyInstaller/NSIS Release packaging and real training on the user's machine: not run here.

## Required Windows acceptance sequence

1. Run `BUILD_TEST.bat` from the project root.
2. Confirm Rust tests and `cargo check` pass.
3. Open Training and rerun the same small Native Trainer test.
4. Confirm the log shows the current source path and training progresses beyond initialization; verify live log expand/collapse and follow-tail behavior.
5. Only after Build Test passes, run `BUILD_RELEASE.bat` and test the packaged Worker separately.
