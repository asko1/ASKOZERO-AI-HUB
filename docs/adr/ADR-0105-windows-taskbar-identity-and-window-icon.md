# ADR-0105: Windows taskbar identity and explicit Tauri window icon

- Status: Accepted
- Date: 2026-12-24

## Context

The user reported that the application appeared in the Windows taskbar with a generic/unknown-app icon even though `tauri.conf.json` listed ASKOZERO PNG/ICO assets. The release builder copies the Tauri-built `askozero-ai-hub.exe` to `ASKOZERO.exe`, preserving the compiled executable resource. However, the Rust application did not explicitly assign a process AppUserModelID or explicitly apply the embedded icon to its WebView windows. The ICO also lacked 64, 128 and 256px representations.

## Decision

1. Set the process AppUserModelID to the exact Tauri identifier `com.askozero.aihub` at the very beginning of `run()`, before any UI is shown.
2. Explicitly apply `App::default_window_icon()` to the main WebView window during Tauri setup.
3. Explicitly apply the same icon to detached Live Workspace windows at construction time.
4. Ship multi-resolution ICO images at 16, 24, 32, 48, 64, 128 and 256px derived from existing brand artwork.
5. Treat icon API failures as diagnostic warnings, not fatal application startup errors.

## Consequences

Windows gets a stable shell identity and each Tauri native window gets the branded icon directly. The executable's embedded icon and Tauri bundle icon remain the same brand asset. No new dependency or user-data migration is introduced. A previously pinned shortcut can retain a cached icon; the user may need to unpin it and pin the newly running application.

## Verification

Automated source contracts validate process AppUserModelID/config parity, startup call order, main/secondary window icon assignment and ICO resource dimensions. Final taskbar rendering, pinning and NSIS shortcut behavior must be confirmed on Windows.
