# Build 87 engineering status — five accepted priorities

Build 87 is a targeted Windows build reproducibility repair. It does not replace the five engineering priorities or claim that all five are complete.

1. **Resource monitoring — implemented with provider limits.** Opt-in CPU/RAM/swap/disk/process snapshots and GPU/VRAM/temperature values when providers expose them. Monitoring is active only while its page is open. Per-process GPU utilization and universal temperature access remain driver-dependent.
2. **Model memory planning — conservative estimate implemented.** GGUF metadata and available RAM/VRAM inform an estimated GPU/CPU layer split. Build 86 fixes mixed KV-cache residency when KV offload is enabled and all-host cache residency when disabled. This is not a byte-accurate engine allocator or launch guarantee.
3. **LoRA lifecycle — attach/detach plus PEFT export/merge implemented with format boundaries.** GGUF adapters can be attached to compatible local llama.cpp profiles; PEFT adapters can be exported to ZIP with a hash manifest and merged offline on CPU into a new Hugging Face SafeTensors directory. Automatic GGUF conversion and direct llama.cpp use of PEFT SafeTensors are not claimed.
4. **Process reliability — improved, not yet one unified supervisor.** Managed llama-server watchers, read-only external endpoint probing, Worker IPC lifecycle states, cancellation and OOM safeguards exist. A single process registry/orchestrator across training, voice, media and inference remains incomplete.
5. **Windows build reproducibility — source-level bootstrap repair implemented; Windows acceptance pending.** The generator now detects the sibling `training_env`, compiles runtime/build/test Python dependencies into a hashed lock using temporary pip-tools, and publishes only validated output. Both Test and Release auto-bootstrap missing/invalid npm, Cargo and Python locks. Actual lock resolution and build acceptance must still be confirmed on the Windows computer with registry access.

## Required Windows acceptance

1. Extract the full Build 87 source package into `D:\askozero_ai_hub\ASKOZERO VOL 2` after backing up the source folder.
2. Run `BUILD_TEST.bat`. Confirm lock generation completes and `requirements.lock` appears in the project root with pinned versions and SHA-256 hashes.
3. Confirm all tests pass and the development app opens; close it normally.
4. Run `BUILD_RELEASE.bat` and confirm the locked Python/npm/Cargo installs, Worker smoke test, Rust/Vite checks and NSIS packaging complete.
5. Verify the app launches and existing user data, models, training environment and workspaces remain intact.

Never delete or replace `D:\ASKOZERO_DATA` or the sibling `D:\askozero_ai_hub\training_env` during source updates.
