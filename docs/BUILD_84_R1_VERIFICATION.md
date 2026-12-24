# Build 84 R1 — Rust test boundary correction

## Cause
`TRAINING_DEMO_SAMPLES` and `build_training_demo_dataset_rows` support 1–128 examples. The unit test `generated_dataset_rejects_empty_or_oversized_requests` still expected 65 to be rejected, which reflected the old 64-example limit.

## Change
The test now asserts: 0 is rejected, 128 is accepted, and 129 is rejected. No production code was changed.

## Validation performed here
- Confirmed sample bank length is 128.
- Confirmed production range check uses `TRAINING_DEMO_SAMPLES.len()`.
- Confirmed boundary unit test matches the production limit.
- Confirmed obsolete assertion for 65 is absent.

## Not performed here
- `cargo test` / `cargo test --lib`
- Windows `BUILD_TEST.bat` or `BUILD_RELEASE.bat`

Run `BUILD_TEST.bat` before `BUILD_RELEASE.bat` on the Windows development machine.
