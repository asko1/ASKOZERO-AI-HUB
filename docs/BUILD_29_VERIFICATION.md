# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 29 verification

## Scope

Build 29 is a focused diagnostics/localization milestone based on the Build 28 source. It corrects a user-visible raw-error leak in system monitoring and makes backend error categorization consistent across TypeScript, Rust and Python.

## Changes

- Localized system-monitoring exceptions before they reach CPU/GPU/RAM tooltips, status labels and accessibility text.
- Added `rate_limited` as a dedicated error code in all 15 locales; HTTP 429 and quota failures are no longer described as memory exhaustion.
- Aligned missing Python dependency classification, including the Russian missing-component message, across the three runtime layers.
- Extended `tools/audit_backend_localization.cjs` to assert parity for all 15 stable backend error codes as well as 37 worker-message keys.
- Updated regression tests, localization status and generated inventory.

## Checks

- `python -m pytest -q tests/`: **220 passed; 30 subtests passed**.
- `python -m pytest -q tests/test_worker.py`: **37 passed; 15 subtests passed**.
- All 9 `tools/test_*.cjs` suites: **passed**.
- `node tools/audit_backend_localization.cjs`: **passed — 37 worker keys and 15 error codes synchronized across TypeScript, Rust and Python**.
- `python tools/audit_localization.py --strict-ui --write-inventory`: **passed — 15 locales, 816 UI keys per locale, 15 backend error codes per locale, zero unused UI keys**.
- `python tools/check_rust_delimiters.py`: **passed — 11 Rust files**. This does not replace compilation.

## Limitations

Cargo/Rustc, Vite production build, Windows Tauri linking, PyInstaller, NSIS, Windows installation/upgrade, RTL visual acceptance and real GPU/voice/media workflows were not executed in this environment. See `docs/LOCALIZATION_BUILD_29_STATUS.md` for the detailed remaining release gates and source-inventory caveats.
