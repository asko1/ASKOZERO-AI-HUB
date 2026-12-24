# Development Build 73 — verification report

## Scope

Windows PowerShell 5.1 external-process stderr handling in the developer and release build runners. Base source: Development Build 72. The compact Training Manager / Native LoRA Trainer from Build 72 is retained unchanged.

## Automated checks completed

- Complete Python suite: **368 passed, 38 subtests passed**. `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` was used in the preparation container because its globally installed pytest plugins otherwise kept the process alive after all tests had completed; disabling plugin autoload did not skip tests.
- Release-layout / build-script regression tests: **33 passed**.
- Node.js contract suites: **10/10 passed**.
- Strict localization audit: **15 locales, 837 UI keys per locale**, zero unused UI keys; placeholder parity and RTL locale presence passed.
- Backend localization parity passed: 37 worker-message keys and 16 stable error codes across TypeScript, Python and Rust.
- Project hygiene audit passed: 62 unique verification reports, 3 migrated Python runtime modules and 8 Tauri resources present.
- Python compileall passed.

## Change details

- `Invoke-Checked` in both `tools/build_test.ps1` and `tools/build_release.ps1` now temporarily sets `ErrorActionPreference` to `Continue`, merges stderr into the streamed output pipeline, restores the prior preference in `finally`, and uses `$LASTEXITCODE` as the sole process success/failure signal.
- Build Test's `npm ls --depth=0` probe now safely merges/suppresses native output and checks the actual process exit code.
- A regression contract verifies both scripts contain the stderr-safe invocation and the npm probe uses the safe process-exit check.

## Not verified in this environment

- Windows PowerShell 5.1 execution, npm dependency installation on the user's machine, and Windows command-line behavior must be confirmed by rerunning `BUILD_TEST.bat`.
- Cargo/Rust MSVC compilation, Vite production bundling, Tauri WebView startup and Windows release packaging are not run in this preparation environment.
- If npm itself returns a non-zero exit code (for example due to network, registry or dependency resolution failure), Build Test will now report the genuine failure with its exit code instead of failing merely because of a `npm notice` stderr line.

## User data and runtime impact

No model files, `training_env`, `.venv`, workspace, AppData, server lifecycle, chat behavior, Training Manager behavior or localization catalog are changed by Build 73.
