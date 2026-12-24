# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 62 verification

## Scope

Build 62 is a targeted source correction based on Build 61. The user reported three Rust `E0425` errors at the expert CPU/batch settings test in `src-tauri/src/tasks.rs`: the test module called `llama_runtime_options`, but that helper was not imported into the module scope.

## Change

Added `llama_runtime_options` to the `use super::{...}` import list inside `diagnostic_payload_tests`. The helper remains private to the parent `tasks` module; child test modules can import it through `super::`. This directly resolves the reported name-resolution issue without changing runtime behavior.

## Checks run in this environment

- Python suite: **330 passed, 38 subtests passed**.
- Strict UI/localization audit: **passed**, 15 locales and 816 UI keys per locale; 0 unused UI keys.
- Project hygiene audit: **passed**, 50 unique verification reports, 2 migrated runtime modules and 7 Tauri resources.
- Backend localization contract audit: **passed**, 37 worker-message keys and 16 error codes synchronized across TypeScript, Python and Rust.
- Node.js contract suites: **9/9 passed**.
- Python `compileall`: **passed**.
- Source inspection confirms the test module imports `llama_runtime_options` from its parent module.

## Not run / acceptance boundary

- Cargo/Rust unit tests and Tauri compilation were **not run** because `cargo` and `rustc` are not installed in this environment.
- Windows PowerShell `BUILD_TEST.bat`, Vite production build, PyInstaller, NSIS packaging, actual Windows launch and model workflow acceptance were **not run** here.
- The reported missing-import cause is corrected in source, but successful Windows Rust compilation has not been independently confirmed.

## User validation

Extract this full archive over the existing source root, run `BUILD_TEST.bat`, and stop if any check fails. Run `BUILD_RELEASE.bat` only after all checks pass and the development app remains usable. Build 60 remains the last user-confirmed working Windows build until Build 62 passes acceptance.
