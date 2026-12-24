# ASKOZERO AI Hub 0.9.9 Pre-Release — Build 106 Engineering Status

## Windows taskbar icon: lifecycle correction

Build 105 already loaded the intended Tauri `tauri-build` icon resource and assigned both native window icon slots. The Tauri 2.x build contract identifies `tauri-build` as the application icon resource name. The next correction therefore targets a different layer: prevent Windows Explorer from seeing the top-level window before its branded native icon is installed.

Build 106 configures the main window as initially hidden. During setup, ASKOZERO sets the Tauri icon, resolves and validates the root HWND, applies `ICON_BIG` and `ICON_SMALL` plus the window-class icon slots, verifies the handles, and only then calls `show()`. It performs a second assignment/read-back immediately after the window becomes visible and repeats on focus.

The detached Live Workspace follows the same hidden → set icon → verify → show → verify lifecycle. Runtime diagnostics now include the executable path, raw/root HWND, process ID, icon resource source, requested icon dimensions and HICON handles. The HWND's owning PID must match the current process.

The implementation deliberately does not fall back to `IDI_APPLICATION`; an absent branded resource remains a diagnostic error rather than silently accepting a generic icon.

## What this does and does not prove

Source-level tests can verify the intended order and Win32 API calls. They cannot prove that the Windows taskbar displays the branded image. This preparation environment has no Windows desktop, MSVC toolchain or Rust compiler, so no Windows Release build or Explorer acceptance test is claimed here. The fix is designed to eliminate the remaining startup-order race; it must still be confirmed on the user's Windows machine.

If the taskbar remains generic while logs show both pre-show and post-show native icon verification succeeded, the next investigation should inspect the exact installed/portable executable's embedded icon resource and the taskbar shortcut's target, icon location and AppUserModelID. Do not repeat the same `WM_SETICON` assignments without that evidence.

## Data safety

No model files, image/audio assets, LoRA adapters, checkpoints, datasets, workflows, chats, credentials, generated media, training environment or data-root paths are modified by this build.
