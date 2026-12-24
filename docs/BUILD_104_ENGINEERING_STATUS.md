# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 104 Engineering Status

## Root cause

Build 103 applied `WebviewWindow::set_icon` and the process AppUserModelID, but the taskbar still showed a generic icon. The exact Tauri/Wry runtime path on Windows maps `set_icon` to `set_window_icon`, which sets `ICON_SMALL`. Windows keeps separate `ICON_BIG` and `ICON_SMALL` slots; the previous source did not set and verify the large icon slot on the HWND.

## Implementation

- Added a Windows-only direct dependency on `raw-window-handle` 0.6.2 to obtain the real HWND from `tauri::WebviewWindow`.
- `windows_shell::apply_taskbar_window_icons` loads the executable-embedded `tauri-build` icon group via `LoadImageW` at the system large/small icon metrics.
- It applies `WM_SETICON` to both `ICON_BIG` and `ICON_SMALL`, then queries both via `WM_GETICON` and confirms that the actual handles match.
- The primary window and detached Live Workspace both use the same procedure. Failure remains non-fatal and produces a diagnostic message.
- Existing AppUserModelID, EXE resource embedding, ICO sizes, compute backends, DXGI, GPU budget and user configuration are unchanged.

## Verification boundary

Node contracts check the embedded resource name, HWND extraction dependency, both WM_SETICON slots, WM_GETICON read-back and both window call sites. The preparation environment does not have Rust/Cargo/MSVC or a Windows desktop session, so no native Windows compile/runtime claim is made. Final taskbar display must be verified by the target PC's BUILD_TEST.bat and BUILD_RELEASE.bat. A previously pinned .lnk can retain an icon cache; unpin/re-pin the newly built app if needed.


## Development Build 104 R2 — build identifier source of truth

The About page now consumes `APP_DEVELOPMENT_BUILD` from `src/build_info.ts`. The Python and Node contracts verify that single source and its use in App.tsx, rather than duplicating a hard-coded previous build number. No runtime media/backend behavior or user-data schema changes are intended.


## R2 verification

All 562 collected Python tests passed when executed in four non-overlapping batches; 38 subtests passed. The one-process run timed out at 87% in the preparation environment, so batch results are the basis for the complete test claim. All 21 Node contract suites, strict localization, Worker IPC and Project Hygiene audits passed. Target Windows Cargo/MSVC and Tauri release verification remain necessary.
