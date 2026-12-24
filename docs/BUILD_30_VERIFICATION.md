# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 30 verification

## Scope

Build 30 is a Model Intelligence safety and QA-pipeline hardening milestone based on Development Build 29. It does not change model profiles, persisted settings, user files, or model weights.

## Changes

- Model directory inspection now prefers weight files directly in the selected folder. Recursive fallback is bounded by directory count, depth, total entries and model-file count. Symlink entries are not followed.
- A directory containing model weights in multiple separate nested folders is treated as ambiguous instead of silently combining independent components. Multiple unsharded alternatives/quantizations are rejected. Numbered shard sets are accepted only when all parts are present and agree on base name, format and total count.
- `config.json` is only read when it is a regular non-symlink file no larger than 4 MiB. GGUF metadata parsing has a 10,000-entry ceiling, a 1 MiB per-string ceiling and a 16 MiB cumulative read budget. A partial safe prefix may still contribute architecture facts.
- Model metadata dimensions and telemetry values are bounded. Non-finite CPU load/frequency values are shown as unknown. Integer settings reject booleans/fractions rather than silently coercing them; malformed context, GPU-layer, KV-offload and CPU-MoE values fall back to conservative estimate settings with a warning code. Unsupported KV-cache types and launch-mode values are normalized to conservative defaults.
- Added regression coverage for unrelated nested model folders, ambiguous alternatives, complete/incomplete shard sets, symlink files, GGUF metadata budget, oversized config files, untrusted dimensions and invalid launch settings.
- Model-assessment failures now preserve the worker's versioned error code when crossing the Rust/Tauri boundary. Ambiguous folders, alternate variants and incomplete shards resolve to the localized `invalid_input` category rather than an unclassified error.
- Added `tools/run_node_contract_tests.cjs`, which discovers all `tools/test_*.cjs` suites. Both PowerShell build gates and Windows CI now execute all nine suites, the cross-runtime backend localization audit and strict UI localization audit.
- Replaced direct-coercion numeric controls with a common draft-preserving field. Empty/intermediate values remain editable while focused; bounds and documented empty defaults are applied on blur. This removes the `Number(value) || 1` pattern from visible numeric controls, including Model Intelligence context/GPU layers and training/media/voice parameters.
- Added five UI source-contract tests covering clearable numeric entry, focus-safe draft synchronization, blur normalization and zero-valued settings.

## Checks completed in the available environment

- Main Python suite: **237 passed, 34 subtests passed**.
- Compatibility suite (`compat/v0_4`): **15 passed**.
- All discovered Node.js contract suites: **9/9 passed**.
- Strict localization audit: **15 locales**, **816 active UI keys per locale**, **0 unused UI keys**; backend error, Model Manager, process journal and worker/native catalogs passed structural coverage checks.
- Cross-runtime backend localization contract audit: passed for the shared stable error codes and worker-message catalog.
- Localization catalog typecheck: passed.
- Python source compilation (`compileall`): passed.
- Rust source delimiter/structure check: passed for 11 files; this is not a Rust compilation.
- Numeric-input UI regression contracts: **5 passed** (included in the main Python suite).
- CI/build-script contract tests: passed as part of the main Python suite.

The strict audit still reports **760 Rust/Python source-string candidates** across nine files for semantic classification. This inventory includes internal matching strings, technical diagnostics and external-tool output; it is not a count of confirmed untranslated user-facing messages.

## Limitations

The environment does not provide Cargo/Rustc, Windows/MSVC, PowerShell, PyInstaller or NSIS. npm dependency resolution timed out and no synthetic lockfile was created; `tsc -b` could not resolve the absent React/Tauri dependencies and JSX types, so it is not a valid full-project typecheck result. Therefore a full TypeScript/Vite build, Tauri compile/link, installer build, clean install/upgrade, RTL visual QA and real-device GPU/voice/media tests remain release gates.
