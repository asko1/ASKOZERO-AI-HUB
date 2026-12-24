# ADR-0107 — Safe Cargo.lock reconciliation during source updates

## Status
Accepted for Development Build 104 R1.

## Context
Build 104 adds `raw-window-handle = 0.6.2` to `src-tauri/Cargo.toml` for native Windows HWND icon handling. An in-place source update preserves the user's previous `src-tauri/Cargo.lock`. The old lock therefore may no longer match the new manifest. Release used `cargo metadata --locked`, correctly refusing to modify it, while the existing dependency-lock generator only regenerated Cargo.lock when the file was missing or `-Force` was supplied. This left an in-place update with no supported repair path.

## Decision
Use one shared `tools/ensure_cargo_lock.ps1` helper from Build Test, Build Release, and `generate_build_locks.ps1`.

1. Validate an existing lock with `cargo metadata --locked`; if valid, preserve it byte-for-byte.
2. If missing or stale, keep a temporary backup of the existing lock.
3. Attempt `cargo metadata --offline` without `--locked` to reconcile the manifest from the local cache.
4. If offline resolution fails, restore the original lock and retry without `--offline`, allowing Cargo to access configured registries.
5. Require a final `cargo metadata --locked` success before returning to build scripts.
6. Restore the original lock (or remove a newly created one) on any failed resolution or final validation.

Compilation and packaging commands remain locked. The helper does not delete the lock, pin arbitrary new versions itself, or bypass final validation.

## Consequences

- In-place source updates can safely add/remove Rust dependencies without requiring users to manually delete Cargo.lock.
- Cached builds can repair the lock without network access.
- A stale lock is not silently accepted: it is updated, then validated under the same frozen policy used by later build steps.
- Target-PC PowerShell 5.1, Cargo registry/cache and Windows build behavior must be validated by `BUILD_TEST.bat` / `BUILD_RELEASE.bat`.
