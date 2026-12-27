# ASKOZERO AI Hub — project hygiene

The repository keeps durable product documentation, architecture decision records, build instructions and one current quality report. Per-build verification sheets, engineering-status snapshots and one-off update instructions are not product features and are not needed to reproduce a build; the chronological `CHANGELOG_0.9.9_PRE_RELEASE.md` remains the compact history of product changes.

## Retained documentation

- `README.md` — project overview and current build summary.
- `CHANGELOG_0.9.9_PRE_RELEASE.md` — chronological product changes.
- `docs/BUILD_WINDOWS.md` and `docs/development/BUILD_AND_RELEASE.md` — maintainer build instructions.
- `docs/USER_INSTALLATION.md` — end-user installation instructions.
- `docs/TRAINING_SYSTEM.md`, `docs/WORKER_PROTOCOL_V1.md`, `docs/ADAPTER_ARCHITECTURE.md`, localization, media, model and voice guides — current technical contracts.
- `docs/adr/` — durable architecture decisions.
- `docs/development/QUALITY_REPORT.md` — the current verification state and its limits.

## Removed documentation clutter

- `docs/BUILD_*_VERIFICATION.md` — per-build test snapshots, superseded by the current quality report and the chronological changelog.
- `docs/BUILD_*_ENGINEERING_STATUS.md`, `*_ARCHITECTURE_AUDIT.md`, `*_AUDIT_REPORT.md`, `LOCALIZATION_BUILD_*_STATUS.md` and other per-build localization snapshots — duplicated development commentary, not build inputs.
- `BUILD*_UPDATE_INSTRUCTIONS.txt` from the project root and `docs/archive/` — obsolete one-off update recipes; the general maintainer and user guides replace them.

The build preflight removes only those exact, generated naming patterns from old source checkouts. It does not recursively delete directories, user files, settings, models, datasets, LoRA/checkpoints, logs or credentials.

This cleanup improves source-tree clarity; it does not materially shrink the installed application because `docs/` is not part of the Tauri resource bundle. Installed size is controlled by the explicit resource map and release finalizer.

## Safety rules

- Preserve all files referenced by Rust module declarations, TypeScript imports, Python imports/PyInstaller spec, Tauri resource maps, test discovery and build scripts.
- Never remove user-selected data roots or their contents during build cleanup.
- Delete generated Rust, frontend and Python build caches only after the exact installer has passed its installation and runtime smoke tests.
