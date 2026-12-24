# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 52 verification

## Why this build exists

Build 51 continued to exit with `-1073741571` (`0xC00000FD`, Windows `STATUS_STACK_OVERFLOW`) after System Monitor was disabled in a controlled test. The preserved Build 51 startup journal showed that Tauri setup, configuration, journal initialization, and native chat-history reading completed. The native `history.json` and backup were each 55 bytes; there were no configured model profiles. These observations rule against several early guesses, but do not expose the native stack trace or prove the root cause.

## Remaining startup path under investigation

When the native chat history is empty, the frontend can inspect legacy WebView `localStorage` keys (`az-chat-threads-v1` and `az-chat-history-v1`) and migrate accepted records through `save_chat_history`. The native history file size does not describe the contents of WebView storage. This is a plausible trigger because the Build 51 startup journal ended just after native history reading. It is not confirmed as the cause.

The Build 51 monitor-isolation test left the same `0xC00000FD` exit code, and the original config was restored afterward. System Monitor is therefore not the sole cause.

## Changes in Build 52

- Added a `--askozero-safe-start` command-line mode and `START_ASKOZERO_SAFE_MODE.bat`. Safe mode opens a minimal localized frontend and does not import `src/App.tsx`; it therefore bypasses chat migration, QA polling, System Monitor, Model Manager, and feature modules.
- Added `get_startup_mode` and sanitized `record_startup_stage` Tauri commands.
- Added startup checkpoints for frontend entry, safe/full mode selection, full App import, app-state request, chat-history request/response, legacy storage validation/migration, autosave, QA polling, and native save/read command boundaries.
- Added iterative, bounded validation of legacy WebView chat data before it crosses Tauri IPC. It caps raw size, depth, node count, thread/message counts, message body size, attachment count, and attachment path length; only recognized chat fields are passed to Rust.
- Invalid or oversized legacy localStorage data is rejected without deleting or rewriting the original WebView keys.
- Added a second iterative depth/node validation in Rust `save_chat_history` before serializing/writing chat history.
- Kept the full application feature tree and QA/monitoring/model functionality intact; no feature modules or user data were removed.
- Added the safe-start launcher to the Tauri resource list and portable staging logic.

## Automated checks executed in the available environment

| Check | Result |
|---|---:|
| Main Python suite | **326 passed, 38 subtests passed** |
| Compatibility suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Strict localization | **15 locales; 821 UI keys each; 0 unused keys** |
| Backend localization parity | **16 error codes and 37 worker-message keys across 15 locales** |
| Python `compileall` | **Passed** |
| TypeScript/TSX syntax transpilation | **14 files, 0 syntax diagnostics** |
| CSS syntax parse | **1,400 qualified rules, 52 at-rules, 4,922 declarations, 0 parse errors** |
| Rust delimiter scan | **11 files passed; structural check only** |
| Project hygiene/resource audit | **Passed; 42 unique build reports, 3 compatibility paths, 9/9 Tauri resources present** |
| ZIP archive integrity | **Both archives passed CRC and duplicate-path checks** |

## Packaging audit

- Full source archive: **184 files**; generated `__pycache__`, `.pyc`, `.pyo`, `.pytest_cache`, `node_modules`, Rust `target`, and frontend `dist` artifacts are excluded. Application source, assets, runtime resources, locales, tests and build scripts are retained.
- Overlay update archive: **15 entries** containing 9 changed files, 4 new files and 2 update manifests. The obsolete `BUILD51_UPDATE_INSTRUCTIONS.txt` is listed for deletion; no application feature code is deleted.
- Both ZIPs passed `ZipFile.testzip()` CRC validation and duplicate archive-path checks. SHA-256 sidecars are included alongside the downloadable archives.

## Verification boundaries

- `rustc`/`cargo` are unavailable in this environment. Rust compilation, Rust unit tests, Windows linking and Tauri bundling were **not** run.
- `node_modules` and the pinned npm dependency installation are unavailable. A semantic TypeScript project build and Vite production build were **not** run. TypeScript/TSX transpilation checks syntax only.
- No Windows target machine or WebView2 runtime is available here. The safe-start launcher and normal application launch still require testing on the user's Windows PC.
- Build 52 is a **source package**, not a compiled EXE or installer.
- The exact cause of the `0xC00000FD` crash remains unconfirmed. The purpose of Build 52 is to isolate the native Tauri/WebView boot path from the full frontend and to record the exact stage reached during normal startup.

## Recommended target-PC isolation test

1. Build the Windows application from this source checkout using the repository's Windows build scripts.
2. Start `START_ASKOZERO_SAFE_MODE.bat` from the generated application directory.
3. If safe mode also exits with `0xC00000FD`, investigate native Tauri/WebView initialization before the full React feature tree.
4. If safe mode remains open, close it and start the normal application with diagnostics. The last `startup.log` checkpoint then narrows the failing frontend operation, including legacy chat migration, QA polling, and autosave.

Do not delete the user's config, native chat history, WebView localStorage, models, datasets, or checkpoints as part of this test.
