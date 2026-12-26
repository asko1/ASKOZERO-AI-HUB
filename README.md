<div align="center">

# ASKOZERO AI Hub

### A local-first AI workspace for Windows

**Chat · Model Management · Image & Video Workflows · Voice Tools · LoRA Training · System Monitoring**

[![Windows x64](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-2563eb)](https://www.microsoft.com/windows)
[![Pre-release](https://img.shields.io/badge/status-pre--release-orange)](https://github.com/asko1/ASKOZERO-AI-HUB/releases)
[![Development build](https://img.shields.io/badge/build-0.9.9%20%2F%20110%20R1-64748b)](https://github.com/asko1/ASKOZERO-AI-HUB)
[![Windows checks](https://github.com/asko1/ASKOZERO-AI-HUB/actions/workflows/build-windows-test.yml/badge.svg)](https://github.com/asko1/ASKOZERO-AI-HUB/actions/workflows/build-windows-test.yml)

[Download](https://github.com/asko1/ASKOZERO-AI-HUB/releases) · [Report a bug](https://github.com/asko1/ASKOZERO-AI-HUB/issues/new?template=bug_report.yml) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

</div>

---

## What is ASKOZERO AI Hub?

ASKOZERO AI Hub is a Windows desktop application that brings several AI workflows into one configurable workspace. It helps you connect to language-model runtimes, inspect local model files, run image and video workflows, configure speech tools, manage supported LoRA training jobs, and monitor application activity and system resources.

ASKOZERO is an **orchestration and management application**, not a model or a replacement for every AI runtime. You choose the engines, model files, endpoints, workflows, and training environments that you want to use. Compatibility is checked against the selected component where possible; the application does not assume that every model or backend works with every device.

> **Project status:** Pre-release — application version `0.9.9`, Development Build `110 R1`. Features and compatibility may change. Read the limitations below before relying on a workflow.

## What you can do

### Chat and Model Hub

- Configure profiles for **llama.cpp**, **Ollama**, **LM Studio**, **vLLM**, and generic OpenAI-compatible endpoints.
- Manage local `llama-server` processes for profiles configured for the local llama.cpp adapter.
- Browse a bounded, read-only inventory of model files in folders you explicitly select.
- Review one-shot model/resource-fit estimates based on available metadata, RAM, reported VRAM, and disk space.
- Run an explicit generation check for a selected profile. A catalogue entry or model-list response alone is not treated as proof that generation works.

Model Intelligence provides conservative estimates, not benchmark guarantees or a promise that a model will load. Unknown hardware values remain unknown rather than being guessed.

### Media Studio

- Configure local image generation through a compatible **stable-diffusion.cpp `sd-cli`** executable.
- Select a batch of **1–20 images** and follow a normalized progress indicator showing completed images and overall progress from 0% to 100%.
- Validate an explicitly selected compute backend against evidence from the exact image-engine executable; unsupported choices are not silently substituted.
- Connect video workflows to a separately installed **ComfyUI** server through its HTTP API.

Video workflow support includes generate, edit-from-image, and reference-conditioned modes. You must provide compatible API-format workflow JSON, models, and any required ComfyUI custom nodes. ASKOZERO does not bundle those assets.

### Voice workspace

- Configure separate speech-to-text (STT) and text-to-speech (TTS) components.
- Use compatible local command-line tools with user-defined argument templates and model paths.
- Record speech through the application, convert it to mono 16 kHz PCM WAV for the configured STT component, and place the returned text in the chat input for user review.

The current generic speech adapter is a **local CLI contract**. It is not a universal prompt format and does not automatically make arbitrary executables, Python modules, or HTTP speech services compatible. No preferred speech model is bundled or installed automatically.

### Training Manager

- Inspect a selected local model, dataset, Python environment, and supported training configuration before launch.
- Use the built-in Native Trainer for **LoRA training on supported local Hugging Face Qwen2-family causal language models**.
- Select an external Python trainer through the documented trainer entrypoint/manifest contract.
- Inspect JSON and JSONL datasets before starting a job and keep training outputs separate from the base model.

The built-in trainer does **not** claim QLoRA, full fine-tuning, vision-model, GGUF, or arbitrary-architecture support. Other training methods require a compatible external trainer.

### Monitoring and Activity Journal

- View system resource telemetry and the application's task/process activity in the monitoring workspace.
- Inspect task events, statuses, diagnostics, and errors through the Activity Journal.
- Open the Live Workspace as a compact monitoring surface.

System-wide CPU/RAM/GPU/VRAM telemetry is not the same as per-process resource attribution. The current interface does not claim precise per-process CPU/GPU usage for every engine.

## Design principles

- **User-selected components:** model weights, engines, endpoints, ComfyUI workflows, and training environments are configured by the user.
- **Evidence-based compatibility:** the selected executable or service is authoritative for its supported flags and capabilities.
- **No invented hardware facts:** unavailable VRAM, backend support, or performance values remain unknown instead of being fabricated.
- **Explicit actions:** discovery, compatibility assessment, saving a profile, starting a server, and verifying generation are separate steps.
- **Bounded operations:** local inventory scans, network responses, worker messages, and diagnostic paths use explicit limits.
- **Data preservation:** ordinary application updates are designed not to overwrite user model files, datasets, LoRA adapters, checkpoints, workflows, or chat history.

## Installation

1. Open the [GitHub Releases](https://github.com/asko1/ASKOZERO-AI-HUB/releases) page.
2. Download `ASKOZERO_Setup.exe` for the standard Windows installation.
3. Run the installer and launch ASKOZERO from the Start Menu or its newly created shortcut.

A portable package may also be published as `ASKOZERO_Portable.zip`. When using it, extract the **entire archive** and keep `ASKOZERO.exe` beside its `resources` directory. Do not move or run the EXE by itself.

### External components

The source package does not include model weights or automatically install third-party AI engines. Depending on the features you use, you may need to install and configure components such as llama.cpp, Ollama, LM Studio, vLLM, a compatible `sd-cli`, ComfyUI, speech command-line tools, Hugging Face model files, or a separate Python training environment.

## System and development requirements

### Running the packaged application

- Windows 10/11, x64.
- Microsoft WebView2 Runtime.
- External AI engines, models, workflows, and training dependencies required by the features you choose.

There is no single GPU minimum that guarantees every workflow. Requirements depend on the selected model, engine, resolution, context, backend, and available system memory. Check the selected engine and model rather than relying on a generic hardware claim.

### Building from source

The supported Windows build environment is documented in [`docs/BUILD_WINDOWS.md`](docs/BUILD_WINDOWS.md). It includes:

- Windows 10/11 x64.
- Node.js/npm.
- Python 3.11–3.13 x64.
- Rust stable with the `x86_64-pc-windows-msvc` target.
- Visual Studio Build Tools with **Desktop development with C++** and Windows SDK.
- WebView2 Runtime and NSIS 3.x for installer creation.

From the project root, run:

```powershell
.\BUILD_TEST.bat
```

After the complete test and development checks succeed, create the Windows release package with:

```powershell
.\BUILD_RELEASE.bat
```

The release script produces `ASKOZERO.exe`, `ASKOZERO_Setup.exe`, `ASKOZERO_Portable.zip`, a `resources` directory, and `SHA256SUMS.txt`. Keep the EXE and its companion `resources` directory together.

## Documentation

- [Windows build and installation guide](docs/BUILD_WINDOWS.md)
- [Adapter architecture](docs/ADAPTER_ARCHITECTURE.md)
- [Model Intelligence](docs/MODEL_INTELLIGENCE.md)
- [Local Model Inventory](docs/MODEL_MANAGER.md)
- [Training System](docs/TRAINING_SYSTEM.md)
- [Voice Components](docs/VOICE_INPUT.md)
- [Video Workflows](docs/VIDEO_WORKFLOWS.md)
- [Worker Protocol](docs/WORKER_PROTOCOL_V1.md)
- [Localization](docs/LOCALIZATION.md)
- [Build 110 verification scope](docs/BUILD_110_VERIFICATION.md)
- [Build 110 R1 update instructions](BUILD110_UPDATE_INSTRUCTIONS.txt)
- [Changelog](CHANGELOG_0.9.9_PRE_RELEASE.md)

## Known limitations

- ASKOZERO does not bundle model weights, third-party model servers, image/video binaries, ComfyUI custom nodes, or speech models.
- A model inventory result or resource-fit estimate does not prove that the selected engine can load or generate with that model.
- Backend options are engine-specific. A GPU vendor name does not prove that a particular compute API is installed or supported by the selected binary.
- The generic speech adapter currently targets compatible local CLI tools; other transports require separate adapters.
- The built-in Native Trainer is limited to its documented Qwen2-family LoRA scope.
- Video generation requires the user's own ComfyUI server, API-format workflows, models, and custom nodes.
- Windows installation, driver, runtime, and hardware acceptance should be verified on the target machine. Source tests are not a substitute for testing the packaged installer.

## License

No `LICENSE` file is currently included in this repository. Until the project owner selects and adds a license, do not assume that the source code may be redistributed, relicensed, or used commercially.

## Community and support

- Use [Issues](https://github.com/asko1/ASKOZERO-AI-HUB/issues) for reproducible bugs and feature requests.
- Read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting code.
- Read [SECURITY.md](SECURITY.md) before reporting a security issue.

---

<div align="center">

**ASKOZERO AI Hub — one workspace, your choice of AI engines.**

</div>
