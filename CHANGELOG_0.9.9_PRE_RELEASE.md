## Development Build 110 R1 — Windows runtime ICO path correction

- Corrected the Windows runtime lookup: Tauri 2.13.1 `resource_dir()` resolves to the directory containing the main executable, while bundled resources are installed in its `resources` child. The previous loader incorrectly searched `<exe_dir>\icons`; it now resolves `<exe_dir>\resources\icons\ASKOZERO.ico`.
- Added a shared path resolver and a Rust unit test for the exact Windows resource layout.
- Strengthened `tools/test_windows_taskbar_icon.cjs` to cross-check the configured Tauri resource mapping, the NSIS resource path and the runtime path resolver; it explicitly rejects the previous incorrect lookup.
- No UI, model, configuration, user-data, process-cancellation or image-progress behavior changed. The development build identifier remains 110.

## Development Build 110 — Windows branded icon resource parity

- Corrected the actual packaging gap for the standalone/root `ASKOZERO.exe` and Portable ZIP: the release builder now copies `src-tauri/icons/icon.ico` to sibling `resources/icons/ASKOZERO.ico`, exactly where the runtime resolves Tauri `$RESOURCE`.
- Verifies source/staged ICO SHA-256 equality before packaging and re-checks the final root `resources/icons/ASKOZERO.ico` after the atomic resource-directory publish, before replacing `ASKOZERO.exe`.
- Confirmed and retained the NSIS hook path `$INSTDIR\resources\icons\ASKOZERO.ico`; Tauri's resource map is installed below `$RESOURCE`, which is `$INSTDIR\resources` on Windows. The installer now stops with a clear error if that required resource is missing.
- Icon loading caches successful HICON handles only; transient resource/load errors can be retried.
- Runtime logs distinguish verified HWND HICON slots from successful Windows Shell AppUserModelID/RelaunchIconResource properties. A Shell-property warning is no longer mislabeled as complete taskbar identity verification.
- Added parity tests across Tauri config, NSIS hook, standalone release staging and staged icon SHA-256.
- No model, configuration, credential, history, dataset, LoRA, checkpoint, workflow or generated-media data is changed.

## Development Build 109 — Windows Python 3.11 cancellation-test isolation

- Fixes `tests/test_image_engine_cancel.py::test_cancel_racing_with_process_creation_terminates_new_sdcli` on Windows. The test previously monkeypatched `subprocess.Popen` globally through the shared Python module, so `subprocess.run()` also received `_FakeProcess` while launching the `taskkill` helper. Python 3.11 requires the `Popen` context-manager protocol, which the fake did not implement.
- The race test now mocks the taskkill runner independently, simulates successful `/PID <sd-cli> /T /F` termination, and asserts that cancellation reports the engine process exit. This preserves the real process-creation race under test without replacing the implementation detail used internally by `subprocess.run`.
- No production cancellation behavior, taskbar icon behavior, image batch progress, model/runtime configuration, dependency pins, user data or generated media are changed.

## Development Build 108 — Windows taskbar identity, reliable engine cancellation and image batch progress

- Loads the branded multi-resolution ICO from the actual Tauri packaged resource directory (`resources/icons/ASKOZERO.ico`) rather than relying on guessed PE resource IDs. The same ICO remains embedded as the EXE/bundle icon.
- Sets window-level `PKEY_AppUserModel_RelaunchIconResource` and `PKEY_AppUserModel_ID` through `SHGetPropertyStoreForWindow` / `IPropertyStore`, alongside `WM_SETICON` and class icon assignment. Shell relaunch metadata points directly to the packaged ASKOZERO ICO; hidden-before-show startup remains in place.
- Adds an NSIS post-install hook that sets the explicit ASKOZERO ICO path and matching AppUserModelID on existing Start Menu/Desktop shortcuts, rather than relying solely on the EXE default icon.
- Closes the Worker-to-Job Object race with a startup gate: Python cannot start its image engine until Rust has assigned the Worker to a Windows Job Object. If assignment fails, task startup fails closed instead of launching an unmanaged engine.
- Stop now terminates the complete Windows Job Object and waits until its active process count is zero. A checked `taskkill /T /F` fallback runs if Job Object termination or the wait fails; ASKOZERO re-checks Job Object membership afterward and does not report successful cancellation if all processes could not be confirmed stopped. The Python image adapter also guards cancellation-before-spawn and the process-creation race, using `taskkill /PID <sd-cli> /T /F` before falling back to direct termination.
- Media Studio now displays localized `Сгенерировано N из X` plus an overall batch percentage from 0% to 100%. Percentage is derived from normalized Worker progress, not `N × 100`; failed attempts do not inflate the successful-image count.
- Preserves the user's 1–20 image selection range. Adds regression contracts for the taskbar Shell identity, startup gate, Job Object zero-process wait, Python cancellation race and batch progress math.
- This source update is not a claim of completed Windows verification; target-PC installation and runtime acceptance are documented separately.

