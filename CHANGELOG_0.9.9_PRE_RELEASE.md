# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R27

## Development Build 115 R27 — Light Blue contrast, theme selection and chat scroll restoration

- Fixed the Light Blue theme picker so only the active theme shows a filled checkmark; the previous CSS override incorrectly painted both indicators as selected even though the React state was correct.
- Raised Light Blue contrast: darker secondary text, clearer card/control borders, more distinct surfaces and stronger FAQ outlines. Dark Emerald appearance is unchanged.
- Chat now remembers the scroll offset and bottom-follow state per conversation. Returning to Chat restores the previous reading position instead of starting at the top; conversations last viewed at the bottom continue following new messages.
- Added UI source-contract tests for theme indicator styling, FAQ contrast and per-conversation chat scroll restoration. No new runtime dependencies, model weights, engines, configuration migrations or user-data changes.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R26 — Windows Rust compile fix for the local audio runtime

- Fixed Rust E0283 type inference in the managed ACE-Step ready event by passing the string literal directly to record_event instead of calling ambiguous .into().
- Scoped validate_cache_directory test import with cfg(unix), since its only direct unit-test use is inside a Unix-only symlink test; Windows builds no longer emit the unused-import warning.
- Added a regression contract for the readiness event argument and platform-gated test import. Runtime behavior, ACE-Step lifecycle, Audio Studio UI, themes, model configuration and saved user data are unchanged from R25.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R25 — Local ACE-Step Audio Studio and Light Blue control refinement

- Added a direct local ACE-Step 1.5 Audio Studio adapter while preserving the existing ComfyUI/API workflow provider. The provider is opt-in and does not change existing saved workflow settings.
- Added managed local ACE-Step API lifecycle: use the Python interpreter from the separately installed engine environment, launch only the explicitly selected local engine, check API health, retain a bounded log, and stop/restart only the process owned by ASKOZERO. External API servers are never stopped.
- Validate the local ACE-Step DiT checkpoint directory, VAE checkpoint directory and optional 5Hz LM directory before managed startup. Offline environment flags prevent implicit model downloads; missing local weights produce an explicit setup error.
- Audio Studio now exposes ACE-Step text-to-music, cover/style transfer, repaint, lego/add-track, extract and complete operations with local source/reference audio pickers, track options, duration, BPM, steps, format and repaint/cover controls. Base-only operations are identified in the UI.
- Integrated the managed ACE-Step process with the shared local-GPU coordination path. Chat, summarization, deep synthesis and local model verification suspend only ASKOZERO-owned audio/LLM servers when required; remote audio workflows remain independent.
- Refined Light Blue native checkboxes, help-dot outlines, card borders and status/compatibility pills so the light theme has consistent control boundaries and contrast. Dark Emerald styling and persisted theme identifiers remain unchanged.
- Externalized new Audio Studio copy across all 15 supported locales and removed obsolete UI catalog keys. No engine binaries, model weights, training weights or heavy ML packages were added to the application.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R24 — TypeScript compute-device metadata compatibility

- Introduced a shared TrainingEnvironmentDevice type for both legacy cudaDevices and generic acceleratorDevices reports. Device memory, backendId and deviceApi are optional where older or partial runtime payloads may omit them.
- Fixed TS2339 errors in training device selection and labels without unsafe casts, non-null assertions, runtime payload changes or changes to backend-selection behavior.
- Kept the legacy CUDA report compatible: when backendId is absent, existing torchBackend fallback logic continues to identify the active PyTorch backend.
- Added a regression contract that protects the shared device type and verifies both environment declarations use it.
- No runtime dependencies, model formats, engine behavior, persisted settings, user data or release resources were changed.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R23 — Universal runtime capability evidence and adaptive execution foundations

