# Development Build 90 — Rust system-monitor compile repair

## Reported Windows Rust errors addressed

Build 89 `BUILD_TEST.bat` output reported these related errors in `src-tauri/src/lib.rs`:

- `cannot find macro json in this scope` for system-monitor error/stopped event payloads.
- `AppHandle.emit` unavailable because the `tauri::Emitter` trait was not imported.
- Three `E0308` mismatches passed `&std::io::Error` to `command_error_with_detail`, whose detail parameter is `&str`.

## Changes

- Changed the serde_json import to `use serde_json::{json, Value};`.
- Added `Emitter` to the Tauri imports: `use tauri::{AppHandle, Emitter, Manager, State};`.
- Converted the `Command::spawn`, `Child::try_wait`, and `Child::kill` I/O errors using `&error.to_string()` before calling `command_error_with_detail`.
- Preserved the `worker_command_parts` error conversion as `&error`, because that helper already returns `String`.
- Added `tests/test_build90_rust_monitor_compile_regressions.py` to guard the imports, conversions and existing string-error path.

## Verification performed in the preparation environment

- Full Python unittest suite: **294 passed**.
- Build 90 Rust monitor compile regression contracts: **4 passed**.
- Existing Rust source contracts: **67 passed** as part of the targeted 71-test run.
- Node.js contract suites: **11/11 passed**.
- Strict localization audit: **15/15 locales**, 950 migrated UI keys, zero unused keys; backend error and Worker-message catalogs synchronized.
- Worker IPC audit: passed (`askozero.worker` v1, 16 error codes, 5 lifecycle states).
- Project hygiene audit: passed (87 unique verification reports, 3 migrated Python runtime modules, 9 Tauri resources).
- Rust delimiter checker: passed for 13 Rust source files. This is a structural check only, not a Rust type-check.
- Python compileall: passed.
- Release Worker smoke test executed by the Python test suite: passed.

## Not verified here

- `cargo test` / `cargo check`: not run because rustc/cargo are not installed in this preparation environment.
- Full `npm run build` (`tsc -b && vite build`), Windows PowerShell, PyInstaller Windows, Tauri packaging, NSIS and actual Windows runtime acceptance: not run here.

The Build 89 Rust compiler errors have been corrected in source, but successful Rust compilation must be confirmed on the target Windows PC.

## Required Windows acceptance

1. Extract the full Build 90 source ZIP into `D:\askozero_ai_hub\ASKOZERO VOL 2`.
2. Run `BUILD_TEST.bat`.
3. Confirm Rust tests/check complete and frontend `tsc -b && vite build` passes.
4. Confirm the test app opens and the Monitoring tab starts/stops its Worker correctly.
5. Close Build Test normally.
6. Only after all Test checks pass, run `BUILD_RELEASE.bat`.
