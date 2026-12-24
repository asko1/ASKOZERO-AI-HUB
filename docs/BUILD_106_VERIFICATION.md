# Development Build 106 — Verification

## Scope

- Main and detached windows are created hidden and receive the branded native icon before being shown.
- Both `ICON_BIG` and `ICON_SMALL` and both window-class icon slots are assigned and read back.
- The raw HWND is validated and its root/taskbar HWND is resolved; the owning PID must match the current process.
- Diagnostics identify the exact running executable and the selected embedded icon resource.
- Existing provider-neutral audio work and user-data contracts are retained unchanged from Build 105.

## Source-preparation checks

The exact results are recorded below after the test run for this package:

- `node tools/test_windows_taskbar_icon.cjs`
- `node tools/run_node_contract_tests.cjs`
- Focused Python source-contract tests and project audits.
- ZIP integrity, duplicate-path check and SHA-256 after packaging.

## Requires the target Windows PC

- `BUILD_TEST.bat` including Rust/MSVC compilation.
- `BUILD_RELEASE.bat` and inspection of the resulting installed executable.
- Observe the taskbar button at first appearance, before and after focus changes.
- Compare the taskbar image with Alt+Tab and title-bar icons.
- Test launching the newly built `ASKOZERO.exe` directly before testing a pinned shortcut.

The source-preparation environment cannot run Windows Explorer, inspect a built PE resource table, or prove taskbar rendering. No claim of target-PC success is made until those checks pass.
