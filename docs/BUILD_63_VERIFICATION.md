# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 63 verification

**Scope:** Build 63 source update based on Build 62.

## Checks executed in the preparation environment

| Check | Result |
|---|---:|
| Main Python suite | **335 passed, 38 subtests passed** |
| Node.js contract suites | **9/9 passed** |
| UI locale quality | **15 locales × 824 UI keys; passed, 0 unused UI keys** |
| Strict localization audit | **Passed**; 16 backend error codes × 15 locales; 37 worker-message keys × 15 locales |
| Backend localization parity | **Passed** |
| JSX literal-copy audit | **Passed**; 2 TSX/JSX files scanned, no unlocalized literal UI copy |
| Python compileall | **Passed** |
| Project hygiene audit | **Passed**; 52 unique verification reports, 2 migrated runtime modules, 7 Tauri resources present |
| Rust delimiter/structure scan | **Passed** for 11 Rust source files; structural only |
| TypeScript/TSX syntax transpilation | **14 files, 0 syntax diagnostics** |
| CSS parser | **1,767 rules, 54 at-rules, 5,551 declarations, 0 parse errors** |
| ZIP/archive validation | **Passed**; 197 entries, CRC check clean, 0 duplicate paths, 0 legacy/cache/build paths, all required source files present |

## Build 63 changes covered by source contracts

- Chat status stages and completed duration are localized; duplicate placeholder status text was removed.
- Completion tokens/sec is derived only from provider-supplied completion-token counts and a generation-duration measurement. Character count and chunk count are not used as token estimates.
- OpenAI-compatible requests request optional usage metadata. A 400/422 error mentioning only `stream_options`/`include_usage` triggers one retry without the optional field; arbitrary request errors are not retried.
- CPU threads, batch threads, batch/microbatch and context recommendations remain conservative, model/hardware-informed starting values.
- Generic STT/TTS JSON-array CLI templates support documented placeholders; no shell is used. User-selected engines/models remain optional and no built-in speech model is selected.
- Existing configured speech paths are preserved by the v12→v13 migration; clean installs remain unconfigured.
- Model Hub retains separate connection and model selectors, removes the redundant chevron and keeps the model-refresh action.
- Duplicate backend error headline/detail text is collapsed.
- All 15 localization catalogs remain structurally aligned.

## Not verified here

- Cargo/Rust compilation and Rust unit tests: `cargo`/`rustc` are unavailable in this environment. Delimiter scanning is not a substitute for the compiler.
- Full semantic TypeScript project check and Vite production build: project `node_modules` are not present. `transpileModule` verifies syntax only.
- Windows PowerShell build scripts, PyInstaller, Tauri linking, NSIS/Portable packaging and WebView2 launch.
- Windows installation, upgrade, uninstall, responsive visual testing, and RTL visual acceptance.
- Live model throughput against every endpoint type. Providers that do not return exact token usage will correctly show no tokens/sec figure.
- Interoperability with every external speech component. The generic CLI argument template must be configured and tested for each specific executable/model pair; HTTP-native speech services or non-WAV TTS outputs need additional adapters.

## Data-safety notes

- No model weights, user profiles, endpoint credentials, chat history, datasets, checkpoints, workflows, generated media or workspace paths are intentionally removed or rewritten.
- The version-13 migration preserves existing speech executable/model paths and fills only missing argument templates for already configured legacy components.
- Fresh installs do not receive a default STT/TTS executable or model.

**Build 63 is a source development package, not a certified Windows release.** Run `BUILD_TEST.bat`; only if all checks pass and the development app works should `BUILD_RELEASE.bat` be run.
