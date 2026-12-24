# ASKOZERO Model Intelligence

## Scope

Model Intelligence performs a user-requested, one-shot analysis. It does not continuously poll the computer, start a model automatically, or change a saved profile without approval. Local hardware facts and model metadata are kept separate from network catalogue hints.

## Local inspection and fit

The local planner inspects supported model formats, GGUF header metadata, model configuration metadata and sharded SafeTensors sizes. It considers available RAM, reported/available VRAM when the driver interface supplies it, disk space, architecture hints and context/KV-cache requirements. Unknown values stay unknown; the planner must not invent VRAM or benchmark throughput.

Folder validation rejects ambiguous model directories, multiple unrelated quantization alternatives and incomplete numbered shard sets. Bounded file traversal and metadata parsing prevent unbounded scans or oversized metadata reads.

## CPU and batch starting values

Build 63 estimates CPU threads from physical/logical core counts, leaves a small number of physical cores available to the OS and other work, and conservatively adjusts for a high one-shot CPU-load sample. Batch threads are bounded by logical cores. Batch size is reduced as context grows and is chosen from a conservative RAM-based starting tier; microbatch is derived as a smaller fraction of the selected batch.

The values are initial suggestions, not a performance optimum. The app does not claim that more threads or larger batches are always faster. Users can edit every value manually. A value of `0` leaves the choice to the selected engine.

## Applying a recommendation

1. The user selects a specific local model and profile.
2. The user explicitly runs the assessment.
3. The result shows fit status, resource estimates, data provenance and warnings.
4. Choosing Apply modifies only the unsaved frontend draft.
5. The user separately saves the profile.
6. A managed local server receives optional flags only when its own `--help` output advertises them. A real generation test is a separate explicit action.

A successful capacity estimate is not proof that the server can load or run the model. A successful smoke test verifies generation for that specific profile at that time; it is not a broad benchmark.

## Generation performance

Chat may display tokens/sec only when the selected server provides an exact completion-token count. OpenAI-compatible streaming requests request optional usage metadata; if the server explicitly rejects that field, ASKOZERO retries without it. Ollama's exact `eval_count`/`eval_duration` values are also supported. For streamed responses without a provider duration, the measured interval from first generated token to terminal stream marker may be used with the server-supplied token count. Non-streaming fallback responses show tokens/sec only if the server supplies a completion duration. No rate is inferred from characters, chunks or model parameter count.

## Current limitations — do not overstate

- Recommendations are conservative estimates, not benchmark-derived optima.
- Exact per-layer VRAM allocation for every architecture/backend is not available; GPU-layer estimates may remain conservative or automatic.
- No speed prediction is made before real generation. Per-model historical benchmark storage and ranking are not yet implemented.
- Multi-GPU split optimisation, NUMA tuning and exhaustive engine capability matrices are not yet implemented.
- Catalogue metadata does not prove that a particular quantization exists locally or that a runtime can load it.
- Engine flags remain engine-specific; llama.cpp options are not treated as universal Ollama or remote-endpoint settings.

## Future gates

1. Add measured, opt-in per-profile benchmark history only after defining reproducible prompts, warm-up, sample count and device conditions.
2. Expand GPU placement only when reliable driver/device data and the selected engine's capability output are available.
3. Consider additional host/catalog adapters without making network metadata override the local hardware assessment.
4. Keep preview, user approval, save, launch, health check, generation verification and rollback as distinct observable steps.
