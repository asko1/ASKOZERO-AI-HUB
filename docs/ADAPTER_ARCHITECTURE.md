# ASKOZERO adapter architecture

## LLM adapters

The frontend adapter registry (`src/adapters.ts`) describes the built-in connection types:

- `llama_cpp`: managed local `llama-server.exe` using GGUF and its OpenAI-compatible chat API.
- `ollama`: Ollama native API.
- `lm_studio`: LM Studio OpenAI-compatible API.
- `vllm`: vLLM OpenAI-compatible API.
- `openai_compatible`: generic compatible endpoint.

The Rust Model Hub registry (`src-tauri/src/model_hub.rs`) accepts the same provider identifiers. Provider IDs must remain aligned in these two registries. This is a fixed built-in adapter registry, not a third-party plugin loader.

## Speech adapters

Speech recognition (STT) and speech synthesis (TTS) are separate roles. The application is model- and vendor-neutral: it ships no preferred speech model, does not install an engine and does not populate executable/model paths on clean install.

The local CLI contract is configurable per role:

- STT: executable + model file + JSON-array command arguments. Placeholders are `{model}`, `{input}`, `{output}`, `{outputPrefix}`, `{language}` and `{threads}`. Output is read from the `{output}` text file or stdout.
- TTS: executable + model file + JSON-array command arguments. Placeholders are `{model}`, `{output}`, `{speaker}`, `{speed}` and `{text}`. Text is sent to stdin unless `{text}` is included in the argument template. The component writes a WAV file to `{output}`.

Arguments are passed directly to the executable; no shell is invoked. Templates have bounded size and argument counts, and unknown placeholders are rejected. The contract is intentionally explicit: a component is not declared compatible merely because it has an executable and a model file. Its CLI must implement the documented input/output behavior. HTTP-native speech services or engines with different streaming/audio contracts require separate adapters and are not implied by this CLI contract.

The configuration migration preserves already configured legacy executable/model paths and maps them to equivalent argument templates. Clean installations remain unconfigured.

## Runtime capability discovery

For managed llama.cpp processes, ASKOZERO starts the selected `llama-server.exe --help` with a bounded timeout. Optional CLI features are passed only if the exact binary advertises the matching flag. The user receives an error for an explicitly selected but unsupported option.

For remote or externally managed endpoints, ASKOZERO does not launch or mutate the server process. Its advanced llama.cpp settings therefore remain local-llama.cpp-only.

## Resource strategy

The built-in runtime planner estimates memory capacity from local model files and one-shot hardware inventory. It inspects supported local formats, metadata and available RAM/VRAM/disk, and reports uncertainty. It does not continuously poll hardware, claim benchmarked performance or invent tokens/sec predictions. A model-fit estimate is not proof that the selected engine can load or run the model.

## Extension rule

A new engine should be added only with:

1. A distinct provider identifier and protocol/transport contract, unless an existing generic adapter already covers it.
2. A capability description that does not overstate unsupported features.
3. A connectivity/model-list or component smoke test.
4. A launch/configuration adapter if ASKOZERO owns the process; otherwise a clear statement that configuration stays external.
5. Runtime error propagation and compatibility tests.

Do not add another subsystem when an existing adapter can be extended without making it harder to understand or test.

## Bounded request/response handling

- Chat request history, roles, sampling values, attachment count and attachment sizes are validated before network submission.
- Local image/text attachment reads enforce byte limits during the read itself, not only from a prior metadata snapshot.
- JSON responses, error bodies, SSE/NDJSON streams and individual stream buffers have separate size limits.
- Streaming generation is verified only after the protocol-specific terminal marker; an abruptly closed stream is reported as incomplete even if partial text was already displayed.
- Chat timing is measured in the UI for the complete user-initiated operation. Tokens/sec is shown only when the server supplies an exact completion-token count; the rate uses server-reported generation duration when available or measured first-token-to-terminal-stream time. Missing counts never become a character-based estimate.
- If an OpenAI-compatible server rejects the optional `stream_options.include_usage` field with an explicit 400/422 unsupported-field response, ASKOZERO retries once without that optional field. Other request failures are not retried.
- Deep synthesis limits the question size and number of selected profiles. Summary input has its own message and character ceilings.
- Duplicate live request IDs are rejected, preventing a second request from replacing the cancellation handle of an in-progress request.

## Network probe safety and routing neutrality

Model endpoint and public catalogue clients use explicit timeouts, disabled automatic redirects, and bounded response bodies. Redirects are not silently followed; malformed or unrelated JSON is not reported as a healthy empty catalogue.

