# Build 85 engineering status — five accepted priorities

## 1. Resource monitoring — implemented, with provider limits

- CPU load, core count and frequency; CPU temperature when a provider reports it.
- RAM, swap, local disk totals/free space.
- GPU load, VRAM and temperature when available from NVIDIA/AMD/Windows providers.
- Bounded process list with PID, process name, CPU and RSS memory.
- UI is opt-in and stops the monitor worker when the Monitoring tab closes.
- Per-process GPU engine usage and universal temperature access are not guaranteed by Windows drivers. Missing values remain unavailable rather than guessed. The monitor retains a bounded 90-sample local history only while the UI page is open; it does not persist telemetry after the app closes.

## 2. Model memory planning — conservative estimate implemented

- Reads model metadata and size, available RAM/VRAM, layer count and KV-cache choices.
- Recommends a CPU/GPU layer split and estimates memory with headroom/reserves.
- Blocks applying the recommendation when the estimate says it cannot fit.
- Estimate is layer-average based; exact tensor placement and final allocation are decided by llama.cpp.

## 3. LoRA lifecycle — attach/detach plus PEFT export/merge implemented

- GGUF LoRA adapters can be attached to a local llama.cpp profile and detached by clearing the path. Flags are used only when the server advertises support.
- PEFT `adapter_model.safetensors` / `.bin` can be exported into a portable ZIP with manifest and SHA-256.
- PEFT adapter can be merged into a local Hugging Face base model on CPU, after RAM/disk checks, into a new output directory. Original weights are never overwritten.
- Merge output is Hugging Face SafeTensors. Automatic GGUF conversion, direct llama.cpp use of PEFT SafeTensors, and online model download are intentionally not claimed.

## 4. Process reliability — improved, not a single universal orchestrator yet

- Local model status is polled read-only while Model Hub is open; external stop is reflected within the polling interval and never causes an automatic server start.
- Managed llama-server watchers, explicit stop/start, and inference-only OOM shutdown are retained.
- A single fully unified orchestrator for every media, voice, training and inference Worker remains incomplete.

## 5. Windows build reproducibility — gates and generator implemented; lockfiles pending Windows generation

- `GENERATE_BUILD_LOCKS.bat` creates npm, Cargo and hashed Python locks.
- CI uses `npm ci`, `cargo --locked` and Python `--require-hashes` when lockfiles are checked in.
- `BUILD_RELEASE.bat` refuses to publish unless all three lockfiles exist and the Python lock contains SHA-256 hashes.
- The lock files must be generated and committed on a Windows machine with Node, Rust and Python toolchains plus first-time registry access. This preparation environment cannot produce or validate them.
- The developer Test script still permits an explicitly warned unlocked bootstrap when lockfiles are absent; Release is strict and blocks. For reproducible Test → Release acceptance, generate and commit the lockfiles before using the package as a release candidate.
