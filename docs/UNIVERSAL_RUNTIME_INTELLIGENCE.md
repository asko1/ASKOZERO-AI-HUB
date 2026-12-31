# Universal Runtime Intelligence

## Product contract

ASKOZERO is model-, engine-, vendor- and device-neutral at the product layer. It does not promise that every backend works with every GPU. It discovers what the installed runtime actually exposes, chooses only confirmed execution paths, and otherwise leaves placement to the engine or explains the missing evidence.

The runtime contract is deliberately conservative:

- A GPU vendor name, marketing model name, or catalog entry is not proof that an execution backend is installed or usable.
- Engine help output and runtime API results are scoped to the exact binary/environment being used.
- Unknown CPU/GPU memory values remain unknown. The application does not fabricate free VRAM, add unrelated device memory pools together, or assume a device is supported because Windows can see it.
- Automatic placement is an execution hint, not a benchmark. A larger memory pool is not necessarily a faster processor.
- User-persisted model, quantization, quality, resolution, device, and engine settings are not silently rewritten.

## Current implementation

### Shared backend identity

`python/compute_backends.py`, `src/compute_backends.ts`, and `src-tauri/src/compute_backends.rs` share canonical backend identities. Catalog membership is descriptive only; per-engine availability must be established separately. The registry includes CPU and supported accelerator families, including CUDA, ROCm/HIP, Vulkan, DirectML, OpenCL, OpenVINO, SYCL, Metal and PyTorch XPU. It does not inject every catalog item into every engine.

The PyTorch training probe enumerates devices through the APIs exposed by the selected Python environment. CUDA and ROCm/HIP share the PyTorch `torch.cuda` namespace and are distinguished using PyTorch runtime metadata. Intel XPU is enumerated through `torch.xpu` only when that API reports an available device. Explicit device selections are validated against the returned device list; a missing requested device is an error, not a silent CPU fallback. The built-in LoRA trainer uses the selected API for seeding, device naming and the memory-fraction limiter when that API provides it.

Auto-selection prefers a discrete device only when the runtime explicitly exposes an integrated/discrete property. Otherwise it preserves runtime enumeration order. Reported capacity can be used as a fit-oriented tie-breaker, but is never described as a speed measurement. It does not sum memory across adapters.

### Engine-scoped capabilities

`python/runtime_intelligence.py` inspects the exact engine help text and runtime output. It records advertised options such as backend selection, device selection/enumeration, CPU offload, memory budgets, parameter placement, VAE tiling and multi-device split. Unsupported or unadvertised options are not injected into command lines. If no reliable evidence exists, capability remains unknown and the engine keeps its own policy.

The execution planner is a dependency-free, side-effect-free policy helper. It accepts task-adapter requirements and measured resource evidence; it never starts a process, changes a profile or mutates model settings. It only treats free device memory as measured when telemetry marks it measured. Distinct GPU pools are evaluated separately.

### Image generation

The stable-diffusion.cpp adapter inspects the selected binary's help and reports the confirmed capabilities in the generation log. Backend flags and memory-control flags are added only when that exact binary advertises them. The engine's own auto-fit and parameter-residency behavior remains authoritative unless the user has explicitly selected a supported option.

When a generation fails with a positively identified GPU-memory allocation error, ASKOZERO first retries the same requested dimensions with `--offload-to-cpu` only when that flag is advertised and was not already enabled. If the retry also reports a GPU-memory allocation failure, Auto mode may make one final same-resolution attempt with `--backend cpu`, but only when the exact selected binary help advertises `cpu` as a backend choice. Explicit user backend preferences are never overridden. Resolution reduction is a later fallback and is reported as such. Non-memory errors are not disguised as VRAM failures and do not trigger repeated retries.

Model-family adapters continue to map their components explicitly. For Qwen-Image-2.1 the main GGUF is passed as `--diffusion-model`, Qwen3-VL as `--llm`, and the matching VAE as `--vae`; CLIP is not populated for this family. Optional vision projection is not required for text-to-image generation.

### Local versus remote tasks

The Runtime Coordinator distinguishes local GPU work from server-owned work:

- Local GPU-bound chat, image generation, and loopback workflow tasks share the local GPU gate while the device-to-engine mapping is not sufficiently explicit to permit safe per-device concurrency.
- Remote workflow/video/audio tasks bypass the local GPU gate because their compute memory is owned by the remote server.
- Loopback video/audio workflow tasks use the local GPU gate and may temporarily unload only an ASKOZERO-owned, auto-started llama-server that is itself a local GPU consumer. External processes and user-stopped profiles are never stopped.
- Remote chat and confirmed local CPU-only chat do not wait for the local GPU gate.
- Video generation remains available through the selected workflow server. Host GPU inventory is not used to reject a server-owned remote generation.

The current coordinator intentionally uses one conservative local-GPU gate. Per-device concurrency and multi-GPU placement require a stable mapping from the selected engine's device IDs to OS adapter identities and must not be enabled by guessing from adapter names.

## External runtime references

These are capability references, not promises that every feature is enabled in the bundled executable:

- `stable-diffusion.cpp` documents the distinction between graph execution backend (`--backend`) and parameter residency (`--params-backend`), including CPU/disk placement and automatic fit. See [backend selection](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/guides/backend.md) and [performance and memory tuning](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/guides/performance.md).
- `llama.cpp` documents runtime device enumeration/selection and optional dynamic backend libraries. ASKOZERO must verify the exact installed server/CLI build before using those options. See [llama.cpp build and backend notes](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md).
- PyTorch documents the XPU device APIs and process memory fraction controls; ASKOZERO uses these only when the installed PyTorch environment exposes the methods. See [XPU memory fraction](https://docs.pytorch.org/docs/main/generated/torch.xpu.memory.set_per_process_memory_fraction.html).

## Non-goals and remaining validation

This module does not claim that every accelerator family supports every engine, that runtime free-memory telemetry is available on every driver, or that automatic offload improves speed in every workload. It does not install drivers, replace a backend binary, download model components, or silently change quantization. New engine adapters must add explicit capability probes, task requirements, regression tests and a clear unknown/unsupported path.

Representative Windows, Linux and macOS hardware validation, multi-GPU device-identity mapping, long-running concurrent workloads and installer/runtime acceptance remain separate QA tasks. Source-level tests cannot substitute for those target-machine checks.
