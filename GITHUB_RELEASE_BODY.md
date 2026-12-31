# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R27

Build 115 R27 corrects Light Blue appearance selection indicators, strengthens visual contrast and card outlines (including FAQ), and restores the last chat reading position separately for each conversation when returning to Chat. The existing model, engine, audio, media, training and data-storage behavior is preserved; no external runtime dependencies, model weights or user data are added or changed.

## Included changes
- Fixed the Light Blue theme picker so only the active theme shows a filled checkmark; the previous CSS override incorrectly painted both indicators as selected even though the React state was correct.
- Raised Light Blue contrast: darker secondary text, clearer card/control borders, more distinct surfaces and stronger FAQ outlines. Dark Emerald appearance is unchanged.
- Chat now remembers the scroll offset and bottom-follow state per conversation. Returning to Chat restores the previous reading position instead of starting at the top; conversations last viewed at the bottom continue following new messages.
- Added UI source-contract tests for theme indicator styling, FAQ contrast and per-conversation chat scroll restoration. No new runtime dependencies, model weights, engines, configuration migrations or user-data changes.

## Download
- `ASKOZEROAIHub_Setup.exe` — single Windows x64 NSIS installer.
- `SHA256SUMS.txt` — SHA-256 checksum for the installer.

The installer is published only after the release pipeline silently installs it into a temporary directory and validates the installed Worker, bundled CPython runtime, built-in training engine, compute backend registry, adapter utility and branded icon.

Rust, Cargo, Node.js, MSVC and NSIS are build-time tools. The app-local Python runtime for the built-in trainer is included. ML packages are prepared automatically in the selected data workspace on first compatibility check; no system Python or sibling training_env is required. User-selected models, datasets and application data are not bundled into this installer.
