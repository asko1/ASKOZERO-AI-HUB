# Build 86 engineering status — five accepted priorities

Build 86 is a targeted correction to the memory-planning subsystem. The current state of the five accepted directions remains: 

1. **Resource monitoring — implemented with provider limits.** Opt-in CPU/RAM/swap/disk/process snapshots and GPU/VRAM/temperature values when providers expose them. Monitoring is active only while its page is open. Per-process GPU utilization and universal temperature access remain driver-dependent.
2. **Model memory planning — implemented as a conservative estimate; Build 86 fixes mixed KV placement.** GGUF metadata and available RAM/VRAM are used for an estimated GPU/CPU layer split. KV-cache is split by layer-device placement when offload is enabled; it remains in host RAM when disabled. This is not a byte-accurate engine allocator or launch guarantee.
3. **LoRA lifecycle — attach/detach plus PEFT export/merge implemented with format boundaries.** GGUF adapters can be attached to compatible local llama.cpp profiles; PEFT adapters can be exported to ZIP with a hash manifest and merged offline on CPU into a new Hugging Face SafeTensors directory. Automatic GGUF conversion and direct llama.cpp use of PEFT SafeTensors are not claimed.
4. **Process reliability — improved, not yet one unified supervisor.** Managed llama-server watchers, read-only external endpoint probing, Worker IPC lifecycle states, cancellation and OOM safeguards exist. A single process registry/orchestrator across training, voice, media and inference remains incomplete.
5. **Windows build reproducibility — gates exist, Windows lock generation and acceptance remain.** `GENERATE_BUILD_LOCKS.bat` creates npm, Cargo and hashed Python locks. CI and Release use locked modes and Release blocks when locks are missing. The lock files must be generated and committed on the target Windows toolchain; this preparation environment cannot produce or validate them.

## Next engineering order

1. Complete Windows dependency-lock generation and establish a green Build Test baseline.
2. Extend process supervision across Worker families without duplicating existing cancellation and model-server ownership logic.
3. Run real device acceptance for monitor telemetry and model-load estimates, including unavailable-provider cases.
4. Verify GGUF adapter attach/detach and PEFT export/merge on the user's actual model folders and training environment.
5. Run Release only after the above checks pass; preserve all user data and model folders.
