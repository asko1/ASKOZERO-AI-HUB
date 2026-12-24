# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 45 verification

## User-reported release blocker

The user's Windows `BUILD_RELEASE.bat` reached Rust compilation and failed at:

```text
src\model_hub.rs:235:13
error[E0061]: this function takes 4 arguments but 2 arguments were supplied
let _ = crate::write_json_atomic(cache_file, &value);
```

The writer in `src-tauri/src/lib.rs` has the signature:

```rust
fn write_json_atomic(
    path: &Path,
    value: &impl Serialize,
    max_bytes: usize,
    previous_is_valid: bool,
) -> Result<(), String>
```

## Fix

- Updated the sole stale Model Hub call to pass `CATALOG_CACHE_MAX_BYTES as usize` and a computed `previous_is_valid` result.
- Added `catalog_cache_file_is_valid`, which reads the cache through the existing 8 MiB bounded reader and accepts only a JSON object whose entries use either the supported legacy array format or a versioned object containing a `rows` array of at most 200 elements.
- Invalid JSON, non-object roots, malformed row fields, oversized row lists and over-limit files are not treated as valid previous data. Therefore the atomic writer archives a corrupt primary instead of rotating it over a known-good `.bak`.
- Changed the cache-size preflight from compact JSON to pretty-printed JSON so the measured payload matches the serialization format used by `write_json_atomic`.
- Cache persistence remains best-effort: a disk/cache write failure does not invalidate a successful live Hugging Face search response.
- Added Rust unit tests for bounded legacy/versioned cache validation, valid cache backup rotation, corrupt-primary archival and preservation of an existing good backup. Existing oversized-cache replacement coverage remains.
- Added Python source-contract tests ensuring the new call passes all required arguments and enforces the cache size/backup-validity rules.

No model profiles, model files, user settings, chat history, datasets, checkpoints, or credentials were changed.

## Checks run in this environment

| Check | Result |
|---|---:|
| `tests/test_rust_source_contracts.py` | 58 passed |
| `tests/test_qa_core_contracts.py` | 16 passed |
| Main Python suite | 282 passed, 38 subtests passed (pytest printed its completion summary; the outer command runner then reported a timeout) |
| Compatibility suite | 15 passed |
| Node.js contract suites | 9/9 passed |
| Strict localization audit | 15 locales; 817 UI keys per locale; 0 unused UI keys |
| Backend localization | 37 worker keys + 16 error codes synchronized across 15 locales |
| JSX literal-copy audit | Passed; no unlocalized literal UI copy |
| Project hygiene/resource audit | Passed; 35 unique verification reports, 3 compatibility paths, 6/6 Tauri resources |
| Python compileall | Passed |
| Rust call-site search | All runtime `write_json_atomic` calls use the four-argument signature |

## Not run / not certified

- `rustc` and `cargo` are not installed in this environment. The new Rust unit tests have been added but are **not executed**, and `cargo test` / `cargo check` cannot be claimed as passed.
- Frontend `node_modules`, `tsc` and `vite` executables are absent here; `npm run build` was not run.
- Native Windows `BUILD_RELEASE.bat`, Tauri linking, PyInstaller, NSIS, clean installation, in-place upgrade and Windows runtime acceptance were not run.

The reported stale-arity call is corrected in source. The user must rerun `BUILD_RELEASE.bat` in the same Windows environment to confirm the next compilation stage and report any further compiler diagnostics. This archive is source code, not a prebuilt Windows installer.
