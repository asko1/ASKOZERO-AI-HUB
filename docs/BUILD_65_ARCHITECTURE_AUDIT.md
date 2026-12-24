# ASKOZERO AI Hub — Build 65 architecture audit

## Scope

Build 65 continues from the Build 64 source tree. It concentrates on context visibility, local llama-server lifecycle control, safe endpoint parameter changes, the single behavior scenario, and Chat prose/code classification. It does not add a new runtime service or third-party dependency.

## Context indicator

The existing Chat context meter remains the single context indicator; no duplicate counter was added. It reads the active profile's `contextLength`, counts the currently assembled summary/recent-message text plus the scenario/system prompt with a conservative text heuristic, and shows warnings at 80%, 90% and 95%.

The indicator is intentionally labelled approximate. It cannot exactly reproduce every provider tokenizer or chat template and does not fully account for attachments, tool schemas, hidden server prompt tokens or provider-side additions. It must not be interpreted as a server-authoritative token count.

## Persistent local-server lifecycle preference

- Added `ModelProfile.serverAutoStart` / Rust `server_auto_start`, defaulting to `true` for old profile JSON through serde defaults.
- The existing Model Hub Start/Stop actions persist this field through the existing `persistConfig` path before invoking the lifecycle command.
- Stop sets it to `false`; this prevents Chat/discovery from auto-starting the local managed server after the current process stops and remains effective across ASKOZERO restarts.
- Start sets it back to `true`, then calls the existing managed-start command.
- Removed the transient `AppState.manually_stopped_llama_servers` set; the profile field is the single source of truth.
- A valid already-running external endpoint can still be used. ASKOZERO does not terminate external processes and does not claim ownership of them. Only children registered in `managed_llama_servers` can be stopped/restarted. If a profile is changed from a loopback URL to a remote URL, the old managed local child is stopped and no remote process is touched.

No configuration schema number bump is required: the new profile property is additive and has a serde default. Old profile values and all unrelated user data remain unchanged.

## Safe endpoint restart

`restart_managed_profile_server` now first checks whether an ASKOZERO-managed child exists. If there is no managed child, it reports external, stopped-by-user or stopped state without claiming a restart.

Before killing a currently working managed child, it validates:
- the replacement `llama-server.exe` path exists and is a file;
- the selected model path exists and is a file;
- GPU layer value is valid;
- the selected executable can return bounded `--help` output;
- requested expert runtime options are advertised by that executable;
- a non-auto compute-device selection is supported by `--device`.

If preflight fails, the old managed child is left running and the error detail identifies the failed validation. Only after preflight succeeds does the existing process get stopped and the new configuration get launched. This is a safety preflight, not a guarantee that a model will load successfully; readiness and generation checks remain separate.

## Chat scenario and tone

The scenario/system instruction remains the only user-controlled behavior instruction injected into chat requests. The legacy `chatTone` property remains in TypeScript/Rust config structs for backward compatibility with old settings files, but runtime prompt construction ignores it. No second tone instruction is concatenated with the scenario.

## Chat code/prose classification

Fenced blocks are evaluated using content shape, language marker and prose heuristics. Plain-text/poem/Markdown fence labels stay in the normal message flow. Natural-language prose and poems remain prose even if accidentally labelled as `python` or another programming language. Recognizable source blocks continue to use separate inert, copyable code panels. The UI never executes model-provided code.

## Performance and data safety

- No new third-party dependencies, background polling loop or parallel context/server subsystem was added.
- Server autostart preference is stored in the existing model profile. Older profiles default to `true`; no endpoint, model, key, path, chat history, dataset, checkpoint or generated output is rewritten.
- External processes remain outside the app's process ownership.
- The context meter is computed in the existing React render path from already available conversation text; it does not call an external tokenizer on every keystroke.

## Remaining verification

A real Windows `BUILD_TEST.bat` and `BUILD_RELEASE.bat` run is still required. Source-level checks do not replace Cargo type checking/linking, Vite production build, PyInstaller/NSIS packaging, WebView2 launch, or real endpoint/model smoke tests.
