# Development Build 100 R3 — verification report

Verification date: 2026-12-23 (R3 MB display and DXGI diagnostics)

## Scope

Build 100 is based on the supplied Build 99 R3 source archive. It addresses three runtime observations from the RX 580 test and Media Studio workflow: false 4 GiB VRAM reporting from WMI, the training-only Live Workspace log, and the lack of click-to-open generated-media previews.

## Implementation

### Dedicated VRAM inventory

- Windows hardware inventory now queries DXGI `IDXGIAdapter1::GetDesc1` and reads `DedicatedVideoMemory` through pointer-sized `UIntPtr`, serialized as a 64-bit MiB value.
- The DXGI adapter name is matched to the corresponding WMI adapter name. A one-to-one fallback is allowed only when Windows reports exactly one WMI adapter and one DXGI adapter.
- WMI `Win32_VideoController.AdapterRAM` is retained as a diagnostic field. Values at or above 4090 MiB are not used as a confirmed total because the WMI field is 32-bit and may saturate around 4095–4096 MiB.
- The frontend and Media Studio recommendation helper prefer the DXGI field. A lower, non-saturated legacy WMI value can be used as a compatibility fallback; an ambiguous or saturated value remains Unknown/Auto. DXGI inventory capacity wins over a conflicting WDDM total, while runtime telemetry is used only when its adapter identity is unambiguous.
- The DXGI inventory field itself changes the hardware-inventory response. Separately, R2 adds the new persisted `vramBudgetGb` image setting described below. No model files, Worker IPC envelope/version, user-data folders or runtime backend selection are changed.

### GPU managed-memory budget (R2 correction)

- Source review found the 4 GiB slider ceiling was explicitly hard-coded in `src/App.tsx` (`max="4"` and a matching `Math.min(4, ...)`). It was not a hidden DXGI or config conflict.
- The previous `vramReserveGb` semantics kept free VRAM and generated a negative `--max-vram` value. That does not represent a budget allocated to the image engine.
- R2 adds a separate persisted `vramBudgetGb` setting with a backward-compatible serde default of 0 (Auto). The legacy `vramReserveGb` value remains in configuration for compatibility but is no longer surfaced in the new UI.
- The UI now labels the control as a GPU memory budget. Its maximum follows confirmed VRAM capacity, capped at 64 GiB. If capacity is unconfirmed, an 8 GiB manual ceiling is available with a warning that it is not a hardware reading.
- The recommendation retains approximately 20% headroom (at least 0.75 GiB). It uses the confirmed per-adapter capacity only and does not sum separate GPUs.
- Rust passes `--vram-budget-gb`; the Worker passes a positive `--max-vram` value only when the selected `sd-cli` advertises the option. 0 remains Auto. Legacy callers may still pass the old explicit negative reserve flag.
- RAM budget remains separate and continues to use `--max-ram` only when advertised by the selected engine.

### Shared Activity Journal in Live Workspace

- The main-window dock and detached monitor now consume the existing process/activity journal rather than rendering only Training log lines.
- Both views support All, Training, Image generation, Video generation, Network/Servers, Voice/Audio and Errors filters, plus text search.
- The main window sends a bounded recent journal snapshot to the detached window and emits updates through a dedicated Tauri event. The existing training status/progress summary remains available.
- CPU, RAM, GPU and VRAM cards continue to display system-wide telemetry. Build 100 does not claim per-process CPU/GPU attribution or replace the underlying monitor worker.

### Generated-media viewer

- Clicking a generated image opens a large in-app image viewer. If a thumbnail could not be loaded, clicking the placeholder retries the existing bounded preview command.
- The generated video keeps its existing inline player and controls. A separate expand action opens the same large viewer with native video playback controls.
- Escape and clicking the backdrop close the viewer. Existing file-manager, copy, delete and dataset actions remain separate.
- No media files are moved, rewritten or deleted by the viewer.

## R3 refinements

- All user-facing GPU memory measurements and budgets in Media Studio, hardware inventory, runtime assessment, Monitoring and Live Workspace are displayed in integer MB. RAM continues to use GB.
- The persisted config value remains `vramBudgetGb` for backward compatibility. UI slider MB values are converted to GiB (`MB / 1024`) before updating existing settings, and saved GiB values are converted to MB for display. Worker IPC and `sd-cli --max-vram` stay in GiB.
- The slider moves in 64 MB increments. For an 8 GiB adapter the confirmed maximum is 8192 MB; when capacity is unknown, 8192 MB is only a manual range, and 0 remains Auto.
- Hardware inventory now uses WMI `PNPDeviceID` PCI `VEN_xxxx` / `DEV_xxxx` identity to match a DXGI adapter before falling back to normalized names. Exact match mode is retained in `dxgiDiagnostic`.
- Per-adapter diagnostics disclose DXGI failure details, process bitness, an empty enumeration, the matched adapter and IDs/capacity, or non-unique match candidates. The hardware UI displays this diagnostic under the GPU row.
- PCI matching and diagnostic propagation are source/contract-tested only. Whether Windows PowerShell 5.1 and the AMD RX 580 driver return the expected DXGI descriptor must be confirmed on the target machine. If it remains Unknown, copy the exact `DXGI diagnostic` line for the next investigation.

## Preparation-environment checks (Build 100 R3)

