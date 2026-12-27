# Release overview — ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R10

- Product version: `0.9.9`
- Channel: `Pre-Release`
- Development build: `115 R10`
- Installer artifact: `ASKOZEROAIHub_Setup.exe`
- Portable package: not produced.
- Downloadable app EXE duplicate: not produced.
- Installer validation: NSIS post-install resource gate plus a separate isolated silent-install smoke test.

## Release highlights
- Removed the PowerShell Add-Type -TypeDefinition DXGI implementation that could fail before enumeration when .NET CodeDom could not canonicalize the current TEMP/TMP path.
- Added native Rust DXGI enumeration through dxgi.dll, using IDXGIFactory1::EnumAdapters1 and IDXGIAdapter1::GetDesc1 for pointer-width DedicatedVideoMemory, with the DXGI 1.0 EnumAdapters/GetDesc fallback and explicit HRESULT diagnostics.
- Kept the vendor-neutral inventory and matching pipeline: WMI/CIM supplies adapter names, driver versions and PCI PNP IDs; native DXGI supplies dedicated memory and PCI IDs; a unique PCI match is required before VRAM is marked confirmed.
- Passed the small native DXGI result into the existing CIM process through process-local environment data. PowerShell remains responsible only for Windows CIM inventory and JSON shaping; no C# compilation, TEMP/TMP workaround, or system configuration change is needed.
