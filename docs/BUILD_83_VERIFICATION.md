# Development Build 83 — Verification Report

## Scope

Build 83 focuses on endpoint refresh safety, dataset generator range, Native Trainer compute controls, local llama.cpp setting guidance, connection-form layout and the navigation FAQ. It does not add roadmap items or claim unsupported training backends.

## Changes

- Model Hub refresh remains probe-only. The React refresh path calls `discover_models` and reads managed-server status; it does not call the explicit start/restart command. The Rust `discover_models` command calls only `model_hub::discover_models`.
- The demo ChatML corpus contains 128 distinct Russian question/answer pairs. The command accepts 1–128 examples and returns path, actual examples, invalid count and `chatml` format. Default UI count remains 12.
- Native Trainer device discovery uses the selected Python environment's PyTorch `cudaDevices` report. The user can choose Auto, CPU or a detected CUDA device, set PyTorch CPU threads and a CUDA process memory fraction.
- Auto mode exposes the CUDA memory control when at least one CUDA device is reported by the selected environment.
- The UI explains that model weights remain on one selected device; CPU data/background processing does not imply CPU/GPU model-weight splitting. Multi-GPU, AMD DirectML and Vulkan are not advertised as supported by this Native Trainer implementation.
- Training actions/status are grouped into a coherent validation card. Tooltips cover local llama.cpp server/model/runtime settings and API/policy fields. The Add connection action shares the row with the API-key environment and policy-note fields on wide layouts.
- Added a Help navigation tab with eight concise FAQ topics. New and updated user-facing strings are present in all 15 locale catalogs.
- Model assessment continues to send the Tauri camelCase key `moeCacheMib` corresponding to Rust `moe_cache_mib`.

## Executed checks in preparation environment

- Full Python test suite: **435 passed, 38 subtests passed**.
- Node.js contract suites: **11/11 passed**.
- Strict localization audit: **15/15 locales**, 897 UI keys per locale, zero unused keys and no unlocalized visible JSX strings.
- Worker protocol audit: passed.
- Project hygiene audit: passed.
- Python compileall: passed.
- TypeScript syntax transpilation for `src/App.tsx`, `src/localization.ts`, `src/ui_localization.ts` and `src/types.ts`: passed.

## Not verified here

- A complete `tsc --noEmit` / Vite production build could not run because `node_modules` and React/Tauri type packages are not installed in this preparation environment.
- Cargo/rustc with the Windows MSVC target, PyInstaller and Windows Tauri packaging are unavailable here. Rust compilation and Windows release behaviour are not claimed as passed.
- Actual endpoint process termination/restart, CUDA hardware training, visual layout at multiple Windows scale factors and an end-to-end Windows release must be confirmed by running `BUILD_TEST.bat` on the target PC.

## Acceptance rule

Build 83 is a source package, not a verified Windows binary. Do not run `BUILD_RELEASE.bat` until `BUILD_TEST.bat` succeeds and the endpoint, dataset, model-assessment, compute-device and UI acceptance checks in `BUILD83_UPDATE_INSTRUCTIONS.txt` pass.
