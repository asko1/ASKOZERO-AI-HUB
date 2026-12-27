# ADR-0102: GPU budget MB UI and DXGI PCI identity matching

- Status: Accepted
- Date: 2026-12-23
- Scope: Development Build 100 R3

## Context

Build 100 R2 corrected the GPU budget semantics and removed a fixed 4 GiB UI ceiling. On the target RX 580, however, DXGI capacity remained unconfirmed. Users also asked for a finer, more transparent view of GPU memory than fractional GB values.

## Decision

1. Display GPU VRAM and managed GPU budgets as integer MB throughout Media Studio, hardware inventory, runtime-assessment VRAM fields, Monitoring and Live Workspace. RAM remains in GB.
2. Preserve the existing `vramBudgetGb` persisted setting and Worker/CLI interface. Convert between UI MB and the existing GiB representation at the frontend boundary (`1024 MB = 1 GiB`). This avoids a persisted-config migration.
3. Use 64 MB slider increments. Keep 0 = Auto. An unknown adapter capacity may expose a manual 8192 MB ceiling, but this must be labeled as a manual range, never as detected physical memory.
4. Improve DXGI/WMI adapter association by matching PCI Vendor ID / Device ID parsed from WMI `PNPDeviceID` before normalized display names. Keep the constrained single-adapter fallback only for the one-WMI/one-DXGI case.
5. Return a per-adapter diagnostic describing native DXGI enumeration failure/HRESULTs, empty enumeration, match mode and descriptor memory/PCI IDs, or candidate adapters when matching is ambiguous.
6. Never infer physical VRAM from a product name or from a saturated WMI `AdapterRAM` value.

## Consequences

- Existing user settings remain compatible; no new config field or Worker protocol version is introduced.
- The user can set more precise engine budgets such as 5120, 6144 or 6656 MB while the backend still receives GiB values expected by the existing `--max-vram` path.
- If DXGI remains unavailable, the UI stays honest (Unknown/Auto) and presents enough evidence to diagnose the Windows/driver enumeration or adapter-matching layer.
- The current native Rust DXGI implementation still requires execution on Windows with the target AMD driver; source tests cannot certify the actual adapter call. See ADR-0115 for the replacement of the former PowerShell/CodeDom implementation.
