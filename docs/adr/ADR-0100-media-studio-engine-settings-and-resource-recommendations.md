# ADR-0100: Compact Media Studio engine controls and hardware-aware resource recommendations

- Status: Accepted for Development Build 99 R3
- Date: 2026-12-23
- Scope: Media Studio UI, persisted image settings and capability-gated image Worker arguments

## Context

The two large image/video engine cards in Settings split configuration away from the workflow that consumes it and occupied substantial vertical space. Users also needed a compact way to tune GPU/RAM pressure and understand recommended values for the detected hardware. Video workflows may execute on a remote ComfyUI or other server, so local image-runtime resource controls must not be represented as controlling that remote host.

## Decision

1. Remove the separate image/video engine cards from Settings. Place their existing path and endpoint/workflow controls in one collapsed-by-default disclosure in Media Studio, whose contents follow the selected Image/Video mode. Keep advanced options and optional model components separately collapsed.
2. Keep engine executable, model, auxiliary model files, output path, video server and workflow paths independent in the existing configuration model. Do not move model files or alter user-data roots.
3. Add a hardware-aware recommendation helper that uses existing RAM/GPU inventory and runtime telemetry. Do not sum VRAM from multiple adapters unless telemetry identifies the active adapter. If GPU capacity is unknown, recommend engine-managed VRAM budget (`0`).
4. Expose a GPU free-memory reserve, not a claim that memory is allocated to ASKOZERO. The image adapter maps it to the selected engine's negative `--max-vram` reserve syntax only if that engine advertises the option.
5. Expose a host RAM budget only for engines advertising `--max-ram`; document that it limits managed model-weight buffers, not all process memory. `0` leaves the decision to the engine.
6. Recommend conservative VAE tiling and CLIP/VAE CPU placement for unknown or <=8 GiB VRAM profiles. Apply recommendations only after an explicit user action.
7. Treat video server memory as server/engine-owned and display a localized note rather than exposing misleading local GPU/RAM controls.
8. Use compact responsive styling and contextual tooltips. Keep all new UI strings in the 15-locale catalog.

## Alternatives considered

- Keep engine cards in Settings and duplicate shortcuts in Media Studio: rejected because it retains duplicate ownership and consumes more space.
- Present a hard GPU allocation slider: rejected because the runtime option is a reserve from currently free VRAM, not a guarantee of allocated memory.
- Sum all detected GPUs to recommend one budget: rejected because adapters may be independent and not jointly usable by the selected engine.
- Force local RAM/GPU limits on video workflow servers: rejected because those workflows may run remotely and own their own resource policy.

## Consequences

- Settings becomes less crowded and Media Studio owns the configuration for its workflows.
- Existing persisted settings remain the source of truth; no new Tauri command or Worker IPC schema is required for the resource settings already introduced in R2.
- Recommendations are advisory, capability-gated and non-destructive. Unknown hardware remains automatic.
- Users may need to open the disclosure to reach engine paths; a compact summary shows the active engine/model/server identity.

## Validation and rollback

- Validate 15-locale parity, Media Studio placement, Settings removal, responsive styles, tooltip presence, multi-GPU uncertainty and runtime option gating with automated tests.
- Run Windows BUILD_TEST and the R3 Media Studio acceptance matrix before Release.
- Rollback by reverting the R3 Media Studio component/styles/localization/helper changes; existing settings fields default to engine-managed behavior and remain backward-compatible.