- Added a dependency-free Runtime Intelligence layer that inspects the exact selected engine help/runtime output for supported backend selection, device selection/enumeration, CPU offload, memory budgets, parameter placement, VAE tiling and multi-device options. Unsupported flags are never injected merely because another engine supports them.
- Expanded the shared compute-backend registry with PyTorch XPU and added concrete torch.xpu enumeration, device validation, device naming, seeding and per-process memory budgeting where the selected PyTorch build exposes those APIs. CUDA and ROCm/HIP remain distinguished through runtime metadata; CPU remains a first-class fallback.
- Improved automatic PyTorch device choice: an explicitly runtime-reported discrete adapter is preferred over an explicitly reported integrated adapter; absent that evidence, runtime enumeration is preserved. Capacity is only a fit-oriented tie-breaker, not a performance score, and device memory pools are never combined.
- Extended local-versus-remote task coordination. Loopback video/audio workflow servers share the local GPU gate and may unload only ASKOZERO-owned auto-start llama-server processes; remote workflow tasks bypass the local GPU gate because execution and memory belong to the remote server.
- Image generation now retries a positively identified GPU-memory failure at the original requested dimensions using CPU offload only when the selected engine advertises that exact option. Resolution reduction is a later, reported fallback; unrelated engine failures are not mislabeled as VRAM errors.
- Expanded the scoped Light Blue theme pass across chat welcome/suggestions, runtime assessment, video inputs, controls, diagnostics, live workspace, notifications and secondary panels. Dark Emerald and internal theme identifiers are preserved; Russian display names remain “Темная тема” and “Светлая тема”.
- Added a universal runtime architecture note documenting evidence rules, engine ownership, server-managed video placement, known limits and future requirements for safe per-device concurrency. No new runtime dependencies, background services, driver installers, model migrations or user-data migrations were added.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R22 — Native command panic-boundary and cancellation cleanup correction

- Fixed the Release test failure in test_primary_generation_actions_are_protected_from_rust_unwinds: chat_stream and deep_synthesis now keep GPU-gate waiting, cancellation handling and model execution inside protect_native_command.
- Removed early cancellation-branch unregister calls; both commands now use one cleanup path after the protected operation, so cancellation while waiting for the GPU permit cannot bypass the panic boundary or leave stale request registrations.
- Kept the R21 Runtime Coordinator behavior: remote/API chat and local CPU-only requests remain concurrent; local GPU-bound requests use the shared gate; only ASKOZERO-managed auto-start llama-server processes may be unloaded for image generation.
- Preserved Qwen-Image-2.1 component mapping: --diffusion-model for the main GGUF, --llm for Qwen3-VL and --vae for the matching VAE. Vision projector remains optional and is only needed for reference-image editing.
- Preserved the R21 Light theme refinements and Russian appearance names “Темная тема” and “Светлая тема”; internal theme identifiers and stored preferences remain unchanged.
- No runtime dependencies, background services, separate scheduler processes or model/data migrations were added.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R21 — Lightweight runtime coordination, Qwen Image 2.1 integration and Light theme refinement

- Added a compact Runtime Coordinator that serializes only local GPU-bound chat and image work, leaves remote/API and CPU-only requests concurrent, and remains event-driven without a resident service or new runtime dependency.
- Before a heavy image task, temporarily unloads only ASKOZERO-managed local llama-server processes that are configured for automatic restart; external servers and user-stopped processes are never terminated, and the managed server can start again on the next local chat request.
- Fixed Qwen-Image-2.1 command construction: the main GGUF is passed as --diffusion-model, Qwen3-VL is passed as --llm, and the matching VAE is passed as --vae. Missing components are reported before engine launch; CPU offload is enabled only when the selected sd-cli binary advertises support.
- Refined the Light theme across shared panels, form controls, buttons, status areas, Media Studio, training, voice tools, model catalogue and journal while keeping intentional dark media/log canvases and the Dark theme unchanged.
- Renamed the two appearance choices to “Темная тема” and “Светлая тема” in Russian and localized equivalents in the other supported interface languages; internal theme IDs and saved preferences remain compatible.
- Added regression coverage for Qwen component discovery and CLI mapping, local/remote/CPU GPU scheduling rules, cancellation-aware local chat waiting and Light theme scope.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R20 — Complete Media Studio resource panel styling in Light Blue

- Completed the Light Blue palette for the Media Studio “Memory & performance” panel, including hardware details, labels, numeric values, helper text, recommendation divider, icon, action button and input control.
- Kept the panel’s layout, resource calculations, recommendations, slider values and settings behavior unchanged.
- Scoped the new styling only to data-theme="light-blue"; Dark Emerald retains its existing appearance.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R19 — Fix full-size generated image viewing and use the embedded EXE icon for Windows Shell

- Generated image previews always fetch the original output file for the viewer; the viewer is rendered through a document.body portal, fills the available screen and preserves aspect ratio without clipping.
- Windows native large/small HICONs and Shell RelaunchIconResource are now extracted/referenced from the running application EXE PE icon resource, the same source Windows Task Manager already displays correctly.
- NSIS Start Menu, Desktop and existing taskbar shortcuts now use the main EXE itself as their icon source and notify Explorer after updating the shortcut.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R18 — Fix monitor hardware labels, section typography and Windows taskbar identity

