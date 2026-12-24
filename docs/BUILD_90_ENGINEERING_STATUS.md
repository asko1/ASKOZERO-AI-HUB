# Build 90 engineering status

Build 90 is a focused Rust compile repair for the resource-monitor lifecycle added during the engineering-maturity work.

## Fixed

- Tauri event emission now imports the `Emitter` trait required by `AppHandle::emit`.
- JSON monitor payload construction now imports the `serde_json::json` macro.
- `std::io::Error` values from monitor process spawn/wait/kill operations are converted into owned diagnostic strings before passing to the string-based error-envelope helper.
- `worker_command_parts` retains its existing `String` error path without unnecessary conversion.

## Preserved

- Opt-in monitoring Worker lifecycle and the existing telemetry protocol.
- Five engineering priorities: resource monitoring, model memory planning, LoRA lifecycle, process reliability and reproducible Windows builds.
- Build 88 pip 25.3 / pip-tools 7.5.2 lock resolver fix.
- All 15 locales, existing data paths, models, training environment, datasets and checkpoints.

## Verification boundary

Preparation checks: 294 Python tests, 11/11 Node.js contract suites, strict localization, Worker IPC, project hygiene and Rust delimiter validation passed. The target environment must still run Cargo/MSVC, TypeScript/Vite, PyInstaller, Tauri packaging and NSIS.
