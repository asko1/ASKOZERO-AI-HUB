# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 61 verification

## Scope

Build 61 is based on the user-tested Build 60 source baseline. It migrates the active compatibility runtime, improves Chat code presentation and process diagnostics, removes a duplicate Model Hub selector, and extends the model-configuration recommendation draft. It is a source archive, not a prebuilt Windows binary.

## Source-level checks executed

| Check | Result |
|---|---:|
| Main Python tests | **330 passed; 38 subtests passed** |
| Node.js contract suites | **9/9 passed** |
| UI locale quality | **15 locales × 816 UI keys; no unused keys** |
| Strict localization audit | **Passed** |
| Backend localization parity | **37 worker-message keys + 16 stable error codes across 15 locales** |
| JSX visible-copy audit | **Passed; no unlocalized literal UI copy in scanned TSX/JSX** |
| Python compileall | **Passed** |
| Project hygiene audit | **Passed; 50 unique historical reports, 2 migrated runtime modules, 7 Tauri resources** |
| CSS syntax parse | **Passed; 0 parse errors** |
| TypeScript/TSX syntax transpilation | **14 files; 0 syntax diagnostics** |
| Rust delimiter/structural scan | **11 files passed; structural scan only** |

## Functional changes covered by source contracts

- The continuous resource monitor remains removed; one-shot hardware inventory and explicit model assessment remain.
- The legacy image-generation and training helpers are now imported from `python/image_runtime.py` and `python/training_runtime.py`; `compat/` and dynamic `SourceFileLoader` loading are removed from the runtime.
- The process diagnostics launcher reads the existing `processes.jsonl` journal and does not add a resource polling worker or a second journal.
- Chat fenced code blocks render in separate copyable code surfaces. The current surface uses a monospace code view and copy control; syntax highlighting is not included in this increment.
- Model Hub retains its per-profile selector, while the duplicate global quick selector and refresh action are hidden on that page only. The global selector remains on other sections.
- The About-page language notice and its unused localization field are removed.
- Model Intelligence creates a heuristic starting profile draft for supported local llama.cpp models. New CPU/batch fields default to `0`, meaning that llama.cpp chooses its own value. Runtime flags are passed only when advertised by the selected server's `--help`. Applying recommendations edits a draft; saving remains a separate explicit action.
- GGUF `general.file_type` is used as a model quantization metadata source when available. No model weights are altered.

## Not verified in this environment

- Full semantic TypeScript project typecheck and Vite production build: project `node_modules` are not installed. Syntax transpilation is not a substitute for semantic typechecking.
- Cargo/Rust compilation, Rust unit tests and Tauri linking: Cargo/Rust toolchain is unavailable here.
- Windows PowerShell 5.1 execution, PyInstaller worker bundling, NSIS packaging, installer/upgrade/uninstall, WebView2 startup, and execution of the optional diagnostics console.
- Actual Windows startup, screen-by-screen visual consistency, responsive behavior at all target sizes, RTL visual acceptance, physical GPU/VRAM data, local model launch/generation after Build 61, and all image/training/voice/media workflows on the user's hardware.

Build 60 remains the user's last confirmed working Windows baseline. Run `BUILD_TEST.bat` on Windows and stop on any failure; run `BUILD_RELEASE.bat` only after all checks pass and the development app remains usable.
