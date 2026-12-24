# Build 94 engineering status — stabilization pass

## 1. Resource monitoring
- CPU/RAM/GPU/VRAM telemetry behavior from Build 93 is retained.
- Process list now distinguishes per-core raw CPU percentage from whole-machine share and core-equivalent use.
- The optional Live workspace reuses the existing system-monitor Worker. It is user-controlled and runs only while the Monitoring page or Live workspace is open.
- GPU/VRAM unavailable fields remain unavailable; no synthetic readings are inserted.

## 2. Model memory planning
- Preserved from Build 86+; no changes in this build.

## 3. LoRA lifecycle
- Existing attach/detach, PEFT export and safe CPU merge behavior is preserved.
- The UI card is moved below the main Training layout and aligned to the full page width; internal fields/actions use a responsive grid.

## 4. Process reliability
- Existing worker lifecycle and endpoint status logic are preserved.
- Training logs are reused in the Live workspace; no parallel training-log collector is introduced.

## 5. Windows build reproducibility
- Dependency lock generation, Test-before-Release gates and resolver pins from Builds 87–90 are preserved.
- The project audit/current-build docs are advanced to Build 94.
- Target Windows must still run BUILD_TEST before BUILD_RELEASE.

## Live workspace behavior
- Default closed; local UI preference remembers explicit open/closed choice.
- Toggle lives in the top bar and is available across all sections.
- Dock contains four resource graphs and the live training log.
- Closing the dock stops the monitor if the full Monitoring page is not open.
