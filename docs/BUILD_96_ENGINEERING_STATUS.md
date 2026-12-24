# Build 96 engineering status — Live Workspace detachable window

## Live Workspace

- In-app panel: Full / Compact / Collapsed, draggable and resizable, saved geometry, and overlay-only layout. Opening it does not change chat/content sizing.
- Compact mode: 560 x 210 px minimum within available host bounds; four summary values remain visible, sparklines are hidden, RAM includes percentage and used/total GB, and the journal occupies the lower 70%.
- Detached mode: native decorated/resizable Tauri WebviewWindow, movable through Windows window chrome, with 560 x 220 logical-pixel minimum inner dimensions.
- Position/size: stored in physical desktop coordinates; restore occurs only when the saved rectangle intersects a connected monitor. If the monitor was disconnected, the new window remains centered on an available display.
- Synchronization: detached view listens to existing `az:system-metrics` and `az:live-workspace-training-state` streams. The main window owns the only monitor Worker. Training snapshots are bounded to 160 log lines and include status, progress and locale.
- Return lifecycle: user can return from the detached view or from a return action in the main top bar. Full/Compact selection is restored.

## Accepted engineering priorities

1. Resource monitoring: existing single Worker and user-controlled lifecycle retained; the detached view does not duplicate sampling.
2. Model memory planning: unchanged from Build 85/86 — conservative estimates and KV-cache-aware layer split remain in place.
3. LoRA lifecycle: unchanged — attach/detach GGUF adapters, PEFT export and CPU merge to a new SafeTensors output remain available.
4. Process reliability: the detached UI is another view over the same process/event stream, not another supervisor or monitor process. Unified orchestration across every worker category remains a separate outstanding engineering item.
5. Windows reproducibility: dependency lock generation and strict Release gates are preserved. Actual Cargo/MSVC/WebView2/NSIS acceptance remains to be confirmed on Windows.

## Remaining acceptance risks

- Tauri 2.13.1 APIs and capability names are checked against the public API documentation, but Rust compilation must verify the exact installed dependency graph.
- Window restoration must be tested with actual Windows multi-monitor arrangements, especially monitors placed left/above the primary display and mixed DPI scaling.
- Closing the native window while training is active must leave training untouched and stop resource sampling only when no other UI consumer requests it.
