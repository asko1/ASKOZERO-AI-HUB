# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 48 verification

## Scope

This build addresses Windows release output failures such as:

```text
Access to the path 'D:\\askozero_ai_hub\\ASKOZERO RUST\\ASKOZERO.exe' is denied.
```

The observed message alone does not prove whether the cause is a running application, a handle held by Explorer/antivirus, a read-only attribute, or an NTFS/Controlled Folder Access permission. Build 48 adds distinct checks for these cases instead of assuming one cause.

## Changes

1. `tools/build_release.ps1` checks that the project directory can create a temporary file before running the long build pipeline.
2. Existing root release outputs are tested for read-only attributes and exclusive read/write access. `ASKOZERO.exe` process enumeration is attempted through CIM; matching PID is included when available. Transient sharing violations from file scanners are retried up to four times (two-second interval).
3. No process is automatically terminated. A locked file produces an actionable error explaining what to close/check.
4. Previous EXE, installer, portable ZIP and checksum are no longer deleted at the beginning of the build.
5. The companion `resources` directory is built in a private same-volume staging folder; it is not deleted or modified during the long build. The completed directory is swapped at publication and rolled back if the new root EXE cannot be committed.
6. EXE, installer, portable ZIP and SHA-256 file are prepared separately; the portable archive contains the staged `ASKOZERO.exe` plus a correctly named `resources` directory.
7. Final files are published using same-volume atomic file replacement. If replacement fails, the previous deliverable is preserved. Output access is rechecked immediately before publication in case the user launches the old app during compilation.

## Executed checks

- Main Python suite: **305 passed + 38 subtests**.
- Release-layout and output-lock regression subset: **36 passed**.
- Compatibility suite: **15 passed**.
- Backend localization parity passed: **37 worker-message keys + 16 error codes** synchronized.
- Node.js contract suites: **9/9 passed**.
- Strict localization audit: **15 locales × 819 UI keys; 0 unused UI keys**.
- Python compileall passed.
- Project hygiene audit passed: 38 unique verification reports and all 6 Tauri resource paths exist.

## Not executed here

- PowerShell 5.1 parser/runtime execution.
- Windows NTFS process/file locking and Defender/Controlled Folder Access behavior.
- Full `BUILD_RELEASE.bat`, Vite/TypeScript, Cargo/Tauri, PyInstaller and NSIS build.
- Actual Windows run/install smoke test.

These require the target Windows environment. Do not treat source-contract tests as proof of a complete Windows release build.
