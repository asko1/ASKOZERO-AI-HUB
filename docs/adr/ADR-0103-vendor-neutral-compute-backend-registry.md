# ADR-0103: Vendor-neutral, engine-scoped compute backend registry

- Status: Accepted for Build 101 foundation
- Date: 2026-12-23
- Scope: Compute backend identity, evidence and request routing across TypeScript, Rust and Python

## Context

ASKOZERO supports different engines for LLM, image, video, speech and training workloads. These engines do not share one universal device flag or backend implementation. A GPU vendor name is not proof that a particular API/runtime is installed, compatible with the selected model, or compiled into the selected executable. Preferring Vulkan for all AMD devices, CUDA for all NVIDIA devices, or any single API globally would violate the platform's engine-neutral goal.

## Decision

1. Establish one canonical backend identity catalog mirrored in TypeScript, Rust and Python.
2. Keep the catalog unordered by preference. `Auto` is the safe default and delegates to the concrete engine.
3. Treat support as engine- and workload-specific evidence, not as a property inferred from vendor name.
4. Explicit requests are validated against the exact selected engine. Unsupported requests fail with a useful diagnostic; no silent fallback is allowed.
5. Distinguish runtime-verified devices, advertised options, build markers and unknown/unverified states.
6. Keep adapters narrow: `llama.cpp` remains device-registry-driven; `stable-diffusion.cpp` remains binary-help/build-evidence-driven; Native Trainer uses PyTorch CUDA API for CUDA and ROCm/HIP; external workflow and speech tools own their execution unless an explicit adapter contract exists.
7. Preserve old `useVulkan=true` as a legacy explicit choice only until the user selects a new backend preference. New configurations default to Auto.

## Consequences

- The image settings now expose Auto and explicit backend preferences, but a choice only runs when the selected `sd-cli` confirms it.
- Native Trainer displays the runtime family as CUDA or ROCm/HIP rather than conflating the PyTorch `torch.cuda` namespace with NVIDIA hardware.
- PyTorch accelerator memory fractions remain best-effort: the runtime may not expose/enforce a per-process hard limiter.
- Backend IDs are shared across the frontend, Rust request validation and Python engine adapters; tests guard parity and no-vendor-inference rules.
- No new GPU runtime, driver, Python ML package or vendor SDK is installed/bundled by ASKOZERO.

## Not in scope

- Claiming every catalog entry is supported by every engine.
- Installing CUDA, ROCm, Vulkan, DirectML, OpenVINO, SYCL, Metal or TensorRT automatically.
- Rewriting the LLM, video or speech engines to use one common low-level API.
- Full decomposition of the existing large React and Rust modules in one change.

## Acceptance criteria

- TypeScript, Rust and Python expose the same canonical backend IDs.
- Auto injects no backend-specific CLI argument.
- Explicit backend selection is accepted only with exact engine evidence.
- PyTorch ROCm/HIP is detected separately while using the supported `torch.cuda` device API.
- No engine selection policy depends on the GPU vendor string.
- Legacy settings remain readable and explicit legacy Vulkan choice is preserved until the user changes the preference.
