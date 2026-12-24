# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 54 verification

## Evidence from the user's Build 53 Windows trace

The latest normal Build 53 attempt records `get_app_state_result_ready`, then `app_state_request_resolved` at `2026-12-19T01:38:49.066436900+00:00`. It then records `frontend_history_response_received` and `frontend_history_empty_no_migration`. Therefore both initial `get_app_state` and chat-history IPC calls completed. The earlier interpretation that `app_state_request_resolved` was absent was incorrect.

There is no `frontend_qa_request_begin` in this latest attempt, so the QA polling change from Build 53 has already removed QA from this initial path. A separate Build 51 test with monitoring disabled still exited with the same `-1073741571` code, so monitoring is not established as the cause. The process exits with `0xC00000FD` (`STATUS_STACK_OVERFLOW`) after those startup operations. The exact React effect, Tauri callback, Rust frame or Windows native call has not yet been identified.

## Build 54 changes

### Smaller initial state payload

- The initial `get_app_state` no longer scans or serializes historical activity journal entries. It returns loaded configuration plus an empty journal array.
- Added `get_app_state_serde_preflight_begin/complete` markers and a serialization preflight for the bounded initial snapshot.
- Added the dedicated `load_activity_journal` command. It uses the existing bounded reader on `spawn_blocking` and the existing shared journal cache lock.
- The Journal section loads the same existing records on first open; manual refresh and clear remain available.
- The 500-entry UI limit, append listener, JSONL file format, synchronization and clear behavior remain. No journal files are deleted, rewritten or migrated by this source update.

### Full UI-only diagnostic profile

- Added `--askozero-ui-only`, returned through `get_startup_mode`, and the `START_ASKOZERO_UI_ONLY_DIAGNOSTIC.bat` launcher.
- The mode renders the complete React `App` tree with in-memory default configuration. It skips startup config/history IPC, chat autosave, runtime subscriptions, automatic model probing, QA polling, system telemetry, storage auto-refresh, Journal loading and drag/drop native subscriptions.
- The `invoke` boundary rejects native commands in this mode. Startup diagnostics do not write to Tauri from this mode.
- It does not modify AppData config/history/journal or model, dataset, checkpoint, workflow and generated files.
- The helper is included in `tools/build_release.ps1` Portable/installed helper lists and the `src-tauri/tauri.conf.json` resource manifest.
- This mode distinguishes full React tree rendering from normal startup integrations. It is a diagnostic, not a crash fix by itself.

## Validation performed against the Build 54 source tree

| Check | Result |
|---|---:|
| Main Python suite | **334 passed, 38 subtests passed** |
| Compatibility Python suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Strict localization catalog typecheck | **Passed** |
| Backend localization parity | **37 worker keys + 16 backend codes; passed** |
| UI localization quality | **15 locales × 821 keys; passed** |
| Python compileall | **Passed** |
| TS/TSX syntax transpilation | **14 files, 0 syntax diagnostics** |
| CSS parser | **1,746 rules, 52 at-rules, 5,432 declarations; 0 parse errors** |
| Rust delimiter scan | **11 files passed** (structural check only) |
| Project hygiene/resource audit | **44 reports, 3 compatibility paths, 10/10 Tauri resources** |
| ZIP integrity and SHA-256 | Verified after packaging |

## Required Windows acceptance test

1. Compile Build 54 on Windows using the project's pinned toolchain with `BUILD_RELEASE.bat`.
2. Run `START_ASKOZERO_UI_ONLY_DIAGNOSTIC.bat` and keep the full React interface open for 30 seconds.
3. If stable, close it and run `START_ASKOZERO_WITH_DIAGNOSTICS.bat` in normal mode.
4. If UI-only fails, investigate complete React render/layout, module import/render and WebView/native layers. If UI-only stays open but normal mode fails, investigate native startup IPC, persisted-state integration and skipped effects.
5. Open Journal in normal mode and confirm historical records still load on demand.
6. Preserve and share the new Build 54 `logs/startup.log` and `logs/launcher.log` if an exit persists.

## Verification boundaries

This package contains source code, not a compiled Windows executable. The preparation environment does not provide the Windows WebView2 runtime, Rust/Cargo toolchain or pinned npm dependencies. Therefore Rust compilation, Tauri linking, full semantic TypeScript project check, Vite production build, PyInstaller packaging, NSIS/Portable generation and live Windows execution are **not verified** here. `0xC00000FD` still has no proven root-cause call stack. Build 54 adds a targeted separation test; it must not be described as a confirmed crash fix until the new Windows executable is tested.
