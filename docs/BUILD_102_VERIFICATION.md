# Development Build 102 R1 — Verification Report

## R1 regression correction

- Updated `tests/test_build84_file_hygiene.py` to expect the current audited UI catalog of 986 keys (15 locales), rather than the stale Build 101 count of 983.
- Added an invariant that `migratedUiCatalog.keyCount` equals the length of `appReferences`, preventing the inventory count from drifting independently of its reference list.
- The user reported a complete target-PC Python run with 560 passed and 1 skipped; its sole failure was this stale expected count. The source correction is limited to the test contract; no runtime behavior or user data changes.
- R1 local targeted verification: `python -m pytest -q -p no:cacheprovider tests/test_build84_file_hygiene.py` — **7 passed**; Build 100/102 DXGI and localization contract files — **41 passed**.
- R1 Node contracts: **19/19 passed**. Strict localization audit: **15 locales, 986 UI keys per locale, 0 unused keys**. Worker IPC and Project Hygiene audits passed.
- A fresh full-suite run in the preparation container exceeded the 180-second execution limit at 51%; it is not claimed as a full pass. The user's preceding full Windows run already showed 560 passing tests and only the now-corrected stale count assertion failing.

## Passed in the preparation environment

- `node tools/run_node_contract_tests.cjs`: **19/19 contract suites passed**, including the new Build 102 DXGI/HRESULT/backend-help/About checks.
- `python -m pytest -q -p no:cacheprovider tests/test_build100_contracts.py tests/test_build102_dxgi_contracts.py`: **7 passed**.
- Image runtime/backend error regressions (`test_image_vram_fallback.py`, model resolution, diagnostics and backend errors): **31 passed**.
- `python -m pytest -q -p no:cacheprovider tests/test_localization_contracts.py`: **34 passed**.
- `python -m compileall -q python`: passed.
- `python tools/audit_worker_protocol.py`: passed; Worker IPC remains `asko.zero.worker v1`, 17 error codes and 5 lifecycle states.
- `python tools/audit_project_hygiene.py`: passed; 99 unique verification reports, 4 migrated Python runtime modules and 10 Tauri resources present.
- `python tools/audit_localization.py --strict-ui`: passed; 15/15 locales, 986 UI keys per locale, placeholder parity, zero unused keys, RTL locales ar/ur/arz and zero unlocalized visible JSX copy.
- ZIP archive integrity and SHA-256 are checked when the final archive is created.

## Incomplete / not run

- A wider mixed Python regression command containing several integration/runtime suites exceeded its 180-second execution limit after partial progress. The partial output is not counted as a pass and no full-suite pass is claimed.
- Global TypeScript compiler dependencies were not available in this preparation environment; full `tsc -b` and Vite production build were not run.
- Windows PowerShell 5.1 execution of the embedded C# DXGI COM source was not available here. The new flattened COM declarations and HRESULT/fallback behavior have source-contract coverage only.
- No Windows Cargo/MSVC, Tauri packaging, PyInstaller, NSIS, WebView2 or actual AMD RX 580 runtime validation was performed in this environment.

## Target-PC acceptance is required

Run `BUILD_TEST.bat` from the user's Windows project root. Only after a complete successful test sequence and a stable test-app launch should `BUILD_RELEASE.bat` be run. Inspect the new full DXGI diagnostic under Radeon RX 580. If both APIs fail, send the complete diagnostic with both HRESULTs; do not treat Unknown/Auto as a confirmed 4 GB or 8 GB capacity.
