# Release overview — ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R27

- Product version: `0.9.9`
- Channel: `Pre-Release`
- Development build: `115 R27`
- Installer artifact: `ASKOZEROAIHub_Setup.exe`
- Portable package: not produced.
- Downloadable app EXE duplicate: not produced.
- Installer validation: NSIS post-install resource gate plus a separate isolated silent-install smoke test.

## Release highlights
- Fixed the Light Blue theme picker so only the active theme shows a filled checkmark; the previous CSS override incorrectly painted both indicators as selected even though the React state was correct.
- Raised Light Blue contrast: darker secondary text, clearer card/control borders, more distinct surfaces and stronger FAQ outlines. Dark Emerald appearance is unchanged.
- Chat now remembers the scroll offset and bottom-follow state per conversation. Returning to Chat restores the previous reading position instead of starting at the top; conversations last viewed at the bottom continue following new messages.
- Added UI source-contract tests for theme indicator styling, FAQ contrast and per-conversation chat scroll restoration. No new runtime dependencies, model weights, engines, configuration migrations or user-data changes.
