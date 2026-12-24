# Development Build 99 R3 — verification report

Verification date: 2026-12-23

## Scope

Build 99 R3 adds a compact Media Studio engine/resource disclosure and hardware-aware image-runtime memory recommendations on top of R2. The two large image/video engine cards are removed from Settings and consolidated into a collapsed-by-default control in Media Studio. Existing image/video settings remain independently stored. The source update preserves Build 98 ASKO PROTECTOR, Storage refresh, stage preview and Live Workspace behavior, plus R1/R2 model-path and VRAM-recovery corrections.

## R3 implementation

- Moved image engine, main model, auxiliary component and output-path controls into Media Studio's compact disclosure; moved video engine/server/workflow/output controls into the same disclosure under Video mode.
- Kept the disclosure collapsed by default; advanced settings and auxiliary model components remain separately collapsed.
- Added concise responsive styling for path grids, resource controls and recommendation row; added native help tooltips to all resource and engine tuning controls.
- Added a hardware-aware recommendation helper using existing hardware inventory and runtime telemetry. It does not sum VRAM from multiple unidentified adapters. When GPU capacity is unknown, it recommends automatic engine-managed VRAM budgeting (0).
- Added a GPU free-memory reserve control and an optional host-RAM budget. Tooltips clarify that GPU reserve is not memory allocated to ASKOZERO and the RAM limit applies only to managed model-weight buffers when the selected engine advertises `--max-ram`.
- Added conservative VAE tiling / CLIP-on-CPU / VAE-on-CPU recommendations for unknown or <=8 GiB VRAM configurations; these are applied only after the user selects Apply recommendation.
- Video workflow resources remain server/engine-managed; the UI explicitly does not claim control over a remote server's GPU or RAM.
- Added the localized VAE tiling label and maintained 15-locale parity.

## Preparation-environment checks completed

- Node.js contract suites: **16/16 passed**, including the new Media Studio settings/resource recommendation contract.
- Focused Python regression set: **77 passed, 23 subtests passed**. It covered image VRAM fallback, model-path resolution, image diagnostics, file-hygiene migration, Worker behavior and backend error contracts.
- Strict localization audit: **15/15 locales**, 975 migrated UI keys, zero unused keys, 17 backend error codes and 41 Worker message keys; placeholder parity passed. RTL catalog coverage includes `ar`, `ur` and `arz`.
- Project hygiene audit passed: 96 unique verification reports, 3 migrated Python runtime modules and 9 Tauri resources present.
- Python `compileall` passed.
- TypeScript syntax transpilation passed with zero syntax diagnostics for `App.tsx`, `ui_localization.ts`, `types.ts` and `media_resources.ts` using TypeScript 5.8.3.
- Isolated strict TypeScript check passed for `src/media_resources.ts`.
- Full Python test-suite attempt exceeded the available execution limit at approximately 35% progress. It is not counted as passed; no failure was reported before timeout in that run.

## Not completed / not certified

- Full Python test suite did not complete in the preparation environment.
- Full semantic TypeScript project build (`tsc -b`) and Vite production build were not run because project dependencies are not installed here.
- Rust compilation/tests (`cargo check` / `cargo test`), Windows PowerShell 5.1 BUILD_TEST, MSVC/Tauri packaging, PyInstaller-on-Windows, NSIS installer generation and WebView2 launch were not run here.
- Actual visual acceptance at Windows 100%, 125%, 150% scaling and mixed-DPI displays remains required.
- Actual GPU runtime/memory allocation and generation on the target RX 580 were not run in this preparation environment. Resource recommendation tests use deterministic hardware/telemetry fixtures; they do not prove the target GPU's runtime performance.
- The complete Media Studio image/video/audio acceptance and Build 98 interactive regression sequence remain required on the target Windows PC.

## Required Windows acceptance

1. Back up the source project folder and close ASKOZERO and managed workers.
2. Apply this source archive directly to the existing project root; do not touch `D:\ASKOZERO_DATA` or the separate `training_env`.
3. Run `BUILD_TEST.bat` and stop on any failure.
4. Verify Settings no longer contains the two engine cards. Open Media Studio and test the compact engine/resource disclosure in Image and Video modes.
5. Test path persistence, advanced disclosure, auxiliary model paths, tooltips, and layout at the Windows display scales used on the PC.
6. Confirm hardware detection occurs once and does not start a continuous/duplicate monitor Worker. Verify single-GPU, multiple-GPU/unknown selection and unknown-capacity automatic fallback.
7. On the RX 580, verify recommended reserve/RAM values, then compare the recommendation with actual engine CLI support. Unsupported options must not be passed.
8. Generate a real SD 1.5 image; verify progress, cancellation, output dimensions, OOM fallback, localized diagnostic and resource usage.
9. Confirm video server resources are not falsely presented as being controlled by local image settings.
10. Complete Build 98 ASKO PROTECTOR, Storage, chat, Model Hub, Training Pipeline, Live Workspace, 15 locales and Arabic/Urdu RTL acceptance.
11. Run `BUILD_RELEASE.bat` only after all automated and manual acceptance checks pass.
