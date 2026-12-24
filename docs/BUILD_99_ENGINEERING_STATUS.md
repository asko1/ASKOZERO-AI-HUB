# Development Build 99 — engineering status

## Scope

Build 99 is an evolutionary source update on top of Development Build 98. It fixes Media Studio image-runtime path resolution and adds capability-gated resource controls without changing the Tauri command surface, frontend bridge, Worker IPC envelope, user-data roots or existing generation request shape. R2 introduced two backward-compatible image settings (`vramReserveGb` and `ramLimitGb`) with serde defaults; R3 adds no further persisted settings fields.

## Completed in source

### Media Studio / image model resolution

- Removed the filename substring deny-list that classified `v1-5-pruned-emaonly` as stale.
- Removed the OneDrive directory-name deny-list. A cloud-sync path is accepted when the filesystem reports the selected file as available.
- `configure()` now preserves explicit engine/model path values until resolution, so diagnostics can show the exact selected path.
- An explicit engine/model file or model directory is authoritative. When it is missing or invalid, resolution fails clearly rather than silently selecting a different model or executable.
- Automatic model discovery now includes SD 1.5 `.safetensors` files and retains support for `.safetensors`, `.gguf`, and `.ckpt`.
- Automatic discovery skips incomplete download artifacts and sorts candidates deterministically.
- Missing-component diagnostics include the configured path when the user explicitly selected one.

### VRAM-aware generation and recovery

- The image adapter queries the selected CLI's `--help` output once per executable identity and passes memory-management flags only when that exact engine advertises them. No backend is inferred from the GPU vendor/name.
- When supported, `--max-vram -1` reserves approximately 1 GiB from the engine's startup free-VRAM snapshot. This is a relative reserve, not a hard-coded total-VRAM assumption.
- Only explicit accelerator allocation failures trigger automatic retries. The adapter retries at 75% and then 50% of the requested internal dimensions, aligned to the engine's 64-pixel grid.
- On reduced-resolution retries, `--offload-to-cpu` is added only when advertised by the selected engine. Existing CLIP/VAE CPU and VAE tiling settings remain in force.
- The generated image is resized to the user's requested output dimensions. A localized Worker event reports the internal fallback resolution; the application does not silently present it as native-resolution generation.
- If all retries fail, the diagnostic reports the attempted internal sizes. Non-GPU failures do not trigger resolution fallback.
- Existing FLUX preferred fallback, auxiliary-file discovery, output paths, cancellation/progress handling, and engine-default backend policy are retained.

### Regression protection

- Added dedicated tests for explicit SD 1.5 selection, automatic SD 1.5 discovery, explicit directory discovery, OneDrive-style path names, explicit missing-path behavior, deterministic candidate filtering, supported extensions and path-specific diagnostics.
- Added ADR-0099 documenting the decision, rejected alternatives, consequences and rollback.
- Promoted Build 98 update instructions to `docs/archive/` and made Build 99 instructions the current root update guide. A first-run build preflight now safely migrates a stale root-level Build 98 guide left by in-place ZIP extraction, preserving any differing content.

## Architecture and compatibility boundaries

- No Tauri command, frontend bridge, Worker IPC envelope/fields or protocol version was changed. R2 introduced `vramReserveGb` and `ramLimitGb` as backward-compatible persisted image settings with serde defaults; R3 adds no further config fields. Existing versioned Worker message catalogs were extended only with localized status keys where required.
- No model weights, user datasets, LoRA adapters, checkpoints, workspaces, generated media, settings or chat history are included, moved, renamed or migrated.
- The image adapter continues to use the selected `sd-cli` build's default backend behavior. Build 99 does not claim that a GPU name proves Vulkan/CUDA/DirectML support and does not hardcode a backend without a capability contract.
- Build 98 ASKO PROTECTOR, Storage refresh, Media Studio preview, localization catalogs and Live Workspace behavior are retained unchanged.

## Preparation-environment verification

See `docs/BUILD_99_VERIFICATION.md` for the exact commands/checks executed in the packaging environment and all limitations. Passing source tests does not certify Windows/MSVC/Tauri packaging or real-device GPU generation.

## Acceptance still required on the target Windows PC

- Run `BUILD_TEST.bat`; stop on any failure.
- Launch the test app and configure the known `sd-cli.exe` and SD 1.5 model using their absolute paths.
- Generate an image and verify prompt, negative prompt, dimensions, steps, CFG, output location, progress, cancellation and diagnostic journal.
- Verify a missing explicitly selected engine/model is reported without silent fallback.
- Complete Build 98 ASKO PROTECTOR, Storage, Media Studio preview, localization and Live Workspace acceptance.
- Run `BUILD_RELEASE.bat` only after all automated and manual acceptance checks pass.


## Development Build 99 R3 — compact Media Studio and resource tuning

### Media Studio UX

- Removed the two large image/video engine cards from Settings and consolidated their useful controls into one compact, collapsed-by-default Engine & resources disclosure in Media Studio. The disclosure follows the active Image/Video mode.
- Kept engine executable, model, auxiliary component, output folder, video server and workflow paths independently editable and persisted. Advanced controls and optional components remain collapsed until requested.
- Added responsive compact path/resource grids and concise labels. Native tooltips explain path fields, memory semantics, CPU offload and performance trade-offs.
- Kept video workflow resources explicitly server/engine-managed; local image RAM/VRAM controls are not claimed to control a remote workflow server.

### Hardware-aware image resource tuning

- Added a recommendation helper based on the existing hardware inventory and current runtime telemetry. It avoids summing VRAM across multiple adapters unless the active adapter can be identified.
- For unknown GPU capacity, VRAM budgeting remains automatic (`0`) instead of guessing a reserve. For known adapters, the recommendation chooses a conservative free-VRAM reserve.
- Added a host-RAM budget based on detected total/available RAM. The UI explains that `--max-ram` limits managed model-weight buffers only, and the adapter passes it only when the selected engine advertises the option.
- Added hardware-dependent conservative VAE tiling / CLIP-on-CPU / VAE-on-CPU recommendations for unknown or <=8 GiB configurations. Recommendations are applied only after an explicit user action; existing preferences are not silently overwritten.
- No GPU backend is inferred from adapter name. The selected engine's advertised options remain authoritative.

### Regression protection

- Added `tools/test_media_studio_settings.cjs` for Settings removal, Media Studio placement, responsive/tooltip contracts, hardware recommendations, multi-GPU uncertainty, 15-locale parity and Rust/Worker/runtime option forwarding.
- Extended image-runtime tests for `--max-ram` capability gating and resource-bound normalization.
- Added localized `settingsImageVaeTilingLabel`; updated the generated localization inventory to 975 UI keys across 15 locales.
- Added ADR-0100 for compact Media Studio engine ownership and resource recommendations.

See `docs/BUILD_99_VERIFICATION.md` for exact preparation checks and limitations.