- Source base: the user-supplied Build 99 R3 archive, then the R1 regression-corrected source tree.
- The 4 GiB slider root cause was confirmed by source inspection: a fixed JSX range maximum and value clamp. R2 changes the control to a dynamic VRAM managed budget and positive `--max-vram` semantics.
- Node.js contract suites: **17/17 passed**, including tests for the RX 580 8 GiB slider range, 4 GiB confirmed adapter range, unknown-capacity manual ceiling, rejection of telemetry that repeats the WMI 4 GiB boundary, positive budget forwarding, and legacy negative-reserve compatibility.
- Focused Python regression set: **65 passed, 23 subtests passed** across image runtime fallback, Worker, backend error contracts, file hygiene and legacy document migration.
- Strict localization audit and locale-quality contract passed for **15 locales and 980 UI keys**, with placeholder parity and zero unused keys.
- Python compileall passed for the Python source tree.
- TypeScript syntax transpilation and strict standalone type checking for `src/media_resources.ts` passed.
- Build 100 source contracts: **3 passed**; Model Manager plus image-runtime targeted regression group: **34 passed** (includes overlap with the focused set above).
- Project hygiene audit passed: 97 unique verification reports, 3 migrated Python runtime modules and 9 Tauri resources present. Worker IPC audit passed (`asko.zero.worker v1`, 17 error codes, 5 lifecycle states).
- Python `compileall` passed. TS/TSX syntax transpilation reported 0 errors in `App.tsx`, `ui_localization.ts`, `types.ts` and `media_resources.ts`; strict standalone TypeScript checking of `media_resources.ts` passed.

### R3-specific checks

- Node.js contract suites: **17/17 passed**, including the integer-MB slider range, 64 MB step, 0 = Auto conversion boundary, PCI Vendor/Device matching and per-adapter DXGI diagnostic propagation.
- Strict localization audit and locale-quality contract passed for **15 locales and 981 UI keys**, placeholder parity and zero unused keys.
- Focused Monitoring, image-runtime fallback and Rust source-contract tests: **95 passed**.
- Python `compileall` passed. TypeScript/TSX syntax transpilation reported 0 errors in `App.tsx`, `ui_localization.ts`, `types.ts` and `media_resources.ts`; strict standalone TypeScript checking of `media_resources.ts` passed.
- Project hygiene audit passed (97 unique verification reports, 3 migrated runtime modules, 9 Tauri resources); Worker IPC audit passed (`asko.zero.worker v1`, 17 error codes, 5 lifecycle states).
- Full Windows PowerShell/DXGI COM behavior, Cargo/MSVC/Tauri packaging and target RX 580 acceptance remain unverified in this preparation environment.

## Not completed / not certified

- A fresh full Python test-suite run was not completed in this preparation container. A wider mixed test attempt hit the execution limit during a slow localization-contract test. Only the focused 95-test regression group is reported as passed; this is not a claim that the full suite passed.
- Full `tsc -b` and Vite production build were not run because project node modules are not installed in the preparation environment.
- Windows PowerShell 5.1 execution of the embedded C# DXGI COM interop, `BUILD_TEST.bat`, Rust/Cargo compilation and tests, MSVC/Tauri packaging, PyInstaller Windows, NSIS, WebView2 launch and `BUILD_RELEASE.bat` were not run here.
- The DXGI COM interop must be exercised on the target Windows system. Source-level tests cannot prove the 64-bit DXGI call or adapter matching works on the RX 580 driver.
- Visual acceptance of Live Workspace, detached-window event delivery, video codec/preview behavior, mixed-DPI layouts and 15-locale RTL rendering remains required on the target PC.
- The actual RX 580 generation test remains a target-PC acceptance step. The user's Build 99 R3 generation output established that the selected `sd-cli.exe` generation path completed, and Windows Task Manager showed GPU load, but Build 100 has not been run on that device yet.

## Required Windows acceptance

1. Apply `BUILD100_UPDATE_INSTRUCTIONS.txt` to the existing source project and run `BUILD_TEST.bat`. Stop on every error; do not proceed to Release until all checks pass.
2. Confirm that the Hardware Inventory entry for Radeon RX 580 reports roughly 8192 MB from DXGI, not the WMI 4 GiB boundary. If DXGI fails, it must show Unknown/Auto rather than a false 4 GiB total.
3. Open Media Studio and confirm that an RX 580 detected by DXGI at 8 GiB exposes a 0–8192 MB GPU budget slider. The value 0 must mean Auto; the hardware summary must report the DXGI-confirmed total separately from the managed engine budget. If capacity remains unknown, the manual slider ceiling is 8192 MB with a warning, not a claimed hardware detection.
4. Confirm the recommendation is conservative (roughly 80% of confirmed VRAM with headroom) and that applying it sets the positive managed budget. If the selected engine does not advertise `--max-vram`, verify the UI remains usable and the Worker log says the engine manages its own GPU budget.
5. Test Image and Video generation and click the produced media tiles. Confirm image viewing, video playback, Escape/backdrop close, and existing file actions.
6. Open both embedded and detached Live Workspace monitors. Confirm that entries from all Activity Journal categories flow live, category filters work (including audio generation under Voice/Audio), and search works.
7. Confirm system-wide resource metrics continue updating. Do not interpret them as process-specific CPU/GPU values.
8. Complete the existing Build 99 R3 Media Studio and resource-tuning acceptance, along with Build 98 ASKO PROTECTOR, Storage, chat, Model Hub, Training Pipeline, localization and RTL checks.
9. Run `BUILD_RELEASE.bat` only after all automated and manual Build Test checks pass.
