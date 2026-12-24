# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 49 verification

## Scope

Build 49 focuses on three user-reported issues:

1. The Model Hub “Add connection” panel was oversized and visually inconsistent.
2. The topbar resource monitor returned a generic file/model/profile/resource-not-found error when its optional Python telemetry worker could not be started.
3. The application could close unexpectedly, leaving no persistent record of the last native operation or frontend failure.

## Changes

### Compact Model Hub form

- The panel is capped at 920 px and uses the same compact surface/padding scale as surrounding panels.
- Required inputs use a two-column grid; the server URL spans the full form width.
- Optional paths/security settings are placed in a collapsed disclosure.
- Inputs have persistent labels and no visible `placeholder` attributes. `aria-description` remains as non-visible accessibility help.
- Responsive rules collapse the layout to one column below 760 px.

### Model-independent monitoring

- `get_system_metrics` does not inspect AI profiles or model files.
- On Windows, if the optional telemetry worker is absent or fails, CPU and RAM are collected using native `GetSystemTimes` and `GlobalMemoryStatusEx`.
- GPU data is explicitly marked unavailable when the native fallback has no GPU telemetry provider; it is not fabricated as 0%.
- Worker probes are serialized and a 30-second cooldown prevents repeated process launches after a missing/broken worker. CPU/RAM fallback samples continue during the cooldown.

### Crash/action diagnostics

- Critical native commands write bounded localStorage breadcrumbs with command names only; URLs, prompts, model paths, profile names, API keys and command arguments are not stored.
- On the next start, unfinished breadcrumbs are recorded as interrupted actions.
- Frontend errors, rejected promises, native command errors and interrupted commands are persisted to a bounded, rotating JSONL `runtime.log`.
- Rust panic hook writes a bounded `panic.log`.
- Diagnostic messages are sanitized and logs rotate at 2 MiB with one backup.
- Rust `catch_unwind` boundaries convert panics in selected critical commands to normal command errors. This does not catch all Windows native access violations, WebView2 process crashes, or failures in detached child processes.

### Network neutrality

- The implementation does not force direct connections and does not call `no_proxy()` or `Proxy::none()`.
- User/system VPN and HTTP proxy configuration remain under user/system control.

## Verification results

| Check | Result |
|---|---:|
| Main Python suite | **311 passed, 38 subtests passed** |
| Focused UX / Model Hub / monitoring / Rust source contracts | **106 passed, 15 subtests passed** |
| Compatibility suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Strict localization | **15 locales × 821 UI keys; 0 unused keys** |
| Backend localization parity | **37 worker-message keys + 16 error codes synchronized** |
| Python compileall | Passed |
| TS/TSX syntax transpilation | **14 files, 0 syntax diagnostics** |
| CSS parser | **1,735 qualified rules, 52 at-rules, 5,373 declarations, 0 parse errors** |
| Rust delimiter scan | **11 files passed** (structural check only) |
| Project hygiene/resource audit | **39 unique build reports, 3 compatibility paths, 6/6 Tauri resources** |
| Visible placeholder attributes in `src/` | **0** |

## Not verified in this environment

- `cargo check`, `cargo test`, Rust linking against Windows `kernel32`, and the Windows native telemetry test were not run because Cargo/rustc are unavailable.
- Full semantic `tsc -b`, Vite production build and Tauri bundling were not run because `node_modules` is absent.
- PowerShell/NSIS release execution, Windows installation/upgrade, real WebView2 stability, monitor display on hardware, live model chat and generation were not run here.
- The CSS parser and TS transpilation validate syntax, not rendered pixel-perfect UX or semantic component typings.

A successful source-level test suite is not a substitute for the target Windows release build and real-device acceptance.
