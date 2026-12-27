# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R10


<!-- ASKOZERO_RELEASE_METADATA:START -->
> **Pre-Release source build.** Build 115 R10 moves DXGI adapter enumeration out of PowerShell Add-Type/CodeDom and into the native Rust Windows layer. The app reads 64-bit DedicatedVideoMemory, retains PCI vendor/device matching and the DXGI 1.0 fallback, and passes the native inventory to the existing CIM pipeline without depending on TEMP/TMP or a C# compiler.
> Release identity: **ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R10**. Standard distribution is one verified NSIS Setup executable: `ASKOZEROAIHub_Setup.exe`.
<!-- ASKOZERO_RELEASE_METADATA:END -->
ASKOZERO AI Hub is a model-neutral Windows workspace for local AI chat, media workflows, model management and training.

## Development Build 115 R10

- Removed the PowerShell Add-Type -TypeDefinition DXGI implementation that could fail before enumeration when .NET CodeDom could not canonicalize the current TEMP/TMP path.
- Added native Rust DXGI enumeration through dxgi.dll, using IDXGIFactory1::EnumAdapters1 and IDXGIAdapter1::GetDesc1 for pointer-width DedicatedVideoMemory, with the DXGI 1.0 EnumAdapters/GetDesc fallback and explicit HRESULT diagnostics.
- Kept the vendor-neutral inventory and matching pipeline: WMI/CIM supplies adapter names, driver versions and PCI PNP IDs; native DXGI supplies dedicated memory and PCI IDs; a unique PCI match is required before VRAM is marked confirmed.
- Passed the small native DXGI result into the existing CIM process through process-local environment data. PowerShell remains responsible only for Windows CIM inventory and JSON shaping; no C# compilation, TEMP/TMP workaround, or system configuration change is needed.

## Build on Windows (maintainers only)

- Double-click `BUILD_RELEASE.bat` to build the Windows x64 Setup. The script runs the developer checks automatically, prepares the Worker and private Python runtime, creates the NSIS installer, silently installs that exact installer into a temporary directory, validates the Worker/runtime, and then publishes the canonical Setup and SHA-256 file.
- The finished installer is written to `release/windows-x64/ASKOZEROAIHub_Setup.exe`. A source archive is not the installer.

## User installation

A person installing the finished Setup does not need Rust, Cargo, Rustup, Node.js, npm, MSVC, NSIS, system Python or a sibling `training_env`. The app carries its Worker and private Python interpreter. Native Qwen2 LoRA packages are prepared automatically in the selected data workspace on first use. Other training methods are offered only by a selected engine that declares and passes validation for those capabilities.

For the built-in trainer's supported methods and device limits, see [Training System](docs/TRAINING_SYSTEM.md). Maintainer build steps are in [Build and Release](docs/development/BUILD_AND_RELEASE.md).
