# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 41 verification

**Scope:** cancellation-safe serialization of config/history persistence across Tokio blocking tasks.

## Changes reviewed

1. `get_app_state`, `load_chat_history`, `save_chat_history`, `save_app_config` and the config-writing branch of `migrate_v04_data` acquire owned Tokio mutex guards before dispatching synchronous file/JSON operations to `tokio::task::spawn_blocking`.
2. Each blocking closure owns the corresponding guard for the entire duration of the blocking operation. Dropping the outer command future/join handle cannot release the I/O lock while the blocking closure continues.
3. Config load/save/migration return the owned guard to the async layer when necessary; `AppState.config` is updated before the guard is released. This closes the disk-vs-memory visibility gap after a successful commit.
4. Added a Tokio regression unit test that holds a blocking task behind a channel, drops its join handle, and verifies that the owned lock remains unavailable until the task exits. Added Python source-contract coverage for guard capture/return at all five persistence call sites.
5. Existing bounds, atomic writes, `.bak` recovery, corrupt-primary archival, and read/write error contracts remain intact.

## Verification results

| Check | Result |
|---|---:|
| Main Python suite | **271 passed + 38 subtests** (31.19 s) |
| Rust source-contract subset | **56 passed** |
| Compatibility Python suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Strict localization | **15 locales; 816 UI keys/locale; 0 unused UI keys** |
| Backend localization | **37 worker keys + 16 error codes synchronized** |
| JSX copy audit | Passed; no unlocalized literal UI copy |
| Python compileall | Passed |
| TS/TSX syntax transpilation | **14 files; 0 syntax diagnostics** (not semantic typecheck) |
| CSS parser | **1,412 rules; 0 parser errors** |
| Rust delimiter scan | **11 files passed** (not compilation) |
| Project hygiene/resource audit | Passed; **31** unique verification reports, 3 compatibility paths, 6/6 Tauri resources |

## Not verified here

- Rust unit tests are included in source, including the new Tokio cancellation/owned-lock test, but were not executed: `cargo` / `rustc` are unavailable.
- `cargo test`, `cargo check`, Tauri Windows linking, PyInstaller, NSIS and install/upgrade acceptance were not run.
- `tsc --noEmit` was attempted and fails because frontend dependencies/types (`react`, `@tauri-apps/api`, plugins) are not installed. Syntax transpilation passing does not substitute for semantic typecheck.
- Vite production build was not run because project frontend dependencies are not installed.
- `package-lock.json` could not be generated from the offline npm cache (registry metadata for `@tauri-apps/api` is absent); no synthetic lockfile was created. `Cargo.lock` is also absent.
- Real Windows model/GPU/voice/media/training workflows and RTL visual acceptance remain outstanding.

This report separates source-level checks from platform build/acceptance. Development Build 41 is not certified as a Windows release.
