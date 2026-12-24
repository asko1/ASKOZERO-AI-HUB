# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 60 verification

## Scope

Build 60 is the first controlled architectural cleanup based on the complete Build 59.1 source tree. It removes the continuously running system-resource monitoring feature while preserving one-shot hardware and resource information used for model assessment. It does not yet perform the full UI redesign or remove the active compatibility runtime.

## Changes

### Removed continuous resource monitoring

- Removed the frontend `SystemMetrics` contract/state, in-flight sampler guard, 2.5-second polling effect, top-bar CPU/GPU/RAM strip, Settings monitoring panel, About monitoring summary, and monitoring-only localization entries/styles.
- Removed the Tauri `get_system_metrics` command and its handler registration.
- Removed the Python worker `metrics` CLI subcommand and the native CPU/RAM telemetry polling handler.
- Removed the persisted `monitorSections` field and bumped the application config schema from 11 to 12. Serde ignores an old unknown `monitorSections` key and the next saved config omits it; all other profile and configuration fields remain in the schema.

### Preserved intentionally

- `get_hardware_inventory` remains an explicit, one-shot operation for the hardware inventory page.
- `_read_gpu_metrics` / `_read_windows_gpu_metrics` remain available to the explicitly requested `evaluate-launch-config` operation. `_build_launch_telemetry` combines this snapshot with the selected computer inventory for the model resource estimator.
- `launch_config_evaluator.py`, `assess_local_model`, model metadata parsing and resource-fit estimates remain.
- Runtime QA refresh (30 seconds) remains. `documentVisible` was retained solely to pause that QA refresh when the window is hidden.
- Process journal, task lifecycle events, managed llama-server checks/logs, and real-generation verification remain.
- All eight application sections remain: Chat, Studio, Voice, Training, Models, Journal, Settings and About.

### Source-package hygiene

- Removed superseded root-level update instruction/manifest files for Builds 55, 56, 58, 59 and 59.1. One current Build 60 guide/manifest is provided.
- Kept `CHANGELOG_0.9.9_PRE_RELEASE.md` and unique verification reports under `docs/` because these are engineering history, not runtime resources.
- Removed generated Python bytecode and cache folders from the source snapshot.
- Retained `compat/v0_4` intentionally: the worker still dynamically loads `legacy_app.pyw` for `LocalVulkanEngine`, `DatasetLogger`, `SynthesisDatasetManager` and `ModelTrainingLauncher`. Removing it now would break image generation and training. Its extraction is a separate migration with behavior parity tests.

## Verification executed

| Check | Result |
|---|---:|
| Main Python tests | **319 passed; 38 subtests passed** |
| Compatibility Python suite | **15 passed** |
| Python compileall | Passed |
| Strict localization audit | **15 locales × 808 UI keys; 0 unused keys** |
| Backend localization | **37 worker keys + 16 error codes synchronized** |
| Node.js contract suites | **9/9 passed** |
| TypeScript/TSX syntax transpilation | **14 files; 0 syntax diagnostics** |
| CSS structural check | Balanced 1,762 opening/closing braces |
| Project hygiene audit | **49 unique verification reports; 3 compatibility paths; 7/7 Tauri resources** |

The main Python count is lower than the Build 59.1 baseline because tests that only asserted the removed monitoring behavior were retired or replaced with removal/preservation regression contracts. The remaining main suite passed.

## Not verified

- Full `npm run build` (`tsc -b && vite build`): `node_modules` is absent; the syntax transpilation is not semantic typechecking.
- Cargo/Rust compilation and `cargo test`: `cargo` is not installed in this environment.
- Windows PowerShell 5.1 execution, PyInstaller, Tauri linking, NSIS installer, clean install/upgrade and actual app launch.
- Real GPU/VRAM reporting, driver behavior, model load/generation, all interactive workflows, visual layout and RTL on Windows.

Build 60 is a source development update, not a verified Windows executable or installer. Run the provided Windows `BUILD_TEST.bat` before `BUILD_RELEASE.bat`; stop on any test/check failure.
