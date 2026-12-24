# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 77 Verification

## Changes

- Added a user-initiated Training resource discovery command and compact result list.
- The user selects a root folder through the existing native folder picker. Search is limited to that root and descendants.
- Detects model directories containing `config.json` plus recognized weight files; detects JSONL files and JSON files with dataset-like names as candidates.
- Traversal skips common system/cache/build/dependency directories, does not follow symlinks, and is bounded to 80,000 directories, 20 seconds and 500 results.
- Applying a candidate updates the existing training path and reruns the existing compatibility inspector. Discovery does not execute scripts, install packages, modify user files or claim compatibility.
- No new runtime dependencies, bundled assets, services, persistent indexes or database tables.

## Checks performed in the preparation environment

- Full Python test suite: **381 passed, 38 subtests passed**.
- Focused Training tests: **33 passed**.
- Node.js contract suites: **10/10 passed**.
- TypeScript/TSX syntax transpilation for `src/App.tsx`: **passed**.
- `package.json` JSON parse: **passed**.

## Not performed / required on the user's Windows machine

- Full TypeScript typecheck and Vite production build: not run because project `node_modules` is absent. A direct `tsc -b` attempt stopped on missing React/Tauri dependencies; it did not provide a valid project typecheck.
- Cargo/Rust tests and Tauri linking: not run because Cargo/Rust toolchain is unavailable in the preparation environment.
- Windows native picker behavior, drive/folder scanning, installed-app launch and actual training workflow: not verified here.

This is a full source update, not a prebuilt EXE/MSI. Run `BUILD_TEST.bat` on Windows before `BUILD_RELEASE.bat`. No crash-free or release-success claim is made.
