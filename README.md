# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R27


<!-- ASKOZERO_RELEASE_METADATA:START -->
> **Pre-Release source build.** Build 115 R27 corrects Light Blue appearance selection indicators, strengthens visual contrast and card outlines (including FAQ), and restores the last chat reading position separately for each conversation when returning to Chat. The existing model, engine, audio, media, training and data-storage behavior is preserved; no external runtime dependencies, model weights or user data are added or changed.
> Release identity: **ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R27**. Standard distribution is one verified NSIS Setup executable: `ASKOZEROAIHub_Setup.exe`.
<!-- ASKOZERO_RELEASE_METADATA:END -->
ASKOZERO AI Hub is a model-neutral Windows workspace for local AI chat, media workflows, model management and training.

## Development Build 115 R27

- Fixed the Light Blue theme picker so only the active theme shows a filled checkmark; the previous CSS override incorrectly painted both indicators as selected even though the React state was correct.
- Raised Light Blue contrast: darker secondary text, clearer card/control borders, more distinct surfaces and stronger FAQ outlines. Dark Emerald appearance is unchanged.
- Chat now remembers the scroll offset and bottom-follow state per conversation. Returning to Chat restores the previous reading position instead of starting at the top; conversations last viewed at the bottom continue following new messages.
- Added UI source-contract tests for theme indicator styling, FAQ contrast and per-conversation chat scroll restoration. No new runtime dependencies, model weights, engines, configuration migrations or user-data changes.

## Build on Windows (maintainers only)

- Double-click `BUILD_RELEASE.bat` to build the Windows x64 Setup. The script runs the developer checks automatically, prepares the Worker and private Python runtime, creates the NSIS installer, silently installs that exact installer into a temporary directory, validates the Worker/runtime, and then publishes the canonical Setup and SHA-256 file.
- The finished installer is written to `release/windows-x64/ASKOZEROAIHub_Setup.exe`. A source archive is not the installer.

## User installation

The built-in text-model trainer uses the private Python runtime bundled with ASKOZERO. Pinned ML packages are prepared automatically under the selected data workspace on first compatibility check; no system Python or separate training environment is required. The exact model architectures and methods available are confirmed by the in-app compatibility check.

For the built-in trainer's supported methods and device limits, see [Training System](docs/TRAINING_SYSTEM.md). Maintainer build steps are in [Build and Release](docs/development/BUILD_AND_RELEASE.md).
