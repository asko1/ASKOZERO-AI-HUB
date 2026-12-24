# ADR-0102: Positive managed GPU memory budget for image generation

- Status: Accepted
- Date: 2026-12-23
- Scope: ASKOZERO AI Hub 0.9.9 Pre-Release, Development Build 100 R2

## Context

Build 99 R3 exposed `vramReserveGb` as a free-memory reserve and capped its slider at 4 GiB. This was not a managed GPU allocation budget and could not represent the RX 580 8 GiB capacity. Build 100 R1 also introduced DXGI inventory, but a failed DXGI lookup could still be followed by a WDDM telemetry value that repeated the WMI 32-bit 4 GiB boundary.

The selected `sd-cli` may support `--max-vram`. In that engine contract, a positive value sets a managed per-device memory budget, zero delegates to automatic engine management, and a negative value reserves free memory. These meanings must not be conflated in the UI.

## Decision

1. Add persisted `vramBudgetGb` as a separate positive budget. Default is 0 (Auto).
2. Retain the old `vramReserveGb` property as a deprecated compatibility field. Do not silently reinterpret its saved value as a positive budget.
3. Set the UI slider maximum from confirmed dedicated VRAM, with a 64 GiB software ceiling. For unknown capacity, expose an explicitly warned 8 GiB manual control range; this is not a detection result and Auto remains the default.
4. Recommend approximately 80% of confirmed physical capacity while retaining at least 0.75 GiB for driver/desktop/other allocations. Do not aggregate unrelated adapters.
5. Prefer matched DXGI `DedicatedVideoMemory` over WMI/WDDM. Reject WMI values at the 4090–4096 MiB 32-bit boundary. If DXGI is unavailable and matched WDDM telemetry repeats that same boundary while WMI is saturated, treat capacity as Unknown/Auto.
6. Pass positive `--max-vram N` only when the selected engine advertises the option. A zero budget passes no max-vram override. Legacy explicit negative reserve input remains supported for older callers, but the new app UI does not generate it.
7. Record the effective requested budget in the Worker activity log only when the option is actually passed.

## Consequences

- An RX 580 confirmed by DXGI at 8192 MiB exposes a 0–8 GiB budget slider; the conservative recommendation is 6.5 GiB.
- A confirmed 4 GiB device exposes a 0–4 GiB slider.
- Unknown capacity is not misrepresented as 4 GiB; it uses Auto by default and a clearly labeled manual slider ceiling of 8 GiB.
- Existing user configuration remains readable. The legacy reserve field is retained but no longer controls the new UI or new Rust-to-Worker argument.
- The selected engine and its own capability checks remain authoritative; unsupported memory flags are not passed.

## Validation

- Node.js contracts cover RX 580 8 GiB, confirmed 4 GiB, unknown capacity, multi-GPU handling, conflicting telemetry and legacy compatibility.
- Python runtime tests cover positive budget forwarding, emitted diagnostics, legacy negative reserve, capability detection and OOM fallback behavior.
- Target-Windows DXGI COM execution, full Cargo/MSVC build and real RX 580 acceptance remain required.
