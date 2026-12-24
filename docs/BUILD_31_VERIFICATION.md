# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 31 verification

## Scope

Build 31 is a focused project-hygiene, runtime-resource and error-classification pass based on Development Build 30. It does not modify user profiles, preferences, chats, model weights, datasets, checkpoints or user-authored prompts.

## Changes

- Completed the legacy `not_found` classification path. TypeScript, Rust and Python-worker now recognize the Russian wording `Не удалось найти запрошенный файл, модель, профиль или ресурс.` and equivalent English phrases such as `could not be found` and `unable to locate` as the existing stable `not_found` category. The localized message already existed in all 15 locales, so no duplicate catalog entry was added.
- Added regression coverage for missing files, models, profiles and resources across the frontend error catalog, Python worker and Rust classifier.
- Removed `compat/v0_4/core/paths.py`: no runtime import or call referenced it; the code itself described future directories and duplicated path management that is not part of the active compatibility backend.
- Removed the unused `compat/v0_4/hardware/` package. Its only function, `get_hardware_profile()`, had no runtime call sites. Active hardware telemetry remains implemented by `python/az_worker.py` and `src-tauri/src/lib.rs`.
- Removed the empty `python/vendor/README.txt` and the worker's unpopulated vendor-path injection. The dependency preparation script does not populate that directory; it builds `python/runtime_bundle/`. The removed path could also have prepended an unmanaged package directory to Python's import search path.
- Removed the three unused direct Rust dependencies `sha2`, `thiserror` and `tokio-util` after confirming no direct crate imports or API references in the Tauri source. This removes unused manifest declarations; the actual compiled binary size impact remains unmeasured until a Windows/Rust build.
- Updated PyInstaller, Tauri resource mapping, the PowerShell release resource-copy loop and compatibility documentation to collect only the active `app`, `core` and `model_hub` compatibility runtime paths.
- Moved the Build 24/25 verification notes into `docs/` and removed the duplicate root copies of Build 26/27 reports. There is now one canonical location for all build verification notes.
- Updated the localization guide's current-state header and regenerated `docs/LOCALIZATION_INVENTORY.json` for the Build 31 source tree.
- Added `tools/audit_project_hygiene.py` to verify unique build reports, existing Tauri resource sources, required compatibility paths and absence of known retired runtime resources. It is included in developer/release build gates and Windows CI.

## Checks completed in the available environment

- Main Python suite: **238 passed, 38 subtests passed**.
- Compatibility backend suite: **15 passed**.
- Node.js contract suites: **9/9 passed**.
- Strict localization audit: **15 locales**, **816 active UI keys per locale**, **0 unused UI keys**, **15 backend error codes per locale**, **37 worker-message keys per locale**.
- Cross-runtime backend localization contract audit: passed.
- Project hygiene audit: **22 unique build verification reports**, **3 required compatibility runtime paths**, **all 6 Tauri resource sources exist**.
- Python source compilation (`compileall`): passed.
- Rust delimiter scan: passed for 11 Rust files; this is not Rust compilation.

## Remaining verification limits

Cargo/Rustc and the Windows MSVC toolchain are unavailable in this environment. Therefore `cargo test`, `cargo check`, Vite production build, Tauri linking, PyInstaller, NSIS installer creation, clean installation/upgrade, runtime telemetry on Windows, GPU-specific paths, real model loading/generation, speech/media/training workflows and RTL visual acceptance were not run. The removed Rust dependencies have not yet been confirmed against a generated Cargo dependency tree or compiled binary-size comparison.

The strict localization inventory reports **773 Rust/Python source-literal candidates** across nine files. This is a semantic-review inventory, not a count of confirmed untranslated UI messages; it includes technical diagnostics, internal matching strings, legacy defaults and third-party tool output.
