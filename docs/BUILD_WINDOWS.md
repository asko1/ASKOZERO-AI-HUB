# Windows build and installation — ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R27

## For end users
Download and run only `ASKOZEROAIHub_Setup.exe`. Choose the program installation directory in Setup, then launch ASKOZERO from the installed shortcut. On first launch, explicitly select the separate user-data folder. Rust, Cargo, Node.js, Python, MSVC and NSIS are not required on an end-user PC.

## For developers
- Supported host: Windows 10/11 x64.
- Build tools: Node.js 22.12+, Rust stable/MSVC x64, Visual Studio C++ Build Tools, a normal Python 3.11–3.13 build interpreter, and NSIS 3.x. The Release script stages the separate app-local Python runtime automatically; a sibling training_env is not needed.
- `BUILD_TEST.bat` is a developer-only validation command; it is not part of the end-user installer.
- `BUILD_RELEASE.bat` builds the frozen Worker and frontend, runs validation, creates one NSIS Setup, silently installs that exact Setup into an isolated temporary folder, and verifies the installed Worker protocol before publishing.
- Release output: `release\windows-x64\ASKOZEROAIHub_Setup.exe` and `release\windows-x64\SHA256SUMS.txt` only.
- The release build is blocked if the Worker, app-local CPython 3.13.17 runtime, built-in training engine, compute backend registry, adapter utility or branded icon is missing from the installed package.
- After the Setup smoke test passes, generated Rust, frontend and PyInstaller intermediates are cleaned. Source, `node_modules` and user data are kept. Native training uses an app-managed runtime under the selected data workspace; a sibling `training_env` is not required.

`index.html`, `BUILD_TEST.bat`, `BUILD_RELEASE.bat` and other developer files remain source-only. START_ASKOZERO_WITH_DIAGNOSTICS.bat/.ps1 are developer-only startup-recovery tools; they are not included in the installer because they are useful when the application window cannot open. A Portable ZIP and a separate downloadable app EXE are not produced.

## Verification boundary
A source-only check is not proof of a Windows installer. Release status is confirmed only by a successful Windows MSVC/NSIS build and the post-install Worker smoke test.
