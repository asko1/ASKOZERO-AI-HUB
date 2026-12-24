# Development Build 93 — VRAM sparkline parity

## Scope

Build 93 is a focused visual/telemetry presentation correction on top of the user's successfully launched Build 92. No resource collection or driver probing behavior is changed.

## Changes

- Replaced the VRAM chart's `unknown capacity => 0%` fallback.
- If every VRAM sample has a positive, finite total capacity, plot the true used/total percentage with the same 0–100 to SVG Y-coordinate mapping as the other metric charts.
- If capacity is unknown for any sample, auto-scale actual used-MB readings over the visible history window, with small padding so the line does not touch the edges. This is explicitly a relative history shape, not an asserted VRAM utilization percentage.
- When all available readings are constant, keep a centered flat line (y=14), not a false zero baseline.
- Apply `margin-top: auto` to the shared `.monitor-sparkline` slot, aligning all four graphs along the bottom of their equal-height Monitoring cards despite the additional VRAM detail/source rows.
- Added an executable Node.js contract suite that runs the actual helper body after stripping its TypeScript-only annotations and verifies unknown capacity, known capacity, stable readings and common alignment.

## Verification completed

- `tests/test_monitoring_and_release_regressions.py`: **11 passed**.
- `tests/test_monitoring_and_release_regressions.py` plus `tests/test_ux_refinement_contracts.py`: **22 passed**.
- Node.js contract suites: **12/12 passed**, including direct execution of the VRAM graph helper.
- Strict localization audit: **15/15 locales**, 952 UI keys; no unused migrated UI keys. The full localization audit report is in `docs/BUILD_93_LOCALIZATION_AUDIT.txt`.
- Worker IPC audit: passed.
- Project Hygiene audit: passed; **90 unique verification reports** and 9 Tauri resources.
- Full `pytest -q` was attempted but exceeded the available command time limit after partial progress; a full-suite pass is not claimed.

## Not verified here

- Full `tsc -b && vite build`: blocked by missing project `node_modules` in this preparation environment. The global TypeScript compiler reports missing React/Tauri modules, not a complete project typecheck.
- Windows `BUILD_TEST.bat`, Rust/MSVC, PowerShell/CIM, PyInstaller, Tauri/NSIS and actual RX 580 telemetry were not run here. The user confirmed Build 92 Release started successfully; Build 93 still needs Build Test and Release acceptance on the target PC.
