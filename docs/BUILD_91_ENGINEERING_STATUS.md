# Build 91 engineering status

## Priority 1 — Resource monitoring
- Preserved opt-in monitoring: the monitor Worker still runs only while the Monitoring page is open.
- Moved the one-shot computer hardware inventory panel into Monitoring; it is not a new continuously running poller.
- GPU adapter identity can now come from the hardware inventory when the live telemetry provider returns no GPU name.
- If only VRAM used is reported, Monitoring shows that partial figure and marks total capacity unavailable instead of hiding the reading.
- Added a localized explanation of missing GPU/VRAM telemetry and kept unknown values unknown.

## Priority 2 — Model memory planning
- No change in Build 91. Existing Build 86 KV-cache distribution repair is preserved.

## Priority 3 — LoRA
- No change in Build 91. Existing attach/detach and PEFT export/merge behavior is preserved.

## Priority 4 — Process reliability
- No process-orchestrator changes in Build 91. Existing Build 90 system-monitor lifecycle Rust fixes are preserved.

## Priority 5 — Windows build reproducibility
- No dependency resolver changes in Build 91. Build 88 pip-tools 7.5.2 compatibility and Build 87 lock bootstrap repairs are preserved.

## UI and localization
- Hardware inventory now lives under Monitoring rather than Settings.
- FAQ accordion cards no longer stretch alongside an expanded sibling; each answer has an independent reveal animation with reduced-motion support.
- Added GPU telemetry and partial-VRAM messages, and updated the Settings FAQ answer in all 15 locales.

## Verification boundary
- Python 495 + 38 subtests, 11/11 Node contract suites, 15/15 locale audit, IPC audit, hygiene audit, and 9 focused regressions passed in the preparation environment.
- Windows TypeScript/Vite production build, Cargo/MSVC compilation, PyInstaller, Tauri/NSIS release, and actual driver telemetry were not run here.
