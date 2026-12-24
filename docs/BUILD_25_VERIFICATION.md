# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 25 verification

## Scope

Build 25 continues from the Build 24 source archive and addresses the reported resource-monitor overlay, hardware-inventory note overlap, Russian locale mismatch, and default-catalog neutrality.

## Changes

- Notifications are anchored below the application header instead of using a bottom offset that could place them over the resource strip in short-height windows. They remain bounded and scrollable in compact windows.
- Hardware inventory source details and VRAM caveats now live in a dedicated single-column layout. The warning has a full-width text container, explicit minimum-width handling, and independent spacing from the source line.
- Corrected the Russian/German value order for `voiceAssistantPrivacy` and `voicePiperInstallHelp` to match `UI_LOCALES` (`ru` index 10, `de` index 11).
- First-run adapter selection no longer silently inserts provider-specific endpoints or profile names. Selecting an adapter is an explicit user action; connection fields remain empty until the user enters values.
- Removed the embedded offline model seed list, including its fixed model recommendations. Search now returns live catalogue results or the user's query-specific cache; when neither is available, it reports that the catalogue is unavailable instead of substituting a bundled shortlist.
- Existing user-selected model and executable paths are preserved. No configuration or user data migration was performed by this source-only change.

## Automated verification

- Main test suite (compatibility subtree excluded): **207 passed, 29 subtests passed**.
- Compatibility backend suite (`PYTHONPATH=compat/v0_4`): **15 passed**.
- Strict localization release gate: **passed** (15 locales, 818 UI keys).
- Targeted regressions cover Russian/German locale slot order, stacked hardware notes, notification placement, first-run no-prefill behavior, and absence of bundled model seeds.
- Archive integrity: **passed** (`unzip -t`, no errors). SHA-256 checksum generated alongside the source archive.

## Verification limits

- Frontend TypeScript/Vite build was not run because `node_modules` is absent in this environment.
- Cargo/Rust compilation and Windows `BUILD_RELEASE.bat` were not run in this environment.
- Runtime telemetry must still be confirmed on the user's Windows device. The generic monitoring error shown in the screenshot does not expose the underlying worker error; its exact runtime cause cannot be established from the screenshot alone.
- No real-device GPU/VRAM, installation, upgrade, or installer acceptance is claimed.
