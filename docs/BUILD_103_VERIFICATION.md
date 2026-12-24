# Development Build 103 — Verification Report

## Scope

Build 103 corrects the Windows taskbar identity and native window icon handoff. The source change is based on the user's tested Build 102 R1 tree.

## Changes under test

- `SetCurrentProcessExplicitAppUserModelID` is called before Tauri creates or presents UI, using the exact `com.askozero.aihub` identifier from `src-tauri/tauri.conf.json`.
- Tauri's embedded default window icon is explicitly applied to the configured `main` window during setup.
- Detached `live-workspace` construction supplies the same embedded icon through `WebviewWindowBuilder::icon`.
- `src-tauri/icons/icon.ico` contains 16, 24, 32, 48, 64, 128 and 256px representations derived from the existing 256px brand artwork.
- The icon contract test validates the AppUserModelID/config match, both window paths, and ICO structure.

## Verification completed in preparation environment

- `node tools/test_windows_taskbar_icon.cjs`: passed.
- `node tools/run_node_contract_tests.cjs`: **20/20 contract suites passed**, including the taskbar/window-icon contract.
- Focused Python regression set (`test_release_layout`, Build 102 DXGI, Build 84 file hygiene and Build 89 frontend compile): **46 passed**.
- Strict localization audit: **15 locales, 986 UI keys per locale, zero unused keys**.
- Project Hygiene audit: passed (100 unique verification reports, 4 migrated Python runtime modules and 10 Tauri resources).
- Worker IPC audit: passed (`asko.zero.worker v1`, 17 error codes and 5 lifecycle states).
- Python `compileall`: passed.
- TypeScript syntax transpilation for `App.tsx`, `ui_localization.ts`, `compute_backends.ts` and `types.ts`: zero diagnostics.
- ICO image directory: seven required sizes present; image offsets and byte lengths validated.
- Archive integrity: ZIP CRC and duplicate-path inspection are required before delivery.

## Not verified here

- Windows Shell taskbar rendering and pinned-shortcut behavior.
- Rust/MSVC compilation and Tauri Windows packaging.
- NSIS installer and Start Menu shortcut icon after installation.

## Target-PC acceptance

1. Run `BUILD_TEST.bat`, then `BUILD_RELEASE.bat` only if all checks pass.
2. Launch the new `ASKOZERO.exe` from the project root. Confirm the branded AZ icon appears in the title bar, Alt+Tab and taskbar.
3. Open and detach Live Workspace; confirm it carries the same icon and groups with the main application.
4. If a previously pinned taskbar shortcut still shows an old icon, unpin the old shortcut, launch the new executable, and pin the newly running ASKOZERO taskbar button.
5. Verify the About page reports product version 0.9.9 and Development Build 103.
