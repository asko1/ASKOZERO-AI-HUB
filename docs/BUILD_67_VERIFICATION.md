# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 67 verification

## Scope

Full-source update based on Build 66. It integrates only corrections supported by the current audit; it is not a prebuilt executable.

## Changes

1. `src/styles.css`: the final `.composer-box` rule now uses `var(--surface-base)`. This removes the contrasting filled rectangle around Chat input while preserving the panel border, focus styling, dimensions, toolbar controls, context meter and the separate `.composer-wrap` fade. The previous overlay patch's broad transparent override is not included.
2. `src-tauri/src/lib.rs`: removed the unused `command_error_with_detail` import. The panic boundary still calls `error::command_error_with_detail(...)`.
3. Added a narrow regression test for the intended final composer surface and preservation of wrapper/control rules.
4. Updated the localization status note and current changelog entry; historical build reports remain historical.

## Checks

The Build 66 baseline audit completed with 345 Python tests passed and 38 subtests passed; 10/10 Node contract suites; strict localization audit passed (15 locales × 836 UI keys; 0 unused UI keys); backend localization parity passed (16 error codes and 37 worker keys × 15 locales); Python compileall passed; project hygiene audit passed.

The Build 67 focused composer regression test was added. This environment does not contain `cargo`/`rustc` or installed `node_modules`, so Rust compilation and a fresh Vite production build were not rerun here. The user's Windows Build 66 log independently confirms that Vite built and Tauri dev executable launched before this source update.

## Known limitations retained from audit

- Dependency lock files are still absent; exact reproducibility across dates/machines is not yet solved.
- `App.tsx`, `src-tauri/src/lib.rs`, `src-tauri/src/tasks.rs` and `styles.css` remain large; broad refactoring is intentionally not mixed into this low-risk update.
- UI rendering, visual RTL acceptance and real model/voice/media/training flows still require Windows/WebView testing.
- Vite may still report a large chunk; page-level dynamic loading has not been introduced.

## Status

Source changes and available static/Python checks are prepared. Do not claim Windows Rust build, NSIS packaging, installation/upgrade, or visual runtime verification until `BUILD_TEST.bat` and the relevant acceptance checks pass on the target PC.
