# ASKOZERO AI Hub — Development Build 63 architecture audit

## Baseline and intent

Build 63 is a controlled source update based on Build 62. It adds user-visible generation feedback and improves the neutral speech-component contract without introducing a second runtime subsystem or a new third-party dependency. The last user-confirmed working Windows baseline recorded in the project history is Build 60; Build 63 still requires target-machine Windows acceptance.

## Chat generation status and metrics

- The frontend owns a lightweight timer only while a chat request is active. It starts when the user submits the request and is stopped when the operation completes, fails or is cancelled.
- Statuses are `thinking` before answer content, `generating` while the response is being received, and a final localized completed-in duration after success. Deep synthesis changes to the working/generating state when its synthesis operation begins.
- For OpenAI-compatible requests, ASKOZERO asks for `stream_options.include_usage`. If the server explicitly rejects that optional field in a 400/422 response that names `stream_options` or `include_usage`, one retry is made without it. Other request failures are not retried.
- Ollama `eval_count`/`eval_duration` and OpenAI-compatible `usage.completion_tokens` are parsed. A tokens/sec value requires an exact completion-token count and a valid generation-duration measurement. No count is inferred from visible characters, deltas or chunk count.
- When the server omits exact token usage or duration, the UI shows elapsed completion time but omits throughput. Non-streaming fallback only shows throughput when the response itself includes a completion duration.
- Code blocks remain separate, copyable inert text surfaces. This build does not claim syntax highlighting or code execution.

## Model Intelligence

- The existing local model evaluator remains the single assessment engine; no duplicate fit calculator was added.
- CPU threads, batch threads, batch/microbatch and context recommendations use detected physical/logical core counts, a bounded one-shot CPU load sample, available RAM and model context metadata.
- The values are conservative starting estimates, not benchmarks or proof of optimal performance. A value of `0` retains engine-selected behavior.
- Apply changes only the unsaved frontend profile draft. Saving remains a separate explicit user action. The launcher passes optional llama.cpp flags only when the selected server advertises them.
- Existing local model metadata/quantization detection remains read-only. Weight files are not changed or re-quantized.

## Neutral speech CLI adapter contract

- STT and TTS remain separate roles and use user-selected executable/model paths.
- A JSON array of strings defines the command-line arguments. Supported STT placeholders: `{model}`, `{input}`, `{output}`, `{outputPrefix}`, `{language}`, `{threads}`. The component returns text in the `{output}` file or stdout.
- Supported TTS placeholders: `{model}`, `{output}`, `{speaker}`, `{speed}`, `{text}`. Text is sent to stdin unless `{text}` occurs in the argument template. The component writes a WAV file to `{output}`.
- `Command::new(...).args(...)` is used directly. No shell is invoked. Template bytes, argument count and argument lengths are bounded. Unknown placeholders are rejected. Optional speaker flag/value is omitted when the speaker is empty and the placeholder is a separate argument.
- Config schema advances from 12 to 13. Existing configured legacy executable/model paths are retained and receive equivalent legacy argument templates. Clean installations remain blank and unconfigured. No speech engine/model is bundled or recommended by default.
- This is a bounded local CLI contract, not universal support for arbitrary HTTP speech APIs or binaries with incompatible input/output behavior. Additional adapters require a distinct protocol/capability implementation and real integration tests.

## Model Hub topbar

- The connection profile selector and model selector remain separate, because they choose different dimensions of the active connection.
- The decorative chevron that duplicated the selectors' native affordance is removed.
- The separate refresh button remains and still invokes model refresh; it is not the decorative chevron.

## Diagnostics and data

- Existing process journal, Runtime QA, hardware inventory and runtime generation checks are retained.
- No continuous resource sampler was reintroduced.
- Existing chat history, model files, profiles, datasets, checkpoints, workspaces, credentials and generated media are not intentionally rewritten or removed.

## Verification boundaries

Source-level Python/Node/localization/audit checks are recorded in `BUILD_63_VERIFICATION.md`. This environment has no Cargo/Rust toolchain and no project `node_modules`; therefore Build 63 has not been through Rust compilation, full semantic TypeScript/Vite build, Tauri linking, PyInstaller/NSIS, Windows WebView2 runtime, or real external speech-engine interoperability. Run `BUILD_TEST.bat` on the target Windows machine before `BUILD_RELEASE.bat`.
