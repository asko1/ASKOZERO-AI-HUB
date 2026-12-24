# Development Build 109 — Verification Report

## Scope

Build 109 is a focused test-harness correction on top of Development Build 108. It addresses a Windows-only failure in `tests/test_image_engine_cancel.py::test_cancel_racing_with_process_creation_terminates_new_sdcli`.

## Root cause

The test replaced the shared `subprocess.Popen` symbol with `_FakeProcess`. On Windows, the production cancellation path uses `subprocess.run()` to invoke `taskkill /PID <sd-cli-pid> /T /F`. `subprocess.run()` internally constructs `Popen` with a context manager, but `_FakeProcess` did not implement `__enter__` / `__exit__`. This caused a test-fixture `TypeError` before the cancellation behavior could be asserted.

## Correction

The test now isolates the two external process roles: `Popen` creates only the fake image-engine process, while `subprocess.run` is independently replaced with a taskkill stub. The stub validates the tree-kill command shape and simulates termination of the engine process. The test is deterministic on Windows and non-Windows test hosts.

No runtime code in `python/image_runtime.py` or the Rust Worker Job Object lifecycle is changed by Build 109.

## Verification performed in the preparation environment

- Focused Media Studio/image-runtime/process-tree/document-hygiene group: 38 passed.
- Node.js contract suites: 24/24 passed.
- Strict localization audit: 15 locales and 987 migrated UI keys passed.
- Worker protocol audit and executable project hygiene audit passed.
- Python source compilation passed.

The full Python suite was attempted but exceeded the preparation environment's 300-second execution window at approximately 37% collection progress. The target Windows `BUILD_TEST.bat` run remains mandatory.

## Verification boundary

The focused regression test and complete source test suite must pass on the target Windows machine via `BUILD_TEST.bat`. A passing source suite does not itself produce a Windows Release installer. Run `BUILD_RELEASE.bat` only after `BUILD_TEST.bat` exits successfully.
