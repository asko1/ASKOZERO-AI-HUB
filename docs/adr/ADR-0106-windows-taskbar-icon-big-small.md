# ADR-0106: Set both native Windows window icon slots

- Status: Accepted
- Date: 2026-12-24

## Context

Build 103 applied `WebviewWindow::set_icon` and process AppUserModelID, but the taskbar still displayed a generic icon. Review of the exact Tauri/Wry runtime contract showed that Wry's Windows `set_window_icon` implementation sets `ICON_SMALL`; it does not guarantee that the window's `ICON_BIG` slot is populated. Windows distinguishes these slots: `WM_SETICON` with `ICON_BIG` sets the large icon used by Alt+Tab and taskbar/fallback presentation, while `ICON_SMALL` sets the title-bar icon.

## Decision

1. Keep the existing Tauri small-icon assignment as the portable baseline.
2. On Windows, obtain the actual HWND through `raw-window-handle`.
3. Load the app icon from the executable resource embedded by `tauri-build` under the `tauri-build` resource name.
4. Use `WM_SETICON` to set both `ICON_BIG` and `ICON_SMALL` with system/DPI-sized resources.
5. Use `WM_GETICON` to read both slots back and verify the returned handles match.
6. Apply the same procedure to the primary window and detached Live Workspace. Failures produce diagnostics, not a fatal startup error.
7. Keep process AppUserModelID `com.askozero.aihub`; it controls grouping/identity and is not treated as a substitute for window icon assignment.

## Consequences

The main and detached windows now explicitly provide both native icon sizes to Windows, instead of assuming that setting the title-bar icon also sets the large icon. No additional runtime assets, user-data migration, or settings schema changes are introduced. A previously pinned shortcut may still have a cached icon and should be unpinned/re-pinned after upgrading.

## Verification

Node source contracts verify HWND extraction, embedded resource name, `WM_SETICON` for both icon slots, `WM_GETICON` read-back verification, and both window call sites. Final HWND behaviour and taskbar rendering must still be confirmed in a Windows Release build.
