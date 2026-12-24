# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 66 verification

## Scope

Build 66 is a focused correction to the Rust compile error reported by the user's Build 65 `BUILD_TEST.bat` run. It is not a feature update or prebuilt Windows executable.

## Correction

In `src-tauri/src/lib.rs`, `protect_native_command` previously called `command_error_with_detail(...)` without qualifying it or importing it into the module scope. The helper is defined in `src-tauri/src/error.rs`; other call sites use `error::command_error_with_detail(...)`. Build 66 changes the panic-boundary call to that same fully qualified path. This avoids introducing another import and keeps the existing `use error::{command_error, AppErrorCode};` declaration valid.

A regression test in `tests/test_runtime_generation_contracts.py` now asserts that `protect_native_command` uses `error::command_error_with_detail(...)` and rejects the unqualified call form.

No runtime behavior, command error code, diagnostic redaction, panic handling, settings, localization, profiles, model files or user data are intentionally changed.

## Checks executed

| Check | Result |
|---|---:|
| Main Python tests | **343 passed, 38 subtests passed** |
| Targeted runtime/backend error tests | **27 passed** |
| Node.js contract suites | **10/10 passed** |
| UI localization quality | **15 locales × 836 UI keys; passed, 0 unused UI keys** |
| Strict localization audit | **Passed** |
| Backend localization parity | **Passed** (16 error codes and 37 worker keys across 15 locales) |
| Python compileall | **Passed** |
| Project hygiene audit | **Passed** (54 unique verification reports, 2 migrated runtime modules, 7 Tauri resources) |

## Not verified in this environment

- `cargo test`, `cargo check`, Rust type checking/linking and Tauri compilation: `cargo` and `rustc` are unavailable.
- Full semantic TypeScript/Vite production build, PyInstaller, NSIS/Portable packaging and WebView2 runtime acceptance.
- Windows installation/upgrade and real model runtime.

The reported unresolved helper reference is corrected in source and guarded by a regression contract. A successful Windows `BUILD_TEST.bat` is still required to confirm native compilation; do not run `BUILD_RELEASE.bat` after a failed test.
