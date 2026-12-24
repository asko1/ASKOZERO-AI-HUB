# Development Build 35 — bounded training-pipeline inspection and Model Intelligence UX

**Project:** ASKOZERO AI Hub 0.9.9 Pre-Release  
**Revision:** Development Build 35  
**Date:** 18 December 2026

## Changes

### Training-pipeline inspection safeguards

- The Python worker now accepts only an existing `.py` file for capability inspection.
- Training script source is read as bytes with a strict 16 MiB ceiling (`MAX_TRAINING_PIPELINE_SOURCE_BYTES`); an oversized source is rejected before an unbounded allocation can occur.
- The Rust/Tauri caller now spawns the inspector with piped streams and `kill_on_drop(true)`, applies a 30-second timeout, retains no more than 2 MiB of stdout and 256 KiB of stderr, and continues draining both pipes after the retention limits are reached. This avoids unbounded capture and prevents the child from blocking because a pipe fills.
- Oversized stdout is rejected explicitly. Timeout, output-limit, read and worker failures now return the existing versioned `ASKOZERO_ERROR` contract. The Rust side extracts the worker `errorCode`, falls back to classifying its message when the worker reports `unknown`, and avoids returning raw worker JSON to the UI.
- Successful worker output is accepted only when it is a `capabilities` record with correctly typed boolean and string-array fields; malformed success payloads fail as `corrupt_data`.
- Regression tests cover normal inspection, missing/non-Python input, oversized source rejection, native timeout/output bounds, structured worker-code extraction, unknown-code fallback and capabilities payload validation. Three Rust unit tests were added for worker error-code extraction; Cargo is unavailable here, so those Rust tests were not executed.

### Model Intelligence panel

- The expanded/collapsed state is owned by the root application component, so navigating away from and back to the relevant section does not reset the user's choice.
- The summary exposes `aria-controls` and a state-derived `aria-expanded` value.
- The search action now displays its localized Search label instead of the unrelated Model Hub title; its in-progress label remains connected to the existing localized search-in-progress key.
- Added regression coverage for persistent state, accessibility attributes and correct labels.

No existing feature was removed. No user settings, profiles, model files, chats, prompts, datasets, checkpoints or credentials were modified.

## Verification performed

| Check | Result |
|---|---:|
| Complete main Python suite | **248 passed, 38 subtests passed** (final run after error-contract regression tests) |
| Compatibility backend suite | **15 passed** (0.07 s) |
| Node.js contract suites | **9/9 passed** |
| Strict localization audit | **15 locales; 816 UI keys/locale; 0 unused UI keys** |
| Backend localization | **15 error codes and 37 worker-message keys across 15 locales** |
| Localization catalogs | Domain 92 keys; shell 113; sidebar 7; Model Manager 19; Journal 47 |
| Project hygiene/resource audit | Passed (26 unique verification reports, 3 compatibility paths, 6/6 Tauri resources) |
| Python compileall | Passed |
| TypeScript/TSX syntax transpilation | **14 files, 0 syntax diagnostics** |
| CSS parser | **1 stylesheet, 0 parse errors** |
| Rust delimiter scan | **11 source files passed** (not a Rust compiler) |

Additional localization audit notes: no unlocalized literal UI copy was found in the audited JSX/TSX; 779 Rust/Python source-literal candidates remain in a review inventory and are not all user-visible strings. Structural localization checks do not replace translation review by native speakers or visual RTL testing.

## Not verified in this environment

- `cargo check`, `cargo test`, Rust compilation and Tauri Windows linking: Rust/Cargo toolchain is unavailable here.
- Full TypeScript semantic typecheck and `vite build`: dependencies are not installed; package-lock generation did not complete in this environment. Syntax transpilation alone is not a semantic typecheck.
- PyInstaller bundle, Windows NSIS installer, clean install, upgrade, uninstall/data-preservation behavior, real GPU counters, real model loading/generation, speech/media/training workflows on Windows, and RTL visual acceptance.

The Python source-contract tests verify the intended timeout, bounded-output, worker-code and schema-validation wiring, but they do not prove that the changed Rust code compiles. The three new Rust unit tests must be run with `cargo test` in the release environment. Build 35 is an improved source revision, not a certified Windows release.
