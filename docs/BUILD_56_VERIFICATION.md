# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 56 verification

## Scope

Build 56 addresses the Model Hub connection form, Windows hardware inventory resilience, local llama.cpp model discovery, active model identifier visibility, and actionable diagnostics for endpoint generation checks.

## Changes

### Model Hub connection form

- Replaced the oversized, uneven Add Connection form presentation with one compact grid system.
- Desktop uses three aligned columns for short fields; endpoint URL and local executable/model path rows span the full width.
- Medium windows reflow to two columns; mobile windows reflow to one column.
- Inputs, selectors, path browse buttons and submit control share a 33 px control height. Labels, helper copy and heading icon use consistent sizing and wrapping rules.
- Existing provider, protocol, API key environment-variable, insecure-HTTP consent, executable-path and model-path fields remain present.

### Windows hardware discovery

- Isolated CIM reads for CPU, operating system, computer memory, video adapters and local disks. Failure of one CIM class no longer aborts the entire PowerShell inventory script.
- Partial hardware inventory is returned with warning codes where possible. Missing GPU data is reported as unavailable; VRAM is not fabricated from other fields.
- Process execution remains bounded by timeout and output limits.

### Local model discovery and identifier handling

- Added an explicit per-profile local refresh command. For a loopback `llama_cpp` profile with both the server executable and model file configured, this action starts only that selected managed server and then reads the server's real `/v1/models` catalogue.
- Passive discovery of remote profiles remains probe-only. Global refresh starts at most one configured local llama.cpp model (the active local profile, or the only configured local profile) to avoid loading several large GGUF files into RAM/VRAM at once.
- When a local GGUF path is supplied and the optional model identifier is blank, the file stem becomes the initial profile model ID. The ID remains visible in selectors even before the model catalogue has loaded.
- The managed llama-server receives `--alias <profile-model-id>` only when that executable advertises `--alias` in its help output. Otherwise the server's actual reported model ID is authoritative and is staged as an unsaved profile edit for review.
- The UI does not invent model catalogue entries and does not treat catalogue presence as proof of successful generation.

### Endpoint generation diagnostics

- Endpoint generation checks now record structured stages in the embedded Runtime QA journal: profile loaded, endpoint ready, request started and request completed/failed.
- The native command returns a stable localized error code together with a bounded, credential-redacted technical detail for these explicit user actions.
- Frontend notifications preserve the localized headline and include the sanitized detail instead of collapsing every failure into the same generic sentence.
- Existing panic containment remains in place. It catches Rust unwind panics, not `panic=abort`, native access violations, stack overflow, out-of-memory termination, WebView2 crashes or OS termination.

## Source-level verification performed

| Check | Result |
|---|---:|
| Main Python tests | **319 passed; 38 subtests passed** |
| Compatibility Python suite | **15 passed** |
| Python compileall | Passed |
| Backend error localization contract | Passed; 15 locales, 16 codes |
| Model Manager localization | Passed; 15 locales, 19 keys |
| Worker message localization | Passed; 15 locales, 37 keys |
| Strict localization catalogue typecheck | Passed |
| JSX literal-copy audit | Passed; no unlocalized literal UI copy in scanned TSX/JSX files |
| Backend localization parity | Passed; 37 worker keys and 16 error codes synchronized across TypeScript/Python/Rust |
| UI locale quality | Passed; 15 locales × 819 UI keys; placeholder parity checked |
| TypeScript/TSX syntax transpilation | Passed for `src/App.tsx` and `src/backend_errors.ts` (syntax-only) |
| CSS parse | Passed; 1,472 top-level rules, 0 parse errors |
| Rust delimiter/source-structure scan | Passed for 11 Rust files (not a Rust compiler) |

## Not verified in this environment

- Rust compilation and Rust unit tests (`cargo`/`rustc` are unavailable here).
- Full dependency-backed TypeScript semantic typecheck and Vite production build (`node_modules` are not part of this source package).
- Tauri linking, Windows installer/Portable packaging, clean installation or upgrade.
- Windows PowerShell CIM execution and hardware discovery against a physical machine.
- Live startup of the user's `qwen3-8b-q5-k-m` GGUF, the locally installed llama-server option support, real endpoint model enumeration, or live generation.
- A Windows reproduction of the reported process exit.

Build 56 is therefore a source update with successful source-level checks, not a certified Windows binary or a claim that the user's Qwen endpoint has already passed runtime acceptance.

## Windows acceptance sequence

1. Back up the current source directory and extract `ASKOZERO_Build56_Update_Files.zip` into the Build 55 source root, preserving folders and allowing the listed files to be replaced.
2. Run `BUILD_RELEASE.bat` from the source root.
3. Open Hardware and trigger Detect. Confirm that CPU/RAM/disks are reported; if GPU CIM is unavailable, the UI should show an explicit warning rather than failing the whole action.
4. Open Model Hub and refresh the configured local llama.cpp profile. Confirm that only this selected local model is started, the endpoint responds, and the real model ID is shown in the profile selector.
5. Save the profile if the server-reported model ID appears as a staged edit, then make that profile active when it should be used for chat.
6. Run the endpoint's generation test. Confirm either a real response or a detailed localized error. The process must remain open on a normal command error.
7. If the application exits, preserve the current Build 56 `logs/startup.log`, `logs/launcher.log`, `logs/panic.log`, and the matching Windows Event Viewer Application Error entry. Do not delete the logs before collection.

No existing user profile, chat history, journal, model file, dataset, checkpoint, workflow or generated file is intentionally removed or migrated by this source update.