ASKOZERO does not choose, bypass, disable, or replace a user's network route. The application must not call `no_proxy()` or `Proxy::none()` for loopback or remote endpoints. HTTP clients retain Reqwest's default proxy-resolution behavior; VPN routing at the OS/network layer remains outside the application's control.

## Runtime generation verification

`verify_model_generation` is an explicit user-triggered smoke test for a profile. It uses the profile's actual configured protocol, strict redirect refusal, bounded response parsing and short timeouts. Its outcome is recorded as either `generation_verified` or `generation_failed`. It does not infer a loaded model from catalog membership and does not change chat history or the profile.

## Vendor-neutral compute backend registry (Build 101)

The compute registry is an identity and evidence contract, not a global backend ranking. Its canonical identifiers are `cpu`, `cuda`, `rocm_hip`, `vulkan`, `directml`, `opencl`, `openvino`, `sycl` and `metal`. The order in the catalog is not a preference order. The selected engine may expose only a subset, or may own the decision entirely.

The same identifiers are represented in:

- `src/compute_backends.ts` for typed frontend settings and labels;
- `src-tauri/src/compute_backends.rs` for validating persisted/user requests before a Worker launch;
- `python/compute_backends.py` for engine-scoped evidence, capability reports and PyTorch device resolution.

### Selection contract

1. `Auto` is the default: Auto delegates to the selected engine/runtime.
2. A GPU vendor name never implies that CUDA, ROCm/HIP, Vulkan, DirectML or another API is installed or usable.
3. An explicit image backend is forwarded only when the exact selected `sd-cli` binary advertises a matching `--backend` choice or its build exposes one unique matching backend marker. No guessed CLI flag is added.
4. If the exact engine cannot confirm an explicit choice, generation stops with a diagnostic. ASKOZERO does not silently switch to a different backend and misreport the requested one.
5. A compiled/build marker is reported as build evidence, not as proof that a real model operation completed on that backend. Runtime output may provide additional evidence.
6. External servers own their hardware and backend policy unless they implement a documented ASKOZERO adapter/manifest that exposes those capabilities.

### Current engine adapters and their boundaries

| Engine family | Current selection boundary | What is not claimed |
|---|---|---|
| `llama.cpp` | The selected llama-server binary's device registry and advertised options remain authoritative. | A CUDA/Vulkan/etc label is not inferred solely from the GPU vendor; remote endpoints are not controlled. |
| `stable-diffusion.cpp` | `LocalImageEngine` uses Auto by default and validates explicit backend choices against that exact executable. | Every catalog entry is not assumed to be compiled into every `sd-cli.exe`. |
| Native LoRA Trainer | PyTorch runtime probing distinguishes CUDA from ROCm/HIP. PyTorch ROCm uses the `torch.cuda` device API internally but is labelled `ROCm / HIP` in ASKOZERO. | Native Trainer does not claim DirectML, Vulkan, OpenVINO, SYCL or TensorRT training support. Those require separate tested adapters. |
| Video workflow API | The workflow server controls its execution device and model placement. | Local GPU inventory does not reveal the remote/server GPU or its backend. |
| STT/TTS CLI | The selected speech executable owns its runtime/device selection unless it exposes a specific adapter contract. | ASKOZERO does not assume all speech engines share one device flag or model format. |

### Capability evidence levels

- `runtime_verified`: the selected runtime/device probe reports an available device.
- `advertised`: the exact executable explicitly declares a selectable option.
- `build_marker`: a concrete backend build marker was observed; this alone is not a successful runtime smoke test.
- `installed_unverified`: a component is present but no compatible operation/device has been verified.
- `unknown`: evidence is missing or ambiguous; Auto remains available, but manual selection is not asserted as supported.

The registry is deliberately static and safe: external files cannot register arbitrary executable code. A future adapter can be added by implementing the same capability/evidence contract, a bounded probe, a launch/configuration mapping and a regression suite. It must not be added merely because its name appears in the catalog.

### Safe modularization strategy

Build 101 extracts the cross-cutting backend identities and policies from UI/Worker call sites into the shared TypeScript, Rust and Python contracts. It does not attempt a high-risk wholesale rewrite of `App.tsx` or `lib.rs`. Further decomposition should move one bounded feature/service at a time behind typed interfaces, retain the existing Tauri command and Worker IPC contracts, and include parity tests before changing call sites. The next candidates are per-feature UI containers and Tauri command modules, not arbitrary line-count splits.
