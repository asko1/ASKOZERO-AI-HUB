# Development Build 107 — engineering status

## Scope

Build 107 is a source-maintenance update based on Build 106. It fixes a mismatch between the intended documentation-hygiene policy and two stale assertions in the Python test suite / executable hygiene audit. It also preserves the user-requested Media Studio maximum image count of 20 as a source-level contract.

## Changes

- Archived the original `BUILD99_UPDATE_INSTRUCTIONS.txt` and `BUILD101_UPDATE_INSTRUCTIONS.txt` from the preceding source package under `docs/archive/`.
- Expanded `tools/migrate_legacy_build_docs.ps1` to archive historical root-level build update guides matching `BUILD<number>[_R<number>]_UPDATE_INSTRUCTIONS.txt`, with Build 107 explicitly excluded as the current guide. Build 98, Build 99 and Build 101 remain explicit baseline checks.
- Migration behavior is conservative: absent canonical archive file -> move; byte-identical copy -> remove duplicate only; differing content -> preserve as a uniquely named `.legacy-<SHA256-prefix>` archive file. It does not recurse and does not touch arbitrary root files or user data.
- Updated `tests/test_build84_file_hygiene.py` and `tools/audit_project_hygiene.py` to expect archived historical instructions and reject their return to the project root.
- Updated `tests/test_build99_legacy_doc_migration.py` to cover all three known guides and verify migration still runs before pytest in both build scripts.
- Kept the Media Studio UI image count at 1–20 and added a Node regression assertion for the max field and clamp.

## Compatibility and data safety

No Tauri commands, Rust structures, Worker IPC envelopes, persisted settings schemas, model paths or user-data directories are changed. No models, datasets, LoRA adapters, checkpoints, workflows, workspaces, credentials, chat history or generated media are migrated, deleted or rewritten.

## Verification boundary

The full Python suite and source/Node audits are run in the preparation environment and recorded in `docs/BUILD_107_VERIFICATION.md`. PowerShell 5.1 execution, the actual in-place migration on the target Windows project, Cargo/MSVC/Tauri packaging and real Media Studio image generation remain target-PC checks.