## Development Build 107 — release-test hygiene and Media Studio image-count contract

- Fixed the mismatch behind two full-suite failures: the source package intentionally keeps historical Build 99 and Build 101 update instructions out of the project root, but two old tests and the project hygiene audit still required the guides at root level.
- Restored the original Build 99 and Build 101 update guides under `docs/archive/` so historical engineering instructions remain available without cluttering the active project root.
- Extended the safe legacy-guide preflight to archive stale root-level Build update guides matching the documented filename pattern (while excluding the current Build 107 guide), including Build 98, 99 and 101. Identical duplicates are removed only after SHA-256 equality; differing copies are preserved under unique `.legacy-<hash>` names. Unrelated files and user data are untouched.
- Updated both Python hygiene tests and `tools/audit_project_hygiene.py` to enforce the same archive policy rather than the obsolete root-level expectation.
- Preserved the user's Media Studio image-count change: the UI accepts 1–20 images and the frontend clamps to 20. Added a Node contract test to prevent regression to the old limit of 8.
- No model files, datasets, LoRA adapters, checkpoints, workspaces, workflows, credentials, chat history or generated media are migrated, deleted or rewritten.

## Development Build 106 — Windows taskbar icon lifecycle correction

- Changes the main window startup visibility to hidden so Explorer cannot create the taskbar button before the branded icon is assigned.
- Applies and verifies `ICON_BIG`, `ICON_SMALL`, `HICON` and `HICONSM` on the resolved root HWND before the window is shown, then re-verifies immediately after show and on focus.
- Applies the same hidden-before-show lifecycle to the detached Live Workspace window.
- Verifies that the native HWND belongs to the current ASKOZERO process and logs the exact executable path, root HWND, PID, icon resource source, dimensions and handles.
- Keeps icon failures diagnostic/non-fatal and does not substitute the generic Windows application icon.
- Adds ADR-0109 and target-PC acceptance guidance. No model, configuration, credential, history, dataset, LoRA, checkpoint, workflow or generated-media data is changed.

## Development Build 103 — Windows taskbar identity and branded window icon

- Sets the process AppUserModelID to `com.askozero.aihub` before Tauri startup, giving Windows a stable application identity for taskbar grouping.
- Applies the Tauri-embedded branded icon explicitly to the primary window and detached Live Workspace window using Tauri's native window icon API.
- Rebuilds `src-tauri/icons/icon.ico` from the existing ASKOZERO 256px artwork with 16, 24, 32, 48, 64, 128 and 256px images.
- Adds regression tests for identifier parity, early initialization, primary/secondary window icon assignment and ICO directory integrity.
- No model/runtime selection, user-data schema, paths, credentials, history or generated media are changed.

## Development Build 102 R1 — localization inventory test contract

- Updated the historical localization-inventory test to expect the current 986-key UI catalog instead of the stale 983-key Build 101 count.
- Added an internal consistency assertion that the key count matches the inventory `appReferences` list.
- No runtime behavior, application settings, model paths or user data are changed.

## Development Build 102 — DXGI COM enumeration fallback and diagnostics

- Replaced inherited COM interface declarations in the embedded Windows hardware probe with flattened ABI-ordered DXGI interfaces. This avoids relying on managed COM interface inheritance for the factory/adapter vtable layout.
- Hardware inventory now tries `IDXGIFactory1::EnumAdapters1` first and falls back to the desktop-compatible `IDXGIFactory::EnumAdapters` path. Both paths read the 64-bit `SIZE_T` dedicated-memory field (`GetDesc1` or `GetDesc`) and retain PCI Vendor/Device identity.
- HRESULTs from factory creation, adapter enumeration and descriptor retrieval are preserved and included in diagnostics. An unexpected enumeration failure is no longer silently converted into a generic “0 adapters” result. When neither API returns an adapter, the diagnostic includes both attempts and HRESULT descriptions.
- Successful per-GPU diagnostics identify which DXGI API supplied the descriptor. WMI `AdapterRAM` remains diagnostic-only and is never promoted to confirmed VRAM.
- The Media Studio backend helper now changes with the selection: Auto explicitly states that the selected engine owns backend selection; an explicit choice identifies the requested backend and clarifies that actual execution is unknown until the engine reports it.
- The About page now shows the product version (`0.9.9`) separately from the Development Build number (`102`).
- No model, profile, endpoint, credential, chat-history, dataset, LoRA, checkpoint or generated-media data is migrated, deleted or rewritten. No GPU runtime, driver, SDK or ML framework is installed.

