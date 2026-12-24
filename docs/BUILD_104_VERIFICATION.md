# Development Build 104 — Verification Report

## Scope

Build 104 corrects the incomplete Windows taskbar icon handling from Build 103. The source change is based on the Build 103 source tree.

## Changes under test

- The process AppUserModelID `com.askozero.aihub` is still initialized before Tauri creates or presents UI.
- The primary and detached Live Workspace HWNDs now receive both `ICON_BIG` and `ICON_SMALL` through Win32 `WM_SETICON`.
- Icon handles are loaded from the executable-embedded Tauri `tauri-build` resource with system/DPI-sized dimensions.
- Both native slots are read back using `WM_GETICON`; the implementation reports an error if Windows does not retain the expected handles.
- The Tauri `set_icon` call remains as the portable/small-icon layer; the native Windows helper closes the missing large-icon path.

## Verification completed in preparation environment

- `node tools/run_node_contract_tests.cjs`: **20/20 contract suites passed**, including native taskbar icon source contracts.
- Focused Python regression set (`test_build84_file_hygiene.py`, `test_build99_legacy_doc_migration.py`, `test_backend_error_contracts.py`, `test_worker.py`): **57 passed, 23 subtests passed**.
- Strict localization audit: **15 locales, 986 UI keys per locale, zero unused keys**.
- Project Hygiene audit: passed (**101 unique verification reports**, 4 migrated Python runtime modules and 10 Tauri resources).
- Worker IPC audit: passed (`asko.zero.worker v1`, 17 error codes and 5 lifecycle states).
- Python `compileall`: passed.
- `App.tsx` TypeScript/TSX syntax transpilation: no diagnostics.
- ICO image directory: seven required sizes present; image offsets and byte lengths validated.
- ZIP CRC, duplicate-path inspection and SHA-256: checked before delivery.

## Not verified here

- Native Rust/MSVC compilation of the Windows HWND helper.
- Actual Windows Shell taskbar rendering, Alt+Tab rendering and pinned-shortcut behavior.
- NSIS installer and Start Menu shortcut icon after installation.

## Target-PC acceptance

1. Apply `BUILD104_UPDATE_INSTRUCTIONS.txt`.
2. Run `BUILD_TEST.bat`; do not run Release if any stage fails.
3. After successful Build Test, run `BUILD_RELEASE.bat`.
4. Launch the new `ASKOZERO.exe` directly from the project root. Confirm the branded AZ icon appears in the title bar, Alt+Tab and taskbar.
5. Open and detach Live Workspace; confirm it carries the same icon and groups with the main application.
6. If a previously pinned shortcut still shows an old generic icon, unpin the old shortcut, launch the new executable, and pin the newly running ASKOZERO taskbar button.
7. Verify the About page reports product version 0.9.9 and Development Build 104.

Build 104 sets both native icon slots in source, but actual Windows taskbar rendering is not certified until the target-PC acceptance sequence passes.


## R2 test-contract correction

The Build 102 DXGI/About regression test previously expected Build 103 even though the source had advanced to Build 104. R2 centralizes the current build identifier in `src/build_info.ts` and updates Python/Node contracts to verify that shared source. This removes the stale literal and prevents the same test from failing solely because a new development build number is assigned.


## R2 source verification results

- Python suite collected **562 tests** and was executed in four non-overlapping batches: **562 passed, 38 subtests passed**. A single-process run exceeded the preparation environment's time limit after 87%, so the complete set was verified by sharded execution instead.
- `node tools/run_node_contract_tests.cjs`: **21/21 contract suites passed**.
- `python tools/audit_localization.py --strict-ui`: **15 locales, 986 UI keys per locale, zero unused keys**.
- Project Hygiene audit: passed (102 unique verification reports).
- Worker IPC audit: passed (`asko.zero.worker v1`, 17 error codes, 5 lifecycle states).
- `python -m compileall -q python`: passed.
- `tsc --noEmit --strict --target ES2022 src/build_info.ts`: passed.

The R2-only source change centralizes the development build identifier in `src/build_info.ts`; the stale Build 103 expectation is no longer duplicated in the Python/Node tests. Cargo/MSVC, PowerShell 5.1 and Windows Tauri packaging remain target-PC checks.
