This folder is generated during BUILD_RELEASE.bat.
- az_worker/: PyInstaller onedir Worker bundle.
- training_runtime/: app-local CPython 3.13.17 runtime with pip for Native LoRA.
Both are staged before Tauri bundling and removed after the exact Setup passes
the installed-package smoke test. They are never required as manually supplied
files, never installed into system PATH, and never written over user data.
