# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 39 verification

**Scope:** persistent-data serialization, backup integrity, and regression verification on the source tree.

## Changes reviewed

1. `save_chat_history` and `load_chat_history` share `AppState.chat_history_save_lock` so concurrent autosaves and history loads cannot overlap the primary/backup rename sequence.
2. `get_app_state` uses `config_save_lock` while loading configuration, matching `save_app_config` and `migrate_v04_data` lock ordering.
3. `write_json_atomic` rejects oversized serialization before creating a temp file. It receives a type-specific validity result for the previous primary file. Only a valid previous primary is rotated into `.bak`; a corrupt/oversized primary is retained as a unique `.corrupt` archive, preserving the previous `.bak`.
4. Previous `.bak` is staged while the primary is committed. A failed rename attempts to restore previous primary and backup. The old staged backup is discarded only after the new primary is committed.
5. Added Rust unit tests for corrupt-primary backup preservation and Python source-contract tests for lock sharing and persistence ordering.

## Verification results

| Check | Result |
|---|---:|
| Main Python suite | **269 passed + 38 subtests** (31.30 s) |
| Rust source-contract subset | **53 passed** |
| Compatibility Python suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Strict localization | **15 locales; 816 UI keys/locale; 0 unused UI keys** |
| Backend localization | **37 worker keys + 16 error codes synchronized** |
| JSX copy audit | Passed; no unlocalized literal UI copy |
| Python compileall | Passed |
| TS/TSX syntax transpilation | **14 files; 0 syntax diagnostics** (not semantic typecheck) |
| CSS parser | **1,189 top-level rules; 0 errors** |
| Rust delimiter scan | **11 files passed** (not compilation) |
| Project hygiene/resource audit | Passed; 29 unique verification reports, 3 compatibility paths, 6/6 Tauri resources |

Localization review inventory: 798 Rust/Python source-literal candidates remain; these include technical/internal strings, diagnostics and external-tool output, and are not 798 proven untranslated UI messages.

## Not verified here

- Rust unit tests are included in source but not executed: `cargo` / `rustc` are unavailable.
- `cargo check`, Tauri Windows linking, PyInstaller, NSIS and install/upgrade acceptance were not run.
- Semantic TypeScript typecheck and Vite production build were not run because project frontend dependencies are not installed.
- `package-lock.json` could not be generated from the offline npm cache (registry metadata for `@tauri-apps/api` is absent); no synthetic lockfile was created. `Cargo.lock` is also absent.
- Real Windows model/GPU/voice/media/training workflows and RTL visual acceptance remain outstanding.

This report separates source-level checks from platform build/acceptance. Development Build 39 is not certified as a Windows release.
