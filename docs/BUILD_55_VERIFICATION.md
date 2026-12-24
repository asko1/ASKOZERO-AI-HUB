# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 55 verification

## Recovery strategy

Build 55 is deliberately rebased on the full Development Build 48 source tree. Build 48 is the last available source revision before the reported Build 49 startup failure. The archive history does not prove that Build 48 was independently run successfully on the user's target PC; it is the last pre-regression baseline available for a controlled comparison.

## Comparative findings (source-level)

### Build 48 → Build 49

The first runtime deltas appeared in `src/App.tsx`, `src-tauri/src/lib.rs`, `src-tauri/src/state.rs` and `src/backend_errors.ts`; `src/styles.css` changed the Model Hub form. Build 49 added critical-action breadcrumbs and native-command error recording, telemetry retry/backoff, Windows-native CPU/RAM fallback plus optional worker probing, telemetry worker synchronization/cooldown and the compact Model Hub UI. The release builder and `tauri.conf.json` were unchanged in this first transition. These changes are plausible regression candidates but the available Windows trace does not identify a specific Build 49 call stack.

### Build 49 → Build 54

Builds 50–54 accumulated additional runtime startup machinery: early startup/panic diagnostics, global frontend error listeners, React ErrorBoundary, dynamic `React.lazy` App import behind `get_startup_mode`, startup-stage IPC, safe/UI-only launch modes, stricter localStorage chat normalization, and a call to `traceStartupStage()` from `loadChatStore()`. Because `loadChatStore` is used as a `useState` lazy initializer, that later call invokes Tauri IPC during React render. This violates React's purity expectations and is removed from the recovery baseline. It is a concrete architectural defect, but not proven as the original cause of `0xC00000FD`; the first reported crash predates this later code.

Build 54's refactor also deferred activity-journal loading and moved QA polling to the About section. The user's traces show `get_app_state` and chat-history IPC resolving, while the latest Build 54 log provided in the conversation was a normal-start trace, not a successful UI-only test. The earlier UI-only BAT invocation failed in CMD due to quoting/encoding, so it did not provide evidence about a full React tree with native integrations bypassed.

## Byte-level restoration check

The following startup-critical files in Build 55 are byte-identical to the extracted Build 48 source tree:

- `src/main.tsx`
- `src/App.tsx`
- `src-tauri/src/lib.rs`
- `src-tauri/src/state.rs`
- `src-tauri/src/tasks.rs`
- `src-tauri/src/qa_core.rs`
- `src/styles.css`
- `src/ui_localization.ts`
- `src/backend_errors.ts`
- `python/az_worker.py`

In particular, Build 48 and Build 49 `src/main.tsx` were identical. The async startup-mode IPC, `React.lazy` bootstrap and `record_startup_stage` path arrived later, not in the first Build 49 transition. Similarly, the call from `loadChatStore()` to `traceStartupStage()` is a later Build 52–54 addition, not a Build 49 change. These later changes are architectural risks to remove, but cannot alone explain the first Build 49 report.

The only runtime bundle change in Build 55 is the addition of the external BAT diagnostic launcher to the Tauri resource map. It does not execute during application startup. `tools/build_release.ps1` changes only copy/publish the helper beside the EXE and include it in the Portable archive.

## Build 55 source decisions

- Restore Build 48 `src/main.tsx`: direct static App import and normal React root render; no startup-mode IPC, lazy App import, Suspense bootstrap or frontend startup-stage IPC.
- Restore Build 48 `src/App.tsx`, including the original `loadChatStore` and startup effects; no `traceStartupStage` call from render and no UI-only props/branches.
- Restore Build 48 `src-tauri/src/lib.rs` and `state.rs` startup/command behavior.
- Restore Build 48 `src-tauri/tauri.conf.json` application resource/runtime manifest, adding only the external diagnostic launcher as a resource.
- Keep the Build 48 feature set and modules intact. Later runtime improvements from Builds 49–54 are intentionally held out so the baseline test is diagnostically meaningful. They can be reintroduced one at a time after the baseline launch is confirmed.
- Add an ASCII-only external BAT launcher to capture process stderr and exit code. This helper runs outside the ASKOZERO process and does not change React/Tauri startup. The release script includes it beside the EXE and in Portable packaging; the Tauri resource manifest includes it for installed builds.
- Add regression tests to prevent reintroduction of React-render IPC and asynchronous startup-mode bootstrap.

## Verification performed in this preparation environment

| Check | Result |
|---|---:|
| Main Python suite | **311 passed, 38 subtests passed** |
| Compatibility suite | **15/15 passed** |
| Node.js contract suites | **9/9 passed** |
| Strict localization | **15 locales × 819 UI keys; 0 unused UI keys** |
| Python compileall | **Passed** |
| TS/TSX syntax transpilation | **14 files, 0 syntax diagnostics** |
| CSS parser | **1,727 qualified rules, 52 at-rules, 5,346 declarations, 0 parse errors** |
| Rust delimiter scan | **11 files passed** (structural check only) |
| Project hygiene/resource audit | **45 unique reports, 3 compatibility paths, 7/7 Tauri resources** |
| Build 55 recovery contracts | **6 passed** (included in main Python suite) |
| ZIP CRC / duplicate-path audit | **Checked after packaging** |

The checks above are source-level checks. They do not execute the Rust/Tauri Windows application.

## Not verified here

- `cargo check`, `cargo test`, Windows linking and Tauri compilation.
- Full semantic `tsc -b` / Vite production build where pinned npm dependencies are not installed.
- Windows PowerShell execution of `BUILD_RELEASE.bat`, PyInstaller, NSIS/Portable packaging and real Windows/WebView2 startup.
- The exact native stack trace for the user's `0xC00000FD` failure.

Build 55 must not be described as a confirmed crash fix until the newly compiled Windows executable is launched and remains stable on the target PC. If this baseline launches successfully, the next iteration should reintroduce only one independent runtime delta at a time (starting with the Build 49 Model Hub CSS/layout update, then telemetry reliability), with a Windows smoke test after each change.
