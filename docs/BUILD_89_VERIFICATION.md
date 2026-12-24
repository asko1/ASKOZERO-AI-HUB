# Development Build 89 — frontend TypeScript compile repair

## Reported Windows errors addressed

The Build 88 Windows Test output reported:

- `TS2448` / `TS2454`: `ui` was read in the resource-monitor effect before its block-scoped declaration.
- `TS2322`: the LoRA tools panel used `IconName` value `layers`, which was absent from the icon-name union and SVG path map.
- `TS2322`: the LoRA adapter clear button used unsupported icon name `x`; the project already defines `close`.

## Changes

- Moved `const ui = getAppUiCopy(config.language)` above the first effect that uses it. The effect continues to use `ui.monitorStartFailed`, preserving the shared localization catalog and its dependency.
- Added `layers` to the `IconName` union and its SVG icon path map.
- Changed the unsupported `x` icon usage to the existing `close` icon.
- Added `tests/test_build89_frontend_compile_regressions.py` to guard the declaration order, localization reference, icon union/path parity, and JSX icon names.
- Archived the Build 87/88 update instructions and published Build 89 as the active source package.
- Preserved the Build 88 pip 25.3 / pip-tools 7.5.2 lock-generator repair.

## Verification performed in this preparation environment

- Full Python test suite: **488 passed, 38 subtests passed**.
- Node.js contract suites: **11/11 passed**.
- Strict localization contracts: passed; all 15 locales and 950 migrated UI keys remain synchronized.
- Worker protocol and backend message contracts: passed.
- Project hygiene audit: run against the Build 89 tree; see the result in the build output / status record.
- TypeScript TSX syntax transpilation using globally available TypeScript 5.8.3: **0 syntax diagnostics**.
- Added frontend regression contracts: **2/2 passed**.

## Not verified here

- The full `npm run build` (`tsc -b && vite build`) was **not completed**. Installing the exact pinned npm dependencies timed out in this preparation environment; therefore a successful full TypeScript semantic type-check and Vite production build are not claimed.
- Windows PowerShell 5.1, Cargo/MSVC, PyInstaller Windows, Tauri packaging, NSIS and actual Windows runtime acceptance remain unverified here.

## Required Windows acceptance

1. Extract the full Build 89 source ZIP into `D:\askozero_ai_hub\ASKOZERO VOL 2`.
2. Run `BUILD_TEST.bat`. Confirm the frontend stage passes `tsc -b && vite build`.
3. Confirm the test app opens and the monitor tab and LoRA tools panel render without errors.
4. Close Build Test normally.
5. Only after every check succeeds, run `BUILD_RELEASE.bat`.
