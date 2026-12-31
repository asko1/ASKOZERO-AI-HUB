# Quality report — ASKOZERO AI Hub 0.9.9 / Development Build 115 R22

## Scope

R22 is a focused correction over R21. It fixes a regression test failure in the Rust native-command panic boundary for chat and deep synthesis. The GPU permit wait and cancellation paths are now protected by `protect_native_command`; cleanup is centralized after the protected operation.

## Changes

- `chat_stream`: moved the shared GPU-gate wait, queue cancellation, managed-server preparation, chat streaming and bounded OOM recovery inside `protect_native_command`.
- `deep_synthesis`: moved the GPU-gate wait, cancellation handling and synthesis operation inside `protect_native_command`.
- Removed cancellation-path calls to `unregister_request_cancellation` from inside the pre-protection path. Both commands now unregister exactly once after the protected operation returns.
- Preserved normal cancellation results, shared GPU-gate semantics and RAII release of the GPU permit.
- No UI, model mapping, theme, configuration schema, persisted data, runtime dependencies or release resources were changed by this correction.

## Verification performed in this environment

| Check | Result |
|---|---:|
| `tests/test_runtime_generation_contracts.py` | **21 passed** |
| Focused Runtime/Rust/Qwen/Coordinator/Media Studio Python regression group | **122 passed** |
| Node.js contract scripts | **25/25 passed** |
| UI localization quality | **15 locales; 990 UI keys each; placeholder parity passed** |
| Release metadata synchronization | **Passed — Build 115 R22** |
| Python compileall (`python` and `tests`) | **Passed** |
| Project hygiene/resource audit | **Passed** |
| Release metadata synchronization | **Passed — Build 115 R22** |
| Source archive / update overlay comparison | **Passed — overlay reproduces the full source tree** |

## Verification boundaries

- A complete `python -m pytest -q` run was attempted in this preparation environment but exceeded the tool execution limit after partial progress. No full-suite pass is claimed here. The user's reported run before the fix had 670 passed, 1 failed, 1 skipped; the specific failing contract now passes, and the complete runtime-generation file passes 20/20.
- Rust/Cargo are not installed in this preparation environment. Rust compilation and Rust unit tests were not run. Python source-contract tests and Rust structural checks are not substitutes for compilation.
- Project-local npm dependencies are not installed. No dependency-backed Vite production build, Windows Tauri/WebView2 launch, MSVC build, NSIS installer or target-device runtime test was performed.
- Target-PC `BUILD_TEST.bat` and `BUILD_RELEASE.bat` remain required. This package is source-only, not a prebuilt EXE or Setup installer.

No model weights, user datasets, adapters/checkpoints, generated media, chat history, credentials or user-selected data root are included or modified.
