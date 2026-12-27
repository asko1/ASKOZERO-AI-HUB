# ADR-0104: Robust DXGI COM adapter enumeration and HRESULT reporting

- Status: Accepted
- Date: 2026-12-23
- Scope: Windows hardware inventory

## Context

Build 101 reported `DXGI enumeration returned 0 adapters` on a 64-bit PowerShell process even though WMI identified the Radeon RX 580. Source review showed that `EnumAdapters1` preserved HRESULT but the loop silently stopped on every unexpected negative HRESULT or null adapter pointer. The diagnostic therefore could not distinguish `DXGI_ERROR_NOT_FOUND` from an ABI, interface, or driver error. The implementation also relied on inherited COM interface declarations in an embedded C# interop definition.

## Decision

Declare DXGI factory and adapter COM interfaces with explicit flattened, ABI-ordered vtable methods. Attempt the DXGI 1.1 `IDXGIFactory1::EnumAdapters1` + `IDXGIAdapter1::GetDesc1` path first. If it yields no adapter, attempt the desktop-compatible DXGI 1.0 `IDXGIFactory::EnumAdapters` + `IDXGIAdapter::GetDesc` path. Preserve HRESULT values for factory creation, enumeration and descriptor retrieval. Include the successful enumeration API in per-adapter diagnostics and include both attempted APIs and HRESULT descriptions when both fail.

Both descriptor structures expose dedicated adapter memory as `SIZE_T`, represented with `UIntPtr` in the 64-bit process. WMI `AdapterRAM` remains a diagnostic field only; a value at the 32-bit boundary is never promoted to confirmed capacity.

## Consequences

- The DXGI probe can distinguish no adapters from a failed COM method call.
- The legacy factory path provides an independent desktop API fallback; it does not switch compute backend or runtime. Microsoft documents that the factory enumerates adapters and that `EnumAdapters` returns `DXGI_ERROR_NOT_FOUND` only when the requested index is beyond the available adapter count.
- Source contracts can verify method layout and HRESULT handling, but only execution under Windows PowerShell with the actual DXGI runtime and GPU driver can validate the ABI and RX 580 descriptor.
- Unknown capacity remains unknown; the inventory does not guess 8 GiB from the GPU model or WMI saturation.

## Non-goals

This change does not install GPU drivers, select CUDA/ROCm/Vulkan/DirectML, infer a compute backend from adapter name, or alter user model/runtime configuration.


Superseded for implementation details by [ADR-0115: Native DXGI hardware inventory](ADR-0115-native-dxgi-hardware-inventory.md). The current implementation calls DXGI from native Rust and does not compile C# through PowerShell CodeDom.
