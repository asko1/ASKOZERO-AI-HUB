# Development Build 87 — Windows dependency-lock bootstrap repair

## Scope

Build 87 addresses the repeated Windows Release stop caused by a missing `requirements.lock`. The repair covers the canonical Test and Release paths, not only a standalone helper batch file.

## Changes

- `tools/generate_build_locks.ps1` now checks the established sibling `..\training_env\Scripts\python.exe` first, then the project `.venv`, `py.exe` launchers for Python 3.11–3.13, the PATH Python and standard installation paths.
- The generator creates an isolated temporary resolver venv from the selected interpreter. It installs pinned `pip==25.3` and `pip-tools==7.5.0`, then resolves `requirements.txt`, `build-requirements.txt` and `test-requirements.txt` together.
- `requirements.lock` is generated into a unique temporary file. The generator verifies pinned package versions and SHA-256 hash entries before publishing it. Existing requirements.lock is not deleted before a new file passes validation.
- `BUILD_TEST.bat` checks for the three required lockfiles and Python hashes before installing dependencies. If any are missing/invalid, it invokes the generator and verifies the result.
- `BUILD_RELEASE.bat` performs the same automatic repair/verification before beginning Release installation or packaging, so a missing `requirements.lock` no longer causes the same immediate hard stop when prerequisites are available.
- Both Build Test and Release prefer the existing sibling training environment as their Python interpreter source. They create/use the isolated project `.venv`; they do not delete, recreate or install pip-tools into the sibling `training_env`.
- Added regression contracts for interpreter selection, atomic lock publication, SHA-256 validation and automatic Test/Release bootstrap.

## Automated verification in the preparation environment

- Full Python test suite: **485 passed, 38 subtests passed**.
- Strict localization audit: **15/15 locales**, 950 UI keys per locale, zero unused migrated UI keys; backend error and Worker message catalogs are synchronized.
- Worker IPC audit: passed (protocol v1, 16 error codes, 5 lifecycle states).
- Python `compileall`: passed.
- Project hygiene audit: passed (**85 unique verification reports**, 9 Tauri resources).
- Backend localization contract audit: passed.
- Node.js contract suites: **11/11 passed**.
- The full Python suite includes the lock generator contract tests for sibling `training_env` discovery, staged lock publication, SHA-256 validation and automatic Test/Release bootstrap.

## Not verified here

This preparation environment does not provide a Windows PowerShell runtime, Cargo/Rust MSVC, installed project npm dependencies, PyInstaller for Windows, Windows Tauri packaging or NSIS. Therefore the modified PowerShell scripts have not been executed here, and this report does not claim that `BUILD_TEST.bat` or `BUILD_RELEASE.bat` has completed on the user's Windows machine. The Vite production build, Cargo tests/checks, frozen Worker and installer remain unverified.

The full Windows generation still requires first-time registry access to npm, crates.io and PyPI. The source archive deliberately does not contain fabricated `package-lock.json`, `Cargo.lock` or `requirements.lock` files. Build 87 makes the canonical build scripts generate/validate them locally on the target machine before continuing.
