# Development Build 92 — GPU Performance Counters / VRAM card stability

## Scope

Build 92 addresses the Monitoring VRAM card layout when the selected telemetry source is `Windows GPU Performance Counters`, and hardens the Windows WDDM counter query against temporary CIM/provider failures.

## Changes

### VRAM tile layout
- The large metric value now contains only a compact numeric value (`x.x GB`) when used VRAM is known but total capacity is unknown.
- The existing localized explanation (`used · total unavailable`) is displayed below the meter as secondary detail, rather than in the large metric heading.
- Long provider identifiers are normalized for display: `Windows GPU Performance Counters` appears as `Windows GPU`; the full technical provider remains available as the element tooltip.
- Added width constraints, ellipsis and safe wrapping for the provider label so a technical source string cannot expand or break the metric card.

### Windows GPU Performance Counters
- Engine and Adapter Memory CIM queries now have separate error boundaries. Failure of one provider no longer aborts the other query.
- PowerShell uses terminating errors inside those boundaries and emits a single compact JSON result with optional counter warnings.
- Device-name correlation through PnP is best-effort and isolated from telemetry reads.
- The Python caller uses a bounded 8-second timeout, non-interactive stdin and hidden-console flags where supported.
- The JSON reader tolerates a diagnostic line before the final complete JSON object, but does not scrape numeric values from arbitrary text.
- Missing counters remain unavailable; no utilization, VRAM capacity or usage values are fabricated.

## Regression coverage
- Added test coverage for separate CIM failure boundaries, PowerShell diagnostic output before JSON, bounded/no-stdin subprocess invocation, and compact VRAM card/source presentation.
- Focused Monitoring/Worker tests: **50 passed, 23 subtests passed**.

## Automated verification in preparation environment
- Full Python test suite: **498 passed, 38 subtests passed**.
- Node.js contract suites: **11/11 passed**.
- Strict localization audit: **15/15 locales**, 952 UI keys per locale, zero unused keys.
- Worker IPC audit: passed.
- Project Hygiene audit: passed; 89 unique verification reports and 9 Tauri resources present.

## Not verified here
- Full `tsc -b && vite build`: project `node_modules` are not installed in this preparation environment.
- Windows PowerShell execution of the WDDM counter query, Windows GPU telemetry on the target AMD RX 580, Cargo/MSVC, PyInstaller, Tauri packaging and NSIS were not run here.
- Target-PC confirmation remains required through `BUILD_TEST.bat`. A successful source-level test does not certify the local driver or WDDM counter provider.