- Changed the light-theme hardware inventory labels, adapter details and detected-tools notes from inherited emerald text to high-contrast AZ blue-gray colors.
- Section eyebrow labels now use the same readable Segoe UI typography as Chat, without forced uppercase styling; Russian Audio, FAQ, Activity Log and About labels use natural case.
- Windows Shell identity now sets RelaunchCommand and RelaunchDisplayNameResource together with the branded icon and AppUserModelID. The installer refreshes only an existing ASKOZERO taskbar pin and notifies Explorer, without touching unrelated pinned applications.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R17 — Fix the frozen Worker Native Trainer release verification contract

- Fixed a release-verification mismatch: the Worker reports the current display name ASKOZERO Built-in Training Engine, while the verifier previously required the obsolete ASKOZERO Native Trainer label.
- The verifier now checks the stable engine ID asko-native-lora-v1, native engine kind, bundled trainer availability, physical trainer and compute-backend files, worker protocol correlation, method and optimizer contracts.
- Added regression coverage for the current engine identity and for rejection of an unexpected native engine ID. The verification was not weakened and no runtime capability was removed.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R16 — Make controls, training language and Windows application identity consistent

- Native select popups and their option lists now follow the selected appearance at document level, including the About language picker and top-bar connection/model selectors; Light Blue uses white surfaces, dark-blue text and AZ-blue selection accents.
- Training UI wording is provider-neutral: user-facing method names describe adapter and quantized-adapter approaches without presenting a specific model vendor or method as the whole platform. Model and dataset paths remain user-selected.
- The selected data root now stores model-library caches under generic cache/model-repositories paths rather than creating a vendor-branded Hugging Face directory. Existing data is not deleted or moved.
- Chat branding, headings, random-topic action and composer attachments/microphone/tool controls have clear Light Blue styling; the Windows build explicitly embeds src-tauri/icons/icon.ico as the executable application icon.
- Dark Emerald remains unchanged; backend method identifiers and adapter interoperability formats are retained internally so existing training and inference behavior is not broken.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R15 — Apply consistent AZ blue accents to monitoring, training and controls in Light Blue

- Updated the in-app and detached monitor to use blue/indigo telemetry lines, progress meters, live markers and journal accents in Light Blue; removed inherited emerald decoration from neutral monitoring states.
- Restyled Training Manager idle/off states, collection marker, heading icon, state icon and ready labels with AZ blue and blue-gray neutrals so idle does not look like success.
- Replaced the legacy dark context usage meter surface with a bordered light panel, readable labels and blue/indigo progress track; warning and critical states retain distinct amber/red semantics.
- Unified neutral form/select icons and native select surfaces with the AZ blue accent, and changed text selection highlight to saturated AZ blue.
- Preserved Dark Emerald and all application behavior; this build changes presentation only and does not modify user files, models, datasets or runtime configuration.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R14 — Correct contrast and theme-specific surfaces across the application

- Reworked the Light Blue palette with stronger blue-gray borders, darker readable secondary text, distinct panel layers and restrained indigo accents; the goal is the same clear component hierarchy as Dark Emerald, not a decorative redesign.
- Fixed Media Studio image/video tabs, the task/output stage banner, engine configuration disclosure, preview frame and workflow information surfaces that retained hard-coded dark colors.
- Separated chat code blocks from the conversation background with a clearly outlined cool-blue code surface, distinct toolbar and readable code text.
- Restyled Model Hub provider icons, endpoint cards, model catalog results, metadata chips and catalog guidance for the Light Blue appearance.
- Improved FAQ cards, Settings storage path and last-updated row, About panels, metadata dividers and status details so text and panel boundaries remain readable.
- Renamed Voice Studio to Audio Studio in the navigation, page heading, related action copy and FAQ guidance across all 15 supported locales.
- Preserved Dark Emerald colors and application functionality; no media pixels, model files, datasets, LoRA outputs, checkpoints or user data are changed.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R13 — Match the dark theme structure in Light Blue and finish training journal styling

