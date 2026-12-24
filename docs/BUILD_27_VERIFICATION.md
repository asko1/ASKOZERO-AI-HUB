# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 27 verification

## Scope

Build 27 is a consolidated regression/stability pass based on Development Build 26. The primary goals were to restore telemetry reliability, stop the monitoring status badge from breaking the resource strip layout, prevent concurrent metric-worker invocations, keep new connection profiles genuinely blank, preserve user configuration during upgrades, and strengthen the release quality gates.

## Changes implemented

### Monitoring and diagnostics

- Increased the Tauri `get_system_metrics` whole-worker deadline from 8 to 15 seconds. The worker's individual driver-probe timeouts remain bounded; `kill_on_drop(true)` remains enabled so a timed-out child process is not left running.
- Wrapped GPU telemetry in its own failure boundary. An unavailable or throwing GPU driver/parser now yields an explicit unavailable GPU payload while valid CPU and RAM readings are still returned.
- Kept the CPU/RAM `psutil` path, but fall back to the native Windows counter reader when `psutil` raises or returns invalid/non-finite values. If neither source can return valid CPU/RAM data, the worker emits a structured error instead of invented zeroes.
- Moved the topbar status marker out of the CPU metric's four-column grid. CPU, GPU and RAM keep the same four-cell structure; the error marker is a sibling element in the resource strip.
- Moved the in-flight lock into a shared React ref. Effect cleanup/restart due to section or document-visibility changes no longer creates a second simultaneous telemetry worker while the prior invocation is still pending.
- Clears stale metric values after a failed sample, so an old reading is not shown as current. Errors remain available to the status indicator tooltip and accessible status text.
- Kept unsupported GPU readings as `null`/unavailable. The Linux smoke test below demonstrates this explicitly; it is not evidence of Windows GPU telemetry.

### Neutral configuration and data preservation

- New connection drafts have blank name, adapter/provider and server address. The user must explicitly enter a name and choose an adapter/address before saving. No model or secret environment-variable name is prefilled.
- Removed the placeholder sentinel previously used to render a default connection name. Reset after saving returns to a blank draft.
- Reversed Build 26's automatic clearing of the `sd-cli.exe` + `flux1-schnell-Q4_K_S.gguf` path pair. Loading an existing configuration no longer rewrites or saves over user-selected paths. Clean installs remain neutral through blank `DEFAULT_CONFIG` image paths. A user who wants to remove an old path can clear it explicitly in settings.
- Existing speech configuration field names and legacy command contracts remain internal compatibility details. The visible Russian interface does not name a speech model/engine as a default or favorite. Arbitrary external speech executables are not claimed to be interchangeable; a generic manifest/argument-template adapter remains future architecture work.
- Russian user-facing connection and privacy copy uses localized terms such as «конечная точка», «подключение» and «адрес сервера». Internal placeholders such as `{endpoint}` remain data tokens and are not displayed as English labels.

### QA and maintenance

- Added regression tests for GPU failure isolation, invalid `psutil` fallback, bounded worker timeout, monitor status/grid structure, shared in-flight lock, blank connection defaults, user-config preservation, Russian terminology and Tauri command registration.
- Added backend-error, message-count-normalization and model-discovery Node contract suites to `BUILD_TEST.bat`, `BUILD_RELEASE.bat` and Windows CI release-quality gates.
- Updated `README.md` and `FULL_SOURCE_PACKAGE.txt` to identify the actual Development Build 27 source revision.
- Updated adapter documentation to distinguish neutral voice UI/defaults from the still-legacy local speech CLI argument contract.

## Checks executed in the available preparation environment

| Check | Result |
|---|---:|
| Main Python suite | **220 passed; 29 subtests passed** |
| Compatibility backend suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Localization catalog typecheck | **Passed** |
| Backend localization contract audit | **Passed** |
| Strict localization audit | **15/15 locales; 816 UI keys per locale; 0 unused UI keys** |
| Python syntax compilation | **Passed** |
| Rust delimiter scan | **11 Rust source files passed** |
| TypeScript/TSX syntax transpilation | **14 files; 0 syntax diagnostics** |
| CSS parse | **1,189 top-level rules; 0 parse errors** |
| Windows CI YAML syntax parse | **Passed** |
| Python worker `metrics` smoke test | **Structured response; CPU/RAM numeric; GPU honestly unavailable on this Linux host** |
| ZIP integrity | **Passed** (`unzip -t`, no corrupt entries) |
| Fresh archive extraction — main Python suite | **220 passed; 29 subtests passed** |
| Fresh archive extraction — compatibility backend | **15 passed** |
| Fresh archive extraction — strict localization gate | **Passed** (15 locales, 816 UI keys per locale, 0 unused UI keys) |

The nine Node suites include the specialized localization, formatting, worker-message, backend-error, message-count and model-discovery contracts. The strict localization audit also verifies JSX-visible strings and synchronized backend error/message catalogs.

## Not verified here — mandatory Windows release gates

The following checks were not available in this preparation environment and are not claimed as passed:

- `cargo test`, `cargo check` and Windows MSVC Tauri linking (`cargo`/`rustc` are unavailable here).
- Full semantic TypeScript typecheck and Vite production build (`node_modules` are not installed; syntax transpilation is not a substitute).
- PowerShell execution of `BUILD_TEST.bat` / `BUILD_RELEASE.bat`, PyInstaller, NSIS, installer or portable package creation.
- Actual Windows CPU/RAM/GPU counter behavior, real driver tools and device-specific sensor telemetry.
- Visual rendering at different Windows DPI/scales, narrow windows and RTL locales; CSS parsing is not visual QA.
- Clean Windows installation, upgrade over an existing installation, preservation of chats/configuration/model directories, live local/remote model generation, microphone/speaker workflows and long-running training.

A successful `BUILD_RELEASE.bat` run and real-device acceptance check on Windows remain required before this source build can be rated release-ready at 9/10 or higher.
