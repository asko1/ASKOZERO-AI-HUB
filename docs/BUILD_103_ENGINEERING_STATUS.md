# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 103 Engineering Status

## Root cause and implementation

The Tauri bundle already listed the ASKOZERO PNG and ICO assets, but the Rust application did not explicitly set a Windows AppUserModelID for the process and did not explicitly apply the embedded default icon to the primary/secondary WebView windows. Windows taskbar grouping could therefore rely on shell heuristics, and the window HWND could present an icon different from the EXE's embedded icon.

Build 103 addresses both layers:

- `src-tauri/src/windows_shell.rs` calls `SetCurrentProcessExplicitAppUserModelID` from Shell32 with `com.askozero.aihub`.
- `src-tauri/src/lib.rs` invokes that function as the first operation in `run()`, before crash diagnostics, runtime initialization and Tauri UI creation.
- The Tauri setup hook obtains `app.default_window_icon()` and explicitly calls `set_icon` on the `main` window. Failure is non-fatal and does not prevent app startup; the target-PC acceptance step verifies the resulting native icon.
- The detached Live Workspace builder supplies the same icon via `.icon(icon)`.
- The `.ico` is regenerated with 16/24/32/48/64/128/256px resources so Windows shell surfaces have appropriate resolutions.

## Compatibility and data safety

The AppUserModelID matches the existing Tauri identifier `com.askozero.aihub`; it does not change application identity. Product version stays `0.9.9`; the Development Build number is incremented to 103. The DXGI inventory, compute-backend registry, worker protocol, settings schema, model paths, endpoints, credentials, chat history, datasets, LoRA adapters, checkpoints, workflows, workspaces, logs and generated media remain unchanged. No new runtime dependency is introduced.

## Important limitation

A source-level pass cannot prove Windows taskbar display. Windows may cache a previously pinned shortcut icon independently of the new EXE resource. Target-PC testing should launch the rebuilt executable; when an old pinned icon persists, unpin that shortcut and pin the newly running application.
