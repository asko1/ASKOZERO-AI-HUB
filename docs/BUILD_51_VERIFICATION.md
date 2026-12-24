# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 51 verification

## Scope

Build 51 is an audit and hardening revision following the reported immediate Windows process exit with code `-1073741571` (`0xC00000FD`, `STATUS_STACK_OVERFLOW`). The source changes target identified stack-depth risks, startup workload, telemetry separation and better boot-stage evidence.

## Findings and changes

### 1. Stack-depth hardening

- `src-tauri/src/tasks.rs`: worker payload sanitization now uses an explicit mutable-reference worklist rather than recursive descent through arrays/objects. Credential redaction remains before child traversal. A Rust regression test builds a 4,096-level nested payload on a deliberately small thread stack and dismantles it iteratively.
- `python/az_worker.py`: `_flatten_mapping`, `_replace_workflow_tokens`, `_collect_video_outputs`, and `_collect_audio_outputs` use explicit worklists. Traversal is depth-first and retains the original ordering, token-substitution behavior, file filtering and deduplication semantics. Python tests exercise deep nested structures.
- A static AST scan of the Python sources found no remaining direct self-recursive Python functions. This scan does not prove the absence of mutual recursion or recursion inside third-party libraries.

These were genuine avoidable stack-depth hazards. They are plausible risk reductions, **not proof** that one of these functions caused the specific reported Windows process crash. The supplied exit code establishes the exception class, not the originating function.

### 2. First-window startup and QA

- `get_app_state` now performs the configuration read and process-journal snapshot only. It no longer runs the full startup QA audit in parallel with the frontend's separate chat-history load.
- `qa_get_status` still calls `qa_core::latest_report`; if no report exists, the full QA check is created there. The UI QA status effect now waits for `historyReady`, then runs and refreshes on its existing 30-second cadence. QA remains built in; no user-facing QA tab has been added or removed.
- The redundant chat-history lock acquisition in `get_app_state` was removed because the command no longer scans that file. `load_chat_history` retains the shared lock with chat-history writes.
- Additional `startup.log` breadcrumbs mark command entry, history read begin, and history read success/failure, enabling identification of the last startup stage on a Windows machine.

### 3. Monitoring and workload optimization

- On Windows, CPU/RAM metrics are obtained first through `GetSystemTimes` and `GlobalMemoryStatusEx`, before reading the configured Python interpreter or starting a child process. This path does not inspect model profiles, model files, endpoints or engines.
- Optional GPU probing is performed asynchronously and is cooldown/lock protected. The worker now has a dedicated `gpu-metrics` action that runs `_read_gpu_metrics` only; it no longer repeats CPU/RAM collection that has already been completed natively.
- GPU cache overlay copies only GPU fields and does not overwrite native CPU/RAM measurements. If GPU telemetry is unavailable, the UI retains an explicit unavailable state rather than a fabricated zero.
- Non-Windows systems retain the previous Python metrics path.

### 4. File/resource audit and cleanup

- SHA-256 comparison of file contents in the Build 50 source archive found **no byte-identical duplicate files** among its 178 files.
- The two same-named `__init__.py` files occur in different compatibility Python packages (`compat/v0_4/core` and `compat/v0_4/model_hub`); they are package markers at separate import roots, not conflicting duplicate files. Both are retained.
- Tauri resource manifest continues to reference all eight required resources; the hygiene audit confirms all eight exist. Compatibility paths and `python/runtime_bundle/README.txt` are retained because packaging/import rules use them. Historical verification documents, locales, tests, icons, workflows and feature modules are retained; they are not dead runtime duplicates.
- The new source archive excludes generated `__pycache__`, `.pyc`, `.pytest_cache`, build outputs and other generated cache artifacts. The stale `BUILD50_UPDATE_INSTRUCTIONS.txt` is omitted from Build 51; the current Build 51 update guide replaces it. No functional application module, localization key set, user data path or feature was deleted.

## Verification executed

| Check | Result |
|---|---:|
| Main Python suite | **323 passed, 38 subtests passed** |
| Compatibility suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Strict localization | **15 locales × 821 UI keys** |
| Backend localization parity | **37 worker keys + 16 error codes** |
| Python compileall | Passed |
| TypeScript/TSX syntax transpilation | **14 files, 0 syntax diagnostics** |
| CSS parser | **1,400 qualified rules, 52 at-rules, 4,922 declarations, 0 parse errors** |
| Rust delimiter scan | **11 files passed** (structural check only) |
| Project hygiene/resource audit | **41 unique verification reports, 3 compatibility paths, 8/8 Tauri resources** |
| Exact duplicate content scan | **0 duplicate-content files in 178-file Build 50 baseline** |
| Python direct-recursion AST scan | **0 direct self-recursive functions found** |

## Explicitly not verified

- `cargo check`, `cargo test`, Rust borrow/type checking, Windows linking and Tauri compilation were not run because `cargo`/`rustc` are unavailable in this environment. The delimiter scan is not a substitute for compilation.
- Full semantic `tsc -b` and `vite build` were not run because project `node_modules` is absent. `transpileModule` verifies syntax only, not type correctness.
- PyInstaller worker bundling, NSIS/Portable packaging, clean install/upgrade/uninstall, Windows WebView2 startup, physical hardware telemetry and actual application launch were not run here.
- The contents of the user's `launcher.log` and `startup.log`, as well as a Windows crash call stack, were not available. The exact source function responsible for the reported `0xC00000FD` remains unconfirmed.

Build 51 is a source-level development package. It is not a precompiled Windows EXE, Portable package or Setup installer and must not be described as a verified Windows runtime fix until compiled and tested on the target Windows environment.
