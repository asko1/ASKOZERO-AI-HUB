# Development Build 91 — Monitoring / hardware inventory / FAQ polish

## Scope

Build 91 applies the requested UI refinement to ASKOZERO AI Hub 0.9.9 Pre-Release:
- move the Computer Hardware inventory card from Settings to Monitoring;
- explain why live GPU load and VRAM can remain unavailable even when Windows detects the adapter;
- prevent FAQ accordion cards in the same CSS grid row from appearing to expand together.

## Changes

### Monitoring and hardware inventory
- Moved the existing full hardware inventory panel (CPU, RAM, OS, video adapters, local drives, detected tools and inventory warnings) from Settings into Monitoring.
- Kept the existing one-shot `get_hardware_inventory` command and explicit Detect/Refresh action; no new background polling or always-on hardware scan was added.
- The GPU load card falls back to the detected adapter name from hardware inventory when live telemetry has no name. It does not substitute inventory data for a live utilization value.
- The VRAM card now reports the used amount on its own when a provider reports usage but cannot report total capacity; it only displays a used/total pair when both values are known.
- Added a fully localized explanatory note when Windows hardware inventory detects at least one GPU but live GPU/VRAM values are incomplete. It explains the distinct telemetry paths: `nvidia-smi`, `rocm-smi` and Windows GPU Performance Counters.
- Updated the FAQ Settings answer to direct users to Monitoring for hardware and live resource measurements.

### Why GPU and VRAM may show “Unavailable”
- `python/az_worker.py` uses NVIDIA Management Interface (`nvidia-smi`) for NVIDIA, ROCm SMI (`rocm-smi`) for supported AMD/ROCm setups, and Windows GPU Engine / Adapter Memory performance counters as a vendor-neutral fallback.
- These are telemetry providers, not the Windows hardware inventory query. Windows can list an AMD GPU even if the driver or Windows performance counter provider does not expose supported live readings.
- On AMD RX 580 systems running Windows, absence of `rocm-smi` is not surprising; the practical fallback is the Windows WDDM performance-counter path. If those counters are absent, inaccessible, or not populated by the installed driver, load/VRAM readings remain unavailable.
- The application deliberately does not convert an approximate WMI AdapterRAM value into live dedicated memory usage or invent a GPU load percentage.
- This source-level diagnosis cannot confirm the exact state of the user's Windows driver. The relocated inventory card will show the detected adapter independently so the next target-machine test can distinguish “GPU not detected” from “telemetry not available.”

### FAQ accordion
- Added `align-items: start`, `align-self: start` and `grid-auto-rows: min-content` so grid siblings do not stretch to the height of the expanded card beside them.
- Added a short independent answer reveal animation and `prefers-reduced-motion` handling.
- Retained separate native `<details>` elements, so each FAQ item keeps independent open/close state.

### Localization
- Added `monitorGpuTelemetryHelp` and `monitorVramUsedOnly` in all 15 application languages.
- Updated `faqSettingsAnswer` in all 15 languages to reflect the new location of hardware inventory.
- Updated the localization inventory to 952 migrated UI keys.

## Automated verification in preparation environment
- Python: **495 passed, 38 subtests passed**.
- Focused Monitoring/FAQ regressions: **9 passed**.
- Node.js contract suites: **11/11 passed**.
- Strict localization audit: **15/15 locales**, 952 migrated UI keys, zero unused UI keys.
- Project Hygiene audit: passed; 89 unique verification reports and 9 Tauri resources.
- Worker IPC audit: passed.
- JSX literal-copy audit and locale quality audit: passed.

## Not verified here
- Full `npm run build` / `tsc -b && vite build` (npm project dependencies are not installed in this preparation environment).
- Windows `cargo test` / `cargo check`, PowerShell scripts, PyInstaller, Tauri packaging, NSIS, and real Windows UI acceptance.
- Actual GPU telemetry on the user's Windows AMD RX 580. The source-level UI now distinguishes adapter discovery from live telemetry, but the availability of Windows WDDM counters must be checked on the target PC.
