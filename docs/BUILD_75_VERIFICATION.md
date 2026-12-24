# Build 75 Verification — Dataset Picker / JSON Import

## Changes
- Dataset picker filter accepts both `.json` and `.jsonl`; the button uses `type="button"` and stores the selected path.
- Added safe, bounded parsing for JSON documents: single record objects, arrays, and common array wrappers (`data`, `examples`, `records`, `train`, `training_data`).
- Supported training record shapes: chat `messages`; prompt/completion; query/response; user/assistant; Alpaca instruction/input/output.
- JSON source files are not modified. Before training, they are normalized to a unique JSONL copy under `Training/PreparedDatasets` for Native Trainer and manifest-protocol external trainers.
- JSONL continues to use the original file directly.
- All 15 locale descriptions updated for JSON/JSONL support.

## Completed checks
- `tests/test_training_manager.py` + `tests/test_training_runtime_cli.py`: 28 passed.
- Focused dataset picker/localization tests: 2 passed.
- `tests/test_release_layout.py`, `tests/test_qa_core_contracts.py`, `tests/test_rust_source_contracts.py`, `tests/test_runtime_generation_contracts.py`: 137 passed.
- Node.js contract suites: 10/10 passed.
- Strict localization audit: passed (15 locales, 846 UI keys).
- Backend localization parity: passed.
- Project hygiene audit: passed.
- Python compileall: passed.
- Targeted JSON tests cover JSON arrays, single objects, wrapped examples, malformed JSON, JSONL normalization, and Alpaca instruction/input/output.

## Not verified in this environment
- Full combined Python suite did not complete within the available execution window; listed groups above were run separately.
- `npm run build` could not be completed because `node_modules` were not present in the extracted environment (React/Tauri packages unavailable); TypeScript/Vite build must be verified by `BUILD_TEST.bat` on Windows.
- Windows Tauri dialog behavior, Rust/MSVC build and the actual Windows app run were not available here.

## Notes
- No Rust source or Cargo dependencies changed.
- No Qwen weights, `training_env`, AppData, chat history or other user data are changed.
- No extra installer or patch BAT files were added.
