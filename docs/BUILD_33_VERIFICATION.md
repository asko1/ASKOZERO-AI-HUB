# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 33 verification

## Scope

A focused defensive update to Voice Studio input handling. The existing 64 MiB decoded WAV limit remains unchanged. This build rejects an oversized Base64 request before decoding it into a second in-memory buffer, then retains the decoded-size and WAV-header checks.

## Changes

- Added `MAX_AUDIO_UPLOAD_BYTES` and the corresponding maximum Base64 character count.
- Added `validate_audio_base64_size`, called immediately after trimming the request and before `STANDARD.decode`.
- Retained the post-decode size check as defence in depth.
- Added Rust boundary tests (exact limit accepted; one character over rejected) and a Python source-contract test for guard ordering.
- No user settings, chat history, model files, datasets, checkpoints, credentials or existing application data are modified.

## Verification completed

- Main Python suite: **240 passed, 38 subtests passed**.
- Compatibility backend: **15 passed**.
- Node.js contract suites: **9/9 passed**.
- Cross-runtime backend localization parity: **passed** (37 worker-message keys and 15 error codes synchronized across TypeScript, Python and Rust).
- Strict localization audit: **passed**, 15 locales, 816 active UI keys per locale, 0 unused UI keys.
- Project hygiene audit: **passed**, 24 unique build verification reports, 3 required compatibility runtime paths and all 6 Tauri resources present.
- Python compileall: **passed**.
- TypeScript/TSX syntax transpilation: **14 files, 0 syntax errors** (global TypeScript 5.8.3; not a semantic project typecheck).
- CSS parsing: **1,189 top-level rules, 0 parse errors**.
- Rust delimiter scan: **passed for 11 source files**; this is structural validation only.
- Focused Rust source-contract and adjacent worker/QA tests: **87 passed, 23 subtests passed**.

## Not verified

Rust compilation and unit tests, full TypeScript/Vite build, Windows Tauri linking, PyInstaller/NSIS packaging, clean install/upgrade and real microphone/Whisper workflow require the Windows build environment and are not certified by source-level tests. The container has no `rustc`, `cargo`, PowerShell or installed project-local npm dependencies. `npm install` did not complete in the available network window, so no lockfile was generated and the production frontend build was not run. The project currently has no `package-lock.json` or `Cargo.lock`; reproducible dependency resolution remains a release-engineering task.
