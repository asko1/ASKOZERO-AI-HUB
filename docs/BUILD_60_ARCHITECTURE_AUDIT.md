# ASKOZERO AI Hub — Build 59.1 architecture audit and rebuild map

## Executive finding

The project has a solid set of domain capabilities, but ownership is concentrated in a few oversized orchestration files and a legacy Python monolith. The right response is a moderate boundary cleanup, not a large-scale micro-module rewrite. Preserve all eight existing application sections and all existing user workflows while moving only code with a clear responsibility boundary.

## Current application surface

The primary navigation in `src/App.tsx` contains eight sections:

1. Chat
2. Studio (image/media workflows)
3. Voice
4. Training
5. Models / Model Hub / Model Intelligence
6. Journal
7. Settings
8. About

All eight must remain, including their existing subpanels, controls, charts, labels, actions, dialogs and responsive behavior. A redesign is not permission to remove functionality or replace real handlers with placeholders.

## Measured high-density files in Build 60 working tree

| File | Lines | Approx. size | Current responsibility |
|---|---:|---:|---|
| `src/App.tsx` | 2,750 | 267 KiB | Shell, navigation, global state/events and all eight page bodies |
| `src/styles.css` | 3,000 | 172 KiB | Global and page styling |
| `src/ui_localization.ts` | 900 | 819 KiB | Migrated localized UI catalog for 15 locales |
| `src/localization.ts` | 264 | 213 KiB | Domain/shell localization |
| `src-tauri/src/lib.rs` | 3,257 | 175 KiB | Tauri commands, hardware inventory and orchestration |
| `src-tauri/src/tasks.rs` | 1,978 | 107 KiB | Worker/process execution, journal and task lifecycle |
| `src-tauri/src/chat.rs` | 1,031 | 55 KiB | Chat transport and response handling |
| `python/az_worker.py` | 1,412 | 73 KiB | Worker CLI and image/video/audio/training operations |
| `python/launch_config_evaluator.py` | 838 | 46 KiB | Model metadata/resource evaluation |
| `compat/v0_4/app/legacy_app.pyw` | 9,548 | 449 KiB | Legacy Tk UI plus still-used image/training classes |

The goal should not be to make every file tiny. Split by durable ownership boundaries and keep related behavior together. Keep the 15-locale catalog centralized until there is a measured, maintainable domain split; never split it into one file per key or component.

## Confirmed dependency and cleanup map

### `compat/v0_4` is still active

`python/az_worker.py::load_legacy_module()` loads `compat/v0_4/app/legacy_app.pyw` dynamically using `SourceFileLoader`. The current worker uses these classes:

- `LocalVulkanEngine` for image generation (`handle_generate`)
- `DatasetLogger`, `SynthesisDatasetManager` and `ModelTrainingLauncher` for training (`handle_train`)

The legacy module imports Tkinter, `PIL.ImageTk`, `core.generation`, `core.training` and the old `model_hub.adapters` module. This causes a large legacy UI module and its compatibility imports to be bundled even though current worker execution only needs a small set of non-UI classes/helpers.

Build configuration still collects the app file, `core` and `model_hub` from `python/az_worker.spec`, `src-tauri/tauri.conf.json` and `tools/build_release.ps1`. `tools/audit_project_hygiene.py` enforces these paths.

**Decision:** do not delete `compat/v0_4` yet. Extract the four active classes and only their required helpers into a small number of current Python modules. Add behavior-parity tests for image generation and training. Then remove the dynamic loader, Tkinter/PIL.ImageTk hidden imports, old adapter package and compatibility resource entries only after tests and live acceptance pass. Keep the old compatibility test suite until its scenarios have equivalents in the new test locations.

### Historical update files and engineering history

Build-specific root update instructions/manifests for Builds 55, 56, 58, 59 and 59.1 are not referenced by app runtime or build scripts; they have been removed from the active root. Build 60 provides the single current instruction/manifest. Keep the changelog and the 49 unique `docs/BUILD_*_VERIFICATION.md` reports as engineering history; they are not in the Tauri runtime resource map. Generated Python caches are excluded from the source archive.

