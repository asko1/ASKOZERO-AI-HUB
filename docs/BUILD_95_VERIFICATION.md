# Development Build 95 — verification report

## Scope

Build 95 implements the first in-app phase of the Live Workspace design: Full, Compact and Collapsed modes, compact telemetry values plus a 30/70 journal layout, draggable and resizable panel geometry, and persistence. It deliberately does not implement a detached native second window.

## Automated verification completed

- Python: **507 passed, 38 subtests passed**.
- Targeted Live Workspace/Monitoring/frontend regression tests: **25 passed** before the full suite.
- Node.js contract suites: **12/12 passed**.
- Strict localization audit: **15/15 locales**, **964 migrated UI keys**, zero unused keys and zero placeholder mismatches.
- Worker IPC audit: passed; the monitor command/event protocol remains unchanged.
- Project Hygiene audit: passed (unique verification reports, required Worker modules and Tauri resources present).
- Python compile checks: passed.
- TypeScript/TSX syntax transpilation: changed TSX/TS files produced zero syntax diagnostics.
- ZIP integrity: passed after packaging.

## Not verified in this preparation environment

- Full `tsc -b && vite build`: not run because `node_modules` (React/Vite/Tauri packages) are not installed in this preparation environment.
- `cargo test`, `cargo check`, MSVC/Tauri build and NSIS installer: not run here.
- Actual Windows pointer capture/drag/resize behavior, WebView2 layout, monitor Worker lifecycle, and chat-composer clearance: require target Windows acceptance.
- Native detached window / second-monitor display: intentionally not included in Build 95.

## Required Windows acceptance sequence

1. Run `BUILD_TEST.bat`; stop on any error.
2. Open the Live Workspace from the top bar and verify Compact mode opens by default.
3. Confirm four metric summaries appear; RAM shows percent plus used/total GB; sparklines are hidden.
4. Switch to Full and confirm graphs plus journal remain visible.
5. Drag the panel by its header and resize it from the lower-right corner. Confirm it remains inside the main application window and remembers its geometry after restart.
6. Switch to Collapsed and verify the panel disappears and resource monitoring stops unless the Monitoring page remains open.
7. Confirm chat input remains usable while Compact mode is shown, and verify there is still only one monitor Worker.
8. Run `BUILD_RELEASE.bat` only after all Build Test stages and UI checks succeed.
