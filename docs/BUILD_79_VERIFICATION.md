# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 79 Verification

## Scope

Build 79 addresses the Release-vs-Test difference in the built-in training path. Build Test executes the live Python Worker source; Release executes the PyInstaller onedir Worker. A passing source-mode test alone did not prove that the Release Worker contained the Native Trainer entrypoint.

## Source changes

- `tools/verify_release_worker.py` runs the just-built PyInstaller executable with `inspect-pipeline` and verifies the returned `capabilities` record, engine identity, LoRA/AdamW contract and packaged `native_lora_trainer.py` entrypoint.
- `tools/build_release.ps1` invokes that verifier immediately after PyInstaller and before the frontend/Rust/Tauri/NSIS stages. A failed Worker smoke test stops Release before app packaging.
- `python/training_runtime.py` now includes actual Native Trainer entrypoint resolution in the engine readiness decision and returns `trainerAvailable`; the UI cannot receive a false-ready Native Trainer result when the script is absent from the source or frozen runtime.
- `src-tauri/src/lib.rs` omits `--pipeline` entirely when the optional external-script field is empty. This explicitly selects the built-in Native Trainer without relying on empty-string native argument behavior on Windows.
- `src/App.tsx` removes trailing localized punctuation from the inspection-failure title before appending the error separator, preventing `.:` in Russian and corresponding double punctuation in other locales.
- Added regression tests for missing trainer entrypoint, Release Worker smoke gating and empty optional script argument handling.

## Checks executed in the preparation environment

- Full Python unittest suite: **270 passed**.
- Strict localization audit: **15/15 locales**, all 849 UI keys and surfaced backend contracts passed.
- Localization typecheck: passed.
- Node.js contract suites: **10/10 passed**.
- Python compileall: passed.
- Source Worker CLI smoke (`az_worker.py inspect-pipeline` with the build interpreter): returned a valid `capabilities` record and `trainerAvailable: true`; expectedly reported `needs_attention` because this preparation environment has no Native Trainer ML packages or user model/dataset.
- Project hygiene audit: passed.
- Rust source delimiter audit: passed for 11 files (not a substitute for `rustc`/`cargo`).

## Not executed here — target Windows acceptance required

- Windows PowerShell 5.1 execution of `BUILD_TEST.bat` and `BUILD_RELEASE.bat`.
- PyInstaller Windows build and execution of the frozen `az_worker.exe` smoke test. The verifier is part of the Release pipeline, but the Windows frozen executable could not be built in this preparation environment.
- Rust/Cargo compilation and tests, Tauri resource bundling, NSIS installer creation and the installed/portable Windows resource layout.
- Actual Native Trainer compatibility inspection from the newly built Release executable with the user's `training_env`, model and JSONL dataset.
- Training itself. Build 79 does not claim that a real training run has been completed.

This is a full source package, not a prebuilt EXE/MSI. Run `BUILD_TEST.bat` first. Run `BUILD_RELEASE.bat` only after the test build opens and the compatibility check succeeds. The Release pipeline now has an explicit frozen-Worker smoke gate before Tauri packaging.
