# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 24

## Critical Rust build regression fixed

Build 23 registered `search_model_catalog` in `tauri::generate_handler![]` but the corresponding `#[tauri::command]` function was absent from `src-tauri/src/lib.rs`. This caused both missing generated macro errors (`__tauri_command_name_search_model_catalog` and `__cmd__search_model_catalog`) reported by the Windows build.

Build 24 restores the Tauri command and keeps the existing shared catalog search implementation in `model_hub::search_public_model_catalog`. The command remains user-initiated: blank queries return an empty result without starting discovery, the requested limit is bounded to 1–100, and no model/provider is preselected. The cache remains under the application's AppData catalog directory.

Removed two unused imports reported by the same compiler invocation (`Emitter`, `AsyncReadExt`). `AsyncWriteExt` is retained.

## Validation status

- ZIP extraction and archive integrity: checked.
- Main Python suite: **204 passed, 29 subtests passed**.
- Compatibility backend suite: **15 passed** (`PYTHONPATH=compat/v0_4`).
- Source inspection: command definition, Tauri handler registration, frontend invocation name and shared catalog function are consistent.
- Rust compilation / `cargo test`: **not run in this environment** (Cargo and rustc are not installed). Run `BUILD_RELEASE.bat` on Windows to confirm the native build.
- Installer generation and runtime catalog request: not claimed as tested.

No existing features, user data, profiles, models, datasets, checkpoints, or chat history were intentionally removed or migrated by this fix.
