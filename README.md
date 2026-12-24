# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 110

> **Current source:** Development Build 110, Revision R1 (icon path correction). The runtime now resolves the branded ICO from `<Windows executable directory>\resources\icons\ASKOZERO.ico`, matching Tauri's Windows `resource_dir()` behavior and the NSIS/standalone resource layout. All Build 110 process cancellation and Media Studio batch-progress changes are preserved.

## Development Build 110 changes

- Copies the exact Tauri ICO source to `resources/icons/ASKOZERO.ico` beside the standalone `ASKOZERO.exe` and into the Portable ZIP's resource directory.
- Verifies source/staged icon SHA-256 equality before publishing the root EXE/resources pair or Portable ZIP.
- Keeps the NSIS hook path aligned with Tauri's `$RESOURCE` layout (`$INSTDIR\resources`) and fails installation explicitly if the required icon resource is absent.
- Corrects the runtime lookup for Windows: `resource_dir()` returns the main EXE directory, so the code loads `resources/icons/ASKOZERO.ico` below that directory rather than incorrectly looking for `icons/ASKOZERO.ico` directly.
- Makes native icon loading retryable after a missing/transient resource error; only successful HICON handles are cached.
- Separates `[WINDOW_ICON][HICON_SLOTS_VERIFIED]` from `[TASKBAR_IDENTITY][OK]` so HWND icon verification cannot be mistaken for successful Explorer Shell identity setup.
- Adds cross-checks for the Tauri resource map, NSIS shortcut icon path, portable/root staging copy and staged icon hash.

## Retained behavior

- Build 108 process-tree cancellation: Worker startup gate, Windows Job Object and checked `sd-cli.exe` tree termination remain in place.
- Media Studio batch progress remains `Сгенерировано N из X` with a bounded 0–100% bar; image count remains 1–20.
- Build 105 provider-neutral generic CLI audio adapter and WAV/ASR diagnostics remain unchanged.
- Existing user-data storage, model paths, datasets, LoRA, checkpoints, workspaces, workflows, chat history and credentials are untouched.

## Documentation

- `BUILD110_UPDATE_INSTRUCTIONS.txt` — safe update and Windows icon acceptance steps.
- `docs/BUILD_110_VERIFICATION.md` — scope and verification boundary.
- `docs/adr/ADR-0113-windows-icon-resource-parity.md` — decision record.
- Historical Build 109 update guide is retained under `docs/archive/`.
