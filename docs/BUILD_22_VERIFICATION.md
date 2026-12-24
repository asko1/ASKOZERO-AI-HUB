# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 22 verification

## Scope

This build corrects model-discovery defaults and Model Hub layout after the reported
`sd-cli.exe` + `flux1-schnell-Q4_K_S.gguf` preselection and misaligned local-model /
Add Connection panels. It also removes the four Rust compiler warnings reported from
the previous source snapshot.

## Changes

- Added `src/model_discovery.ts`, a pure selector that stages only an **unsaved**
  LLM connection draft from a recognized `llama-server`, Ollama executable, or
  non-image GGUF candidate.
- Image-model names are excluded from LLM candidate selection (Flux, Stable
  Diffusion, SDXL, diffusion families, DreamShaper/Pony, Kolors, PixArt, AuraFlow,
  Hunyuan Image/Video, Qwen-Image and WAN family markers).
- Image/video engines, image weights, training weights, Safetensors/CKPT and
  generic binary files are not assigned to an LLM profile based on extension
  alone. Discovery results remain visible for manual review.
- The discovery action is disabled when no supported LLM draft can be prepared;
  a localized explanation is shown instead.
- The discovery action label, loading text and no-LLM-result explanation are
  localized in all 15 supported application locales.
- Model Hub's Model Intelligence, Local Model Inventory and Add Connection
  panels have stable grid placement, responsive controls, consistent heading
  alignment and wrapping for long localized labels and paths.
- Rust source changes address the four warnings in the user-provided log:
  deprecated `fetch_update` uses the suggested `try_update`; unused error
  bindings and the unused cursor assignment have been removed.

## Automated checks executed

- Main Python test suite: **200 passed, 29 subtests passed**.
- Compatibility backend test suite: **15 passed**.
- Strict localization audit: **passed**.
- Supported locales: **15/15**; domain catalog 92 keys, shell 113, sidebar 7.
- Migrated UI catalog: **839 keys × 15 locales**, 839 references, zero unused keys.
- Backend/localized surfaces: 14 error codes, 19 Model Manager keys, 47 journal
  keys, 37 worker/native message keys, assistant prompt localization 15/15.
- Locale quality and placeholder parity: passed.
- TypeScript catalog typecheck: passed.
- Changed TS/TSX syntax transpilation: `App.tsx`, `localization.ts`, and
  `model_discovery.ts` passed without syntax diagnostics.
- Executable model-discovery selector tests: **6 scenarios passed**, including:
  - image-only `sd-cli.exe` + `flux1-schnell-Q4_K_S.gguf` returns no LLM draft;
  - a discovered llama-server does not inherit the Flux model path;
  - non-image Qwen GGUF can stage an unsaved llama.cpp draft;
  - Safetensors alone does not become an OpenAI-compatible profile;
  - image weights remain excluded;
  - Ollama stages an `ollama_native` draft without guessing a model or executable path.
- Rust structural source guard: 11 files passed; this is not a Rust compiler.

## Configuration and data safety

- `DEFAULT_CONFIG.image.enginePath` and `DEFAULT_CONFIG.image.modelPath` remain
  empty for a new installation.
- Discovery no longer persists configuration or writes media settings. A prepared
  LLM connection remains an in-memory draft until the user explicitly saves it.
- Existing persisted settings are not silently cleared on upgrade. If a previous
  build already saved `sd-cli.exe` and a Flux model into the user's config, those
  values may remain visible until the user deliberately changes them. This avoids
  deleting a configuration the user may have intentionally selected.
- The scanner and draft selector do not modify model files, chat history, datasets,
  adapters, or checkpoints.

## Not verified in this source-edit environment

- Full `npm run build` (`tsc -b && vite build`) with all React/Tauri dependencies.
- Cargo/Rust compilation and unit tests. The user's previous log showed Rust
  compilation completing and unit tests starting, but did not include the final
  `test result` line. The four warning sites were updated in source; Build 22 still
  needs a fresh `cargo test` result from the Windows toolchain.
- PyInstaller/NSIS installer, clean installation, upgrade and uninstall.
- Visual rendering of all 15 locales and RTL on the user's actual Windows display,
  DPI scaling, and window sizes.
- Live model inventory on user disks, endpoint probes, GPU loading, generation,
  Voice Studio microphone/speaker, Whisper/Piper, ComfyUI image/video workflows,
  LoRA training, persistence across real restarts, and crash recovery.

This report separates automated source checks from the real-device acceptance
scenarios in `docs/REAL_DEVICE_ACCEPTANCE.md`. It is not a release certification.

## Final package verification

The complete source archive was created at the project root (not wrapped in an
extra directory), checked with `ZipFile.testzip()`, extracted into a fresh
verification directory, and tested from that extracted copy:

- Main Python tests: **200 passed, 29 subtests passed**.
- Compatibility backend: **15 passed**.
- Strict localization release gate: **passed**.
- Model-discovery draft contract: **6 scenarios passed**.
- UI locale quality: **15 locales / 839 keys each; passed**.
- Localization catalog typecheck: **passed**.

The archive excludes build caches, `.venv`, `node_modules`, Rust `target`,
PyInstaller output and EXE/MSI artifacts. `package-lock.json` was not present in
the preparation workspace and no synthetic lockfile was created. Preserve the
lockfile already created by `npm install` in the user's Windows working copy.

## Rust compiler warnings from the user's Windows log

The source now uses `AtomicU64::try_update` in place of deprecated
`fetch_update`, discards intentionally unused error bindings without warnings,
and removes the unused cursor assignment. This is a source-level correction.
Cargo compilation and Rust unit tests still require a fresh run on the user's
Windows toolchain; the previously shared console excerpt ended before the final
Rust test summary.
