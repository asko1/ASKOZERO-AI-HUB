# llama.cpp runtime controls — ASKOZERO AI Hub

These controls are available only for managed local `llama-server.exe` profiles. ASKOZERO probes the selected executable's own `--help` output before passing optional flags. A requested unsupported option produces an explicit error; it is not silently ignored. Externally managed endpoints are not modified.

## Controls

- Context length and GPU layers.
- GPU layers: `-1` means `auto`; `0` means no layer offload; positive values specify a layer count. Legacy saved value `0` is preserved.
- Flash Attention: auto/on/off.
- `--fit`: auto leaves the engine default unchanged; on/off is passed only when advertised by the selected server binary. `--fit` adjusts supported unset runtime arguments; it is not a weight quantizer and does not override every explicitly configured value.
- KV-cache K/V types and KV offload.
- Model loading mode: auto/none/mmap/mlock/mmap+mlock/dio.
- MoE: all expert weights on CPU, first N MoE layers on CPU, and GPU MoE cache size. Mutually exclusive expert-placement controls are validated.
- Explicit device selection is passed only when the executable advertises `--device`.

## Quantization and model format

Weight quantization is selected by the model file that the user supplies (for example Q4_K_M or Q8_0). ASKOZERO does not convert or requantize the source weights in this version. KV-cache quantization is a separate runtime memory setting.

## Boundaries

- These native controls are specific to llama.cpp and the exact binary build. They do not apply to Ollama, LM Studio, vLLM, or generic OpenAI-compatible endpoints.
- MoE controls are meaningful only for compatible MoE models and builds.
- Speculative decoding is not configured in this development version.
- Runtime flags are not exposed as universal controls for every model adapter.
- The automatic resource assessment is not a speed benchmark and does not guarantee that a model will start.
