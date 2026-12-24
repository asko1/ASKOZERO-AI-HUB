# ADR-0101: DXGI VRAM inventory, shared Live Workspace activity, and media viewer

- Status: Accepted for Development Build 100; target-Windows acceptance pending
- Date: 2026-12-23

## Context

Build 99 R3 hardware inventory reported an RX 580 as 4 GiB even though the installed adapter is an 8 GiB model. The current hardware inventory used WMI `Win32_VideoController.AdapterRAM`, a 32-bit field that can saturate around the 4 GiB boundary. Separately, the Live Workspace monitor surfaced only the Training log even though the application already maintained a shared activity journal for Training, image/video generation, network/server and voice tasks. Generated images and videos had file actions and inline previews but no unified large click-to-open viewer.

## Decision

1. Query DXGI adapter descriptions and use `IDXGIAdapter1::GetDesc1::DedicatedVideoMemory` as the primary dedicated-memory value. Match DXGI and WMI adapters by normalized identity; permit a fallback match only for a single WMI and single DXGI adapter. Keep WMI `AdapterRAM` for diagnostics, but do not promote values at or above 4090 MiB to confirmed memory capacity. Media Studio prefers DXGI inventory over conflicting WDDM capacity and uses runtime telemetry only when adapter identity is unambiguous. If capacity cannot be confirmed, retain Unknown/Auto.
2. Reuse the existing Activity Journal in the embedded monitor dock and detached monitor. Send a bounded journal snapshot and updates to the detached window; provide matching category filters and search. Keep existing system-wide CPU/RAM/GPU/VRAM metrics and training status summary.
3. Reuse existing image preview loading and video asset URLs to provide one large in-app viewer. Keep existing file management controls separate and make viewer close behavior explicit.

## Alternatives rejected

- Treating WMI's 4 GiB boundary as a valid 4 GiB VRAM total: rejected because it can understate 6/8/12/16 GiB adapters and produce misleading recommendations.
- Guessing VRAM from the GPU model string: rejected because product names do not prove installed memory capacity, especially for board variants.
- Building a second monitor journal or a new telemetry worker: rejected because the shared Activity Journal and existing system metrics already provide the required data without duplicating resource polling.
- Opening media only through the OS file manager: rejected as the only interaction because users need an immediate in-app image/video preview; existing open/copy/delete actions remain available.

## Consequences

- DXGI detection may fail on a driver/session where COM interop is unavailable; the correct fallback is Unknown/Auto rather than a guessed capacity.
- Source-contract tests cannot certify the DXGI COM ABI or adapter matching. Windows acceptance must verify the RX 580 is returned as approximately 8192 MiB.
- The monitor now exposes task journal events across supported task categories, but resource metrics remain system-wide rather than per-process.
- Existing inline video controls remain in the result tile; the expand action opens the large viewer with its own playback controls.
- No saved configuration schema, model files, generated media paths, Worker protocol version or user-data migration is introduced.
