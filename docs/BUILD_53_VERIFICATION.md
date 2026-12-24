# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 53 verification

## Evidence from the Build 52 Windows startup log

The full frontend reached `frontend_app_import_complete`, `app_state_request_resolved`, `frontend_history_empty_no_migration`, and `qa_get_status_result_ready`. The launcher then reported `-1073741571` (`0xC00000FD`, `STATUS_STACK_OVERFLOW`). The frontend checkpoint `frontend_qa_request_resolved` was absent. This narrows the next investigation to the QA command response/IPC handoff or another operation running concurrently at that point. It does not prove that QA itself is the root cause.

## Changes

- Deferred automatic `qa_get_status` polling until `section === "about"`, the only section that renders `qaStatus`.
- Retained the native QA command, QA status rendering, and 30-second polling while About remains visible.
- Added `frontend_qa_panel_visible` immediately before the request and `frontend_qa_response_received` immediately after the Tauri invoke resolves.
- Added a bounded native `serde_json` preflight with separate `qa_get_status_serde_preflight_begin/complete` markers before Tauri returns the QA report, so the next run can distinguish report serialization from IPC delivery.
- The startup path no longer invokes QA merely because app state and chat history finished loading.
- No application modules, user settings, chat history, profiles, models, datasets, or checkpoints were deleted or migrated by this change.

## Automated verification completed in this preparation environment

| Check | Result |
|---|---:|
| Main Python suite | **328 passed, 38 subtests passed** |
| Compatibility suite | **15 passed** |
| Node.js contract scripts | **All `tools/test_*.cjs` passed** |
| Backend localization parity | **37 worker keys + 16 error codes synchronized** |
| Strict localization | **15 locales × 821 UI keys; 0 unused keys** |
| Python compileall | **Passed** |
| TypeScript/TSX syntax transpilation | **14 files, 0 syntax diagnostics** |
| CSS syntax parse | **1 CSS file, 1,400 rules, 52 at-rules, 4,922 declarations, 0 errors** |
| Rust delimiter scan | **11 files passed; structural check only** |
| Project hygiene/resource audit | **43 build reports, 3 compatibility paths, 9/9 Tauri resources** |
| Full source ZIP | **187 files; no generated Python caches** |
| ZIP integrity | **Source and update archives passed CRC and duplicate-path checks** |

## Target-Windows test

1. Build the Windows application from this source checkout.
2. Start the normal app with `START_ASKOZERO_WITH_DIAGNOSTICS.bat`.
3. Keep the main window open for at least 60 seconds.
4. Open the About section to deliberately trigger QA polling.
5. If the app exits after `qa_get_status_serde_preflight_complete` but before `frontend_qa_response_received`, investigate Tauri IPC response serialization/delivery. If it fails before `qa_get_status_serde_preflight_complete`, investigate report serialization. If it remains open, QA polling was implicated but the actual root cause still needs a focused fix. If it exits before `frontend_qa_panel_visible`, examine other startup effects and concurrent native commands.

## Verification boundaries

This package is source-only. `cargo` and `rustc` are not installed in the preparation environment; `node_modules` and the pinned npm dependencies are also absent. Therefore Rust compilation/unit tests, Tauri linking, semantic TypeScript project build, Vite production build, WebView2 integration, and Windows execution were **not** run. Build 53 isolates the QA request from startup and adds serialization checkpoints; it does **not** certify that the original stack overflow is fixed.
