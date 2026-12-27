# Contributing to ASKOZERO AI Hub

1. Open an issue before large architectural changes.
2. Keep provider/network adapters separate from UI components.
3. Never commit model weights, API keys, personal logs, generated datasets, `node_modules`, `.venv`, or build output.
4. Add regression tests for every bug fix.
5. Run `python -m unittest discover -s tests -v`, `npm run build`, and `cargo test --manifest-path src-tauri/Cargo.toml`.
6. For Windows packaging, run `BUILD_RELEASE.bat` on Windows x64.

Keep diagnostics actionable and avoid reporting guessed hardware capabilities as facts.
