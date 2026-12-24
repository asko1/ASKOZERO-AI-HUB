# Development Build 105 — Verification

## Scope

- Provider-neutral audio adapter direction documented in ADR-0108.
- CLI argument JSON labels/help explicitly scoped to local command-line executables.
- ASR result selection now falls back to stdout when the output file is absent or empty.
- PCM WAV diagnostics include duration, sample rate, channel count, bit depth, peak and RMS without logging raw audio or transcript text.
- Windows taskbar icon loading tries the named Tauri icon resource and conventional numeric group-icon IDs; per-window and class icon slots are set/read back, with focus-time reapplication.

## Checks completed in the source-preparation environment

- `node tools/run_node_contract_tests.cjs`: 22/22 contract suites passed.
- Focused Python source-contract tests: 85 passed.
- Strict localization audit: 15 locales, 986 UI keys, zero unused keys, no unlocalized JSX copy.
- Project Hygiene audit: 103 unique verification reports, 4 migrated Python runtime modules, 10 Tauri resources present.
- Worker IPC audit: `askozero.worker v1`, 17 error codes, 5 lifecycle states.
- Python `compileall`: passed.
- ZIP integrity and SHA-256: verified after packaging.

## Not run / requires target Windows machine

- Rust/Cargo compilation and Windows MSVC/Tauri packaging.
- Actual Windows RT_GROUP_ICON resource lookup and taskbar rendering.
- Real microphone capture, ASR execution against user-selected engines, TTS output and audio-device testing.
- Python-module, HTTP API and ONNX-native audio adapters are not implemented in this build.

## Acceptance on target PC

1. Run BUILD_TEST.bat; wait for its complete result.
2. Run BUILD_RELEASE.bat only after successful Build Test.
3. Confirm About shows Development Build 105.
4. For ASR, test with a short clear utterance and inspect the new empty-result diagnostics if the engine returns no transcript.
5. Unpin the stale taskbar shortcut, launch the new EXE directly, then pin it again. If the icon remains generic, capture `[ASKOZERO][WINDOW_ICON]` diagnostics and compare taskbar, Alt+Tab and title-bar icon behavior.
