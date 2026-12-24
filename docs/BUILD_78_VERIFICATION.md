# Development Build 78 verification — drive-root data storage

## Implemented source changes

- Windows default root is derived from `std::env::current_exe()` and normalized to the executable drive root, then `ASKOZERO_DATA` is appended. The EXE parent directory depth is irrelevant.
- The selected path from the native folder picker is normalized the same way. Selecting `E:\some\folder` results in `E:\ASKOZERO_DATA`.
- The chosen root is persisted in `HKCU\Software\ASKOZERO\AIHub\DataRoot`; if no override exists, the running EXE drive is used.
- Configuration, chat history, journal/task logs, catalog cache, voice temp data, QA and panic diagnostics use the unified root on Windows. The PowerShell diagnostics launcher reads the same root and no longer uses `%APPDATA%\com.askozero.aihub`.
- Legacy AppData is used only as a read-only migration source/config-recovery source. The migration keeps the source copy. Differing destination files stop the copy; identical destination files are accepted.
- Default Workspace settings that pointed to the old AppData `workspace` are normalized to `<ASKOZERO_DATA>\workspace`. A custom Workspace setting is retained.
- Labels and tooltips are translated in all 15 locales.

## Automated checks executed in the preparation environment

- `python tests/test_data_root_contracts.py -v`: **11 passed**.
- `python -m unittest discover -s tests -p 'test_*contracts.py'`: **122 passed**.
- `python -m unittest discover -s tests`: **263 passed**.
- `python tools/audit_localization.py --strict-ui`: passed for **15/15 locales**, all 849 UI message keys and surfaced backend contracts.
- `node tools/typecheck_localization.cjs`: passed.
- `node tools/run_node_contract_tests.cjs`: **10/10 suites passed**.
- TypeScript transpile syntax checks passed for `src/App.tsx` and `src/ui_localization.ts`.
- `python -m compileall -q python tests` and `python tools/audit_project_hygiene.py`: passed.
- The contracts verify executable-drive resolution, selected-path normalization, persistence of an explicit drive selection, no Windows AppData fallback in the active root helper, read-only legacy migration, conflict handling, settings UI, 15-locale tooltip rows, storage call sites and diagnostics launcher path selection.

## Not executed / must be verified on Windows

- Rust/Cargo compilation and Tauri build. Cargo and rustc are not installed in the preparation environment.
- Windows PowerShell 5.1 execution and registry access.
- Native drive/folder selection and an actual migration between two Windows drives.
- Full `BUILD_TEST.bat`, Vite production build, NSIS installer and runtime acceptance.

The archive is source-only. Run `BUILD_TEST.bat` first on the target Windows PC. Run `BUILD_RELEASE.bat` only if all tests pass and the development build starts successfully.
