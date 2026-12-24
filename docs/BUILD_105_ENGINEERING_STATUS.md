# ASKOZERO AI Hub 0.9.9 Pre-Release — Build 105 Engineering Status

## Audio runtime direction

Build 105 establishes the adapter boundary rather than pretending that every speech engine shares one JSON template. The implemented local CLI adapter remains vendor-neutral and can wrap compatible executables. Its argument JSON is explicitly a CLI-only configuration. Python-module, HTTP API and ONNX-native adapters require separate protocol implementations and capability declarations before they can be offered as selectable modes.

The ASR path now checks the PCM WAV input metrics and selects the first non-empty transcript source. An empty output file no longer masks stdout. If neither source contains text, the error includes bounded byte counts, exit status, WAV duration/format/peak/RMS and stderr byte counts. Audio samples and recognized text are not written to logs.

Legacy configuration names `whisperExecutable` and `piperExecutable` are preserved as serialized compatibility fields; runtime semantics remain generic recognition/synthesis executables.

## Windows taskbar icon investigation

The previous code assumed the embedded group icon was always addressable by the named `tauri-build` resource. Build 105 tries that name plus conventional numeric group-icon identifiers, sets both per-window and window-class icon slots, verifies the handles, and reapplies on focus. This is a more defensive implementation, not proof of correct rendering on the target Windows installation. If the taskbar still shows a generic icon, the new `[ASKOZERO][WINDOW_ICON]` diagnostics are required before another implementation change; also inspect stale pinned shortcut/cache behavior.

## Validation boundary

Node.js contracts and focused Python source contracts pass in the preparation environment. Full Rust/MSVC build, actual Windows resource loading, and hardware/audio-device runtime acceptance must be performed on the user's Windows system.
