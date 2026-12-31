# ASKOZERO Build 115 R24 — update instructions

## Base version

This update is intended for the **ASKOZERO AI Hub Build 115 R23** source tree.

## Before updating

1. Close ASKOZERO and all build processes.
2. Back up the source directory or ensure all source changes are committed/stashed in Git.
3. Preserve `.git` and the selected `ASKOZERO_DATA` directory.
4. Do not remove models, datasets, LoRA/checkpoints, generated media, chat history, journals or runtime configuration.

## Apply the update

1. Extract `ASKOZERO_AI_Hub_0.9.9_PreRelease_Development_Build_115_R24_Update.zip` over the R23 source tree, allowing listed files to be replaced.
2. Do not extract the archive into the user-data directory.
3. Compare the changed and added paths with `BUILD_115_R24_UPDATE_MANIFEST.txt`.
4. Run `BUILD_TEST.bat` from the project root.
5. Run `BUILD_RELEASE.bat` only after all Windows release checks pass.

## Fix included

R24 defines one shared `TrainingEnvironmentDevice` TypeScript type for both the legacy `cudaDevices` payload and the generic `acceleratorDevices` payload. `backendId` and `deviceApi` are optional so older Worker responses remain valid. Existing `torchBackend` fallback behavior is preserved. No IPC payload, runtime behavior, dependency, model file, setting or user-data schema changes.

R24 is a source update, not a prebuilt Windows Setup executable.
