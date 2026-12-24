# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 68 verification

## Scope

Build 68 is a full source package correcting a stale test file left behind by earlier Build 67 overlay patches. It does not change application runtime behavior.

## Root cause

The user's merged working directory still contained `tests/test_build67_chat_composer_server_ui_patch.py` from the first Build 67 overlay. That test asserted a hard-coded `.composer-box { background: #111d1d; }` rule and obsolete inner-textarea focus rules. The consolidated Build 67 source intentionally uses `background: var(--surface-base)` on the outer `.composer-box`, while preserving the separate sticky `.composer-wrap` fade. The old test file was absent from the consolidated archive, so extracting the archive over an existing directory did not replace it.

## Correction

- Included the exact stale test path in this full source archive with assertions matching the consolidated composer CSS contract.
- Retained the two external-server regression checks from the old test: external status remains clearly labeled, the managed Stop control is not offered for external processes, and the backend does not terminate external processes.
- Kept the current composer styling unchanged: `.composer-box` uses `var(--surface-base)`; its border and dimensions remain; `.composer-wrap` fade remains separate; toolbar and controls are untouched.
- No new BAT or PowerShell patch-application files were added.

## Verification in this environment

- Full Python suite: **348 passed, 38 subtests passed**.
- Node.js contract suites: **10/10 passed**.
- Strict localization audit: **passed**, 15 locales × 836 UI keys; 0 unused UI keys; 16 backend error codes and 37 worker keys remain synchronized across 15 locales.
- Rust delimiter check: **passed** for 11 source files (this is not a substitute for compilation).
- Project hygiene audit: **passed**, 57 unique verification reports, 2 migrated Python runtime modules and 7 Tauri resources present.
- Python compileall: **passed**.

## Not verified here

This environment has no `cargo`/`rustc` and no installed project `node_modules`. Therefore Cargo/Tauri compilation, `npm run build`, Windows WebView visual acceptance, model execution, and release packaging were not run here. The target Windows `BUILD_TEST.bat` remains the required acceptance gate.

## Status

The stale Python test failure reported from Build 67 is corrected in this source package. Do not claim Windows build or release readiness until `BUILD_TEST.bat` passes on the target machine.
