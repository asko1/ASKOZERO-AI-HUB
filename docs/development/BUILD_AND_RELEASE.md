# Build and Release (developer reference)

This folder is for maintainers. It is not required by an end user who receives the finished `ASKOZEROAIHub_Setup.exe`.

- Double-click `BUILD_TEST.bat` to run the developer validation suite.
- Double-click `BUILD_RELEASE.bat` to create the Windows x64 NSIS Setup. It stages the Worker and a private Python 3.13.17 runtime, runs checks, builds the installer, silently installs that exact installer into a temporary folder, and verifies its Worker and runtime resources.
- The finished installer and its checksum are written to `release/windows-x64/`.
- Do not copy `.venv`, `node_modules`, `src-tauri/target`, `python/build-dist`, generated Worker bundles, models or user data into a user-facing package.
- A normal user needs only the finished Setup file. Rust, Cargo, Python, Node.js, MSVC, NSIS and Git tools are development dependencies, not installation prerequisites.
