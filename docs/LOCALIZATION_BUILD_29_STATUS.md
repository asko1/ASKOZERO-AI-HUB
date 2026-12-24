# Localization status — Development Build 29

## Verified source coverage

- 15 application locales: `en`, `zh`, `hi`, `es`, `ar`, `fr`, `bn`, `pt`, `id`, `ur`, `ru`, `de`, `ja`, `pcm`, `arz`.
- Main UI catalog: 816 keys per locale; 0 unused UI keys.
- Domain catalog: 92 keys; application shell: 113; sidebar: 7.
- Backend error catalog: 15 stable codes × 15 locales.
- Model Manager: 19 keys × 15 locales; Process Journal: 47 keys × 15 locales; worker messages: 37 keys × 15 locales.
- Assistant prompt, tone, synthesis and custom-prompt preservation contracts remain covered.
- JSX literal-copy audit: no unlocalized visible literal UI copy in the scanned TSX/JSX files.

## Build 29 changes

- System monitoring failures now use `getBackendErrorMessage` before entering CPU/GPU/RAM tooltips, accessibility labels and the monitoring error indicator. Raw Rust exception text is no longer surfaced in this UI path.
- Added `rate_limited` as a separate stable category. HTTP 429, rate-limit and quota messages no longer map to memory/resource exhaustion. The new category is translated for all 15 locales.
- Aligned missing Python component/package classification across TypeScript, Rust and Python worker, including the Russian message «Отсутствует необходимый компонент или пакет Python».
- Extended the backend contract audit to compare the complete stable error-code set across the TypeScript union, Rust mapping and Python worker allow-list.
- Updated regression tests and the generated localization inventory.

## Checks executed

| Check | Result |
|---|---:|
| Main Python suite (`python -m pytest -q tests/`) | **220 passed; 30 subtests passed** |
| Python worker focused suite | **37 passed; 15 subtests passed** |
| Node contract/localization suites | **9/9 passed** |
| Cross-runtime backend contract audit | **PASS — 37 worker keys and 15 error codes synchronized across TypeScript, Rust and Python** |
| Strict localization audit | **PASS — 15 locales; 816 UI keys/locale; 15 backend error codes/locale; 0 unused UI keys** |
| Rust delimiter validation | **PASS — 11 Rust source files** |

## Remaining release gates

- Cargo/Rust compilation and Rust unit tests were not run because `cargo` and `rustc` are unavailable in this environment. Delimiter validation is not compilation.
- Full Vite production build/typecheck, Windows Tauri linking, Windows worker execution, installer/upgrade and actual device tests remain unverified.
- RTL visual acceptance for Arabic, Urdu and Egyptian Arabic remains pending on Windows at real DPI/scaling settings.
- Native-speaker review of every translated string has not been completed.
- 718 Rust/Python source-literal candidates remain in the inventory. They include internal matching strings, technical diagnostics, legacy defaults and third-party output as well as potential app-authored messages; they are not 718 confirmed untranslated UI strings. Semantic classification remains ongoing.
- The broad legacy `compat/v0_4/tests` collection still requires its legacy import path and is not included in the passing current `tests/` suite.

No user profiles, settings, model paths, chats, datasets, checkpoints, runtime adapters or user files were modified.
