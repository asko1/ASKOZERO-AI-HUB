# Build 76 Verification — Native Training Pickers

## Changes
- Three training selectors now call a single Rust Tauri command backed by `tauri_plugin_dialog::FileDialogBuilder` and `DialogExt`.
- The native dialog is parented to the main `WebviewWindow`, has a localized title and starts in a useful directory based on the previous selection.
- Model selection uses `blocking_pick_folder`; external trainer uses `.py` / `.pyw`; dataset uses `.json` / `.jsonl`.
- Returned paths are converted to real `PathBuf` values and checked for expected file/folder kind and extension. Cancellation is a no-op.
- App state is updated with the selected path, then Training compatibility is re-inspected with the just-selected value. A monotonic request ID prevents stale inspection results from overwriting newer ones.
- A lock prevents multiple native training dialogs from opening at the same time.

## Automated verification completed
- `tests/test_training_native_dialogs.py`: 4 passed.
- `tests/test_training_manager.py`: 23 passed.
- `tests/test_training_runtime_cli.py`: 5 passed.
- Training subset of `tests/test_localization_contracts.py`: 3 passed.
- `tests/test_rust_source_contracts.py`, `tests/test_release_layout.py`, `tests/test_backend_error_contracts.py`, and native-picker tests: 114 passed.
- Node.js contract suites: 10/10 passed.
- Strict localization audit: 15 locales; 846 migrated UI keys; no unused keys.
- Backend localization parity, JSX copy audit, strict localization catalog typecheck and project-hygiene audit passed.
- `App.tsx` TypeScript/JSX transpilation: 0 diagnostics. Rust delimiter audit: 11 source files passed. Python compileall passed.

## Not verified here
- Cargo/rustc/MSVC are not installed in the preparation environment; Rust compilation has not been run.
- Windows PowerShell, Vite production build, and the actual Windows native file/folder dialogs have not been executed here.
- Manual acceptance must verify: select a Hugging Face folder containing config/weights/tokenizer; select a `.py` or `.pyw`; select `.json` and `.jsonl`; cancel each picker; confirm field persistence and immediate compatibility output.
