# ADR-0114: Explicit user-selected storage root

- Status: Accepted
- Build: 0.9.9 Pre-Release — Development Build 111

## Context

Earlier builds inferred a data root from the executable volume when no saved path
existed. A failed migration could therefore leave the user on the old volume and
recreate `ASKOZERO_DATA` there on later launches. The selected root also did not
cover Tauri's WebView2 profile, cache, logs and temporary files.

## Decision

1. No active storage path is inferred from the executable, Windows profile,
   `APPDATA`, `LOCALAPPDATA`, system drive or any other subsystem.
2. The main WebView window is not created until the user explicitly chooses a
   writable local folder using the native Windows folder picker.
3. Cancellation exits the bootstrap process without creating an ASKOZERO data
   directory. An unavailable previously selected drive causes a prompt to choose
   a new location; there is no automatic C: or executable-drive fallback.
4. The chosen folder contains `ASKOZERO_DATA` unless the user selected a folder
   already named `ASKOZERO_DATA`. All ASKOZERO-managed persistent directories
   are below that selected root:
   - `config/` — app configuration and related state
   - `webview2/` — Tauri's Windows WebView2 profile, localStorage and IndexedDB
   - `cache/` — app cache
   - `logs/` — journals, diagnostics and app logs
   - `temp/` — temporary files and child-process TEMP/TMP
   - `cache/` — model repositories, Transformers, PyTorch/TorchInductor, Triton,
     Numba, CuPy, CUDA, Sentence Transformers, Python bytecode and package caches
   - `config/` — app configuration plus Matplotlib/Ultralytics user configuration
   - other root children — models metadata, workspaces, datasets and user content
5. Tauri `AppDirectoriesOverride::Directories` redirects app config, data,
   local-data/WebView2, cache and log paths before any WebView is created.
6. Legacy C:/executable-drive/AppData trees are read-only migration sources only
   after the user has selected a destination. Identical files are skipped;
   differing files are preserved under `migration_conflicts/`. No source tree is
   deleted or overwritten.
7. A change initiated from Settings is staged in `PendingDataRoot`; the process
   restarts without a WebView, migrates the old profile, commits `DataRoot` and
   an explicit-consent marker, then starts the UI from the new root.
8. The Windows registry stores only the selected root pointer and consent marker.
   The shared Microsoft Edge WebView2 Runtime itself remains an OS-managed
   component; ASKOZERO's profile and data are redirected to the selected root.

## Consequences

- A first-run folder picker appears before the ASKOZERO UI.
- If no location is selected, the application exits without creating an app data
  folder on any drive.
- A missing or unwritable selected drive never causes automatic fallback.
- Legacy user data is preserved; conflicting files are archived rather than
  overwritten.
- The OS-owned WebView2 Runtime and Windows registry remain managed by Windows,
  but ASKOZERO-managed profile/cache/log/temp files live under the chosen root.

## Verification

Regression contracts cover first-run window suppression, explicit consent,
Tauri directory overrides, WebView2 profile location, pending-root migration,
conflict preservation, temp environment, no fallback on missing media, and
read-only legacy imports. A Windows x64 build and real WebView2 acceptance are
required before claiming runtime verification.