## Development Build 100 R3 — GPU memory units and DXGI adapter diagnostics

- Converted user-facing GPU memory values in Media Studio, hardware inventory, runtime assessment, Monitoring and Live Workspace from GB to integer MB. A value of 8192 MB corresponds to 8 GiB; the persisted `vramBudgetGb` setting and Worker/engine contract remain unchanged, with UI values converted back to GiB at the boundary.
- The GPU budget slider now uses 64 MB increments, displays the selected budget in MB, retains 0 = Auto, and preserves the 8192 MB manual ceiling when hardware capacity is unknown.
- Added PCI Vendor ID / Device ID matching before normalized adapter-name matching when joining WMI adapter identity to DXGI enumeration.
- Added a per-adapter DXGI diagnostic explaining whether enumeration failed, returned no adapters, matched by PCI/name/single-adapter fallback, or failed to find a unique match. This detail is shown under the GPU entry so a target-PC run can report the exact failure path.
- Updated GPU VRAM telemetry values to MB in the Monitor and detached Live Workspace; RAM display remains GB.
- Added 15-locale translations and regression coverage for MB conversions, slider range/step, PCI identity matching and diagnostic propagation. Windows DXGI COM execution remains a target-PC acceptance step.

## Development Build 100 R1 — journal search compatibility correction

- Removed the `placeholder` attribute from the Live Workspace activity search input to preserve the established Model Manager connection-form contract. The localized accessible label and hover hint remain; filtering behavior is unchanged.
- Added a regression guard and reran the focused Model Manager, Journal, Live Workspace and Monitoring Python tests.

## Development Build 100 — DXGI VRAM, shared activity monitoring and media viewer

- Replaced WMI `AdapterRAM` as the primary VRAM source with DXGI `IDXGIAdapter1::GetDesc1::DedicatedVideoMemory` (64-bit). WMI remains diagnostic and values at the 4 GiB saturation boundary remain unconfirmed/Auto instead of being reported as the adapter's total memory.
- Replaced the training-only Live Workspace log with the existing shared Activity Journal in both the embedded dock and detached monitor. Added matching All, Training, Images, Video, Network/Servers, Voice/Audio and Errors filters plus search.
- Kept the existing system-wide CPU/RAM/GPU/VRAM metrics and training status. The monitor does not claim per-process CPU/GPU attribution and does not add a duplicate monitoring worker.
- Added click-to-open image and video previews in a large in-app viewer. Missing image thumbnails retry the existing bounded preview command; video controls are available inside the viewer. Escape and backdrop close the viewer.
- Added DXGI, monitor journal, media viewer and 15-locale regression contracts plus ADR-0101. Windows PowerShell/DXGI COM, Cargo/MSVC, Tauri packaging and target RX 580 acceptance remain required; see `docs/BUILD_100_VERIFICATION.md`.

## Development Build 99 R2 — VRAM-aware image generation

- Added CLI capability detection so memory-management switches are passed only when the selected image engine advertises them.
- When supported, image generation reserves approximately 1 GiB from current free VRAM with `--max-vram -1`; CPU weight offload is enabled only on memory-recovery retries and only when supported by the engine.
- Confirmed GPU allocation failures trigger bounded 75% / 50% internal-resolution retries, aligned to 64 pixels. Successful fallback images are resized to the requested output dimensions and accompanied by localized notices; the UI does not misrepresent the internal render size.
- Generic runtime/file errors do not trigger resolution fallback. Exhausted retries report the attempted internal dimensions.
- Added regression coverage for capability detection, memory-budget arguments, CPU-offload gating, fallback success/upscaling, and non-GPU failure isolation.

## Development Build 99 — Media Studio model-path correctness

