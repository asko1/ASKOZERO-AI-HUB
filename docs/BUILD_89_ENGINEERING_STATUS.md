# Build 89 engineering status

Build 89 is a frontend compile repair within ASKOZERO AI Hub 0.9.9 Pre-Release. It fixes the three errors reported by the Windows Build 88 Test stage and adds focused regression coverage.

## Fixed

- Resource-monitor effect: the shared `ui` localization binding is now declared before its first use. The effect still reads `ui.monitorStartFailed` and includes that value in its dependency list.
- Icon catalogue: `layers` is now defined in the `IconName` union and has a corresponding SVG path.
- LoRA adapter clear action: unsupported `x` was replaced with the existing `close` icon.

## Preserved

- Build 88 isolated dependency resolver fix (`pip==25.3` with `pip-tools==7.5.2`).
- Resource monitoring, model memory planning, LoRA lifecycle and process reliability work.
- Fifteen application locales and the existing user-data layout.

## Verification boundary

The Python suite passes (**488 tests, 38 subtests**) and Node.js contracts pass (**11/11**). TSX syntax transpilation reports zero syntax diagnostics. A full TypeScript semantic build and Vite production build have not been completed in this environment because pinned npm dependency installation timed out. Windows acceptance is required before Release.

## Target-machine next steps

Run `BUILD_TEST.bat` from `D:\askozero_ai_hub\ASKOZERO VOL 2`; verify the `tsc -b && vite build` stage, then verify the app opens. Run `BUILD_RELEASE.bat` only after all Test checks pass.
