# ADR-0115: Native DXGI hardware inventory

- Status: Accepted
- Date: 2026-12-27

## Context

The Windows hardware inventory previously embedded a C# DXGI interop implementation in a PowerShell script and compiled it at runtime with `Add-Type -TypeDefinition`. `Add-Type` uses .NET CodeDom temporary files. On systems where the inherited TEMP/TMP path cannot be canonicalized by CodeDom, compilation fails before DXGI enumeration begins. The application then reports VRAM as unconfirmed even though the GPU driver is installed.

## Decision

Enumerate DXGI adapters in the native Rust Windows layer by loading `dxgi.dll` and calling its factory exports through the documented COM ABI. Prefer DXGI 1.1 (`CreateDXGIFactory1`, `EnumAdapters1`, `GetDesc1`) and retain DXGI 1.0 (`CreateDXGIFactory`, `EnumAdapters`, `GetDesc`) as fallback. Read `DedicatedVideoMemory` at `SIZE_T` width, preserve Vendor ID and Device ID, and return adapter name, PCI identity, memory in MB, and the enumeration API used.

Pass this bounded, process-local inventory to the existing PowerShell CIM query. PowerShell continues to collect CPU, OS, WMI adapter names/driver versions/PNP IDs, RAM and disk metadata, and performs the established unique PCI/name matching. It no longer compiles or loads C# source.

## Invariants

- No PowerShell `Add-Type -TypeDefinition` or CodeDom compilation is used for GPU discovery.
- GPU discovery does not depend on TEMP/TMP or a system C# compiler.
- WMI `AdapterRAM` is diagnostic only; it is not a trusted VRAM source.
- If DXGI fails or matching is ambiguous, dedicated VRAM remains unconfirmed rather than fabricated.
- The same hardware inventory contract remains vendor-neutral across AMD, NVIDIA and Intel adapters.

## Validation

Source-contract tests verify COM vtable slots, DXGI 1.1/1.0 fallback, pointer-width memory, result transport, PCI matching and removal of the prior CodeDom path. A Windows x64 build and real-device validation are still required to verify the ABI against the target PC's DXGI implementation.