- Fixed an incorrect path-validity deny-list that rejected Stable Diffusion 1.5 model filenames containing `v1-5-pruned-emaonly` and locally available paths under OneDrive-named folders.
- Preserved explicitly configured engine/model paths until validation so Media Studio can report the actual selected path when it is unavailable.
- Made explicit engine/model selection authoritative: a missing explicit path no longer silently falls back to a different executable or model.
- Restored SD 1.5 `.safetensors` files to automatic model discovery; retained `.safetensors`, `.gguf`, and `.ckpt` support, deterministic candidate ordering and incomplete-download filtering.
- Added focused regression tests and ADR-0099. Existing Tauri commands, saved settings format, Worker IPC and Build 98 product behavior are unchanged.
- Added a safe first-run build preflight that archives a leftover root-level Build 98 update guide after in-place extraction. Identical duplicates are removed only when the archived copy is byte-for-byte identical; differing copies are preserved under a separate archive name.
- Windows Build Test, full package checks and real Media Studio generation on the target device remain required; see `docs/BUILD_99_VERIFICATION.md`.

## Development Build 98 — ASKO PROTECTOR, storage refresh and Media Studio polish

- Added ASKO PROTECTOR as an internal software-level policy module without a separate UI or intrusive protection panel.
- Centralized confirmation handling for cache cleanup, generated-media deletion, journal clearing, training launch, remote attachment submission, media workflows and training-data collection. Duplicate in-flight prompts for the same action/scope are coalesced.
- Added canonical-path checks that keep generated-media copy/delete/dataset operations inside configured output roots. Added no-symlink/no-non-directory checks for cache and process-journal folders.
- Added a localized `unsafe_path` backend error to all 15 application locales.
- Added storage refresh on Settings/About entry, every 30 seconds while visible, on focus/visibility return, and on manual request. Failed refreshes preserve the last valid data and timestamp.
- Added a last-successful-refresh indicator and manual refresh action to Storage views.
- Added a decorative Media Studio stage preview with mode, output dimensions/frame details and engine label; no generation workflow behavior changed.
- Removed a duplicated Build 98 CSS block. No unverified source/runtime files were deleted.
- Full Windows build and acceptance remain required; see `docs/BUILD_98_VERIFICATION.md`.

## Development Build 97 — Live Workspace adaptive layout hardening

- Added size-query based responsive layouts for both the embedded and detached Live Workspace. Layout breakpoints now follow the actual panel/window size, including changes caused by Windows display scaling.
- Full mode switches from side-by-side to stacked resource/log layout at narrow widths and uses two-column metric cards when necessary. Compact mode switches to a two-by-two metric grid when four columns would become cramped.
- Metric labels and values use stable no-wrap/ellipsis behavior; ordinary words are not split. Long paths and diagnostic text wrap only inside the journal scroll area.
- Short panels/windows reduce nonessential spacing while preserving metric visibility and a scrollable log.
- Embedded resize limits are clamped to the available main area. Detached native and frontend minimum dimensions are synchronized at 600 x 360 logical pixels.
- The single-monitor-Worker and shared metrics/training event architecture from Build 96 is preserved.

### Verification boundary

Source-level responsive contracts and automated project tests are added. Full Vite/TypeScript, Rust/Cargo, MSVC, WebView2 and visual mixed-DPI acceptance must be run on the target Windows PC with `BUILD_TEST.bat`.


## Development Build 99 R3 — compact Media Studio and hardware-aware resource tuning

- Removed the separate image/video engine cards from Settings and moved engine, model, workflow and output controls into a compact, collapsed-by-default Media Studio disclosure.
- Added concise responsive controls, advanced subpanels and contextual tooltips without removing useful settings or changing their storage ownership.
- Added hardware-aware VRAM free-memory reserve and RAM budget recommendations for image generation. Recommendations use actual inventory/telemetry, avoid aggregating unidentified GPUs, and leave GPU budgeting automatic when capacity is unknown.
- Added capability-gated RAM limit forwarding and conservative VAE tiling / CLIP/VAE CPU-placement suggestions for low/unknown VRAM. Suggestions apply only on user request.
- Clarified that video workflow GPU/RAM resources are controlled by the configured workflow server/engine, not by local image-runtime settings.
- Added 15-locale label coverage, Media Studio contract tests and ADR-0100. See `docs/BUILD_99_VERIFICATION.md` for checks and target-Windows acceptance still required.


## Development Build 100 R2 — GPU budget semantics correction

