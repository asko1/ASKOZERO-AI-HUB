# Development Build 100 R3 — engineering status

## Baseline and compatibility

Build 100 is an incremental full-source update based on the user-supplied Build 99 R3 archive. It retains the R3 Media Studio layout, image runtime VRAM/RAM options, existing resource recommendation helper, and all prior Build 98/99 behavior.

No existing user data, profiles, model files, datasets, LoRA adapters, checkpoints, workspaces, generated media, credentials or chat history is intentionally moved, reset or deleted. R2 adds one backward-compatible persisted image setting, `vramBudgetGb`, with a serde default of 0 (Auto). The legacy `vramReserveGb` field remains readable and is retained for old app/worker compatibility; the new UI no longer exposes or forwards it. Worker protocol version and envelope are unchanged.

## R3 refinements — GPU MB units and DXGI diagnostics

- The Media Studio GPU budget control now displays integer MB. The slider maps MB to the existing persisted GiB field (`vramBudgetGb`) by dividing by 1024, then maps the saved value back to MB for display. This avoids a config-schema migration and keeps Worker IPC and `--max-vram` values in GiB.
- The slider uses 64 MB steps. 0 remains Auto. An 8 GiB manual ceiling is rendered as 8192 MB and is explicitly not presented as detected physical capacity while the inventory is Unknown.
- Hardware inventory now attempts PCI Vendor ID / Device ID matching from the WMI PNPDeviceID before normalized adapter-name matching. The single-WMI/single-DXGI fallback remains bounded to the one-to-one case.
- Each GPU row now carries a diagnostic that reports DXGI enumeration failure/bitness, zero adapters, PCI/name match path and capacity, or available DXGI candidates when a unique match is not found. The detail is surfaced under the adapter name to aid target-PC diagnosis.
- Media Studio hardware summary, hardware-adapter entries, runtime assessment VRAM values, Monitoring and Live Workspace VRAM counters display MB. RAM and CPU units remain unchanged.
- The hardware detection result can still legitimately remain Unknown when the DXGI call or association fails; R3 adds diagnostics rather than guessing a capacity from the adapter name.

## Implemented

### DXGI VRAM inventory

- Added DXGI 1 adapter enumeration using `CreateDXGIFactory1`, `IDXGIFactory1::EnumAdapters1`, and `IDXGIAdapter1::GetDesc1`.
- Captures `DedicatedVideoMemory` as a 64-bit MiB field and labels its source as DXGI.
- WMI `AdapterRAM` remains in the payload as a diagnostic value. The frontend and resource helper reject the WMI saturation boundary rather than treating it as confirmed adapter capacity.
- Ambiguous adapter association or DXGI failure leaves VRAM unknown. No assumption is made from the GPU product name.
- The Media Studio helper prefers DXGI hardware capacity over conflicting WDDM total-memory telemetry. Telemetry is used only when its adapter identity can be associated unambiguously. If DXGI cannot confirm physical capacity, a 4090–4096 MiB WDDM value is not treated as independent evidence of a true 4 GiB adapter, even when WMI inventory is unavailable.


### GPU managed-memory budget (R2 correction)

- R1 exposed a UI mismatch: the visible control was a free-memory reserve (`--max-vram -N`) and had a hard-coded 4 GiB slider ceiling. That is not the requested GPU budget and is independent of hardware detection.
- R2 replaces the control with an explicit positive managed VRAM budget (`vramBudgetGb`). The slider maximum follows confirmed adapter capacity, up to 64 GiB. If capacity is unknown, the slider exposes an 8 GiB manual input ceiling with a localized warning; this is not shown as a detected capacity.
- 0 means Auto. A positive value is forwarded as positive `--max-vram N` only when the selected engine advertises `--max-vram`; unsupported options remain engine-managed.
- The hardware recommendation starts at roughly 80% of confirmed dedicated VRAM, retaining at least 0.75 GiB headroom. It does not sum unrelated GPUs or estimate VRAM from a product name.
- The old negative reserve behavior remains available only to legacy callers that explicitly pass `--vram-reserve-gb`; new ASKOZERO app builds send `--vram-budget-gb`.
- RAM limit behavior remains independent and capability-gated through `--max-ram`.

### Live Workspace process/activity journal

- Replaced the training-only log surface in the monitor dock and detached window with the bounded shared Activity Journal.
- Added All, Training, Images, Video, Network/Servers, Voice/Audio and Errors filters and search.
- Kept the training status/progress summary and existing system-wide resource metrics.
- Uses bounded snapshots and a Tauri event for detached-window updates; no duplicate monitoring worker is created.

### Media preview viewer

- Generated image tiles are clickable and open the in-app viewer; missing thumbnails trigger a bounded preview retry when clicked.
- The existing inline generated-video player and its controls are retained; a separate expand action opens the modal with video controls.
- Escape/backdrop close behavior is implemented. Existing output file actions remain present.

## R1 regression correction

- Removed the newly introduced `placeholder=` attribute from the Live Workspace journal search input. The field keeps `aria-label` for assistive technology and `title` as a hover hint. Search state and filtering are unchanged. This restores the existing project-wide Model Manager form contract that forbids visible placeholder props in `App.tsx`.
- Added a Node.js regression guard for the accessible, placeholder-free activity search.

## Known verification boundary

The embedded DXGI PowerShell/C# COM interop requires target-Windows execution; this environment cannot run Windows PowerShell, Cargo/MSVC or Tauri packaging. The activity and viewer code has source/contract tests and syntax transpilation, but the detached window and native video decode require manual acceptance on Windows. The monitor continues to expose system-wide hardware telemetry and task journal entries; it does not yet attribute CPU/GPU usage to each individual operating-system process.

Latest R3 preparation checks are recorded in `docs/BUILD_100_VERIFICATION.md`. Windows-specific DXGI COM execution, Cargo/MSVC, Tauri packaging and target-device acceptance remain pending.

See `docs/BUILD_100_VERIFICATION.md` for exact checks and `BUILD100_UPDATE_INSTRUCTIONS.txt` for the safe update procedure.
