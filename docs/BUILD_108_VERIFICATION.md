# Development Build 108 — verification report

## Source-level checks
- Full Python suite: **572 passed, 38 subtests passed, 0 failed**. Includes process-cancellation race tests and image-batch progress mathematics.
- Node.js contract suite: **24/24 suites passed**. Includes taskbar resource and installer-shortcut Shell identity, process-tree cancellation and Media Studio generated/total progress.
- Strict UI localization audit: **15 locales, 987 UI keys each, 0 unused UI keys**, placeholder parity and no unlocalized visible JSX strings.
- Project hygiene audit: passed; 106 unique verification reports, 4 migrated Python runtime modules and 11 Tauri resources present.
- Worker protocol audit: passed (`askozero.worker v1`, 17 error codes, 5 lifecycle states).
- `python -m compileall -q python`: passed. `python tools/check_rust_delimiters.py`: 17 Rust files passed (structural check only).
- Source inspection: Windows Job Object assignment occurs before the Python Worker startup gate is released; failed assignment aborts task startup; cancellation waits for zero active Job Object processes after primary termination or taskkill fallback, and the task is not reported as cancelled if cleanup cannot be confirmed.

## Target-Windows acceptance still required
1. Extract the full source ZIP, run `BUILD_TEST.bat`, then run `BUILD_RELEASE.bat` only if the test gate succeeds.
2. Confirm installed resource exists at `<install-root>\resources\icons\ASKOZERO.ico` and opens as the ASKOZERO multi-resolution icon. Confirm the Start Menu/Desktop shortcuts use that ICO as their explicit icon and carry AppUserModelID `com.askozero.aihub`.
3. Confirm `[ASKOZERO][WINDOW_ICON] verified` and `[ASKOZERO][TASKBAR_IDENTITY] Window AppUserModelID and RelaunchIconResource set` lines in the active build's `logs\launcher.log`.
4. Check the taskbar, Alt+Tab and window title bar. If only a previous pinned shortcut remains generic, unpin that old shortcut, launch the new EXE directly, then pin it again.
5. Generate a batch of 2 and 7 images. The counter must read `Сгенерировано N из X`; percentage and bar must remain between 0% and 100% throughout.
6. Stop generation during model loading, during diffusion, and between images. Confirm the Python Worker and every associated `sd-cli.exe` process exit, the task reaches `cancelled`, and CPU/GPU usage from that PID no longer continues.
7. Close ASKOZERO unexpectedly during an active image task and confirm the Job Object's kill-on-close policy removes the Worker and its engine descendants.

Windows Rust/Cargo/MSVC compilation, NSIS installation and Explorer behavior are not verifiable in this non-Windows preparation environment. A source contract pass is not represented as a runtime proof.
