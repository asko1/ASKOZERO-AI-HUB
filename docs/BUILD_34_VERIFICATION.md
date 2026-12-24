# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 34 verification

## Scope

Voice Studio temporary-file lifecycle hardening, following the Build 33 upload-size preflight.

## Changes

- Added `TemporaryFileCleanup`, a scope-bound Rust cleanup guard that attempts to remove its file when the operation exits.
- Applied it to the temporary WAV and transcript output in `transcribe_audio_inner`, and the temporary WAV in `synthesize_speech`.
- This covers early returns from file writes, process launch failures, subprocess timeouts and read failures, rather than relying solely on cleanup statements reached on the success path.
- Retained explicit cleanup statements where they already existed; the guard is a second safety net.
- Kept the 64 MiB audio limit and Build 33 pre-decode Base64 validation unchanged.
- Added a Rust unit test for cleanup-on-drop and a Python source-contract test for both Voice Studio call paths.
- No user settings, chat history, model files, datasets, checkpoints, credentials or existing application data are modified.

## Verification completed

- Rust source-contract tests: **35 passed**.
- Targeted adjacent worker/QA tests: **88 passed, 23 subtests passed**.
- Compatibility backend: **15 passed**.
- Node.js contract suites: **9/9 passed**.
- Strict localization audit: **passed**, 15 locales, 816 active UI keys per locale, 0 unused UI keys.
- Project hygiene audit: **passed**.
- Python compileall: **passed**.
- Rust delimiter scan: **passed for 11 source files**; structural validation only.

The full main Python suite did not finish within the execution window during this Build 34 pass. The last fully completed main suite was Build 33: 240 passed, 38 subtests passed.

## Not verified

Rust compilation/unit-test execution, full TypeScript/Vite semantic build, Windows Tauri linking, PyInstaller/NSIS packaging, clean install/upgrade and real microphone/Whisper/Piper workflows remain unverified. `rustc`, `cargo`, PowerShell and resolved frontend dependencies are unavailable in this environment.
