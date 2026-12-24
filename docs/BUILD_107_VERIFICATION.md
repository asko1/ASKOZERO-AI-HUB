# Development Build 107 — verification report

## Scope

Verification covers the Build 106 full-suite failure, historical-guide migration policy, Media Studio image count, and source contracts retained from Build 106.

## Automated checks — final source tree

- Full Python suite: `python -m pytest -q -p no:cacheprovider tests` — **563 passed, 38 subtests passed, 0 failed** (97.00 seconds, Python 3.13.5 / pytest 9.0.2 in the preparation environment).
- Focused documentation tests: `tests/test_build84_file_hygiene.py` and `tests/test_build99_legacy_doc_migration.py` — **9 passed**.
- `python tools/audit_localization.py --strict-ui` — passed: 15 locales, 986 migrated UI keys, 17 backend error codes, 41 Worker message keys, no unused UI keys, and no unlocalized visible JSX strings.
- `python tools/audit_project_hygiene.py` — passed: 105 unique verification reports, 4 migrated Python runtime modules and 10 Tauri resources present; historical root update guides are archived and only the Build 107 guide remains at project root.
- `python tools/audit_worker_protocol.py` — passed: `asko.zero.worker` v1, 17 error codes, 5 lifecycle states and direct Worker entry-point correlation.
- `node tools/run_node_contract_tests.cjs` — **all 22 Node.js contract suites passed**, including Media Studio image count 1–20 and the retained Build 106 taskbar identity contract.
- TypeScript syntax transpilation — passed for `src/App.tsx`, `src/ui_localization.ts`, `src/build_info.ts` and `src/compute_backends.ts` (TypeScript 5.8.3).
- `python -m compileall -q python` — passed.

## Root cause and correction

Two old Python assertions and the executable project hygiene audit required `BUILD99_UPDATE_INSTRUCTIONS.txt` and `BUILD101_UPDATE_INSTRUCTIONS.txt` in the project root even though the current packaging policy removes historical guides from that root. The full test gate therefore failed on documentation placement, not application code. Build 107 stores the original guides in `docs/archive`, updates tests/audit to enforce the archive policy, and expands the preflight to archive stale root-level build guides while excluding the current Build 107 guide. If a canonical archived copy differs, the old copy is preserved with a SHA-256-derived `.legacy-...` filename rather than overwritten.

The Media Studio image-count control remains 1–20, with a specific Node regression assertion against the previous 8-image clamp.

## Target-PC checks still required

The preparation environment is Linux and does not contain PowerShell 5.1, Rust/Cargo, MSVC or the Windows Tauri toolchain. It therefore cannot validate execution of the PowerShell migration helper, Windows compilation/installer packaging, Explorer taskbar behavior, or physical GPU image generation. Those remain acceptance checks for `BUILD_TEST.bat` and `BUILD_RELEASE.bat` on the target Windows PC.

Passing source tests do not certify the actual Windows build or hardware behavior.
