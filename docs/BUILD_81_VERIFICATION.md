# Development Build 81 verification

## Changes

- Added inference-only OOM recovery for ASKOZERO-managed local llama.cpp servers.
- Classified common CUDA, cuBLAS and host-memory allocation failures as `resource_exhausted`.
- Prevented a second concurrent inference request from racing the OOM shutdown of the same managed server.
- Made OOM shutdown idempotent so simultaneous failures do not produce duplicate kill attempts or journal entries.
- Added the `stoppedAfterOom` server state and localized Model Hub status in all 15 UI locales.
- Kept remote endpoints, externally launched local servers and training/media processes outside the recovery path.

## Source-level verification in the preparation environment

- Python test suite: **415 passed, 38 subtests passed**.
- Node.js contract suites: **11/11 passed**.
- Backend localization contract: **38 worker-message keys and 16 error codes synchronized** across TypeScript, Python and Rust.
- Strict localization audit: **15/15 locales**, 849 UI keys per locale, all backend error codes translated.
- Worker protocol audit: passed.
- Project hygiene audit: passed.
- Rust delimiter audit: passed for 13 Rust source files.
- Python compileall: passed.

## Not verified here

This environment does not provide Cargo/rustc with the Windows MSVC target, Windows PowerShell, Tauri packaging, or a runnable llama.cpp Windows binary. Therefore Rust compilation, Windows Build Test/Release, actual process termination, and real-device OOM recovery remain mandatory target-machine acceptance checks. Static delimiter checks are not a substitute for `cargo test`.
