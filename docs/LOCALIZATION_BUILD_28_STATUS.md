# Localization status — Development Build 28

## Verified in source

- 15 locale objects are present: `en`, `zh`, `hi`, `es`, `ar`, `fr`, `bn`, `pt`, `id`, `ur`, `ru`, `de`, `ja`, `pcm`, `arz`.
- Main UI catalog: 816 referenced keys per locale; strict audit reports zero unused keys and complete locale rows.
- Domain catalog: 92 keys; application shell: 113; sidebar: 7.
- Backend error catalog: 15 stable error codes × 15 locales (including the new `rate_limited` category).
- Model Manager: 19 keys × 15 locales.
- Process Journal: 47 keys × 15 locales.
- Worker messages: 37 stable keys × 15 locales.
- Assistant prompt, tone, synthesis and custom-prompt preservation contracts are tested.
- JSX literal-copy audit reports no unlocalized literal UI copy in the scanned TSX/JSX files.

## Follow-up corrections after Build 28

- System monitoring failures now pass through the localized backend-error catalog before appearing in CPU/GPU/RAM tooltips or the status indicator.
- Added `rate_limited` across TypeScript, Rust, Python and all 15 locales. HTTP 429/quota errors no longer appear as memory exhaustion.
- The Russian missing-component/Python-package phrase is recognized consistently by TypeScript, Rust and Python worker classifiers.

## Build 28 corrections

Russian backend error wording now consistently uses «конечная точка», «рабочий процесс» and «вычислительный модуль». Missing Python dependencies are presented as an actionable localized message. The frontend recognizes dependency failures from `ModuleNotFoundError`, `ImportError` and related legacy messages through stable error classification.

## Not yet certified

- All 718 current Rust/Python literal candidates have not been individually classified as internal, third-party or user-visible.
- Native-speaker review of every translated string has not been completed.
- RTL visual layout for Arabic, Urdu and Egyptian Arabic has not been accepted on real Windows DPI settings.
- Native Windows dialogs inherit some text from the operating system.
- Third-party engine output, model names, paths, commands, protocol identifiers, user-authored prompts and model-generated answers remain in their original form by design.

The strict audit is a source/catalog contract check, not a guarantee of complete runtime translation or translation quality.
