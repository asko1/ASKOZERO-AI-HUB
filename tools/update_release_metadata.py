#!/usr/bin/env python3
"""Generate every user-facing release description from release_manifest.json."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "release_manifest.json"


def load_manifest() -> dict:
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    required = ("product_name", "version", "channel", "development_build", "release_title", "release_summary", "installer_filename", "highlights")
    missing = [key for key in required if key not in data]
    if missing:
        raise ValueError("release_manifest.json is missing: " + ", ".join(missing))
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(data["version"])):
        raise ValueError("release_manifest.json version must use semver X.Y.Z")
    if not str(data["installer_filename"]).lower().endswith(".exe") or any(ch in str(data["installer_filename"]) for ch in "\\/:"):
        raise ValueError("installer_filename must be a plain .exe file name")
    if not isinstance(data["highlights"], list) or not data["highlights"]:
        raise ValueError("highlights must be a non-empty array")
    return data


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8", newline="\n")


def update_json(path: Path, mutate) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    mutate(data)
    write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def release_intro(m: dict) -> str:
    return "\n".join([
        "<!-- ASKOZERO_RELEASE_METADATA:START -->",
        f"> **{m['channel']} source build.** {m['release_summary']}",
        f"> Release identity: **{m['release_title']}**. Standard distribution is one verified NSIS Setup executable: `{m['installer_filename']}`.",
        "<!-- ASKOZERO_RELEASE_METADATA:END -->",
    ])


def changelog_entry(m: dict) -> str:
    lines = [f"## Development Build {m['development_build']} — {m.get('changelog_heading', 'single verified Windows installer and deterministic Worker packaging')}", ""]
    lines.extend(f"- {item}" for item in m["highlights"])
    lines += [
        "- The release builder silently installs the produced NSIS package into an isolated temporary directory and runs the frozen Worker from that installed location before publishing the installer.",
        "- The release output is a single canonical Setup executable plus its SHA-256 file. Portable ZIP, duplicate standalone app EXE and diagnostic launchers are not published or bundled.",
        "- Source, models, user datasets, LoRA/checkpoints, chat history and the separate user-selected data root are not removed or modified by release cleanup.",
        "- Windows MSVC/NSIS installer execution and target-PC runtime acceptance are verified by the Windows release pipeline, not by source-only checks.",
        "",
    ]
    return "\n".join(lines)


def generated_files(m: dict) -> dict[Path, str]:
    version = str(m["version"])
    build = str(m["development_build"])
    title = str(m["release_title"])
    highlights = "\n".join(f"- {line}" for line in m["highlights"])

    package = ROOT / "package.json"
    cargo = ROOT / "src-tauri" / "Cargo.toml"
    tauri = ROOT / "src-tauri" / "tauri.conf.json"
    app = ROOT / "src" / "App.tsx"
    readme = ROOT / "README.md"
    changelog = ROOT / "CHANGELOG_0.9.9_PRE_RELEASE.md"

    package_data = json.loads(package.read_text(encoding="utf-8"))
    package_data["version"] = version

    cargo_text = cargo.read_text(encoding="utf-8")
    package_header, separator, remainder = cargo_text.partition("[package]")
    if not separator:
        raise ValueError("src-tauri/Cargo.toml has no [package] section")
    header, sep, body = remainder.partition("\n[")
    if not sep:
        body = ""
        rest = ""
    else:
        rest = "\n[" + body
        body = ""
    header, count = re.subn(r'(?m)^version\s*=\s*"[^"]+"', f'version = "{version}"', header, count=1)
    if count != 1:
        raise ValueError("Could not update package version in src-tauri/Cargo.toml")
    cargo_new = package_header + "[package]" + header + rest

    tauri_data = json.loads(tauri.read_text(encoding="utf-8"))
    tauri_data["version"] = version
    tauri_data.setdefault("bundle", {})["shortDescription"] = m.get("bundle_short_description", "ASKOZERO AI Hub — chat, media generation and model training tools")
    tauri_data["bundle"]["longDescription"] = m.get("bundle_long_description", "Model-neutral Windows AI workspace with chat, local runtimes, media workflows and training utilities.")

    build_info = (
        "/** Generated from release_manifest.json by tools/update_release_metadata.py. Do not edit by hand. */\n"
        f'export const APP_VERSION = "{version}";\n'
        f'export const APP_CHANNEL = "{m["channel"]}";\n'
        f'export const APP_DEVELOPMENT_BUILD = "{build}";\n'
    )

    app_text = app.read_text(encoding="utf-8")
    app_text = app_text.replace('import { APP_DEVELOPMENT_BUILD } from "./build_info";', 'import { APP_DEVELOPMENT_BUILD, APP_VERSION } from "./build_info";')
    app_text, n1 = re.subn(r'<span>0\.9\.9</span>', '<span>{APP_VERSION}</span>', app_text, count=1)
    if n1 == 0 and '<span>{APP_VERSION}</span>' not in app_text:
        raise ValueError("Could not find the sidebar application version label")
    app_text, n2 = re.subn(r'(<div className="about-meta-row"><span>\{locale\.version\}</span><strong>)0\.9\.9(</strong>)', r'\g<1>{APP_VERSION}\g<2>', app_text, count=1)
    if n2 == 0 and '<span>{locale.version}</span><strong>{APP_VERSION}</strong>' not in app_text:
        raise ValueError("Could not find the About application version label")
    app_text, n3 = re.subn(r'ASKOZERO AI Hub <strong>(?:v)?0\.9\.9</strong>', 'ASKOZERO AI Hub <strong>{APP_VERSION}</strong>', app_text, count=1)
    if n3 == 0 and 'ASKOZERO AI Hub <strong>{APP_VERSION}</strong>' not in app_text:
        raise ValueError("Could not find the status-bar application version label")

    readme_text = readme.read_text(encoding="utf-8-sig")
    lines = readme_text.splitlines()
    if not lines:
        raise ValueError("README.md is empty")
    lines[0] = f"# {title}"
    readme_text = "\n".join(lines) + "\n"
    intro = release_intro(m)
    if "<!-- ASKOZERO_RELEASE_METADATA:START -->" in readme_text:
        readme_text = re.sub(
            r"<!-- ASKOZERO_RELEASE_METADATA:START -->.*?<!-- ASKOZERO_RELEASE_METADATA:END -->",
            intro,
            readme_text,
            count=1,
            flags=re.S,
        )
    else:
        readme_lines = readme_text.splitlines()
        insert_at = 1
        while insert_at < len(readme_lines) and not readme_lines[insert_at].strip():
            insert_at += 1
        readme_lines[insert_at:insert_at] = ["", *intro.splitlines()]
        readme_text = "\n".join(readme_lines) + "\n"
    # Remove the legacy hand-maintained release blurb immediately after the generated block.
    readme_text = re.sub(r"(?m)^> \*\*Development source build for Windows x64\.\*\*.*(?:\n)?", "", readme_text, count=1)
    readme_text = readme_text.replace("ASKOZERO_Setup.exe", str(m["installer_filename"]))
    readme_text = readme_text.replace("ASKOZERO_AI_Hub_0.9.9_Setup.exe", str(m["installer_filename"]))
    readme_text = readme_text.replace("ASKOZEROAIHub_Setup.exe", str(m["installer_filename"]))
    # Keep the one compact current-build summary in sync, regardless of the
    # previous development build heading. Historical details live in the changelog.
    readme_text = re.sub(
        r"(?ms)^## (?:Development )?Build \d+ R\d+\n.*?(?=^## Build on Windows \(maintainers only\)\n)",
        f"## Development Build {build}\n\n{highlights}\n\n",
        readme_text,
        count=1,
    )
    readme_text = re.sub(r"BUILD\d+(?:_R\d+)?_UPDATE_INSTRUCTIONS\.txt", "docs/development/BUILD_AND_RELEASE.md", readme_text)
    readme_text = re.sub(r"(?m)^- Microsoft Edge WebView2 Runtime\.$", "- Microsoft Edge WebView2 Runtime. Setup includes a small bootstrapper and installs or repairs the runtime automatically only when needed; internet access is required only for that repair.", readme_text)

    changelog_text = changelog.read_text(encoding="utf-8-sig")
    entry = changelog_entry(m)
    heading = entry.splitlines()[0]
    if heading not in changelog_text:
        changelog_text = changelog_text.lstrip("\ufeff\n")
        first_heading = changelog_text.find("## ")
        if first_heading >= 0:
            changelog_text = changelog_text[:first_heading] + entry + "\n" + changelog_text[first_heading:]
        else:
            changelog_text = entry + "\n" + changelog_text
    changelog_text = re.sub(r"(?m)^# ASKOZERO AI Hub .*?$", f"# {title}", changelog_text, count=1)

    release_body = "\n".join([
        f"# {title}",
        "",
        str(m["release_summary"]),
        "",
        "## Included changes",
        highlights,
        "",
        f"## Download",
        f"- `{m['installer_filename']}` — single Windows x64 NSIS installer.",
        "- `SHA256SUMS.txt` — SHA-256 checksum for the installer.",
        "",
        "The installer is published only after the release pipeline silently installs it into a temporary directory and validates the installed Worker, bundled CPython runtime, built-in training engine, compute backend registry, adapter utility and branded icon.",
        "",
        "Rust, Cargo, Node.js, MSVC and NSIS are build-time tools. The app-local Python runtime for the built-in trainer is included. ML packages are prepared automatically in the selected data workspace on first compatibility check; no system Python or sibling training_env is required. User-selected models, datasets and application data are not bundled into this installer.",
    ])
    overview = "\n".join([
        f"# Release overview — {title}",
        "",
        f"- Product version: `{version}`",
        f"- Channel: `{m['channel']}`",
        f"- Development build: `{build}`",
        f"- Installer artifact: `{m['installer_filename']}`",
        "- Portable package: not produced.",
        "- Downloadable app EXE duplicate: not produced.",
        "- Installer validation: NSIS post-install resource gate plus a separate isolated silent-install smoke test.",
        "",
        "## Release highlights",
        highlights,
    ])
    build_windows = "\n".join([
        f"# Windows build and installation — {title}",
        "",
        "## For end users",
        f"Download and run only `{m['installer_filename']}`. Choose the program installation directory in Setup, then launch ASKOZERO from the installed shortcut. On first launch, explicitly select the separate user-data folder. Rust, Cargo, Node.js, Python, MSVC and NSIS are not required on an end-user PC.",
        "",
        "## For developers",
        "- Supported host: Windows 10/11 x64.",
        "- Build tools: Node.js 22.12+, Rust stable/MSVC x64, Visual Studio C++ Build Tools, a normal Python 3.11–3.13 build interpreter, and NSIS 3.x. The Release script stages the separate app-local Python runtime automatically; a sibling training_env is not needed.",
        "- `BUILD_TEST.bat` is a developer-only validation command; it is not part of the end-user installer.",
        "- `BUILD_RELEASE.bat` builds the frozen Worker and frontend, runs validation, creates one NSIS Setup, silently installs that exact Setup into an isolated temporary folder, and verifies the installed Worker protocol before publishing.",
        "- Release output: `release\\windows-x64\\" + str(m["installer_filename"]) + "` and `release\\windows-x64\\SHA256SUMS.txt` only.",
        "- The release build is blocked if the Worker, app-local CPython 3.13.17 runtime, built-in training engine, compute backend registry, adapter utility or branded icon is missing from the installed package.",
        "- After the Setup smoke test passes, generated Rust, frontend and PyInstaller intermediates are cleaned. Source, `node_modules` and user data are kept. Native training uses an app-managed runtime under the selected data workspace; a sibling `training_env` is not required.",
        "",
        "`index.html`, `BUILD_TEST.bat`, `BUILD_RELEASE.bat` and other developer files remain source-only. START_ASKOZERO_WITH_DIAGNOSTICS.bat/.ps1 are developer-only startup-recovery tools; they are not included in the installer because they are useful when the application window cannot open. A Portable ZIP and a separate downloadable app EXE are not produced.",
        "",
        "## Verification boundary",
        "A source-only check is not proof of a Windows installer. Release status is confirmed only by a successful Windows MSVC/NSIS build and the post-install Worker smoke test.",
    ])
    github_publish = "\n".join([
        f"# GitHub publishing — {title}",
        "",
        "## Update the existing repository",
        "Use the existing local repository in GitHub Desktop. Replace/merge source files from this release but preserve `.git`. Do not create a second repository. Review Changes before committing; never add user data, model weights, credentials, local caches, `.venv`, `node_modules`, `src-tauri/target` or generated Worker bundles.",
        "",
        "## Create the Windows installer on GitHub Actions",
        "1. Commit and push the source update to the existing repository.",
        "2. Open the repository on GitHub and select **Actions**.",
        "3. Choose **ASKOZERO Windows release**, then **Run workflow** and the branch you just pushed.",
        "4. Wait for the Windows x64 build to finish green. The job builds the frozen Worker and app, creates the NSIS Setup, silently installs that exact Setup into a temporary directory, and verifies the installed Worker protocol and required resources.",
        "5. Only after every check passes, the workflow creates a GitHub Pre-Release. Download the single `" + str(m["installer_filename"]) + "` asset from Releases. `SHA256SUMS.txt` is an optional integrity file, not another installer.",
        "",
        "The GitHub runner is the build machine; end users do not need Rust, Cargo, Node.js, Python, MSVC, NSIS, PowerShell or a server. Their installation is fully local after downloading the Setup, except that WebView2 may need an internet repair if absent or outdated.",
        "",
        "## Build artifact",
        "The CI artifact is named `ASKOZERO-Windows-x64-Setup` and contains the one Setup file plus its checksum.",
        "",
        "## What is published",
        "Exactly one user-facing executable: `" + str(m["installer_filename"]) + "`. No Portable ZIP, duplicate standalone app EXE, diagnostic launcher or developer BAT is published.",
        "",
        "## Local Windows build (developers only)",
        "A developer may run `BUILD_TEST.bat` and `BUILD_RELEASE.bat` on a supported Windows x64 build machine. The release is not publishable unless the installed-package smoke test passes.",
        "",
        "## Metadata and release notes",
        "Edit `release_manifest.json` as the single source of version identity, installer filename, summary and highlights. Run `python tools/update_release_metadata.py --write` and then `--check` before committing. README, changelog, About labels and GitHub release description are generated from that manifest.",
        "",
        "## Security before push",
        "Review GitHub Desktop Changes for `.env`, API keys, personal paths, logs, local user data, model weights, training datasets, credentials, `.venv`, `node_modules`, `src-tauri/target` and generated Worker binaries. Keep local-only artifacts out of the repository.",
    ])
    user_install = "\n".join([
        f"# Install ASKOZERO AI Hub {version}",
        "",
        f"1. Download `{m['installer_filename']}` from the ASKOZERO download page.",
        "2. Double-click the Setup file. The installer language is selected from the Windows display language; no separate language selector is shown.",
        "3. Read the short agreement, choose the application folder with Browse, and select Install.",
        "4. Setup installs the application and its local Runtime Worker, checks the required files, and creates the Start menu/desktop shortcuts.",
        "5. Start ASKOZERO. On first launch, choose a separate folder for ASKOZERO data. Do not select the application installation folder or a folder inside it.",
        "6. Models, datasets, trained adapters/checkpoints and generated files stay in the data folder you choose. Uninstall removes program files only and does not delete that folder.",
        "",
        "Rust, Cargo, Rustup, Node.js, Python, Visual Studio, NSIS and command-line steps are not required on an end-user PC. The installer is built and validated by the Windows GitHub Actions workflow. If WebView2 is missing or outdated, Setup silently repairs it using the embedded Microsoft bootstrapper; that uncommon repair path requires internet access.",
        "",
        "If Setup reports an AZI-SETUP error code, save `%TEMP%\\ASKOZERO-Setup-Error.log` and include it when reporting the issue. Do not send model files, credentials or private data with diagnostics.",
    ])


    return {
        package: json.dumps(package_data, ensure_ascii=False, indent=2) + "\n",
        cargo: cargo_new,
        tauri: json.dumps(tauri_data, ensure_ascii=False, indent=2) + "\n",
        ROOT / "src" / "build_info.ts": build_info,
        app: app_text,
        readme: readme_text,
        changelog: changelog_text,
        ROOT / "GITHUB_RELEASE_BODY.md": release_body,
        ROOT / "docs" / "RELEASE_OVERVIEW.md": overview,
        ROOT / "docs" / "BUILD_WINDOWS.md": build_windows,
        ROOT / "docs" / "GITHUB_PUBLISH.md": github_publish,
        ROOT / "docs" / "USER_INSTALLATION.md": user_install,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="write generated metadata to project files")
    group.add_argument("--check", action="store_true", help="check generated metadata is synchronized")
    args = parser.parse_args()
    try:
        manifest = load_manifest()
        outputs = generated_files(manifest)
        mismatches = [path.relative_to(ROOT).as_posix() for path, content in outputs.items() if not path.is_file() or path.read_text(encoding="utf-8-sig") != (content.rstrip() + "\n")]
        if args.check:
            if mismatches:
                print("Release metadata is out of sync: " + ", ".join(mismatches), file=sys.stderr)
                return 1
            print(f"Release metadata synchronized: {manifest['release_title']}")
            return 0
        for path, content in outputs.items():
            write_text(path, content)
        print(f"Release metadata generated from release_manifest.json: {manifest['release_title']}")
        return 0
    except Exception as exc:
        print(f"Release metadata generator failed: {exc}", file=sys.stderr)
        return 1



def finalize_project_docs() -> None:
    """Apply maintainer-only documentation hygiene after manifest generation."""
    root = Path(__file__).resolve().parents[1]
    for obsolete in root.glob("*_UPDATE_INSTRUCTIONS.txt"):
        obsolete.unlink(missing_ok=True)
    developer_guide = root / "docs" / "development" / "BUILD_AND_RELEASE.md"
    developer_guide.parent.mkdir(parents=True, exist_ok=True)
    if not developer_guide.exists():
        developer_guide.write_text(
            "# Build and Release (developer reference)\n\n"
            "This guide is for maintainers. End users receive only the finished Setup EXE.\n\n"
            "- Double-click `BUILD_TEST.bat` to run developer checks.\n"
            "- Double-click `BUILD_RELEASE.bat` to build and validate the Windows x64 Setup.\n"
            "- The release builder stages the Worker and app-local Python runtime and silently verifies the exact installed Setup.\n",
            encoding="utf-8",
        )
    current_runtime_note = (
        "The built-in text-model trainer uses the private Python runtime bundled with ASKOZERO. "
        "Pinned ML packages are prepared automatically under the selected data workspace on first compatibility check; "
        "no system Python or separate training environment is required. The exact model architectures and methods "
        "available are confirmed by the in-app compatibility check."
    )
    for relative in ("README.md", "docs/BUILD_WIN.md", "docs/GITHUB_PUBLISH.md"):
        target = root / relative
        if not target.is_file():
            continue
        content = target.read_text(encoding="utf-8-sig")
        content = re.sub(r"BUILD\d+(?:_R\d+)?_UPDATE_INSTRUCTIONS\.txt", "docs/development/BUILD_AND_RELEASE.md", content)
        content = "\n".join(current_runtime_note if "training_env" in line else line for line in content.splitlines()) + "\n"
        content = content.replace("Native LoRA Trainer", "built-in training engine")
        content = content.replace("Native Qwen2 LoRA packages", "built-in training packages")
        content = content.replace("Native LoRA workflow", "built-in training workflow")
        target.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    status = main()
    if status == 0 and "--write" in sys.argv:
        finalize_project_docs()
    raise SystemExit(status)
