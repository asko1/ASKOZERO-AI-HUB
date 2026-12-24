# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 42 verification

**Scope:** move startup diagnostics, process-journal I/O and workspace storage scans off Tokio async workers; make journal refresh/append/clear mutually exclusive; bound storage inventory work and return explicit errors rather than incomplete totals.

## Changes reviewed

1. `get_app_state` now holds owned config/history I/O guards while startup QA and config loading run inside `tokio::task::spawn_blocking`. The guards are returned to the async command; `AppState.config` is updated before the config guard is released. QA failure remains diagnostic and does not silently replace the normal config-load result.
2. `qa_get_status` reads the persisted QA report on the blocking pool.
3. Initial process-journal loading, journal append/rotation and journal clear now run on the blocking pool. The writer returns failures from path resolution, directory creation, rotation, backup pruning, open/write and flush; append updates memory only after the disk write succeeds and emits no success event on failure. Journal loading now retains at most 500 parsed entries while iterating JSONL lines rather than temporarily materializing every valid record. A shared owned `journal_cache` mutex serializes snapshot, append and clear; append commits cache+file under the same guard, and emits the event only after the blocking commit succeeds. Clear additionally uses the process-journal file mutex and removes only `processes*.jsonl` files.
4. Workspace/storage inventory includes the previously omitted workspace `Models` directory and uses one shared budget across the page's locations: at most 100,000 directory entries, depth 64 and 15 seconds. The scanner is iterative (no recursive call stack), does not follow symlinks, and returns explicit read/limit/timeout errors rather than reporting a silently partial size as zero.
5. `get_storage_info`, workspace folder preparation and cache cleanup execute synchronous filesystem work on the blocking pool. Cache cleanup first performs the bounded scan and stops rather than deleting when the scan cannot be completed safely. Symlinked Cache roots are rejected.
6. Added Rust unit tests for journal append/JSONL validity, directory error propagation, backup rotation/retention, nested storage byte totals and explicit entry-budget failure, plus Python source-contract checks for blocking-pool dispatch, cache/file locking and bounded storage operations. Rust unit tests are included but were not executable in this environment.
7. Updated older source-contract tests to assert the current blocking-task call paths rather than their superseded synchronous implementations.

No existing user configuration, model profile, model file, chat, dataset, checkpoint, prompt, endpoint or credential was intentionally migrated, deleted or rewritten by these changes.

## Verification results

Main suite command: `python -m pytest -q -p no:cacheprovider -p no:cov -p no:ddtrace -p no:json-report -p no:metadata tests`. The same tests pass with unrelated environment plugins disabled; this does not disable any project test or assertion.

| Check | Result |
|---|---:|
| Main Python suite | **272 passed + 38 subtests** (31.55 s; environment-only pytest plugins `cov`, `ddtrace`, `json-report` and `metadata` disabled after they caused inconsistent teardown hangs) |
| Rust source-contract subset | **57 passed** |
| Compatibility Python suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Strict localization | **15 locales; 817 UI keys/locale; 0 unused UI keys** |
| Backend localization | **37 worker-message keys + 16 stable error codes synchronized** |
| JSX copy audit | Passed; no unlocalized literal UI copy |
| Python compileall | Passed |
| TS/TSX syntax transpilation | **14 files; 0 syntax diagnostics** (not semantic typecheck) |
| CSS parser | **1,412 rules; 0 parser errors** |
| Rust delimiter scan | **11 files passed** (not compilation) |
| Project hygiene/resource audit | Passed; **32** unique verification reports, 3 compatibility paths, 6/6 Tauri resources |

## Not verified here

- Rust unit tests (including Build 42 journal-writer and storage-scan tests), `cargo test`, `cargo check`, Rust formatting and Windows Tauri linking: unavailable because Cargo/rustc are not installed.
- Full semantic TypeScript typecheck and Vite production build: frontend dependencies are not installed. `tsc --noEmit` cannot resolve React/Tauri modules and types; the syntax transpilation result above is not a substitute.
- `package-lock.json` generation: npm offline cache lacks metadata for declared Tauri API packages; no synthetic lockfile was created. `Cargo.lock` remains absent.
- PyInstaller worker build, NSIS installer, clean Windows install, in-place upgrade, uninstall and user-data preservation acceptance.
- Real Windows GPU/CPU telemetry, model discovery/load/generation, speech, media, dataset and training workflows; RTL visual acceptance.

Build 42 is a source development revision, not a certified Windows release. Static source contracts and syntax checks do not prove Rust compilation or actual Windows runtime correctness.
