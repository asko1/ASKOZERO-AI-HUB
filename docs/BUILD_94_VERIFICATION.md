# Development Build 94 — LoRA layout, process CPU semantics and optional live workspace

## Scope

Build 94 is a stabilization and usability update based on the user's successfully launched Build 92/93 lineage. It addresses alignment of the LoRA tools card, confusing per-process CPU percentages above 100%, and user-controlled access to monitoring graphs plus training logs across all app sections.

## Changes

### LoRA tools layout
- Moved `Инструменты адаптера LoRA` out of the narrow Training side rail into a full-width row beneath the main Training layout.
- Aligned the panel to the Training page content width and equalized inner spacing.
- Adapter/output folder controls occupy aligned responsive columns; browse buttons have bounded widths; Export/Merge actions have equal columns; explanatory notes span the panel width.
- On smaller screens the panel and fields collapse to a single column without horizontal overflow.

### Tracked process CPU
- Kept `cpuPercent` as the original psutil per-logical-core percentage for diagnostics and compatibility.
- Added `cpuSharePercent`, normalized against the machine's logical CPU count (0–100%), and `cpuCoresEquivalent`.
- UI now displays whole-machine share as the primary number and the approximate number of logical cores below it. The raw per-core value remains in the hover title.
- Example: 550% on a 12-logical-thread CPU represents about 5.5 logical cores and 45.8% of total machine CPU capacity. It is not a 550% share of the whole CPU.
- A deterministic mock-psutil regression exercises the actual Worker snapshot function and verifies the normalization fields.

### Optional Live workspace
- Added a global top-bar toggle accessible from every application section.
- The dock combines compact CPU/RAM/GPU/VRAM history graphs with the bounded live training log.
- The dock is closed by default and stores the user's open/closed UI preference locally.
- Resource monitoring is requested only while the full Monitoring page or the Live workspace is open. Closing the dock stops monitoring when the full Monitoring page is not active; keeping Monitoring open retains its own sampling session.
- The dock does not make monitoring permanently active and does not create another monitoring Worker.

## Automated verification completed
- `tests/test_monitoring_and_release_regressions.py`: **15 passed**, including a mocked Worker test for 550% raw process CPU on 12 logical CPUs -> 45.8% machine share / 5.5 cores.
- Python suite excluding the subprocess-heavy localization wrapper: **470 passed, 38 subtests passed**.
- Localization wrapper suite: **34 passed** separately. Total Python test cases across both runs: **504 passed**, plus 38 subtests.
- Node.js contract suites: **12/12 passed**.
- Strict localization audit: **15/15 locales**, 960 migrated UI keys, zero unused UI keys.
- Localization catalog typecheck: passed.
- Worker IPC audit: passed.
- Python compileall: passed.
- Project Hygiene audit: passed after updating current-build metadata.
- TypeScript transpilation/syntax diagnostics: **0** for `src/App.tsx`, `src/ui_localization.ts`, and `src/types.ts`.

## Not verified here
- Full `npm run build` / `tsc -b && vite build`: not run because project `node_modules` are not installed in the preparation environment. Transpilation validates syntax but is not a substitute for complete TypeScript semantic type-checking or Vite production bundling.
- `cargo test`, `cargo check`, Windows PowerShell, PyInstaller, Tauri/NSIS packaging and runtime behavior on the target Windows machine were not run here. `cargo` is unavailable in this preparation environment.
- Live dock behavior, actual per-process telemetry and training log updates still require the user's Build Test/runtime acceptance on Windows.

Build 94 is a full source update, not a precompiled EXE/MSI installer.
