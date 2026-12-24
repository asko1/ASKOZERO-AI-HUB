# Development Build 88 — pip-tools compatibility repair

## Root cause

Build 87 created its temporary resolver environment with `pip==25.3` and `pip-tools==7.5.0`. Pip 25.3 removed the `InstallRequirement.use_pep517` attribute; pip-tools 7.5.0 still accessed it during resolution, resulting in the reported AttributeError. The upstream pip-tools changelog records pip 25.3 compatibility in pip-tools 7.5.2.

## Changes

- Updated `tools/generate_build_locks.ps1` to install `pip==25.3` and `pip-tools==7.5.2` in the disposable resolver venv.
- Added an explicit installed-metadata version check before running `pip-compile`; a mismatched resolver pair now fails early with a clear diagnostic.
- Added a regression test that requires the compatible pair and rejects the old `pip-tools==7.5.0` pin.
- Updated the active changelog, README and Windows update instructions.
- No changes to the user's `training_env`, runtime dependency set, model data, chat history or the five engineering priorities.

## Verification performed in this preparation environment

- Full Python test suite: **486 passed, 38 subtests passed**.
- Targeted lock-generator and Release recovery contracts: **17 passed**.
- Node.js contract suites: **11/11 passed**.
- Backend localization contract audit: passed (39 Worker message keys and 16 stable error codes synchronized across TypeScript, Python and Rust).
- Strict localization audit: **15/15 locales**, 950 migrated UI keys per locale, zero unused migrated UI keys; no unlocalized visible JSX copy.
- Worker protocol audit: passed (protocol v1, 16 error codes, 5 lifecycle states).
- Python `compileall`: passed.
- Project hygiene audit: passed; **86 unique verification reports**, 9 Tauri resources present.

## Not verified here

This environment cannot execute Windows PowerShell 5.1, Cargo/MSVC, the user's PyPI index/network, Windows PyInstaller, Tauri packaging or NSIS. Therefore Build 88 does not claim that `requirements.lock` was successfully resolved on the target PC or that a Windows Release has been produced. The exact pip/pip-tools compatibility pair is based on the upstream pip-tools 7.5.2 changelog; its actual installation and resolver run still need Windows acceptance. Run `BUILD_TEST.bat` first on Windows and proceed to `BUILD_RELEASE.bat` only after all checks pass.
