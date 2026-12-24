# ASKOZERO AI Hub 0.9.9 Pre-Release — Build 84 R2

## Scope

Build 84 R2 is a focused reliability and UX correction on top of Build 84 R1.

## Changes

- `assess_local_model` now accepts the two optional MoE tuning values (`cpuMoeLayers` and `moeCacheMib`) as optional Rust command arguments. Missing values normalize to zero, which disables those optional tuning values instead of preventing the assessment command from being dispatched.
- The TypeScript caller explicitly sends non-negative integer defaults for both MoE values.
- The Add Connection button is vertically centered in the same grid row as Model name, API-key environment variable, and Connection note. The manual top padding and bottom alignment were removed.
- The field previously labeled “Policy note” is now labeled “Connection note (optional)” across all 15 supported locales. Its tooltip explains that it is only a reminder for provider terms, data handling, or rate limits; it does not configure security or store a checkpoint path.
- The training memory control is explicitly labeled as a CUDA memory limit. It remains disabled unless the selected training environment exposes a CUDA device. CPU execution does not use this CUDA-only setting.
- Added regression contracts for absent MoE values, safe frontend numeric values, connection button alignment, and the note's semantics.
- Updated older assertions that still expected a required MoE argument.

## Test results

- Full Python test suite: **443 passed, 38 subtests passed**.
- Targeted changed-area suite: **102 passed** before the final two optional-field assertions were tightened; the full suite above includes the final assertions.
- Localization contract: **33 tests passed**, 15 locales.
- Cargo/Rust compilation was not run in this environment. Windows Tauri packaging and runtime verification remain required on Windows.
- Full `tsc`/Vite build was not run because project node modules are not installed in this environment. Changed TS/TSX syntax was checked by TypeScript transpilation; localization type contracts passed.

## Known capability limits

- Native Trainer currently supports CPU and CUDA devices detected by the selected PyTorch environment. It does not expose AMD DirectML/ROCm support on this Windows setup.
- The GPU memory percentage is implemented through PyTorch's CUDA per-process memory fraction. It is not a general VRAM limiter and is not meaningful for CPU-only training.
- Native Trainer saves a PEFT LoRA adapter and report; it does not merge a standalone full model and the app does not yet expose a complete one-click adapter-to-chat activation path.
- Training logs are streamed live. A separate live resource monitor (per-process RAM/CPU and vendor-specific GPU telemetry) remains a follow-up implementation; unavailable hardware metrics must be displayed as unavailable rather than guessed.
