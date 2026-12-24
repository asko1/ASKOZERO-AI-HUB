# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 69 verification

## Scope

Build 69 repairs the diagnostic launcher file encoding and hardens the regression contract. The launcher continues opening the existing PowerShell process-journal viewer; this does not add a resource sampler or second journal. No runtime application code changes are included.

## Reported failure

The user's Build 68 working directory contained a `START_ASKOZERO_WITH_DIAGNOSTICS.bat` whose bytes were NUL-filled when read by Python. The regression test checked only `byte < 128`; NUL (`0x00`) satisfies that condition, so the test then decoded a sequence of NULs as ASCII and failed to find `powershell.exe` and the PowerShell script path.

The Build 68 source archive inspected during this repair already contained a 310-byte plain-ASCII launcher, so the failing local file was a stale or non-replaced copy in the user's merged working directory. Build 69 includes the launcher explicitly in plain ASCII with CRLF line endings, adds explicit NUL/UTF-16 rejection tests, and instructs removal of that one stale file before extracting.

## Correction

- `START_ASKOZERO_WITH_DIAGNOSTICS.bat`: canonical ASCII bytes, CRLF line endings, no BOM, no NUL bytes. Existing command and arguments preserved.
- `tests/test_build55_recovery_baseline.py`: checks the ASCII header, rejects NUL bytes, then checks the script path and PowerShell executable.
- `tests/test_release_layout.py`: applies equivalent encoding/content checks before checking the journal-viewer contract.
- Superseded root Build 67/68 update-instruction files removed.

## Scope and limitations

This build changes no Rust source, Tauri runtime, CSS, Chat UI, server lifecycle, model behavior, persisted settings, chat history, or localization. Windows PowerShell execution and the diagnostic console itself still require acceptance on the target Windows machine.
