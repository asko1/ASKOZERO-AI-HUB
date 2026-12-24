# Development Build 9 — verification report

## Scope

This build closes a diagnostic-security gap in the managed `llama.cpp` process path. In earlier builds, the managed native process wrote stdout/stderr directly to its log file, bypassing the application's diagnostic redactor. Build 9 pipes both streams through bounded readers and sanitizes each complete line before persistence.

## Changes

- Managed `llama-server` stdout and stderr are captured through Tokio pipes.
- Both streams are drained concurrently to avoid child-process pipe backpressure/deadlock.
- Each line is limited to 64 KiB. An oversized line is discarded and replaced by a truncation marker; memory use is bounded per stream.
- The common diagnostic redactor runs before any native process output is written to the log.
- Redaction coverage includes additional common variants for client secrets, refresh/ID tokens, private keys, webhook secrets and signing keys.
- Rust unit coverage was added for stream redaction and oversized unterminated lines, alongside source-contract regression tests.

## Checks executed in this environment

- Main Python suite: **135 passed**.
- Compatibility suite: **15 passed**.
- Localization catalog strict TypeScript typecheck: **passed**.
- Python AST syntax check: **2 files passed**.
- Rust source delimiter guard: **9 files passed**. This is only a structural guard, not a Rust compiler.
- Localization audit: all 15 locale structures match; all 150 migrated UI keys have non-empty values and all 150 are referenced. Full application localization remains blocked by remaining frontend/backend string candidates.
- Archive integrity and SHA-256: verified after packaging and after extraction.

## Not verified here

- `cargo test` / `cargo check`: unavailable because Cargo and rustc are not installed in this environment. The new Rust async stream code and its unit test therefore still require compilation and execution on the Windows development machine.
- Vite/React production build: not run; `node_modules` is absent.
- Windows Tauri packaging, NSIS installer, clean install, upgrade, and data-preservation tests: not run.
- Real llama.cpp execution, log capture against an actual engine, GPU offload and model generation: not run.
- Log file rotation/maximum total file size: not implemented in this build; per-line memory is bounded, but a long-running process can still grow its log file.

## Release decision

Development Build 9 is a source development build, not a release candidate. Do not treat Rust compilation, installer validation, or real-engine behavior as passed until those checks run on Windows.
