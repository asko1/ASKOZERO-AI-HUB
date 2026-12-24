# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 65 verification

## Scope

Build 65 is a source update based on Build 64. It improves existing behavior without adding third-party runtime dependencies or parallel services.

## Changes covered by regression contracts

- Context meter reads the active profile context length and warns at 80%, 90% and 95%; the display explicitly describes the number as an estimate.
- `serverAutoStart` is an additive profile field with a serde default of `true`, preserving existing profiles. Model Hub Start/Stop persists the preference through the existing application config writer.
- The transient runtime-only stopped-server registry is removed; the profile preference is the single source of truth across application restarts.
- External servers are not killed. Only ASKOZERO-managed child processes are eligible for Stop/Restart.
- Managed endpoint restart preflights executable/model files, GPU layer value, selected binary help and optional flags before terminating the currently working process.
- Chat scenario remains the only injected behavior instruction; legacy `chatTone` remains deserializable but is ignored by runtime prompt construction.
- Poems/prose remain normal message text even when incorrectly fenced with a code-language label; recognizable source blocks remain separate and copyable.

## Checks executed in the preparation environment

| Check | Result |
|---|---:|
| Main Python suite | **342 passed, 38 subtests passed** |
| Node.js contract suites | **10/10 passed** |
| UI locale quality | **15 locales × 836 UI keys; passed, 0 unused UI keys** |
| Strict localization audit | **Passed**; 16 backend error codes × 15 locales and synchronized worker messages |
| Backend localization parity | **Passed**; 37 worker keys and 16 stable error codes |
| Python compileall | **Passed** |
| TypeScript/TSX syntax transpilation | **6 files, 0 syntax diagnostics** |
| CSS parsing | **1,793 rules, 0 parse errors** |
| Rust delimiter/structure scan | **11 files passed; structural only** |
| Project hygiene/resource audit | **Passed**; 54 unique verification reports, 2 migrated runtime modules, 7/7 Tauri resources present |

## Not verified here

- `cargo test`, `cargo check`, Rust type checking/linking and Tauri compilation: Cargo/rustc are unavailable in this preparation environment. A delimiter scan does not prove Rust code compiles.
- Full semantic TypeScript project check and Vite production bundle: project `node_modules` are absent. `transpileModule` verifies syntax only.
- Windows PowerShell build scripts, PyInstaller, NSIS/Portable packaging, WebView2 startup, install/upgrade/uninstall and real model/server acceptance.
- Exact context token counts for every model/server. The current meter is a text estimate and explicitly warns about templates, tools and attachments.
- Every third-party llama-server build's `--help` behavior and actual restart/ready/generation path on the user's Windows device.

Build 65 is a development source package, not a certified Windows release. Run `BUILD_TEST.bat` on the target Windows toolchain; only after all checks pass and the development app is usable should `BUILD_RELEASE.bat` be run.

## Data-safety notes

- The new server autostart property is additive. Existing profile JSON defaults to automatic start when the field is absent.
- Existing endpoints, model identifiers and file paths are not rewritten.
- No model weights, chat history, datasets, checkpoints, credentials, workspaces or generated media are removed or moved.
