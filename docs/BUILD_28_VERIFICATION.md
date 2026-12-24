# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 28 verification

## Scope

Build 28 is a focused localization and error-contract follow-up based on Build 27. It addresses the requested missing-component/Python-package message and consistency of Russian backend error terminology. It does not claim that all 710 Rust/Python literal candidates are untranslated UI; the inventory contains internal matching strings, technical diagnostics, legacy defaults and third-party output as well as potential user-facing messages.

## Changes

- Reworded Russian `dependency_missing` to: «Не найден необходимый компонент или пакет Python. Установите недостающую зависимость и повторите попытку.»
- Replaced the remaining Russian `endpoint` in the network error with «конечная точка».
- Replaced user-facing Russian `worker`/`engine` phrasing in the process error with «рабочий процесс»/«вычислительный модуль».
- Extended frontend regression tests for the exact Russian dependency message, `ModuleNotFoundError`, `ImportError`, and consistent Russian terminology.
- Added Rust classification tests for missing Python modules/packages. Rust tests were authored but not executed because Cargo/Rustc are unavailable in this environment.
- Updated source package revision metadata. No user configuration, model paths, profiles, chat history or compatibility adapters were changed.

## Checks executed

| Check | Result |
|---|---:|
| Main Python suite (`pytest tests/`) | **220 passed; 29 subtests passed** |
| Python worker focused suite | **37 passed; 14 subtests passed** |
| Node localization/contract suites | **9/9 passed** |
| Strict localization audit | **PASS — 15 locales; 816 UI keys/locale; 14 backend error codes/locale; 0 unused UI keys** |
| Rust delimiter validation | **PASS — 11 Rust source files** |
| ZIP integrity | **PASS — archive test completed without errors** |

## Remaining limitations

- The broad `pytest -q` invocation also collects legacy `compat/v0_4/tests`; collection fails because those tests require the legacy package import path (`model_hub`, `core`) and are not part of the current `tests/` suite. The current suite `pytest tests/` passes.
- Cargo/Rustc compilation and Rust unit tests were not run.
- Full Vite production build, Windows Tauri linking, Windows worker execution and actual device validation were not run here.
- The localization audit proves catalog completeness and checked contracts, not native-speaker quality or visual RTL correctness. Arabic, Urdu and Egyptian Arabic still require visual RTL acceptance on Windows.
- 710 Rust/Python source-literal candidates remain in the review inventory; they are not all untranslated UI strings. They require continued semantic classification to identify any remaining app-authored messages surfaced directly to users.
