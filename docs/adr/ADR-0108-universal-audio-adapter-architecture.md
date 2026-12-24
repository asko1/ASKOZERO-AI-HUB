# ADR-0107: Universal Audio Adapter Architecture

- Status: Accepted as an incremental architecture direction
- Scope: ASR, TTS, speech-to-speech and audio-generation integrations

## Decision

Audio engines are provider-neutral components. ASKOZERO must not assume Whisper, Piper, a single model format, a single inference runtime, or a single transport. The integration boundary is an adapter selected by task and protocol.

The first implemented adapter remains `local_cli_process`: it launches a user-selected executable directly (without a shell), substitutes a bounded set of placeholders, and exchanges audio/text through explicit files, stdin, stdout and stderr. This adapter can wrap many engines, but only when their actual CLI contract matches the configured arguments and I/O format. A JSON argument array is therefore a CLI adapter setting, not a universal model prompt or universal audio configuration.

## Adapter families

1. `local_cli_process` — implemented for generic local ASR and TTS executables.
2. `python_module` — planned; a versioned worker protocol will isolate Python package dependencies.
3. `http_api` — planned; provider-specific request/response serializers, authentication and streaming capabilities must be declared explicitly.
4. `onnx_runtime` — planned as a capability-backed local runtime adapter, not assumed for every ONNX model.

Unimplemented adapter families must not appear as selectable working options.

## Common capability contract

Each adapter should declare supported tasks, input/output media formats, model representation, language controls, streaming, timestamps, speaker diarization, cancellation, device selection, and resource controls. Unknown capabilities remain unknown; they are not inferred from a model filename.

## Output contract

ASR returns normalized text plus optional segments, timestamps, detected language and diagnostics. TTS returns validated audio plus optional sample rate, channels and speaker metadata. Speech-to-speech and audio generation use separate task contracts. Empty output, non-zero exit, malformed media, timeout and unsupported options are distinct errors.

## Migration

Legacy `whisperExecutable` / `piperExecutable` configuration fields remain readable for backward compatibility. They are treated as generic recognition/synthesis executable paths. Existing argument arrays and model paths are preserved. Future named engine profiles will be additive and will not silently rewrite existing user settings.

## Privacy and process safety

No transcript or raw audio is written to diagnostic logs. Diagnostics may include duration, sample format, peak/RMS levels, output byte counts, exit status and stderr byte counts. CLI processes are started without a shell, with bounded output, timeouts and temporary-file cleanup.

## Current implementation boundary

This phase hardens the generic CLI adapter and its diagnostics. Python-module, HTTP API and ONNX-native adapters remain future implementation work and must not be described as already supported.
