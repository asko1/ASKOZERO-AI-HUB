# Current quality report — ASKOZERO AI Hub 0.9.9 / Build 115 R10

## Scope

Build 115 R10 changes Windows GPU inventory only. DXGI adapter enumeration is now native Rust code loaded from `dxgi.dll`; the PowerShell CIM script no longer compiles C# with `Add-Type -TypeDefinition`.

## Hardware inventory contract

- DXGI 1.1 uses `CreateDXGIFactory1`, `IDXGIFactory1::EnumAdapters1` and `IDXGIAdapter1::GetDesc1`.
- DXGI 1.0 `CreateDXGIFactory` / `IDXGIFactory::EnumAdapters` / `IDXGIAdapter::GetDesc` remains a compatibility fallback.
- Dedicated memory is read from the pointer-width `SIZE_T` descriptor field and converted to MB only after retrieval.
- PCI Vendor ID and Device ID remain the primary adapter match against `Win32_VideoController.PNPDeviceID`.
- WMI `AdapterRAM` remains diagnostic only and is never promoted to confirmed VRAM.
- The CIM process receives native DXGI results through process-local environment values. No PowerShell `Add-Type`, CodeDom compilation, or temporary C# assembly is involved.
- If DXGI cannot be loaded or returns no usable adapter, VRAM remains unconfirmed and the error contains the native HRESULT/attempt details. No capacity is fabricated.

## Source checks performed in the authoring environment

- Python: 610 passed, 38 subtests passed.
- Node.js: all 25 contract suites passed.
- Python source validation: 9 ASKOZERO-owned modules passed; the bundled Python runtime is deliberately excluded from the build-interpreter syntax check.
- Release metadata: synchronized from `release_manifest.json`.

## Verification boundary

Source-contract, Python and Node.js tests validate the ABI declarations, result transport, PCI matching contract and absence of the old CodeDom path. They cannot prove the actual adapter list on another Windows device. Final hardware acceptance must be performed on the target Windows PC and should show the Radeon RX 580 PCI identity (`VEN_1002`, `DEV_67DF`) with DXGI DedicatedVideoMemory around 8170 MB on the user's reported hardware.

The native Windows DXGI code has not been compiled or executed in this Linux authoring environment. A Windows x64 Release build and target-PC hardware inventory remain required before calling the result device-verified.
