# Development Build 101 — verification report

## Scope

Build 101 adds a vendor-neutral compute backend identity/evidence layer and connects it to image backend preferences and Native Trainer CUDA/ROCm-HIP runtime detection. It is a full source update based on Build 100 R3, not a prebuilt EXE/MSI.

## Source contracts

The preparation environment checks must include:

- Python unit tests for backend ID normalization, evidence detection, engine-scoped reports, advertised CLI choices, Auto delegation, explicit-selection rejection, CUDA/ROCm-HIP PyTorch probing and no-silent-fallback behavior.
- Existing Native Trainer, image runtime, Model Manager, Worker protocol, release-layout and project-hygiene tests.
- Node.js contracts for TypeScript/Python/Rust backend-ID parity, image selector wiring, no global backend preference, engine-owned Auto and frozen Worker packaging.
- Strict localization audit for all 15 supported UI locales.
- Python compileall, TypeScript/TSX syntax checks, Rust source contract/delimiter checks, Worker IPC and Project Hygiene audits.

## Windows acceptance still required

On the target Windows PC, run `BUILD_TEST.bat` and require the complete Python suite, frontend, Rust/Cargo and Worker/package checks to pass before `BUILD_RELEASE.bat`.

After a successful Build 101 Release:

1. In Media Studio, leave Image compute backend at Auto and verify that the selected engine chooses its own backend. No Vulkan default should be imposed.
2. Try an explicit backend only when the selected `sd-cli.exe` actually reports that option/build marker. An unsupported request must stop before launch with a clear diagnostic; it must not silently switch.
3. Run a real image generation and inspect backend build/runtime evidence in the Worker log. Build evidence must not be described as a completed workload test.
4. In Training, inspect the selected Python environment. CUDA and ROCm/HIP must be labelled separately; do not infer ROCm support from an AMD GPU name.
5. Verify an old configuration with `useVulkan=true` remains readable, then select Auto and confirm the legacy flag is cleared.
6. Verify existing image generation, LLM chat, video workflow, voice CLI, Training, user data and generated files remain intact.

## Not claimed by this report

No Windows PowerShell, DXGI, Cargo/MSVC, Tauri packaging, NSIS installer, real RX 580, CUDA GPU, ROCm GPU, DirectML or TensorRT runtime test was executed in the preparation environment. A source-level pass does not certify any of those devices or runtimes.

## Preparation-environment results

- Focused and grouped Python regression sets: **382 passed, 38 subtests passed** across compute-backend registry, Native Trainer device selection, image runtime, training runtime, Worker, LoRA, release layout/verifier, build locks, localization, hygiene, Rust source contracts and Build 100 regression contracts.
- Node.js contract suites: **18/18 passed**.
- Strict localization: **15 locales, 983 UI keys each, 0 unused keys**; backend and Worker message contracts synchronized.
- Python compileall and TypeScript/TSX syntax transpilation: passed (0 syntax diagnostics in the four inspected frontend modules).
- Strict TypeScript catalog typecheck: passed after correcting the alias-normalizer type.
- Full Python suite: **not certified**. 556 tests were collected; full execution exceeded the preparation environment's time limit during the localization-contract section. The 382 focused/grouped tests above passed independently.
- Rust/Cargo and Windows packaging: not run here because Cargo/Rust/MSVC and the Windows target environment are not available.
