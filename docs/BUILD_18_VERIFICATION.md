# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 18

## Change summary

- Fixed the React TypeScript error in the ComfyUI/media task-result summary. `event` is a JSON-derived `Record<string, unknown>`, so `event.created` is not trusted as a `string | number` until validated.
- Added `normalizeAppMessageCount(value: unknown)`. It accepts only finite numbers, truncates fractional values, clamps negative numbers to zero, and bounds the result to `Number.MAX_SAFE_INTEGER`. Unexpected strings, objects, null/undefined, `NaN`, and infinities become zero.
- Updated `App.tsx` to pass only the normalized numeric count to `formatAppMessage`. No `any`, unsafe cast, or disabled compiler option was introduced.
- Added executable regression coverage for 12 valid and invalid count cases.
- Existing translated `{count}` templates and all 15 locale values are unchanged.

## Checks completed in this environment

- Main Python test suite: **187 passed, 14 subtests passed**.
- Compatibility backend test suite: **15 passed**.
- Strict localization audit (`audit_localization.py --strict-ui`): passed.
- JSX literal-copy audit: passed; no unlocalized literal UI copy in the audited JSX/TSX components.
- Backend localization contract audit: passed; 37 stable keys remain synchronized across TypeScript, Python and Rust.
- Locale catalog strict typecheck: passed.
- Locale formatting tests: passed for **15 locales** (number/date/time/direction).
- Assistant prompt localization test: passed for **15 locales**, including custom-prompt preservation.
- Message count normalization: **12 cases passed**.
- TypeScript strict check for `src/localization.ts` and `src/types.ts`: passed using the globally available TypeScript 5.8.3 compiler.
- TypeScript/TSX syntax transpilation for `src/App.tsx` and `src/localization.ts`: passed.
- Python AST parse: **32 files passed**.
- Project JSON parse: passed; TOML parse: **1 file passed**.
- Rust delimiter guard: **11 source files passed**. This is only a structural check, not Rust compilation.
- ZIP integrity and SHA-256: verified for the final source archive.

## Build limitations

- `npm install --ignore-scripts --no-audit --no-fund` timed out in this environment. Therefore the project-local React/Tauri/Vite dependencies were not installed here and no `package-lock.json` was generated or fabricated.
- A full `npm run build` / complete application `tsc -b && vite build` could not be completed here because the React, Tauri and Vite modules are unavailable in this environment. A `tsc -b` attempt reported those missing modules; the specific `event.created` type mismatch was removed by the explicit validation helper, but the complete build must be confirmed on the Windows environment with its installed dependencies.
- Cargo/Rust compilation and unit tests, PyInstaller on this exact build, NSIS/installer generation, clean installation, upgrade preservation, and live model/GPU tests were not run here.
- No EXE/MSI was generated.

## User data and compatibility

This change only validates a worker event count before formatting a localized UI message. It does not modify user settings, chat history, model files, datasets, checkpoints, or existing worker event payloads. Invalid or missing `created` values display a safe count of zero rather than breaking TypeScript compilation or message rendering.
