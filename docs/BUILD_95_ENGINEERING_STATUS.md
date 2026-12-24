# Build 95 engineering status — Live Workspace stabilization

## Live Workspace implementation

- Full mode: existing resource graphs plus training journal, side by side.
- Compact mode: four resource summaries without sparklines; RAM shows percentage and used/total memory; resource row sits above the training journal in a 30/70 layout.
- Collapsed mode: dock hidden; the single system-monitor Worker is not requested unless the main Monitoring section remains open.
- Movement: pointer capture on the dock header moves the panel within the main application window.
- Resizing: lower-right grip supports pointer resizing and keyboard arrow adjustments.
- Persistence: mode and panel geometry are stored in local UI preferences; geometry is clamped to available main-window dimensions when the host changes size.
- Resource metrics continue to come from the existing `az:system-metrics` event and one monitor Worker. Switching between Full and Compact does not restart or duplicate it.
- Training log remains the existing bounded in-memory log stream; the panel displays the latest 120 entries and preserves follow-tail behavior.

## Explicit scope boundary

A native detached Tauri window, monitor selection and second-screen placement are not implemented in Build 95. They are deferred until the in-app modes pass Windows acceptance. When implemented, the detached view must subscribe to the same application-level metric/log stream and must not spawn another system-monitor Worker.

## Five engineering priorities

1. Resource monitoring: existing metrics and process telemetry preserved; Live Workspace visibility remains user-controlled.
2. Model memory planning: Build 86 KV-cache placement estimate preserved.
3. LoRA lifecycle: GGUF attach/detach and PEFT export/merge preserved.
4. Process reliability: current managed process lifecycle and monitor Worker remain single-instance at the application layer; a unified orchestrator for every worker type remains unfinished.
5. Windows build reproducibility: Build 87/88 lock generation and pip-tools compatibility repair preserved. Windows lock generation and target-machine build remain required.

## Validation still required on Windows

- Full `npm run build` / `tsc -b && vite build`.
- `cargo test` and Windows-target `cargo check` with MSVC.
- Tauri Test app runtime: switching modes, drag/resize, persistence after restart, chat composer clearance, monitoring lifecycle and one monitor Worker.
- Release packaging only after the complete Build Test succeeds.
