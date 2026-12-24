# Development Build 74 — verification report

## Scope

Build 74 is based on the verified Build 73 source. It changes only the Training page's model-folder setup, dataset/script labels, immediate model inspection and readiness messaging, plus regression tests and localization.

## User-facing changes

- Base model label now identifies a **local Hugging Face model folder**, with guidance for `config.json`, weights and tokenizer files.
- Choosing a folder triggers `inspect_training_pipeline` with the exact selected folder path. The response is displayed immediately: model type, architecture, and `safetensors`/PyTorch binary format or a diagnostic error.
- The existing resolver looks for a user's `training_env\Scripts\python.exe` alongside the selected model folder and reports the detected Python path/version and availability. It is read-only and does not install packages or scan other drives.
- Dataset / Training Script contains separate labeled fields and button names: **Choose script** and **Choose dataset**. Script selection is optional; leaving it empty selects the built-in Native Trainer. Dataset selector accepts JSONL.
- Readiness messaging differentiates: model/environment recognized but dataset needed; invalid selected dataset; missing/unavailable Python environment; other unsupported configurations.
- All added/updated UI copy is present in all 15 locales; migrated UI catalog is 846 keys.

## Automated verification

- Python tests: all test modules were run in separate groups because a single combined invocation intermittently stalled in a late subprocess test. Totals: **369 passed, 38 subtests passed**.
- Training Manager and focused Training UI/localization tests: **21 passed**.
- Localization contract module: **33 passed**.
- Worker modules: **41 passed, 23 subtests passed**.
- Remaining Python modules: **295 passed, 15 subtests passed**.
- Node.js contract suites: **10/10 passed**.
- `tools/test_ui_locale_quality.cjs`: 15 locales, 846 UI keys; passed.
- `tools/typecheck_localization.cjs`: passed.
- `tools/audit_jsx_copy.cjs`: passed; no unlocalized literal UI copy.
- `tools/audit_localization.py`: passed; all 15 locale objects, key parity and placeholders.
- `python -m compileall -q python tests`: passed.
- `tools/audit_project_hygiene.py`: passed; 62 unique verification reports, 3 migrated Python runtime modules and 8 Tauri resources present.
- TypeScript syntax transpilation for `App.tsx` and `ui_localization.ts`: passed using TypeScript transpile diagnostics.
- ZIP integrity, duplicate-path and packaging hygiene checks: performed when creating the archive.

## Not verified in this environment

- Full Vite production build and complete TypeScript semantic typecheck (frontend dependencies were not installed in the packaging environment).
- Cargo/Rust MSVC compilation, PowerShell 5.1 execution, Windows WebView startup, NSIS installer and native Windows acceptance.
- Real LoRA training on the user's Qwen model. Build 73 has been reported by the user to pass `BUILD_TEST` and launch; Build 74 still requires the user's `BUILD_TEST.bat` run.

## Preservation

No model files, `training_env`, `.venv`, configured workspace, AppData, chat history, credentials, endpoints, external server processes or server lifecycle behavior are modified by Build 74.
