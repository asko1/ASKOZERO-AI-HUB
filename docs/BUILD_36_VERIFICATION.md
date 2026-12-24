# Development Build 36 — verification report

**Project:** ASKOZERO AI Hub 0.9.9 Pre-Release  
**Revision:** Development Build 36  
**Date:** 18 December 2026

## Scope

Build 36 continues the Model Manager / Adaptive Runtime reliability pass and closes two resource/path-safety issues found during source inspection.

## Changes

### Bounded llama-server capability inspection

- Replaced `Command::output()` with spawned-process streaming.
- stdout retention is capped at 1 MiB; stderr retention is capped at 256 KiB.
- Both pipes continue to drain after retention limits are reached, preventing pipe backpressure from blocking the child.
- The probe is limited to 8 seconds; `kill_on_drop(true)` makes timeout cancellation stop the direct child process.
- Timeout, oversized output, empty output, spawn failure and pipe-read failures now return an explicit diagnostic. A malformed probe no longer silently becomes an empty help string.
- Added Rust tests for over-limit output and exact-limit output.

### Filesystem-safe model-server logs

- Removed raw interpolation of `profile.id` into `llama-<id>.log` paths.
- Log names now use a restricted ASCII diagnostic prefix plus a deterministic FNV-1a suffix. This avoids path separators and traversal components while preserving deterministic log naming for existing profile IDs.
- All log creation, watcher and failure-message paths use the same filename builder.
- Added Rust tests for Unix/Windows traversal-like IDs, deterministic names and distinct ordinary IDs.

No profile IDs were rewritten, no settings or model paths changed, and no existing features were removed.

## Verification results

| Check | Result |
|---|---:|
| Main Python suite | **250 passed, 38 subtests passed** |
| Compatibility suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Strict localization audit | **15 locales; 816 UI keys/locale; 0 unused UI keys** |
| Backend localization contract audit | Passed |
| JSX literal-copy audit | Passed |
| Python compileall | Passed |
| Rust delimiter scan | **11 source files passed** (not a compiler) |
| Project hygiene/resource audit | **27 unique build reports; 3 compatibility paths; 6/6 Tauri resources** |
| Targeted Rust-source contract tests | **39 passed** |

## Not verified in this environment

- `cargo test` and `cargo check`: Rust/Cargo toolchain is unavailable in this execution environment. The new Rust unit tests are present but were not executed here.
- `npm run build`: frontend dependencies are not installed; no semantic TypeScript typecheck or Vite production build is claimed.
- PyInstaller worker bundling, Tauri linking, NSIS installer creation, clean install/upgrade/uninstall, preservation of user data and real hardware/model workflows remain unverified.

The full Windows workflow in `.github/workflows/build-windows-test.yml` runs Cargo tests and the Windows-targeted check. Build 36 is a source improvement, not a certified Windows release.
