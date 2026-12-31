# GitHub publishing — ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 115 R27

## Update the existing repository
Use the existing local repository in GitHub Desktop. Replace/merge source files from this release but preserve `.git`. Do not create a second repository. Review Changes before committing; never add user data, model weights, credentials, local caches, `.venv`, `node_modules`, `src-tauri/target` or generated Worker bundles.

## Create the Windows installer on GitHub Actions
1. Commit and push the source update to the existing repository.
2. Open the repository on GitHub and select **Actions**.
3. Choose **ASKOZERO Windows release**, then **Run workflow** and the branch you just pushed.
4. Wait for the Windows x64 build to finish green. The job builds the frozen Worker and app, creates the NSIS Setup, silently installs that exact Setup into a temporary directory, and verifies the installed Worker protocol and required resources.
5. Only after every check passes, the workflow creates a GitHub Pre-Release. Download the single `ASKOZEROAIHub_Setup.exe` asset from Releases. `SHA256SUMS.txt` is an optional integrity file, not another installer.

The GitHub runner is the build machine; end users do not need Rust, Cargo, Node.js, Python, MSVC, NSIS, PowerShell or a server. Their installation is fully local after downloading the Setup, except that WebView2 may need an internet repair if absent or outdated.

## Build artifact
The CI artifact is named `ASKOZERO-Windows-x64-Setup` and contains the one Setup file plus its checksum.

## What is published
Exactly one user-facing executable: `ASKOZEROAIHub_Setup.exe`. No Portable ZIP, duplicate standalone app EXE, diagnostic launcher or developer BAT is published.

## Local Windows build (developers only)
A developer may run `BUILD_TEST.bat` and `BUILD_RELEASE.bat` on a supported Windows x64 build machine. The release is not publishable unless the installed-package smoke test passes.

## Metadata and release notes
Edit `release_manifest.json` as the single source of version identity, installer filename, summary and highlights. Run `python tools/update_release_metadata.py --write` and then `--check` before committing. README, changelog, About labels and GitHub release description are generated from that manifest.

## Security before push
Review GitHub Desktop Changes for `.env`, API keys, personal paths, logs, local user data, model weights, training datasets, credentials, `.venv`, `node_modules`, `src-tauri/target` and generated Worker binaries. Keep local-only artifacts out of the repository.
