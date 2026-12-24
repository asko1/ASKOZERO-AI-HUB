# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 32 verification

## Scope

Build 32 is a targeted correctness pass based on Build 31. It fixes a confirmed locale-ID assignment defect and adds a defensive success gate to real-generation verification. It does not modify user data, profiles, settings, model files, chats, prompts, datasets, checkpoints or credentials.

## Changes

### `appliedToHub` locale binding

The `COPY` catalog in `src/localization.ts` had 15 `appliedToHub` strings, but the first 11 locale IDs were assigned the next language's text in a cycle. The defect was confirmed by reading each locale block by its key, not by relying on file order.

- Correctly rebound the existing translations for `ru`, `en`, `zh`, `hi`, `es`, `ar`, `fr`, `bn`, `pt`, `id` and `ur`.
- Left `de`, `ja`, `pcm` and `arz` unchanged because their values were already correctly assigned.
- No translation key was added, no copy was machine-translated, and no text was discarded.
- Replaced the former test, which checked only message order, with a locale-ID-aware test for all 15 IDs and their expected opening text. This specifically guards against a future cyclic rotation.

### Real-generation success contract

`src-tauri/src/chat.rs` was inspected directly. The current helper:

- rejects a profile without a selected model;
- returns an error on transport, HTTP, JSON or empty-text failure;
- returns a successful JSON object with `verified: true` only after a non-empty model response;
- exposes only safe metadata and does not persist the test response to chat history.

`src-tauri/src/lib.rs::verify_model_generation` forwards the successful JSON result or a localized error and records the corresponding event. No `Ok(verified=false)` path exists in the current helper implementation.

`src/App.tsx::verifyProfileGeneration` now validates the received result before caching it or showing success: `verified` must be exactly true; `modelName` must be non-empty; `responseChars` must be a positive safe integer; and `durationMs` must be finite and non-negative. Invalid/unverified results show the existing localized failure message and are not cached as successful.

## Checks completed

- Main project test suite: **239 passed, 38 subtests passed across two completed invocations**. The combined invocation stalled in this environment, so the two components were run independently.
  - Non-localization main suite (`tests/` excluding `test_localization_contracts.py`): 207 passed, 38 subtests passed.
  - Localization contracts (`test_localization_contracts.py`): 32 passed.
- Compatibility backend suite: **15 passed**.
- Node.js contract suites: **9/9 passed** (`tools/run_node_contract_tests.cjs`).
- Strict localization audit (`python tools/audit_localization.py --strict-ui`): **passed**, 15 locales, 816 active UI keys per locale, 0 unused UI keys; backend errors, worker messages, Model Manager, journal, shell and sidebar parity checked.
- UI locale quality: **passed**, 15 locales and 816 UI keys each; placeholder parity and reviewed technical/cognate matches checked.
- Model Manager localization: **passed**, 15 locales, 19 keys.
- Project hygiene audit: **passed**, 23 unique build verification reports, 3 required compatibility runtime paths, all 6 Tauri resource sources present.
- Python compileall for `python/` and `compat/v0_4/`: **passed**.
- Rust delimiter scan: **passed for 11 source files**; this is structural validation, not Rust compilation.
- TypeScript syntax transpilation for changed `src/App.tsx` and `src/localization.ts`: **passed** using the available global TypeScript compiler API. This is syntax validation, not a full React project typecheck.

## Additional source review

The reported concern that `tests/test_rust_source_contracts.py` was cut off at `fn detects_ll` was checked against the actual source archive. The file is complete, includes its remaining test methods and ends with `unittest.main()`; no repair was needed.

## Not verified

- Rust compilation/tests (`cargo test`, `cargo check`) and Windows MSVC/Tauri linking.
- Full React TypeScript semantic typecheck and Vite production build (project-local dependencies are not installed).
- PyInstaller worker bundle, NSIS installer, clean Windows install/upgrade/uninstall.
- Live model generation and real hardware monitoring on Windows.
- Visual review of all 15 locales, especially RTL (`ar`, `ur`, `arz`).

Build 32 is a source development build, not a Windows release candidate.
