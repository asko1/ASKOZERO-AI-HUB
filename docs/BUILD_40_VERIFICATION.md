# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 40 verification

**Scope:** non-blocking persistence I/O and regression verification on the source tree.

## Changes reviewed

1. `get_app_state` offloads bounded config read/parse/migration to `tokio::task::spawn_blocking` while holding `config_save_lock`.
2. `load_chat_history` and `save_chat_history` offload bounded history reads, schema validation, serialization and atomic commits to the blocking pool while holding the same `chat_history_save_lock`.
3. `save_app_config` and the config-write portion of v0.4 migration offload typed previous-primary validation and atomic JSON commits to the blocking pool while holding `config_save_lock`.
4. Large synchronous file and JSON work no longer occupies an async runtime worker thread. Existing input/write caps (32 MiB config, 128 MiB chat history), backup preservation, corrupt-primary archival and localized read/write error codes remain in effect.
5. Added a regression contract that checks each persistence call path dispatches through `spawn_blocking` only after acquiring its shared I/O lock.

## Verification results

| Check | Result |
|---|---:|
| Main Python suite | **270 passed + 38 subtests** (31.58 s) |
| Rust source-contract subset | **55 passed** |
| Compatibility Python suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Strict localization | **15 locales; 816 UI keys/locale; 0 unused UI keys** |
| Backend localization | **37 worker keys + 16 error codes synchronized** |
| JSX copy audit | Passed; no unlocalized literal UI copy |
| Python compileall | Passed |
| TS/TSX syntax transpilation | **14 files; 0 syntax diagnostics** (not semantic typecheck) |
| CSS parser | **1,189 top-level rules; 0 errors** |
| Rust delimiter scan | **11 files passed** (not compilation) |
| Project hygiene/resource audit | Passed; 30 unique verification reports, 3 compatibility paths, 6/6 Tauri resources |

## Not verified here

- Rust unit tests are included in source but not executed: `cargo` / `rustc` are unavailable.
- `cargo check`, Tauri Windows linking, PyInstaller, NSIS and install/upgrade acceptance were not run.
- Semantic TypeScript typecheck and Vite production build were not run because project frontend dependencies are not installed.
- `package-lock.json` could not be generated from the offline npm cache (registry metadata for `@tauri-apps/api` is absent); no synthetic lockfile was created. `Cargo.lock` is also absent.
- Real Windows model/GPU/voice/media/training workflows and RTL visual acceptance remain outstanding.

This report separates source-level checks from platform build/acceptance. Development Build 40 is not certified as a Windows release.
