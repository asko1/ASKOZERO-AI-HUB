# Contributing to ASKOZERO AI Hub

Thank you for taking an interest in ASKOZERO. Contributions should preserve the project's provider-neutral design, clear capability boundaries, user-data safety, and testable behavior.

## Before making a change

1. For a large architectural change, open an issue first and describe the problem, proposed design, compatibility impact, and alternatives.
2. For a bug fix, include a minimal reproduction and identify the affected runtime or workflow.
3. Keep provider/network adapters separate from UI components. Prefer extending an existing adapter over adding a parallel subsystem.
4. Do not claim compatibility because a model, executable, GPU vendor, or backend name appears in a catalogue. Use evidence from the selected engine and report unknown capabilities as unknown.

## Data and repository hygiene

Never commit:

- Model weights, checkpoints, LoRA adapters, tokenizers, or other downloaded model assets.
- API keys, access tokens, passwords, private endpoints, certificates, or local credential files.
- Personal logs, chat histories, generated media, generated datasets, or user workspaces.
- `node_modules`, `.venv`, Python caches, Rust `target` directories, release outputs, or temporary build artifacts.

Use small synthetic fixtures for tests. Do not add a real user's model, prompt history, endpoint, or diagnostic log as a fixture. Review `git status` and the complete staged diff before committing; `.gitignore` is a safeguard, not a substitute for review.

## Architecture and compatibility rules

- Preserve the TypeScript, Rust, and Python contracts that describe shared provider IDs, backend IDs, and Worker IPC messages.
- Keep provider-specific behavior inside the appropriate adapter or runtime boundary.
- Do not silently substitute an unsupported engine flag or compute backend.
- Keep model discovery read-only and bounded. Discovery must not be described as proof of model compatibility or successful generation.
- Keep model/resource estimates separate from measured runtime performance.
- Preserve existing user configuration and data when adding fields or changing migrations. Use backward-compatible defaults where appropriate.
- Keep UI text localized through the existing localization system. Do not add untranslated user-facing strings to components or backend messages.
- Treat remote endpoints and workflow servers as user-selected services. Make network actions and data sharing clear to the user.

## Required validation

For normal development on Windows x64, the primary project check is:

```powershell
.\BUILD_TEST.bat
```

This script prepares the required development environment and runs the project's Python, localization, hygiene, Worker protocol, Node.js, frontend, Rust, and Windows-target checks before starting the Tauri development app. Follow the script output and do not proceed to release packaging if it reports an error.

The underlying Python suite is **pytest**, not `unittest`. To run it directly in an already prepared environment:

```powershell
python -m pytest -q -p no:cacheprovider tests
```

Useful focused checks include:

```powershell
python tools/audit_localization.py --strict-ui
python tools/audit_project_hygiene.py
python tools/audit_worker_protocol.py
node tools/audit_backend_localization.cjs
node tools/run_node_contract_tests.cjs
python -m compileall -q python
npm run build
cargo test --locked --manifest-path src-tauri/Cargo.toml
cargo check --locked --manifest-path src-tauri/Cargo.toml --target x86_64-pc-windows-msvc
```

Run focused checks while iterating, but do not describe them as a full test pass. If a change affects a particular subsystem, add a regression test that fails before the fix and passes after it.

## Windows release packaging

Only prepare a release after the complete test stage succeeds:

```powershell
.\BUILD_RELEASE.bat
```

Run release packaging on Windows x64 with the required Node.js, Python, Rust/MSVC, Windows SDK, WebView2, and NSIS tooling. The release script is responsible for producing the Windows executable, NSIS installer, portable archive, resources, and checksum manifest.

Before publishing, test the actual installer on a clean or representative Windows machine. Verify install, launch, Start Menu/taskbar identity, update behavior, process cancellation, and the workflows affected by the change. A successful source test does not prove that the packaged installer works on every machine.

## Pull requests

A useful pull request includes:

- The problem and user-visible impact.
- The implementation approach and compatibility considerations.
- Regression tests and exact validation commands/results.
- Screenshots or a short recording for visible UI changes, when practical.
- Any known limitations or target-machine checks that remain outstanding.

Keep changes focused. Do not combine unrelated formatting changes or line-ending conversions with functional changes.
