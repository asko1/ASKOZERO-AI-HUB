# Development Build 86 — verification report

## Scope

Build 86 corrects the llama.cpp model-memory planner for partial GPU layer offload. It is a targeted engineering update based on the Build 85 source tree; it does not claim that all five engineering priorities are complete.

## Change

- With KV-cache offload enabled, the planner now splits cache residency between VRAM and host RAM in proportion to the estimated GPU/CPU layer split.
- With KV-cache offload disabled, the full cache remains accounted for in host RAM.
- The maximum VRAM-fitting GPU layer count is found with a bounded binary search, rather than a calculation that treated the entire cache as GPU-resident before the number of GPU layers was known.
- Existing safeguards remain: model-weight headroom, 1 GiB VRAM reserve, system RAM reserve, fail-closed handling for unavailable memory telemetry, and an explicit estimate-not-guarantee boundary.

The placement model follows upstream llama.cpp's current allocation path: when KV offload is enabled, each layer's KV tensors use the buffer type for that layer's assigned device. See the upstream implementation in `llama-kv-cache.cpp`: https://github.com/ggml-org/llama.cpp/blob/master/src/llama-kv-cache.cpp.

## Automated verification in the preparation environment

- Focused launch-config evaluator tests: **38 passed**.
- Full Python test suite excluding the subprocess-heavy localization wrapper: **449 passed, 38 subtests passed**.
- Regression coverage added for proportional mixed KV residency and for all-host KV residency with KV offload disabled.
- Node.js contract suites: **11/11 passed**.
- Strict localization audit and localization catalog typecheck: passed across **15 locales**, including 950 UI keys per locale and zero unused UI keys.
- Worker IPC audit and backend localization contract audit: passed.
- Python `compileall`: passed. Project hygiene audit: passed (**84 unique verification reports**, 9 Tauri resources).

## Not verified here

This preparation environment does not provide Windows PowerShell, Rust/Cargo with MSVC, installed npm project dependencies, PyInstaller Windows or NSIS. Therefore it has not verified `cargo test`, `cargo check`, full `tsc --noEmit`, Vite production build, frozen Worker creation, Windows Tauri packaging, or installer execution.

The existing Build 85 dependency locks remain a Windows bootstrap prerequisite. If `package-lock.json`, `src-tauri/Cargo.lock` and hashed `requirements.lock` are not present in the user's working tree, run `GENERATE_BUILD_LOCKS.bat` once on Windows before `BUILD_TEST.bat`. Release must not be run until Test and runtime acceptance pass.
