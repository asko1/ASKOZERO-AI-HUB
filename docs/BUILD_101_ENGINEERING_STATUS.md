# Development Build 101 — engineering status

Build 101 establishes the first vendor-neutral compute backend foundation on top of the user-supplied Build 100 R3 source.

## Delivered

- Added a canonical compute backend registry to TypeScript, Rust and Python, with matching identifiers and alias normalization.
- Added engine-scoped capability reports and conservative evidence levels. Catalog presence never marks a backend as installed or usable; multiple build markers are visible but not presented as an individually selectable backend.
- `Auto` remains the default and lets each concrete engine select its own backend. No Vulkan-first or CUDA-first global policy was added.
- Added the image-engine backend preference control in Media Studio. Explicit choices are validated against the exact `sd-cli` help/build evidence before any backend option is passed; no guessed flags or silent backend switching.
- Renamed the main image runtime adapter to `LocalImageEngine`; retained `LocalVulkanEngine` as a compatibility alias for existing callers/tests.
- Added PyTorch runtime inspection that distinguishes CUDA and ROCm/HIP using runtime metadata. ROCm/HIP is labelled as such while using PyTorch's documented `torch.cuda` device namespace. Legacy saved `cuda:N` selections remain readable on ROCm environments.
- Native Trainer memory-fraction limits are now best-effort and logged when the selected PyTorch runtime cannot enforce them.
- Added the registry module to Tauri resources, PyInstaller data/hidden imports and Release staging; the frozen Worker verifier now checks that it is present.
- Updated adapter architecture docs and ADR-0103.

## Explicit boundaries

- No CUDA/ROCm/Vulkan/DirectML/OpenVINO/SYCL/Metal SDK, driver or ML package is installed or bundled.
- Native Trainer currently supports only the PyTorch CUDA API on CUDA and ROCm/HIP builds, plus CPU. Other backend families require separate tested adapters.
- `llama.cpp` continues to use its own device registry and advertised flags. Remote LLM endpoints are not locally controlled.
- Video workflow servers and external speech engines retain their own execution/backend policy unless they implement an ASKOZERO adapter contract.
- A build marker is not a successful generation/training smoke test. Windows hardware verification remains required.
- The large `App.tsx`, `lib.rs` and localization modules are not wholesale split in this build. The shared compute contract is the first bounded extraction; additional feature-level decomposition must be incremental.

## Configuration compatibility

- New image configurations use `computeBackend: "auto"`.
- Existing `useVulkan=true` is treated as a legacy explicit Vulkan request until the user changes the new backend selector; changing the selector clears the old flag.
- Existing training device values such as `cuda:0` remain accepted. On a ROCm/HIP PyTorch environment they map to PyTorch's `cuda:0` API while the runtime is still labelled `ROCm / HIP`.
- No model, profile, dataset, LoRA adapter, checkpoint, workspace, chat history or generated media is migrated, deleted or rewritten by these changes.