- Fixed the Media Studio GPU slider's hard-coded 4 GiB ceiling. Its range now follows confirmed dedicated VRAM, capped at 64 GiB; unknown hardware gets an explicitly labeled 8 GiB manual range while Auto remains the default.
- Replaced the misleading free-VRAM reserve UI with a positive managed GPU memory budget (`vramBudgetGb`). 0 means Auto. The recommendation retains about 20% headroom (minimum 0.75 GiB).
- Added a backward-compatible persisted setting with a serde default. The old `vramReserveGb` value remains readable for compatibility but is not surfaced by the new UI.
- Updated the Rust → Worker → `sd-cli` path to send a positive `--max-vram` budget when supported. The Worker journal records the requested managed budget; legacy explicit negative reserve calls remain supported.
- Hardened capacity fallback: an unconfirmed 4090–4096 MiB WDDM telemetry value is not accepted as independent evidence of a true 4 GiB adapter, even when WMI inventory is unavailable. Unknown capacity remains Auto and receives an explicitly warned manual slider ceiling.
- Kept `--max-ram` behavior and Worker protocol version unchanged.

## Development Build 101 — vendor-neutral compute backend foundation

- Added a canonical compute backend registry across TypeScript, Rust and Python without global vendor/API preference.
- Added engine-scoped capability reports, evidence levels and conservative explicit backend validation.
- Kept Auto as the default. Added an Image backend preference selector; an unsupported explicit selection stops with a clear error instead of silently switching.
- Renamed the main image runtime adapter to `LocalImageEngine` while preserving `LocalVulkanEngine` as a compatibility alias.
- Added PyTorch CUDA vs ROCm/HIP detection and Native Trainer device resolution. ROCm/HIP is labelled correctly while using PyTorch's `torch.cuda` compatibility API.
- Added backend registry packaging checks for Tauri resources, PyInstaller data and the frozen Worker verifier.
- Added ADR-0103 and updated adapter architecture documentation.


## Development Build 104 — Windows taskbar large-icon correction

- Corrected Build 103's incomplete icon fix: Tauri/Wry's Windows `set_icon` path sets only `ICON_SMALL`; Build 104 now applies both `ICON_BIG` and `ICON_SMALL` directly to the real HWND with `WM_SETICON`.
- Loads the multi-resolution `tauri-build` icon resource embedded in the current executable, uses DPI-aware system icon dimensions, and reads both slots back with `WM_GETICON` to verify the assignment.
- Applies the same native icon handling to the main window and detached Live Workspace. Failures are diagnostic and do not prevent app startup.
- Adds a Windows-only `raw-window-handle` dependency for safe HWND extraction. No user-data or configuration migration.

## Development Build 104 R1 — Cargo lock reconciliation

- Fixes a Release/Build Test failure when an existing `src-tauri/Cargo.lock` is stale after a `Cargo.toml` update (for example Build 104's `raw-window-handle` dependency).
- Adds a shared safe helper that preserves a valid lock, tries offline manifest resolution first, falls back to network resolution only when the local Cargo cache is insufficient, and accepts the result only after a final `cargo metadata --locked` check.
- The original lock is backed up and restored if reconciliation fails. Build/compile commands continue to use `--locked`.
- Build Test, Build Release, and the lock generator all use the same helper.


## Development Build 104 R2 — centralized build identifier and test contract repair

- Added `src/build_info.ts` as the single source of truth for the development build identifier displayed in About.
- Updated `App.tsx` to import the identifier instead of defining a duplicate constant.
- Repaired stale Build 102 DXGI/About Python and Node contract tests that still expected Build 103; contracts now validate the centralized source and its use by About.
- Retains the Build 104 R1 safe Cargo.lock reconciliation workflow unchanged.

## Development Build 105 — provider-neutral audio runtime foundation and taskbar icon diagnostics

- Clarifies in all 15 UI locales that recognition/synthesis JSON arrays are CLI-only arguments, not universal model prompts; API/Python adapters will have their own contracts.
- Fixes ASR result handling so a missing or empty transcript file no longer suppresses non-empty stdout.
- Adds PCM WAV diagnostics (duration, sample rate, channels, bit depth, peak and RMS) and bounded stdout/file/stderr details for empty-result failures; raw audio and transcript text are not logged.
- Adds ADR-0108 for provider-neutral ASR/TTS/speech-to-speech/audio-generation adapter architecture. Only the generic local CLI adapter is implemented; Python-module, HTTP API and ONNX-native adapters remain future work.
- Windows icon loading now tries named and conventional numeric embedded group-icon resources, assigns and verifies per-window and window-class large/small icons, and reapplies on focus.
- Legacy serialized voice fields and user configuration remain compatible.
