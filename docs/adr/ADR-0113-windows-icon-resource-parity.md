# ADR-0113: Windows branded icon resource parity and runtime path resolution

- Status: Accepted for Development Build 110
- Date: 2026-12-24

## Context

On Windows, Tauri 2.13.1 `window.path().resource_dir()` resolves to the directory containing the main executable. The Tauri bundle resource mapping `src-tauri/icons/icon.ico` -> `icons/ASKOZERO.ico` is installed below the resource root, which the NSIS installer places at `%INSTALL_DIR%\resources`. Therefore, the runtime file path is `<exe_dir>\resources\icons\ASKOZERO.ico`, while the Tauri resource-relative path remains `icons/ASKOZERO.ico`. These are different path bases and must not be conflated.

Build 110 already corrected a separate packaging omission by copying the ICO into that sibling `resources` folder for standalone and portable outputs. Revision R1 closes the remaining runtime lookup mismatch: the loader must append the `resources` directory to the Windows executable directory returned by `resource_dir()` before appending `icons/ASKOZERO.ico`.

## Decision

1. Keep the Tauri resource mapping and the NSIS hook path aligned to `$RESOURCE/icons/ASKOZERO.ico`; in runtime code, append `resources/icons/ASKOZERO.ico` to the Windows executable directory returned by `resource_dir()`.
2. During standalone/portable staging, copy the exact source `src-tauri/icons/icon.ico` to `resources/icons/ASKOZERO.ico` next to `ASKOZERO.exe`.
3. Compare source and staged SHA-256 values before producing the Portable ZIP or publishing the EXE/resources pair.
4. Make NSIS installation fail clearly if the required Tauri resource file is missing, instead of silently installing with an unbranded shortcut.
5. Cache successfully loaded HICON handles only; a transient resource resolution/load failure must be retryable.
6. Log native HICON slot verification separately from Windows Shell AppUserModelID/RelaunchIconResource verification. Do not label the complete taskbar identity successful when Shell properties failed.
7. Test the config map, NSIS resource path, standalone staging copy, source file existence and hash-verification contract together.

## Consequences

- NSIS-installed builds and standalone/portable builds use the same runtime layout: `<exe_dir>\resources\icons\ASKOZERO.ico`.
- The EXE keeps its embedded bundle icon as an additional fallback.
- A packaging omission is detected by build tests or installation, rather than silently surfacing as the Windows Default Application Icon.
- Existing taskbar-pinned shortcuts may still retain cached metadata; users must unpin the old shortcut and pin the new Start Menu shortcut after upgrading.

## Verification boundary

Source-level contracts can prove path parity and staging logic, but only a real Windows Release build can confirm the resulting files and Explorer behavior. Build 110 records this limitation rather than claiming desktop verification in a non-Windows preparation environment.
