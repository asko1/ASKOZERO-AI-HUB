# Development Build 108 — engineering status

## Implemented

### Windows taskbar identity and branded icon
- The multi-resolution `src-tauri/icons/icon.ico` is included both as the executable bundle icon and as the explicit runtime resource `resources/icons/ASKOZERO.ico`.
- `windows_shell.rs` resolves the packaged file from `window.path().resource_dir()/icons/ASKOZERO.ico` and loads large and small HICON handles directly with `LoadImageW(..., LR_LOADFROMFILE)`. It no longer guesses PE resource IDs as its primary path.
- The handles are retained for process lifetime and assigned to `ICON_BIG`, `ICON_SMALL`, `HICON` and `HICONSM` on the actual root taskbar HWND. Both handles are read back and verified.
- In addition to the process AppUserModelID, the root HWND receives explicit `PKEY_AppUserModel_RelaunchIconResource` and `PKEY_AppUserModel_ID` through `SHGetPropertyStoreForWindow` / `IPropertyStore`. The relaunch icon path points to the exact packaged ICO. This is the Windows Shell contract needed for taskbar grouping, not merely a window-title icon.
- A Tauri NSIS `NSIS_HOOK_POSTINSTALL` now rewrites only the already-created Start Menu/Desktop shortcuts (does not create an unsolicited Desktop shortcut), setting their icon location to `$INSTDIR\resources\icons\ASKOZERO.ico` and reapplying `com.askozero.aihub` through Tauri’s `SetLnkAppUserModelId` macro. This addresses shortcut-originated icon selection separately from per-window shell properties.
- The main and detached windows remain hidden until the icon is assigned. Stale pre-existing pinned shortcuts may still require one unpin/re-pin after the new installer is installed.

### Guaranteed image-engine cancellation
- The Python Worker starts behind an explicit stdin start gate. Rust first assigns it to a Windows Job Object, then releases the gate; Python cannot reach the image handler or spawn `sd-cli.exe` before assignment.
- Windows startup fails closed if a Job Object cannot be created or assigned. The app does not silently start an unmanaged native image engine.
- The Job Object uses `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. Stop calls `TerminateJobObject` and waits for `QueryInformationJobObject` to report zero active processes before finalizing the task. If the operation fails or times out, `taskkill /PID <worker> /T /F` is used as a fallback, followed by another Job Object zero-process check and one final termination attempt. ASKOZERO only marks the task `cancelled` when process-tree cleanup has been confirmed; otherwise it emits a cleanup error.
- The Python image adapter adds a second safety layer: if cancellation is already set, it does not spawn `sd-cli.exe`; if cancellation races with `CreateProcess`, it terminates the new child tree using `taskkill /T /F` and then confirms the direct process exit.
- The job handle remains owned by the task control and monitor until finalization. Closing the final handle also terminates remaining processes on application shutdown.

### Media Studio multi-image progress
- The count label is `Generated N of X` (localized across all 15 UI locales), where N is the number of successfully written image files and X is captured from the submitted request.
- The percentage and bar width are derived from normalized Worker batch progress, not `N * 100`; both are finite and clamped to 0–100%.
- Worker reports completed attempts, successful outputs and requested total independently. Failed images therefore advance work progress without inflating the successful-output count.
- The current Media Studio image-count range 1–20 is preserved.

## Validation boundary
The source package is checked with Python and Node contract tests, strict localization audit, Worker protocol audit and source hygiene checks. This environment does not provide the Windows Rust/Cargo/MSVC toolchain or an interactive Windows Explorer session. Therefore no claim is made that the Windows installer has been compiled or that the actual taskbar icon and native process termination have been confirmed on the target PC. Those remain explicit Windows acceptance checks in `docs/BUILD_108_VERIFICATION.md`.
