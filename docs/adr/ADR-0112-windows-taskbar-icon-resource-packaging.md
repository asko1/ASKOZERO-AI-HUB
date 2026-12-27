# ADR-0112: Package and register the branded Windows taskbar ICO

## Status
Accepted — implemented in Development Build 108; Windows Explorer verification pending.

## Context
Setting `WM_SETICON` only updates the native window's large and small icons. It does not fully define which icon Explorer should use for an application taskbar group or for a shortcut pinned from that group. A window with an explicit AppUserModelID but without an explicit relaunch icon can be represented by a stale shortcut or by the target executable's fallback icon.

## Decision
Tauri bundles `src-tauri/icons/icon.ico` as the executable icon and also copies it to the Tauri resource target `icons/ASKOZERO.ico`, installed directly below `$INSTDIR` on Windows. The native loader resolves that explicit runtime file from Tauri's Windows `resource_dir` (the executable directory), loads the requested large and small HICON sizes directly from the file, retains those handles for process lifetime and applies them to the top-level HWND before it is shown.

The process AppUserModelID remains `com.askozero.aihub`. For each taskbar root HWND, ASKOZERO uses `SHGetPropertyStoreForWindow` and `IPropertyStore` to set `PKEY_AppUserModel_RelaunchIconResource` to the packaged ICO path and then sets `PKEY_AppUserModel_ID` to the same explicit application identity. The order follows the Windows Shell property contract. The main and detached windows remain hidden until icon assignment is complete.

## Consequences
- The running window receives the actual branded icon through both Win32 window slots and Shell relaunch metadata.
- The pinned taskbar group is told exactly which packaged ICO to use; it no longer depends solely on the executable's default icon or an implicit shortcut lookup.
- Existing pinned shortcuts can retain cached metadata and may require a one-time unpin/re-pin after installation.
- Actual Explorer rendering still requires target-Windows verification.
