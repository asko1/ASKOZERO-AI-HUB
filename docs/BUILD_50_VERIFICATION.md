# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 50 verification

## Scope

Build 50 responds to a Build 49 report that the Windows application exits before the interface finishes loading, while Build 49's normal runtime/panic logs are absent.

## Changes

### Early native startup diagnostics

- A `startup.log` boot marker is written at the first line of the Tauri `run()` function, before creating the Tauri Builder.
- Subsequent markers record panic-hook registration, Builder initialization/completion and entry/return from the event loop.
- The first diagnostic destination is `logs` beside `std::env::current_exe()` so portable builds on D: or another drive write logs beside their running EXE.
- If that directory is not writable, the writer falls back to `%LOCALAPPDATA%\\ASKOZERO AI Hub\\logs`, then `%TEMP%\\ASKOZERO AI Hub\\logs`.
- Rust panics are written to `panic.log`. Build 50 deliberately does not install a custom Windows SEH exception filter: doing Rust allocation, mutex locking and filesystem I/O from an unhandled-exception callback can deadlock or fault again if process state is corrupted. Windows-native process failures are instead captured externally by the batch launcher as `launcher.log` stderr plus process exit code; Windows Error Reporting remains the authoritative source for exception module/code details.
- Diagnostic files are size-bounded with one rotating backup. Logging errors are non-fatal and never intentionally block startup.

### Frontend startup recovery

- `main.tsx` registers global `error` and `unhandledrejection` listeners before creating the React root.
- A root `ErrorBoundary` catches React render errors, persists a sanitized best-effort diagnostic, and shows a translated recovery screen with a reload action instead of leaving a blank root view.
- Recovery copy is supplied for all 15 application locales. It explicitly states that saved settings, models and files are not deleted.

### User-facing diagnostic access

- Added `START_ASKOZERO_WITH_DIAGNOSTICS.bat`: it finds `ASKOZERO.exe` beside itself or one directory above (when launched from the installed `resources` folder), checks a writable log destination, writes a launch-start record, runs the EXE, redirects stderr to `launcher.log`, and records the process exit code. This external log does not depend on Rust/Tauri having initialized; it rotates at 2 MiB with one backup.
- Added `OPEN_DIAGNOSTICS.bat` to open the first directory containing an actual diagnostic file (including `launcher.log`), rather than opening an empty folder. Both helpers are added to the Tauri resource manifest and the Windows release builder stages them in `ASKOZERO_Portable.zip` and beside the root `ASKOZERO.exe`.

Portable users run `START_ASKOZERO_WITH_DIAGNOSTICS.bat` beside `ASKOZERO.exe`. In an installed build the same helper is under the application `resources` folder and resolves the EXE one level above. After a failure, run `OPEN_DIAGNOSTICS.bat`. `launcher.log` is deliberately a raw process-level capture: it can include stderr text and local paths, so review/redact it before sharing.

## Automated verification in this environment

- Main Python suite: **316 passed, 38 subtests passed** (`python -m pytest -q -p no:cacheprovider tests`).
- Compatibility suite: **15 passed** (`PYTHONPATH=compat/v0_4 python -m pytest -q -p no:cacheprovider compat/v0_4/tests`).
- Node.js contract suites: **9/9 passed** (`node tools/run_node_contract_tests.cjs`).
- Strict localization catalog typecheck: passed; **15 locales × 821 UI keys**, no unused keys reported by the locale quality suite.
- Backend localization parity: **37 worker-message keys + 16 stable error codes** synchronized.
- Python compileall: passed for `python`, `compat/v0_4`, `tests`, and `tools`.
- TypeScript/TSX syntax transpilation: **14 files, 0 syntax diagnostics** (global TypeScript compiler API; syntax only, not project semantic typechecking).
- CSS parsing: **1,746 qualified rules, 52 at-rules, 5,432 declarations, 0 parse errors**.
- Rust delimiter scan: **11 source files passed** (structural check only; not a Rust compiler).
- Project hygiene/resource audit: **40 unique build verification reports, 3 compatibility runtime paths, 8/8 Tauri resources present**.

## Not verified here

- Windows native compilation/linking (`cargo check`, `cargo test`, Tauri build), WebView2 startup, NSIS installer and Portable execution.
- The actual user's Build 49 crash cannot be confirmed as fixed from source review alone. Build 50 improves capture and recovery paths, but a crash caused by process termination before the application entry point, external security software, WebView2 runtime, or a native dependency may still require Windows Event Viewer / WER evidence. Build 50 is a diagnostic/recovery candidate, not a certified fix for the unobserved crash.
- Real Windows testing is required to verify launcher behavior for the user's EXE and that the executable directory is writable; otherwise fallback storage is used.

## Data-safety notes

- No migration, deletion, rewriting or relocation of user settings, chat history, model files, datasets, checkpoints, caches or generated outputs was added.
- Critical-action breadcrumbs store only command names and timestamps. The frontend localStorage fallback stores only an event category and generic note, not raw exception text. Native diagnostic messages are sanitized for sensitive assignments; command arguments are not written to breadcrumbs. `launcher.log` intentionally captures process stderr and the executable path for pre-entry failures; review it for personal paths or other private output before sharing it.
