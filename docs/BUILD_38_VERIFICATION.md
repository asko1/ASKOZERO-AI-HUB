# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 38

**Verification date:** 2026-12-18  
**Artifact type:** source development package; not a certified Windows release.

## Build 38 changes

### Voice Studio and child processes

- Whisper transcript output is capped at 4 MiB and Piper WAV output at 48 MiB. Output files are monitored while their child processes run and are read with a `max + 1` bounded reader to protect against a post-metadata growth race.
- Piper output must contain a RIFF/WAVE header whose declared RIFF size matches the actual file length.
- The local `BUILD_TEST.bat` pipeline now executes `cargo test` before `cargo check`, matching the Windows CI Rust test gate.
- Piper stdin is written concurrently with stdout/stderr draining under the three-minute operation deadline. This avoids a possible pipe deadlock when a child writes diagnostic output while waiting for input.
- ComfyUI `/object_info` is streamed with a 32 MiB response cap rather than unbounded JSON deserialization.

### Persistent data integrity

- Read limits: app config and backup 32 MiB; chat history 128 MiB; workflow JSON 16 MiB; image preview 64 MiB.
- Config/history writes use a bounded streaming JSON serializer with the same limits. An oversized payload is rejected before a temp file is created or the current file is replaced.
- Temporary JSON files are cleaned on early-return paths. The temp file handle is closed before rename for Windows compatibility.
- A corrupt or oversized primary config/history file triggers a bounded `.bak` recovery attempt. Recovery does not rewrite, delete or truncate either source file. The primary error code is preserved if the backup also fails.
- Process journal loading reads at most the newest six active/rotated files, keeps at most a 10 MiB tail from each, and ignores a partial first record when the tail starts mid-line. The journal files themselves are untouched.

### Model Manager and Adaptive Runtime

- Local model scan has a 45-second deadline and explicit failures for unavailable roots and unreadable directory enumeration/entry metadata.
- Existing scan ceilings remain: 64 roots, 32 KiB per path, depth 4, 30,000 directory entries, 2,000 directories and 1,000 model files. Exceeding a budget is not presented as a complete inventory.
- Build 37 safeguards remain: stale profile-probe responses cannot overwrite newer profile settings, and managed llama-server readiness uses one absolute 45-second deadline.

## Executed verification

| Check | Result |
|---|---:|
| Main Python suite | **265 passed + 38 subtests** (33.69 s) |
| Compatibility Python suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Python compileall | Passed (`python`, `compat/v0_4`, `tools`, `tests`) |
| Strict localization audit | 15 locales; 816 UI keys per locale; 0 unused UI keys |
| Backend localization | 37 worker keys + 16 error codes synchronized across 15 locales |
| JSX literal-copy audit | Passed; no unlocalized visible JSX copy found |
| TypeScript/TSX syntax transpilation | 14 files; 0 syntax diagnostics (not semantic typecheck) |
| CSS parse | 1 stylesheet; 1,189 top-level rules; 0 parse errors |
| Rust delimiter scan | 11 source files passed (not compilation) |
| Project hygiene/resource audit | See `PROJECT_HYGIENE_AUDIT.md`; confirms report/runtime/resource inventory |

## Added but not executed Rust unit tests

Rust tests have been added for:

- exact-limit and over-limit JSON serialization;
- oversized JSON rejection without replacing existing data or leaving temp files;
- successful atomic JSON commit, backup retention and temp cleanup;
- corrupt/oversized primary chat-history recovery from `.bak` without mutating either source;
- missing chat history returning the expected empty structure;
- corrupt/oversized primary config recovery from `.bak` without rewriting the backup;
- capped Voice Studio output files and bounded journal-tail handling.

**These Rust unit tests were not run here.** No `cargo`, `rustc` or Windows MSVC toolchain is installed in this environment. A Rust delimiter scan and Python source-contract tests are not substitutes for compilation or execution.

## Not verified / release blockers

- `cargo check`, `cargo test`, Rust formatting and Windows target linking;
- semantic TypeScript typecheck and Vite production build (project-local frontend dependencies are not installed);
- PyInstaller worker build, Tauri bundle and NSIS installer;
- clean install, in-place upgrade, uninstall and app-data-preservation acceptance;
- real Windows hardware telemetry, GPU backends, model downloads, llama-server startup, generation, Whisper/Piper, media workflows and training workflows;
- visual RTL acceptance and native-speaker review of every locale;
- deterministic dependency installation: `Cargo.lock` and `package-lock.json` are not present in the source package.

Build 38 is a source improvement package. It does not claim that Windows release acceptance has passed or that the application is already 10/10.
