# Development Build 104 R1 — Verification

## Fix

The reported Build 104 failure was caused by `src-tauri/Cargo.lock` from the previous in-place checkout not matching the new `src-tauri/Cargo.toml`. Build 104 added `raw-window-handle = 0.6.2`; the lock generator preserved an existing lock and checked it with `--locked`, so it could not reconcile the newly added dependency.

R1 adds a shared `tools/ensure_cargo_lock.ps1` helper. It preserves current valid locks, repairs stale/missing locks using offline Cargo metadata first, uses network resolution only if necessary, then requires final `--locked` validation. It backs up and restores the original lock on failure.

## Integration points

- `tools/build_test.ps1`: runs the helper before Rust test/check commands.
- `tools/build_release.ps1`: runs the helper before dependency-lock validation and the release process.
- `tools/generate_build_locks.ps1`: delegates existing Cargo lock validation/reconciliation to the same helper.
- Cargo compile/package invocations remain locked.

## Automated source checks completed

- `node tools/run_node_contract_tests.cjs`: **21/21 contract suites passed**, including the new Build 104 Cargo lock recovery contract.
- Focused Python regression set: **57 passed, 23 subtests passed**.
- `python -m compileall -q python`: passed.
- `python tools/audit_localization.py --strict-ui`: passed, 15 locales, 986 UI keys per locale, 0 unused UI keys.
- `python tools/audit_worker_protocol.py`: passed, `asko.zero.worker v1`, 17 error codes, 5 lifecycle states.
- `python tools/audit_project_hygiene.py`: passed, 102 unique verification reports, 4 migrated Python runtime modules and 10 Tauri resources.
- `python tools/check_rust_delimiters.py`: passed for 16 Rust source files (not a substitute for rustc/cargo).
- ZIP integrity and SHA-256 are checked when the final archive is created.

## Not run / target-PC acceptance

The preparation environment does not have Cargo or Windows PowerShell 5.1. Therefore actual PowerShell parsing/execution, Cargo offline/online dependency resolution, Rust/MSVC compilation, Tauri packaging and NSIS installer creation were not performed here. Run `BUILD_TEST.bat` on the target Windows PC; only after it fully passes and the test app launches should `BUILD_RELEASE.bat` be run.
