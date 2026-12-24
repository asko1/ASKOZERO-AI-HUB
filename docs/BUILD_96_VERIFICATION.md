# Development Build 96 — verification report

## Scope

Build 96 completes the second Live Workspace phase: the in-app panel remains a non-layout overlay, compact mode enforces a readable minimum size, and the workspace can detach into a native resizable Tauri window. The detached view consumes the existing application metrics and training-log events; it does not start another monitor Worker.

## Implemented

- Opening the in-app Live Workspace no longer modifies content-area padding or grid dimensions. Chat and its composer keep their original layout.
- Full, Compact and Collapsed modes remain user-controlled. Compact mode has a 560 px minimum width and 210 px minimum height (within the responsive host constraints), keeps all four key values visible, shows RAM as percentage plus used/total GB, hides sparklines and gives the log the lower 70% of the content area.
- The top bar exposes a separate return action while the workspace is detached. Reattaching restores the chosen Full/Compact mode.
- The detached native window is created with Tauri `WebviewWindowBuilder` on a blocking worker, has native decorations, can be moved/resized by Windows, and has a 560 x 220 logical-pixel minimum inner size.
- The detached frontend subscribes to `az:system-metrics` and `az:live-workspace-training-state`. The main window remains the sole owner of system monitor startup; no worker-start command exists in the detached view.
- Detached window position/size are persisted in physical desktop coordinates. Saved bounds are restored only if they intersect a currently connected monitor; otherwise the native window keeps its centered initial position so it cannot reopen off-screen after a monitor is removed.
- The detached training snapshot now includes the selected UI language so the independent WebView can display the same locale even when local-storage notifications are unavailable.
- The Tauri window-destroy event is registered on the created `WebviewWindow`, not on its builder. The separate-window command remains asynchronous and uses `spawn_blocking` to avoid WebView2 UI-thread deadlocks.

## Automated verification completed in the preparation environment

- Python: 511 passed, 38 subtests passed (full `pytest` run after the Build 96 metadata files were added).
- Node.js contract suites: 13/13 passed, including Live Workspace overlay, native detach/reattach, shared stream, no-second-worker, and geometry persistence contracts.
- Strict localization: 15/15 locales, 967 UI message keys, zero unused keys and zero placeholder mismatches.
- Worker IPC audit: passed; the monitor protocol and event envelope remain unchanged.
- Project Hygiene audit: passed; Build 96 is the current update/verification document set.
- Python compile checks: passed.
- TypeScript/TSX syntax transpilation: changed TSX/TS files checked for syntax diagnostics. This is not a full semantic `tsc -b` check.
- Rust source delimiter/structure checks: passed. This is not a `cargo test` or `cargo check` build.
- ZIP integrity and archive path audit: passed after packaging.

## Not verified here

- Full `npm run build` (`tsc -b && vite build`): not completed because project npm dependencies are not installed in this preparation environment and registry resolution did not complete.
- `cargo test`, `cargo check`, MSVC/Tauri packaging, WebView2 behavior and NSIS installer: not run; this environment has no Rust/Cargo/MSVC toolchain.
- Actual Windows multi-monitor placement, mixed-DPI movement, monitor removal/reconnect, and close/reattach lifecycle: require acceptance on the target Windows PC.
- Actual concurrent training + detached monitoring runtime was not executed in this preparation environment.

## Required Windows acceptance sequence

1. Run `BUILD_TEST.bat`; stop on any error.
2. Open Live Workspace from Chat. Confirm the chat column, message area and composer do not move or shrink.
3. Confirm Compact mode shows CPU, RAM, GPU and VRAM values without charts; RAM must show percent plus used/total GB. Check the log remains readable at the minimum allowed compact size.
4. Drag and resize the in-app panel and restart the app to confirm saved geometry.
5. Detach the workspace. Move it to the second display, resize it, close it, and detach again. Confirm the native position and size restore.
6. With a second display connected, remove/disconnect it after placing the workspace there. Reopen the workspace and confirm it is visible on an available monitor.
7. Verify Full/Compact switching, return from the detached window, and the return button in the main top bar.
8. During a real training run, confirm the detached window receives the same log updates and resource metrics without starting a second monitor Worker.
9. Confirm Collapsed/closed monitoring stops sampling unless the Monitoring page is still open.
10. Only after Build Test and all interactive acceptance items pass, run `BUILD_RELEASE.bat`.
