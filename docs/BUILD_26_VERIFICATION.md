# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 26

## Scope

Build 26 continues from the Build 25 source archive. It addresses the reported preselected image component pair, guessed connection endpoints, connection-form layout, monitor recovery, and localization/helper-copy defects.

## Changes

### Neutral defaults and migration

- On config load, the app clears only the exact legacy pair `sd-cli.exe` + `flux1-schnell-Q4_K_S.gguf` when both basenames are present together. This pair is treated as an obsolete bundled preset. All unrelated image paths, model selections, user settings, and data are preserved.
- New image configuration remains empty as before.
- Removed example localhost URLs and provider-specific API-key environment placeholders from chat, video, and audio connection fields.
- Discovery-created LLM drafts no longer guess a localhost API address/port. The address stays blank for the user to enter.
- The connection helper no longer lists specific providers as examples; it describes compatible local/remote connections neutrally. A user-facing backend-selection diagnostic no longer names a particular CLI.

### Monitoring

- The worker previously used native Windows telemetry only when importing `psutil` raised `ImportError`. If `psutil` imported successfully but failed during CPU/RAM sampling, the entire monitor request failed without trying the native fallback.
- The fallback now runs for any `psutil` sampling exception and validates finite CPU/RAM values before emitting metrics.
- If both telemetry sources fail, the worker returns an explicit diagnostic. The UI keeps unavailable metrics as unavailable rather than displaying fabricated zero readings, and the monitor indicator retains the raw failure detail in its tooltip.
- GPU readings remain unknown when no supported driver telemetry source is available.

### Layout and localization

- The connection submit control now has a stable inline-flex layout, fixed icon sizing, a complete localized label, and a full-width mobile layout.
- Catalog and workflow guidance use separate readable panels with wrapping and spacing.
- Russian voice privacy, voice-file guidance, catalog description, workflow instructions and endpoint wording were revised.
- The German `voicePiperInstallHelp` string remains in the German locale slot; the Russian slot now contains Russian copy.
- The Pidgin application-shell label is `Version`, not `Versi`; Indonesian retains its correct `Versi` translation, Russian uses `Версия`, Urdu `ورژن`, Japanese `バージョン`, and Egyptian Arabic `الإصدار`.

## Automated checks executed

- Main project tests: **212 passed, 29 subtests passed** (`python -m pytest -q tests`).
- Compatibility backend tests: **15 passed** (`PYTHONPATH=compat/v0_4 python -m pytest -q compat/v0_4/tests`).
- Strict localization release gate: **passed** (15 locales; 818 migrated UI keys; backend contracts synchronized).
- Node contract suites: all `tools/test_*.cjs`, `tools/typecheck_localization.cjs`, and `tools/audit_backend_localization.cjs` passed.
- Python syntax compilation for the worker and Build 26 regression tests: passed.
- ZIP integrity and SHA-256: recorded with the source archive.

## Verification boundaries

- `cargo` and `rustc` are not installed in this preparation environment. Rust compilation and Windows Tauri linking are **not verified**.
- `node_modules` is absent. Full `npm run build` / TypeScript project build / Vite production build are **not verified**.
- No live Windows hardware session was available. CPU/RAM telemetry fallback is covered by source-level and unit/contract tests, but must still be confirmed on the target Windows PC.
- No real model generation, GPU telemetry validation, NSIS installer build, clean install, upgrade, or uninstall test is claimed.

## User data safety

The only automatic config adjustment is the narrowly matched legacy image preset pair described above. No models, datasets, checkpoints, chat history, generated results, or unrelated settings are deleted or rewritten.
