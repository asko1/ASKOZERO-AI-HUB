# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R10

Build 115 R10 moves DXGI adapter enumeration out of PowerShell Add-Type/CodeDom and into the native Rust Windows layer. The app reads 64-bit DedicatedVideoMemory, retains PCI vendor/device matching and the DXGI 1.0 fallback, and passes the native inventory to the existing CIM pipeline without depending on TEMP/TMP or a C# compiler.

## Included changes
- Removed the PowerShell Add-Type -TypeDefinition DXGI implementation that could fail before enumeration when .NET CodeDom could not canonicalize the current TEMP/TMP path.
- Added native Rust DXGI enumeration through dxgi.dll, using IDXGIFactory1::EnumAdapters1 and IDXGIAdapter1::GetDesc1 for pointer-width DedicatedVideoMemory, with the DXGI 1.0 EnumAdapters/GetDesc fallback and explicit HRESULT diagnostics.
- Kept the vendor-neutral inventory and matching pipeline: WMI/CIM supplies adapter names, driver versions and PCI PNP IDs; native DXGI supplies dedicated memory and PCI IDs; a unique PCI match is required before VRAM is marked confirmed.
- Passed the small native DXGI result into the existing CIM process through process-local environment data. PowerShell remains responsible only for Windows CIM inventory and JSON shaping; no C# compilation, TEMP/TMP workaround, or system configuration change is needed.

## Download
- `ASKOZEROAIHub_Setup.exe` — single Windows x64 NSIS installer.
- `SHA256SUMS.txt` — SHA-256 checksum for the installer.

The installer is published only after the release pipeline silently installs it into a temporary directory and validates the installed Worker, bundled CPython runtime, Native LoRA Trainer, compute backend registry, LoRA helper and branded icon.

Rust, Cargo, Node.js, MSVC and NSIS are build-time tools. The app-local Python runtime for the built-in trainer is included. ML packages are prepared automatically in the selected data workspace on first compatibility check; no system Python or sibling training_env is required. User-selected models, datasets and application data are not bundled into this installer.
