# ADR-0099 — Treat explicit Media Studio engine and model paths as authoritative

- **Status:** Accepted for Development Build 99
- **Date:** 2026-12-23
- **Area:** Python image runtime / Media Studio

## Context

The image runtime classified every path containing `v1-5-pruned-emaonly` as stale and also rejected paths containing `onedrive`, regardless of whether the target file existed. `resolve_model()` independently excluded the SD 1.5 filename from automatic discovery. In addition, `configure()` discarded unavailable explicit engine/model paths before resolution, so diagnostics could not report the user's selected path and the resolver could silently fall back to another discovered resource.

This prevented a valid SD 1.5 `.safetensors` model from being used by Media Studio even though the same file and `sd-cli.exe` worked when invoked directly.

## Decision

1. A filename or directory-name substring is not a path-validity rule. Validate the actual filesystem object and supported file extension instead.
2. Preserve configured engine/model strings through `configure()`. Resolve and validate them at the point of use so an invalid selection can be diagnosed accurately.
3. An explicit engine file/folder or model file/folder is authoritative. If it is unavailable or invalid, return a missing-component result with the configured path; do not silently substitute another engine or model.
4. Automatic discovery runs only when the corresponding explicit setting is blank. It retains the existing workspace/default search roots, prefers the existing FLUX fallback where present, and includes supported `.safetensors`, `.gguf`, and `.ckpt` files without a filename deny-list.
5. Ignore incomplete download artifacts and sort directory candidates deterministically.
6. Keep UI, Rust orchestration, Worker IPC, storage formats, output roots and generation semantics unchanged. No model files are copied, moved, renamed or migrated.

## Consequences

- Users can select SD 1.5 and other supported model files by absolute path, including paths under cloud-sync directory names when the file is actually available locally.
- A stale explicit path now produces an actionable missing-path diagnostic instead of silently selecting a different model.
- Automatic discovery can now return SD 1.5 files. When multiple models exist and no explicit model is configured, the existing first-match policy remains deterministic; users should select a model explicitly when choice matters.
- This decision does not claim that every model family is supported by every `sd-cli` build. The engine's capabilities remain authoritative.

## Alternatives considered

- **Move or duplicate SD 1.5 into a default folder:** rejected; it mutates user storage, wastes disk space and hides the path-resolution defect.
- **Keep the filename deny-list and special-case the user's model:** rejected; it preserves brittle product behavior.
- **Silently fall back when an explicit path is missing:** rejected; it risks generating with the wrong model/engine and makes diagnostics misleading.

## Verification

Build 99 adds regression tests for explicit SD 1.5 paths, automatic SD 1.5 discovery, cloud-sync directory names, explicit-path precedence, missing-path diagnostics, supported extensions and incomplete downloads. Windows runtime generation remains a target-device acceptance check.

## Rollback

Revert the `python/image_runtime.py` path-resolution changes and the corresponding regression tests. No user-data migration or cleanup is required.
