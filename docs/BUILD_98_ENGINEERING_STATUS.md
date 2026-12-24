# Build 98 engineering status — ASKO PROTECTOR and storage/media polish

## Completed in source

### ASKO PROTECTOR
- Added `src/asko_protector.ts` as an internal, software-level risk policy. It has no rendered UI, persistent banner, hardware component or background monitor.
- Routed the existing localized confirmations for seven sensitive action categories through one helper: cache cleanup, generated-media deletion, process-journal clearing, training launch, remote attachment submission, media workflows and training-data collection.
- Coalesces duplicate in-flight confirmation requests for the same action/scope. It does not silently change user settings or terminate external processes.
- Added backend filesystem boundary checks in `src-tauri/src/protector.rs`. Generated-media copy/delete/dataset operations validate canonical source files against configured output roots. Cache and process-journal cleanup reject symbolic-link or non-directory roots.
- Added the `unsafe_path` backend error and localized it in all 15 application locales.

### Storage information
- Refreshes on Settings/About entry, every 30 seconds while either page is visible, on window focus, and when document visibility returns.
- Provides manual refresh on both storage views and reports the last successful update.
- Prevents overlapping storage scans through a shared in-flight lock.
- A failed refresh retains the last valid data and timestamp. Quiet background failures do not produce repeated toast notifications.

### Media Studio
- Added a compact stage strip with a decorative aspect-ratio preview, current mode, dimensions/frame parameters and the configured engine basename.
- The stage strip is presentation-only; it does not alter media generation requests, workflows or engine selection.
- Preserved the Build 97 engine/model path configuration instead of duplicating or replacing its settings model.

### Project hygiene and size
- Removed one duplicated CSS block introduced during the edit pass.
- Moved superseded Build 95 and Build 97 update instructions into `docs/archive/`; historical material remains available for traceability.
- Audited source/package references before considering cleanup. No additional BAT/TXT/source/runtime component was deleted because the available evidence did not establish that it was unused.
- Excluded generated Python/pytest caches from the source package. No model weights, user datasets, adapters, checkpoints, generated media or user data are included in or modified by this source update.

## Preparation-environment verification

- 15/15 Node.js contract suites passed.
- Selected Python regression/contracts: 139 tests passed, with 23 subtests passed.
- Localization audit: 15 locales, 968 UI keys per locale, 17 backend error codes per locale; placeholder parity passed. RTL locales detected: Arabic (`ar`), Urdu (`ur`) and Arabic dialect (`arz`).
- Worker protocol audit passed: v1, 17 error codes, 5 lifecycle states.
- Project hygiene audit passed: 95 unique verification reports, 3 migrated Python runtime modules and 9 Tauri resources.
- Python source compile, TypeScript syntax transpilation, Rust delimiter check (14 files), and CSS parse (1,828 rules, zero parse errors) passed.
- See `docs/BUILD_98_VERIFICATION.md` for exact coverage and limitations.

## Acceptance still required

- Windows `BUILD_TEST.bat`, including the full TypeScript/Vite, Python and Rust checks.
- MSVC/Tauri packaging and WebView2 runtime acceptance.
- Manual Storage refresh/failure-retention tests.
- Manual ASKO PROTECTOR path-boundary and confirmation behavior tests.
- Visual Media Studio acceptance and full regression testing of image, video and audio workflows.
- Localization acceptance for all 15 locales, including Arabic and Urdu RTL.
- `BUILD_RELEASE.bat` only after all Build Test and manual acceptance checks pass.

## Non-goals

- No separate ASKO PROTECTOR tab, panel, persistent banner or physical/hardware component.
- No new duplicate monitor Worker or continuous hardware-polling subsystem.
- No automatic termination of external processes.
- No model, endpoint, training or user-data migration.
- No default/preferred speech or media vendor/model.
