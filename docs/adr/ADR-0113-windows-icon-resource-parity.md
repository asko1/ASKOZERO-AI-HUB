# ADR-0113 — Windows icon resource path parity (corrected)

- Status: Corrected for Development Build 115 R8
- Date: 2026-12-27

## Context

The previous revision incorrectly assumed that Tauri's Windows NSIS bundle adds an extra `resources\` directory below the install folder. Inspection of the Tauri 2 NSIS template shows that each configured `bundle.resources` target is created and written relative to `$INSTDIR` directly. Tauri's Windows `resource_dir()` resolves to the directory containing the main executable. Therefore, a target `icons/ASKOZERO.ico` is installed as `<exe_dir>\icons\ASKOZERO.ico`, not `<exe_dir>\resources\icons\ASKOZERO.ico`.

The same rule applies to the frozen Worker and embedded training runtime: `python-runtime/az_worker/` and `training-runtime/python/` are direct children of the install directory. The old extra `resources\` prefix caused the R7 NSIS post-install Worker check to fail with AZI-SETUP-1201 even though Tauri had packaged its resource targets at the configured locations.

## Decision

1. Keep Tauri resource targets `python-runtime/az_worker/`, `training-runtime/`, `python/lora_adapter_tools.py`, and `icons/ASKOZERO.ico`.
2. In NSIS hooks and post-install smoke checks, resolve these paths directly from `$INSTDIR`.
3. In Windows runtime code, resolve the icon directly from `resource_dir()/icons/ASKOZERO.ico`; on Windows `resource_dir()` is the executable directory.
4. Keep compatibility fallbacks for older manually staged layouts only where needed; new Setup packages must use the direct layout.
5. Build verification must check resource-root parity across `tauri.conf.json`, NSIS, Rust, Python and the installed Setup smoke test.

## Consequences

- The Worker, Python runtime, LoRA adapter utility and branded ICO are checked at the locations where Tauri NSIS actually installs them.
- The previous AZI-SETUP-1201 false negative is removed without weakening file-presence checks.
- The shortcut and application taskbar icon point to the same installed ICO.
- The smoke test now validates the exact installed layout instead of a guessed subdirectory.

## Verification boundary

The path contract is verified statically and by source tests. A real Windows NSIS silent-install test is still required to confirm the new Setup and launch the installed Worker end-to-end.
