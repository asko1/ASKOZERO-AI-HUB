# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 70 verification

## Purpose

Build 70 addresses the recurring Windows test failure where the working-tree copy of `START_ASKOZERO_WITH_DIAGNOSTICS.bat` was read as NUL-filled/UTF-16 even though the source archive contained a valid ASCII copy.

## Corrective behavior

Both `tools/build_test.ps1` and `tools/build_release.ps1` now call `Ensure-AsciiDiagnosticLauncher` before running their validation/build pipelines. The function reconstructs the canonical launcher through `[System.Text.Encoding]::ASCII.GetBytes` and `[System.IO.File]::WriteAllBytes` whenever the existing file is missing or differs from the canonical byte sequence. It immediately reads the file again, verifies the complete `@echo off` header, and rejects NUL and non-ASCII bytes. The canonical content still starts with `@echo off`, uses CRLF line endings, and launches the existing `START_ASKOZERO_WITH_DIAGNOSTICS.ps1` via `powershell.exe`.

This means the user no longer needs to delete the launcher manually or rely on Explorer to overwrite that one file correctly. `BUILD_TEST.bat` remains the normal entry point; no new BAT/PS1 helper file was added.

## Automated verification in the preparation environment

- Main Python suite: **349 passed, 38 subtests passed**.
- Node.js contract suites: **10/10 passed**.
- Strict localization audit: **15 locales × 836 UI keys**, backend error/worker catalogs synchronized; passed.
- Backend localization parity: **37 worker-message keys + 16 stable error codes across 15 locales**; passed.
- Python compileall: passed.
- Root diagnostic BAT in the packaged ZIP: one root-level entry, **320 bytes**, begins with `@echo off`, ASCII-only, no NUL, CRLF line endings.
- ZIP audit: no duplicate archive paths; CRC validation passed.

## Limitations

The preparation environment does not contain Windows PowerShell 5.1, Cargo/Rust MSVC, or the user's Windows WebView2 runtime. Therefore the self-repair function has been structurally checked and both the Python/Node contract suites pass, but its actual execution under Windows PowerShell 5.1 and the full Windows `BUILD_TEST.bat` sequence remain to be verified on the user's PC. `cargo test`, `cargo check`, Vite production build and live UI acceptance must be judged from the Windows test output.