## Monitoring removal boundary

Build 60 removes continuous monitoring only:

- 2.5-second CPU/GPU/RAM polling and its in-flight guard
- top-bar resource strip and its Settings/About surfaces
- Rust `get_system_metrics` command
- Python worker `metrics` command and the old CPU/RAM poller
- monitor-only localization and CSS rules
- persisted `monitorSections` setting (schema 12 ignores and drops this obsolete key)

The following are deliberately retained:

- one-shot `get_hardware_inventory`
- one-shot GPU/VRAM snapshot used by explicit model launch assessment
- `launch_config_evaluator.py` and `assess_local_model`
- QA status refresh (paused when the document is hidden)
- process/task journal, managed-server lifecycle records and generation verification

Do not remove the evaluator's telemetry input fields just because their name contains “telemetry”: they are request-scoped hardware data used in resource estimation, not background polling.

## Moderate target architecture

### Frontend

Keep `App.tsx` as the application shell, navigation host and global orchestration owner. Move only complete page/workspace boundaries into roughly 6–8 feature workspaces, not dozens of atomic files:

- Chat workspace (including a dedicated copyable code view for code-shaped model messages)
- Studio workspace
- Voice workspace
- Training workspace
- Model Hub + Model Intelligence workspace (one owner for profile edits, evaluation and save/apply consent)
- Journal/diagnostics workspace
- Settings/About workspace or two pages if their shared state does not justify coupling
- A compact shared UI layer for the shell, fields, dialogs and status displays

Preserve all existing 8 nav IDs. Keep localization keys and accessibility contracts intact. Extract styles by workspace in a small number of stylesheets only if selectors can be moved without breaking cascade order; do not convert every component into its own CSS file.

### Rust/Tauri

Keep `lib.rs` as a manageable command registration/facade. Move command implementation groups only where ownership is coherent (for example one-shot hardware inventory and model runtime), retaining the existing `tasks.rs`, `chat.rs`, `model_hub.rs`, `config.rs` and `qa_core.rs` boundaries. Avoid a one-command/one-file layout. Preserve error codes, IPC payloads, command names, resource bounds and startup behavior.

### Python

Keep `az_worker.py` as the CLI/event contract entrypoint. Extract the compatibility-only image engine and training/dataset services into a small number of maintained modules after a call-graph pass. Keep `launch_config_evaluator.py` as the single resource-analysis implementation; do not create a second estimator or a separate hardware scanner that duplicates `get_hardware_inventory`.

## New UI concepts already agreed

- **Model Intelligence:** automatic profile proposal plus a full expert editor. The UI previews a diff and explains warnings; applying/saving a new profile requires explicit user approval. Existing profiles are never silently overwritten. Parameter availability is derived from the selected engine's actual `--help`/capabilities, not from a universal guessed list.
- **Diagnostics console window:** implement as an optional second Tauri webview window styled like the existing terminal aesthetic, using the existing `processes.jsonl` journal and `az:journal-entry`, `az:task-event`, `az:task-started`, `az:task-finished` and `az:server-exited` events. Do not spawn a second logging daemon or duplicate the journal. Keep secrets redacted and bound the rendered history.
- **Chat code presentation:** detect fenced code in assistant messages and render a separate code viewer with language label and copy action. Preserve the source message and normal prose; do not route arbitrary assistant text into a shell for execution.

## Mandatory preservation/acceptance rules

- No changes to the persisted meaning of existing endpoints/profiles, user paths, prompts, chat history, datasets, checkpoints, model weights, media output or workflows.
- Add migration only when required; test old config and backup recovery.
- Each moved behavior gets old-vs-new parity or equivalent behavioral regression tests before deleting its prior implementation.
- No automatic model loading, profile overwrite, command execution or settings application without explicit user action.
- All 15 locales and RTL layouts remain supported.
- A source test pass is not a Windows release. Require full npm typecheck/Vite build, Cargo test/check, PowerShell 5.1, PyInstaller, Tauri/NSIS, clean install/upgrade and real-device workflow acceptance.
