# Development Build 110 R1 — Windows icon resource path verification

## Scope

Build 110 R1 corrects the final runtime path used to load the branded ICO after the Build 110 packaging changes. It also retains the NSIS failure path and retryable icon loading.

## Findings corrected

- The Tauri NSIS resource path `$INSTDIR\resources\icons\ASKOZERO.ico` is correct: Tauri maps configured bundle resources below `$RESOURCE`, and Windows NSIS uses `$INSTDIR\resources` as that resource root. The prior hypothesis that the NSIS hook's `resources` segment was erroneous was incorrect; the Build 109 hook path is retained.
- The custom release builder now stages a sibling `resources` directory for the standalone `ASKOZERO.exe` and Portable ZIP and includes `icons\ASKOZERO.ico` there. A second runtime-path mismatch remained: on Windows, Tauri 2.13.1 `resource_dir()` resolves to the directory containing the main executable, not to the `$RESOURCE` child. The old loader looked for `<exe_dir>\icons\ASKOZERO.ico`; Revision R1 now correctly looks for `<exe_dir>\resources\icons\ASKOZERO.ico`.
- The old Node contract checked that a hard-coded NSIS path string existed but did not check the custom portable/root release staging. Build 110 validates the source-to-target mapping, NSIS path derived from that mapping, and the standalone staging copy/hash.

## Changes

- Stage `src-tauri\icons\icon.ico` as `resources\icons\ASKOZERO.ico` in the same release staging directory as `ASKOZERO.exe`.
- Resolve the runtime file using `resource_dir().join("resources").join("icons").join("ASKOZERO.ico")` on Windows. A Rust unit test checks this path and the Node contract cross-checks the Tauri source-to-target mapping against the runtime resolver.
- Verify exact SHA-256 equality between source and staged ICO before packaging.
- Preserve the correct Tauri NSIS resource path and abort installation with a clear message if the required resource is missing.
- Cache only successful HICON loads so file/resource failures can be retried after packaging/availability is corrected.
- Use distinct log status for verified HWND icon slots and verified Shell identity properties.

## Verification performed in preparation environment

- `node tools/test_windows_taskbar_icon.cjs`: passed, including a check that rejects the old `<exe_dir>\icons\ASKOZERO.ico` lookup.
- `node tools/run_node_contract_tests.cjs`: 24/24 suites passed, including Tauri resource-map/NSIS-path parity, root/portable icon staging, runtime path resolution, process-tree cancellation and Media Studio batch progress.
- `python tools/audit_project_hygiene.py`: passed; 108 unique verification reports, 4 migrated Python runtime modules and 11 Tauri resources present.
- Focused Python regression set (`test_rust_source_contracts.py`, `test_build102_dxgi_contracts.py`, `test_build84_file_hygiene.py`, `test_build100_contracts.py`): 86 passed.
- `python tools/audit_localization.py --strict-ui`: passed, 15 locales and 987 UI keys; no unlocalized literal UI copy.
- `python tools/audit_worker_protocol.py`: passed; Worker v1, 17 error codes and 5 lifecycle states synchronized.
- `python -m compileall -q python`: passed.
- The full Python suite collected 572 tests but did not complete within the 300-second preparation-environment execution window; it had reached approximately 38% without reporting an assertion failure. It is not marked as passed.

## Verification boundary

No Windows PowerShell parser check, Rust/Cargo/MSVC compile, Tauri Release/NSIS build or Explorer taskbar acceptance test was performed in the preparation environment. A passing source contract is not proof of actual Windows shell rendering. `BUILD_TEST.bat` and then `BUILD_RELEASE.bat` on the target Windows machine remain mandatory.
