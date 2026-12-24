# Development Build 85 — verification report

## Scope

Build 85 continues the five engineering priorities accepted for ASKOZERO: resource monitoring, model memory planning, LoRA lifecycle, process reliability, and reproducible Windows builds. It also retains the Build 84 R7 fix that routes Native Trainer launch messages through the selected locale key.

## Implemented

- Resource monitor: opt-in, single Worker, CPU/RAM/swap, GPU/VRAM/temperature when supplied by supported providers, disk usage, and a bounded list of process CPU/RSS snapshots. Sampling is active only while the Monitoring tab is open.
- Model memory planner: conservative GGUF layer-split estimate using reported model metadata and available RAM/VRAM; estimates KV-cache placement; refuses to apply a configuration when the estimate says the model does not fit. This is an estimate, not an engine benchmark.
- LoRA lifecycle: existing GGUF adapter attach/detach in local llama.cpp profiles; new offline PEFT adapter ZIP export; new CPU-only PEFT merge to a distinct Hugging Face SafeTensors output folder with RAM/disk preflight. The merge does not convert the result to GGUF.
- Process reliability: periodic read-only probing of local llama.cpp profile status while Model Hub is open; external process termination updates the status but does not trigger a restart. Existing managed-process watchers and inference-only OOM recovery are preserved.
- Windows reproducibility: lock generator for npm/Cargo/Python, SHA-256 hash generation for Python dependencies, locked CI steps, and a Release preflight that blocks packaging until package-lock.json, Cargo.lock, and requirements.lock are present.
- Localization: 16 new LoRA UI messages are translated across all 15 application locales.

## Automated verification in preparation environment

- Python tests excluding `tests/test_localization_contracts.py` (subprocess-heavy wrapper): **447 passed, 38 subtests passed**.
- LoRA utility and lifecycle contract tests: **12/12 passed**, including RAM/disk preflight and base-model mismatch rejection.
- Node.js contract suites: **11/11 passed**.
- Strict localization audit: **15/15 locales**, 950 migrated UI keys, zero unused keys, stable worker/error catalog parity.
- Python `compileall`: passed.
- TypeScript/TSX syntax transpilation: **15 files, 0 syntax diagnostics**. This is syntax validation, not full `tsc --noEmit` type-checking.
- Project hygiene audit: passed; 83 unique verification reports and 9 Tauri resources present.
- Worker IPC audit: passed (protocol v1, 16 stable error codes, 5 lifecycle states).
- Rust delimiter check: passed for 13 files; this is not a substitute for rustc/cargo.
- A single unfiltered `pytest` run exceeded this preparation environment's time limit while executing subprocess-heavy localization wrapper tests. The localization audits and Node.js locale contracts were run separately and passed.

## Not verified here

This environment does not provide Windows PowerShell, Rust/Cargo with MSVC, installed npm dependencies, PyInstaller Windows, or NSIS. Therefore it has not verified `cargo test`, `cargo check`, full `tsc --noEmit`, Vite production build, PyInstaller worker creation, Windows Tauri packaging, or installer execution.

The three lock files are generated on the target Windows machine by `GENERATE_BUILD_LOCKS.bat`; they are not fabricated or included as unverified artifacts in this source package. Run the lock generator, then `BUILD_TEST.bat`, then `BUILD_RELEASE.bat`.
