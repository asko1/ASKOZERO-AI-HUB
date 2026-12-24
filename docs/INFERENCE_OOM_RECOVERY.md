# Inference OOM recovery

## Scope

The recovery path applies only to chat inference requests that select a local `llama_cpp` profile whose endpoint resolves to a loopback host (`localhost`, `127.0.0.1`, or `::1`) and whose server process was spawned and is owned by ASKOZERO.

It does not stop or modify remote endpoints, externally launched local servers, Python training workers, image/video/audio workers, or other processes.

## Flow

1. `chat_stream` executes the inference request and examines a failed result.
2. `AppErrorCode::classify_message` recognizes common backend allocation failures, including CUDA, cuBLAS and host-memory errors.
3. `unload_managed_profile_server_after_oom` checks provider, loopback address and the app-owned profile marker before touching a process.
4. The profile is marked as suspended before the child is killed. Concurrent inference requests are blocked while the managed child is still shutting down.
5. The process watcher may already have reaped a failed child; the separate ownership marker lets recovery still distinguish that process from an external endpoint.
6. A single `oom_unloaded` journal event is emitted. Concurrent OOM reports do not trigger duplicate kill attempts or duplicate events.
7. Automatic restart remains blocked until the user explicitly presses **Start local server**. A valid endpoint started externally after the OOM may be recognized as external and is never killed by ASKOZERO.

## User-visible state

The Model Hub reports `stoppedAfterOom` and displays a localized explanation to reduce context length or GPU layers before explicitly starting the server again. The Start control remains available.

## Safety boundaries

- Recovery is called only from the Rust `chat_stream` inference command.
- Training and media workflows never call the unload function.
- Only child processes held in `managed_llama_servers` and marked in `managed_llama_profile_ids` are eligible for termination.
- Only loopback endpoints are eligible.
- A failed process termination clears the suspension and restores the child handle if the process is still alive, rather than silently pretending the server was unloaded.
- The suspension is runtime state and is not persisted across application restarts. Restarting ASKOZERO is an explicit user action; the server may be autostarted again according to the saved profile setting.