- Matched the Light Blue appearance to Dark Emerald’s component hierarchy: nested cards, panels, controls, dividers and selected states now have clearly visible blue-toned outlines instead of merging into flat white surfaces.
- Restyled range sliders for WebView2 with defined tracks, visible borders and blue-to-muted-violet thumbs; progress bars and training loss panels now have explicit scale surfaces and stronger contrast.
- Fixed the expandable Training live log, including its expanded overlay, so it uses the active light palette rather than the hard-coded near-black background.
- Fixed the Training → Process Journal destination with light filter buttons, search control, table header, alternating rows, status labels and readable detail blocks.
- Shortened the localized Training base-model folder label from “Local Hugging Face model folder” to “Local model folder”; the Russian label is now “Папка локальной модели”.
- Kept Dark Emerald styling and all application workflows unchanged. No model files, datasets, LoRA outputs, checkpoints or user-selected data folders are touched.
- Added regression checks for light-theme borders, range sliders, training log surfaces, process-journal controls and the localized base-model label.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R12 — Refine both themes, restore monitoring contrast and unify chat iconography

- Rebuilt the in-app Live Workspace dock with theme-aware shell, metric cards, logs, search, filters, controls and dividers. The monitor no longer keeps a hard-coded near-black journal surface when Light Blue is selected.
- Gave the detached monitoring window a complete independent palette for both Dark Emerald and Light Blue, including its body, metric cards, activity log, filter buttons, search field, status labels and focus treatment.
- Added an explicit Tauri theme-change event between the main application and detached monitor. Local storage remains as a preference snapshot, while the event keeps independently hosted webviews synchronized immediately.
- Replaced ambiguous chat-history bullets with consistent chat glyphs and changed message participant initials to line icons for the assistant and user. Both icons receive distinct, theme-aware surfaces and borders.
- Strengthened the visual hierarchy in both themes with clearer panel outlines, page-heading dividers, message separators, selected navigation states, form-control borders and focus feedback. The original dark emerald identity and blue light-theme accent remain intact.
- Kept generated image and video pixels untouched; theme styling is limited to interface chrome, framing, controls and metadata.
- Added regression checks for the in-app monitor, detached monitor palettes and synchronization, chat iconography, and visual separation tokens in both themes.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R11 — Complete the Light Blue appearance and theme consistency across the app

- Rebuilt the Light Blue theme as a full visual system with layered white and pale-blue surfaces, refined blue accents, clearer typography, consistent borders, focus states and elevation across Chat, Models, Media Studio, Training, Voice, Journal, Settings, Monitor and About.
- Reworked About > Appearance into two accessible visual theme choices with compact live previews, selected-state feedback, keyboard focus treatment and localized names/descriptions for all 15 supported languages. The selection continues to persist in the existing application configuration.
- Synchronized the selected appearance with the detached Live Workspace window using a small same-device preference snapshot; changes propagate while both windows are open.
- Corrected light-theme contrast for helper copy, status labels, chips, inputs, tables, code blocks, training cards, hardware cards, discovery dialogs, generated-media metadata and empty states.
- Kept generated image and video pixels unmodified. Image preview canvases remain deliberately neutral/dark for faithful media review while surrounding cards, labels and controls follow the selected light theme.
- Added regression coverage for theme choice accessibility, localization, preference persistence, detached-window synchronization, key surface contrast tokens and the no-image-filter requirement.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R10 — Move GPU memory enumeration from PowerShell CodeDom to native DXGI

- Removed the PowerShell Add-Type -TypeDefinition DXGI implementation that could fail before enumeration when .NET CodeDom could not canonicalize the current TEMP/TMP path.
- Added native Rust DXGI enumeration through dxgi.dll, using IDXGIFactory1::EnumAdapters1 and IDXGIAdapter1::GetDesc1 for pointer-width DedicatedVideoMemory, with the DXGI 1.0 EnumAdapters/GetDesc fallback and explicit HRESULT diagnostics.
- Kept the vendor-neutral inventory and matching pipeline: WMI/CIM supplies adapter names, driver versions and PCI PNP IDs; native DXGI supplies dedicated memory and PCI IDs; a unique PCI match is required before VRAM is marked confirmed.
- Passed the small native DXGI result into the existing CIM process through process-local environment data. PowerShell remains responsible only for Windows CIM inventory and JSON shaping; no C# compilation, TEMP/TMP workaround, or system configuration change is needed.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R9 — Make installed-Setup smoke-test cleanup idempotent

