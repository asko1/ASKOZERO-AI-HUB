# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 23 verification

## Scope

Build 23 continues from Development Build 22. The work focuses on neutral first-run defaults, blank-preserving numeric inputs, clearer model-generation preconditions, removal of default voice components, and reliable resource monitoring.

## Changes

### Neutral defaults and model selection

- First-run endpoint and connection-name fields start empty. The model catalog search starts empty instead of carrying a provider/model-specific search term.
- New model profiles have an empty endpoint and model path. GPU layers default to `-1` (automatic), not `0` (CPU-only).
- A generation check is blocked with a localized instruction when the profile has no selected model and the available catalog cannot resolve exactly one candidate. This avoids sending an ambiguous profile to the backend and returning a generic invalid-input error.
- Numeric fields for seeds, validation split, GPU/CPU offload values and resource settings use a blank-preserving controlled input. An empty edit is not immediately converted to zero by `Number(value) || 0`.

### Voice and media neutrality

- Voice component/model fields remain empty on a clean install. Entering Voice Studio no longer launches a component scan or automatically populates executable/model paths.
- Removed the built-in one-click speech-model download command and its progress event.
- Removed the voice-specific model-discovery selector; the UI directs the user to the shared Model Hub search. Users must explicitly browse to an executable/model file.
- User-facing labels and diagnostics use generic speech-recognition/synthesis and workflow-server language. No particular speech model, image model or media server is selected or advertised as the built-in favorite.
- Media workflow settings now use the neutral internal adapter ID `workflow_api`. Version-9 configurations migrate the former internal ID while preserving existing endpoint/workflow paths.

**Implementation limitation:** the current local speech execution path still uses the legacy command-line argument contract internally. The UI and defaults are neutral, but this build does not yet introduce a fully vendor-neutral speech adapter manifest/argument-template system. That is a separate engineering step; the source-level work here does not claim that arbitrary speech executables are interchangeable.

### Monitoring

- New configurations enable monitoring across all eight application sections.
- A version-10 config migration enables all sections when a version-9 configuration had an empty monitor scope; non-empty user-selected scopes are preserved.
- Sampling interval is 2.5 seconds. The Rust worker call has an 8-second timeout.
- Sampling failures are retained and exposed as a tooltip instead of silently leaving the panel looking inactive.
- If `psutil` is missing from a custom Python runtime, Windows CPU/RAM counters are used as a fallback. GPU readings remain unknown when the selected driver interface does not provide them; no synthetic values are displayed.

### Numeric inputs and helper copy

- Numeric fields preserve an empty draft while editing, rather than snapping back to zero.
- Storage helper copy now clearly states that folders are created only after an explicit action and that cache cleanup is limited to temporary cache contents.
- Voice privacy copy explains that recognized text is inserted for review and is not automatically sent.

## Automated checks executed

- Main Python test suite: **204 passed, 29 subtests passed**.
- Compatibility backend suite (`PYTHONPATH=compat/v0_4`): **15 passed**.
- Strict localization release gate: **passed**.
- UI locale quality: **15 locales, 818 UI keys each; passed**.
- Python syntax compilation for `python/az_worker.py`: **passed**.
- Source-contract coverage includes voice no-auto-selection, neutral defaults, generation preconditions, monitoring defaults/migration, and native telemetry fallback.

## Not verified in this source-edit environment

- Cargo/Rust compilation and Rust unit tests: Rust toolchain is not installed in this environment.
- Full `npm run build` / Vite production build: project npm dependencies are not installed in this environment. A global `tsc` invocation was attempted but could not resolve React/Tauri dependencies; its missing-module errors are environmental and do not constitute a successful frontend build.
- PyInstaller worker packaging, NSIS installer, clean installation, upgrade and uninstall.
- Physical Windows CPU/GPU monitoring, microphone/speaker operation, actual voice component compatibility, endpoint/model generation, video/audio workflow execution, training, and visual/RTL validation.

## Data-safety notes

- Existing user files, models, datasets, checkpoints, chat history and logs are not deleted or moved.
- Existing configured endpoints and workflow paths are retained during the version-9 to version-10 migration.
- The monitor migration only changes an empty version-9 monitor scope to the all-sections default. Non-empty monitor preferences are preserved.
- Voice executable/model paths are not populated by discovery or download. No speech model is installed or bundled by this change.

This report distinguishes source-level tests from the real-device acceptance scenarios. Build 23 is a development build, not a release certification.
