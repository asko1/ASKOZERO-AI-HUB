# ASKOZERO AI Hub — Build 61 architecture audit

## Baseline and intent

Build 61 is based on Build 60, which the user confirmed starts successfully, runs a connected model, detects the PC hardware, and writes the process journal with the continuous resource monitor removed. Build 61 is a source-level increment; its own Windows acceptance remains outstanding.

The goal is controlled cleanup and capability extension, not a rewrite that discards existing screens. All eight primary areas remain: Chat, Studio, Voice, Training, Models, Journal, Settings and About.

## Compatibility runtime migration

The previous `compat/v0_4/app/legacy_app.pyw` was a large Tkinter monolith dynamically loaded by the worker through `SourceFileLoader`. The active image/training execution path needed several classes from it, so deleting the folder without extraction would have broken features.

Active code was separated into two cohesive, headless runtime modules:

- `python/image_runtime.py`: image-generation engine adapter and its runtime helpers.
- `python/training_runtime.py`: dataset logging, synthesis dataset management, training launch and associated CLI/safety helpers.

The worker now imports these modules directly. The old `compat/` source tree, Tkinter monolith and dynamic loader are removed from the current source/runtime package. PyInstaller, Tauri resource declarations, release/test scripts, CI and project hygiene checks reference the migrated modules. Compatibility regression tests were moved into the primary `tests/` suite.

**Important retained boundary:** the Rust configuration migration for the user's legacy saved data/workspace (the `v0_4` data migration path) remains. It is not the deleted source-code compatibility directory and must not be removed as part of this cleanup.

## Model selection behavior

The global quick model selector and refresh controls are suppressed only while Model Hub is the active page. Each Model Hub profile keeps its own model selector, which is the authoritative choice for that connection. The global selector is retained on other pages. The synthesis final-model selector remains because it is a separate workflow choice, not a duplicate of the active chat connection.

## Model Intelligence and runtime settings

The evaluator still performs one-shot inventory/model assessment; no continuous hardware telemetry is reintroduced. It can draft conservative CPU/batch/context/offload starting values from available hardware and model metadata. These values are estimates, not benchmarked optimal values. New profile fields `threads`, `threadsBatch`, `batchSize` and `ubatchSize` default to `0` so existing configurations retain engine-default behavior. The configuration schema remains version 12; serde defaults keep old profiles loadable.

The launcher checks the selected llama-server executable's help output before passing optional flags. If a flag is unavailable, the runtime omits it instead of sending an unsupported argument. Applying a recommendation only changes the frontend draft; profile saving is a separate user action. Weight quantization metadata is read from GGUF when available; the application does not re-quantize or modify user model files. KV-cache K/V quantization is a distinct runtime option.

## Chat code surfaces

Fenced Markdown code blocks are separated from prose and shown in their own copyable code surfaces. Code remains inert text and is never executed by the UI. The current increment uses a monospace view and copy action; syntax highlighting is not included. Text outside fenced blocks remains in the existing Chat rendering path.

## Diagnostics console

`START_ASKOZERO_WITH_DIAGNOSTICS.bat` opens a separate PowerShell console and launches the application. The PowerShell script tails the application's existing `processes.jsonl` journal and formats new task/process events. It does not collect CPU/GPU/RAM continuously, create a second journal or add another application-side worker. Journal content continues to use the existing diagnostic sanitization path.

## Localization banner and interface consistency

The About-page notice describing the 15-language interface and the response-language caveat has been removed from the UI and all 15 locale catalogs. The first visual consistency pass reduces decorative gradients/glows and standardizes surfaces, buttons, panels and navigation while retaining the existing dark teal/emerald identity. No top-level page was removed. This is not a claim that every screen has completed visual acceptance: responsive, narrow-window and RTL checks still require Windows testing.

## Packaging and duplicate avoidance

No new third-party runtime dependency was introduced. The new image/training modules are included by the existing Python bundle flow and Tauri resource map. The diagnostics console uses the existing process journal. The Model Hub keeps a single authoritative per-profile model selection on its page. The old historical reports remain under `docs/`; old root-level update instructions/manifests are not retained as current release entry points.

## Remaining engineering work

- Complete Windows Cargo/Tauri, Vite, PyInstaller and NSIS build checks.
- Exercise local model loading/generation, image generation, training, voice and media pipelines on the target machine.
- Review every page, chart, row, text block, control, tab and subtab at supported window sizes and all RTL locales.
- Evaluate additional engine-specific expert options (for example multi-GPU split or NUMA) only after inspecting the selected engine's capability output and without introducing duplicate abstractions.
- Do not claim a fully redesigned UI or certified Build 61 runtime until those checks pass.