- Fixed the Release blocker where the NSIS uninstaller removed the temporary smoke-test directory and the verifier then incorrectly treated the already-missing directory as a cleanup failure.
- Smoke-test cleanup now rechecks the install root after silent uninstall and after any removal race; an already-absent temporary directory is accepted, while a directory that remains after cleanup still fails the build.
- Moved the final smoke-test PASS summary until after cleanup has completed, preventing contradictory PASS-then-FAIL output.
- Added regression tests for uninstaller-owned directory removal, missing-directory race handling, and reporting PASS only after cleanup.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R8 — Fix Windows NSIS resource paths and installed Worker verification

- Corrected the Windows NSIS resource layout: configured Tauri bundle.resources targets are installed directly below $INSTDIR.
- Aligned the installer post-install gate and exact-Setup smoke test with the actual Worker, Python runtime, LoRA utility and icon locations.
- Aligned the Windows taskbar icon loader with Tauri resource_dir(), which resolves to the directory containing the main executable.
- Added regression tests preventing an extra resources\ prefix from returning in installer, smoke-test or native icon paths.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Fix NSIS installed resource root and Worker verification

- Fixed the root cause of the R7 `AZI-SETUP-1201` failure: Tauri's Windows NSIS template installs configured resource targets directly below `$INSTDIR`; it does not add an extra `resources\` directory.
- Updated the NSIS post-install gate to check `python-runtime\az_worker\az_worker.exe`, the frozen trainer/backend payload, `python\lora_adapter_tools.py`, `icons\ASKOZERO.ico`, and `training-runtime\python\python.exe` relative to `$INSTDIR`.
- Updated the exact-Setup smoke test to inspect those same install-root paths.
- Updated the Windows taskbar icon loader to use `resource_dir()/icons/ASKOZERO.ico`, matching Tauri's Windows `resource_dir()` and NSIS target semantics.
- Added regression checks that compare Tauri resource targets, NSIS hooks, Rust icon lookup, and the post-install smoke verifier; the old extra `resources\` prefix is explicitly rejected.
- Corrected architecture/training documentation that repeated the incorrect extra-directory assumption.


## Previous revision — Development Build 115 R7 — Fix embedded Python package-path validation on Windows PowerShell 5.1

- Replaced the embedded Python runtime -c probe with a temporary UTF-8 probe script, avoiding legacy Windows PowerShell 5.1 native-argument quote stripping.
- The probe still verifies that the private CPython runtime loads only the explicitly selected data-root ML site-packages through ASKOZERO_TRAINING_SITE_PACKAGES.
- The probe file and temporary probe directory are removed after validation, including on failure; no global PATH, registry or Python installation is modified.
- Added a regression contract preventing reintroduction of the fragile nested-quote -c invocation.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R6 — Correct CPython embeddable runtime checksum

- Corrected the CPython embeddable runtime SHA-256 to the official pythonembed-3.13-64 entry in python.org Windows-3.13.17.json; the checksum now matches the exact embeddable-amd64.zip URL.
- Kept strict SHA-256 verification enabled. A file with any other hash is still rejected and removed; the downloader does not accept a checksum reported by an untrusted download source.
- Added a regression contract that pins the CPython URL, official manifest entry and its SHA-256 together so the similarly named embed archive cannot be confused with the embeddable package again.
- No Python installer, system PATH change, registry registration, external training_env dependency or user-data migration is introduced by this checksum correction.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R5 — PowerShell runtime staging fix and documentation cleanup

- Fixed Windows PowerShell 5.1 parsing in the CPython download failure path by formatting the message without ambiguous variable-colon interpolation.
- Kept the SHA-256-verified CPython 3.13 embeddable runtime staging and pip verification unchanged; no Python installer, PATH edit or registry registration is introduced.
- Removed obsolete per-build verification reports, engineering status notes and historical update instruction files; retained the actual product documentation, technical guides, ADRs and chronological changelog.
- Added a single current quality report and a focused documentation-hygiene contract so the source tree no longer grows hundreds of duplicate build notes.
- The cleanup targets repository documentation only; user data, app resources, runtime modules, tests, build tools and existing storage paths are preserved.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R4 — Deterministic app-local CPython staging for Native LoRA training

- Replaced the fragile quiet Python EXE installer stage with the official CPython 3.13.17 embeddable ZIP; python.exe, python313.dll and the standard-library ZIP are extracted deterministically into the exact Tauri resource directory.
- Pinned and SHA-256 verifies both the CPython embeddable archive and pip 26.3.1 wheel before extraction; the builder verifies python.exe, python313.dll, python313.zip, python313._pth and pip before bundling.
- Removed the Python installer process from runtime staging, so staging does not register Python, edit PATH, create a system Python installation or depend on TargetDir argument parsing.
- Added an app-local sitecustomize bridge so the isolated embedded interpreter can load the ML packages installed under the user-selected ASKOZERO data workspace without relying on PYTHONPATH or a sibling training_env.
- Added a runtime smoke test proving the selected-workspace package path is visible to the embedded interpreter before Tauri bundling; missing runtime files now report the exact missing path and source archive validation result.
- Kept all existing application features, user data, models, datasets, LoRA/checkpoints and the selected data-root contract unchanged.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R3 — Python source validation scope fix for bundled CPython runtime

- Fixed BUILD_TEST and BUILD_RELEASE Python syntax validation: the build interpreter now checks ASKOZERO-owned Python modules only and skips the separate CPython distribution under python/runtime_bundle.
- Added a dedicated syntax-check helper that honors source encoding, reports exact file and line, and does not generate pyc files.
- Updated Windows CI to run the same source-only Python syntax check, preventing the Python 3.11 build interpreter from parsing Python 3.13 standard-library sources.
- Kept the bundled training runtime intact; its version, pip and startup are validated using that runtime itself rather than compileall from the older project venv.
- No model, dataset, LoRA/checkpoint, user-selected data root, worker resource mapping or training functionality was removed.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R2 — repair pass for Build 115 R1 regressions, managed training runtime and safe release publishing

- Restored BUILD_TEST.bat and the ASCII startup-diagnostic recovery launchers as developer-only files; they are not included in the user installer.
- Restored the npm dependency-tree integrity check and kept native stderr handling based on process exit codes.
- Updated obsolete test contracts for the current Worker resource layout, build identity, Python lock resolver and managed Native Trainer behavior.
- Kept the installed Native LoRA Trainer on the app-bundled Python runtime and selected data workspace; a sibling training_env is not required for end-user training.
- Added a dedicated release finalizer that verifies the staged Setup hash, atomically replaces the canonical installer, writes SHA256SUMS.txt and only then allows generated build-cache cleanup.
- Retained the persisted light-blue theme, the dark theme and the 15-language interface.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 115 R1 — managed training runtime, accurate Worker packaging checks and a cleaner developer source tree

- Corrected the Worker resource contract gate and checks the actual nested resource mapping and build/verification/bundle order.
- Kept startup diagnostic launchers as developer-only recovery tools for failures that prevent the application window from opening; they are not installed or shipped.
- Removed the sibling training_env from Release/Test build interpreter discovery; build tooling uses the project-local .venv or a normal Python installation.
- Prepared the Native LoRA Trainer to use an ASKOZERO-managed Python runtime and package directory under the selected data workspace, without a manually maintained training_env.
- Added a persistent light-blue theme option in About while retaining the existing dark-emerald theme and the 15-language interface.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 114 R1 — a polished single-file Windows installer and safer storage boundaries

- Creates one branded Windows x64 installer named ASKOZEROAIHub_Setup.exe; the standard user download contains no Portable ZIP or duplicate standalone application EXE.
- Styles the NSIS wizard with the existing ASKOZERO AZ mark and restrained dark/green artwork matching the desktop application.
- Shows the normal Welcome, short agreement, install-folder selection, progress and finish pages; the installation folder remains editable by the user.
- Selects the installer language from the Windows locale without showing a separate language picker, with a broad set of NSIS languages and localized Russian, Swedish and English setup diagnostics.
- Embeds the small Microsoft WebView2 bootstrapper and runs it silently only if the required WebView2 runtime is missing or below the minimum supported version; an internet connection is needed only for that repair path.
- Adds numbered AZI-SETUP error messages and writes a concise diagnostic log to the Windows temporary directory when mandatory Worker resources or a safe install path are missing.
- Protects user files: install is rejected if the target is the selected ASKOZERO_DATA folder, uninstall always preserves AppData and the separately selected user data root, and the app refuses data-root choices that overlap its install directory.
- Keeps the full application feature set and bundles the frozen local Worker with its Native LoRA Trainer, compute backend registry, adapter helper and icon; Rust, Cargo, Node.js, Python, MSVC and NSIS remain build-time tools only.
- Updates version labels, README, changelog, build instructions and GitHub release notes from release_manifest.json; GitHub Actions can create a direct-download pre-release after the Windows Setup smoke-test passes.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 113 R1 — deterministic Worker installation and a single verified Setup

- Maps the PyInstaller onedir Worker directory explicitly to resources/python-runtime/az_worker so the NSIS installer and Rust runtime resolver use the same path.
- Adds NSIS checks for both supported Worker layouts, plus mandatory Native LoRA Trainer, compute backend registry, LoRA adapter utility and branded icon resources.
- Adds an isolated Windows smoke test that silently installs the exact generated Setup, validates installed files and runs the installed Worker protocol/capability probe before release publication.
- Publishes exactly one canonical Windows x64 Setup executable and SHA256SUMS.txt under release/windows-x64; it no longer creates a portable ZIP, a second standalone application EXE, or duplicate root-level installers.
- Generates README release highlights, changelog entry, About/version labels, Tauri/package versions and GitHub Release body from release_manifest.json.
- After the installed-package smoke test passes, removes Cargo target build caches, generated frontend dist, PyInstaller build trees and the temporary frozen Worker bundle while preserving source, node_modules, the project virtual environment, external training_env and all user data.
- Keeps the full application feature set and runtime dependency set; no model, engine adapter, Media Studio, Training Manager, LoRA, Runtime QA or localization capability is intentionally removed.
- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.
- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.
- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.
- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.

## Development Build 112 — storage worker fix and compact Release packaging

- Fixed the `previous_root` ownership conflict in pending storage migration. The worker now owns a clone for migration/retry callbacks while the caller retains its value for the thread-spawn failure path.
- Removed duplicate Python runtime source copies from Tauri and Portable resource staging. The frozen Worker remains the single packaged copy of its runtime modules; the LoRA adapter tool remains external because Rust executes it through the selected Python interpreter.
- Kept physical `native_lora_trainer.py` and `compute_backends.py` in the frozen Worker data directory because the native trainer is executed by a separate user-selected Python process.
- Added a size-oriented Rust Release profile using `opt-level = "s"`, thin LTO, one codegen unit and symbol stripping.
- Removed temporary PyInstaller build trees after Worker verification and the large Rust `target/debug` tree after successful Rust tests. `target/release`, the actual `python/runtime_bundle`, source and user data remain untouched.
- Added NSIS checks for the Worker executable, Native LoRA Trainer, compute backend registry, LoRA adapter helper and branded icon; missing resources now produce specific installer errors.
- Build/test scripts remain developer source tools and are not included in the installed application resources. No app feature area was intentionally removed.
- Windows PowerShell/MSVC/PyInstaller/NSIS installation and installed-size verification remain required on Windows.

## Development Build 111 R5 — Windows PowerShell Rustup stderr handling

- Fixed a Windows PowerShell 5.1 build interruption while probing `rustup --version`: rustup's normal informational stderr banner was being promoted to a terminating `NativeCommandError` by the release script's global `ErrorActionPreference = Stop`.
- Cargo/Rustup version probes now temporarily capture native stderr under `Continue`, restore the prior preference in `finally`, and decide success solely from the process exit code.
- Added a regression contract for the Rustup stderr-handling path. No Rust installation, machine/user PATH, CARGO_HOME, RUSTUP_HOME or user data is modified.

## Development Build 111 R2 — automatic Rust/Cargo discovery

- BUILD_TEST and BUILD_RELEASE now locate an existing Rust/Cargo installation without requiring manual CARGO_HOME, RUSTUP_HOME or PATH commands.
- Discovery checks process/user/machine environment values, registered Windows environment values, PATH, the user Rustup locations and standard .cargo/.rustup roots on fixed local drives.
- The lock-file helper receives the already-resolved cargo.exe and Rustup home as explicit arguments, avoiding dependence on environment propagation into nested PowerShell processes.
- Build-time environment changes remain process-local; ASKOZERO does not install, move or permanently reconfigure Rust.
- Added regression coverage for automatic Rust discovery, explicit helper handoff and Build 111 Rust compilation fixes.

## Build 111 — Explicit user-selected storage

- Removed automatic active data-root selection from the executable volume, C:, AppData or LocalAppData.
- First launch uses a native Windows folder picker before creating the main WebView window.
- Tauri app config/data/localData (including WebView2 profile)/cache/log paths are redirected below the explicitly selected root.
- TEMP, TMP and TMPDIR are redirected to the selected root before Worker and child-process startup.
- Common Hugging Face, Transformers, PyTorch/TorchInductor, Torch Extensions, Triton, Numba, CuPy, CUDA, Sentence Transformers, Python bytecode, Matplotlib, Ultralytics, XDG, pip and uv cache/config paths are redirected below the selected root.
- Missing or unwritable selected drives trigger a folder prompt; no fallback is performed.
- Migration imports old roots read-only, preserves differing files under `migration_conflicts`, and never deletes source files.
- Settings root changes are staged and completed after restart, so the old WebView2 profile is closed before migration.

## Retained Build 110 R1 behavior

- Windows icon-resource parity across NSIS, standalone and Portable outputs.
- Process-tree cancellation for Worker and `sd-cli.exe`.
- Media Studio batch count `Сгенерировано N из X` and bounded 0–100% progress; quantity 1–20.
- Provider-neutral CLI audio adapter and WAV/ASR diagnostics.

See ADR-0114.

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
- Added DXGI, monitor journal, media viewer and 15-locale regression contracts plus ADR-0101. Windows PowerShell/DXGI COM, Cargo/MSVC, Tauri packaging and target RX 580 acceptance remain required.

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
- Windows Build Test, full package checks and real Media Studio generation on the target device remain required.

## Development Build 98 — ASKO PROTECTOR, storage refresh and Media Studio polish

- Added ASKO PROTECTOR as an internal software-level policy module without a separate UI or intrusive protection panel.
- Centralized confirmation handling for cache cleanup, generated-media deletion, journal clearing, training launch, remote attachment submission, media workflows and training-data collection. Duplicate in-flight prompts for the same action/scope are coalesced.
- Added canonical-path checks that keep generated-media copy/delete/dataset operations inside configured output roots. Added no-symlink/no-non-directory checks for cache and process-journal folders.
- Added a localized `unsafe_path` backend error to all 15 application locales.
- Added storage refresh on Settings/About entry, every 30 seconds while visible, on focus/visibility return, and on manual request. Failed refreshes preserve the last valid data and timestamp.
- Added a last-successful-refresh indicator and manual refresh action to Storage views.
- Added a decorative Media Studio stage preview with mode, output dimensions/frame details and engine label; no generation workflow behavior changed.
- Removed a duplicated Build 98 CSS block. No unverified source/runtime files were deleted.
- Full Windows build and acceptance remain required.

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
- Added 15-locale label coverage, Media Studio contract tests and ADR-0100. 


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


## Development Build 111 — strict user-controlled storage

- No implicit default data drive. The main WebView is not created until a user
  explicitly selects and confirms a writable data folder using a native picker.
- Tauri config/data/WebView2 profile/cache/log directories and child-process temp
  plus common AI model/package caches are redirected under that selected root.
- Existing data on legacy executable/system/AppData locations is imported read-only
  only after a destination is explicitly selected. Conflicting files are retained
  under `migration_conflicts`; sources are not deleted or overwritten.
- Legacy default Workspace paths are rebased to the new selected root; custom user
  Workspace paths remain untouched.
- If the selected volume is unavailable or migration fails, ASKOZERO asks for a
  new selection and does not create a C: fallback.
- The NSIS Setup installation folder and first-run data folder are separate user
  choices. Shared Windows runtimes and independently managed external services
  remain governed by Windows/vendor settings.


## Development Build 111 R4 — Rust discovery empty-list handling

- PowerShell Rust path collection now explicitly accepts empty candidate lists while assembling discovery candidates.
- Prevents Windows PowerShell 5.1 parameter-binding failure when PATH, CARGO_HOME, or an optional candidate source is empty; discovery continues through the remaining sources.
- Adds a regression contract asserting that the shared resolver permits empty collections.
- No application runtime, user data, model, or Windows environment settings are changed by this correction.

## Development Build 111 R1 — Windows Rust/Cargo build fixes

- Adds shared Cargo/Rustup discovery for the project-drive Rust installation (including D:\.cargo and D:\.rustup), and restores its PATH after Visual Studio environment initialization.
- Makes Cargo.lock synchronization use the resolved Cargo executable directly.
- Fixes Build 111 Rust compiler errors involving `Cow<str>` path conversion, a moved `PathBuf` in `set_data_root`, and the missing `DialogExt` trait import.
