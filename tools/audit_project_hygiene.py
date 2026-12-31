#!/usr/bin/env python3
"""Verify shipped resources, migrated worker modules, and documentation hygiene."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    errors: list[str] = []
    obsolete_doc_patterns = (
        re.compile(r"^BUILD\d+(?:_R\d+)?_UPDATE_INSTRUCTIONS\.txt$"),
        re.compile(r"^BUILD_\d+.*\.md$"),
        re.compile(r"^BUILD_\d+_LOCALIZATION_AUDIT\.txt$"),
        re.compile(r"^LOCALIZATION_BUILD_\d+_STATUS\.md$"),
        re.compile(r"^CHANGELOG_BUILD\d+(?:_R\d+)?\.md$"),
    )
    for directory in (ROOT, ROOT / "docs", ROOT / "docs" / "archive"):
        if directory.exists():
            for path in directory.iterdir():
                if path.is_file() and any(pattern.fullmatch(path.name) for pattern in obsolete_doc_patterns):
                    errors.append(f"Obsolete per-build documentation remains: {path.relative_to(ROOT)}")
    if (ROOT / "docs" / "archive").exists() and not any((ROOT / "docs" / "archive").iterdir()):
        errors.append("Empty docs/archive directory should be removed")
    if not (ROOT / "docs" / "development" / "QUALITY_REPORT.md").is_file():
        errors.append("The consolidated current quality report is missing")
    if not (ROOT / "docs" / "development" / "BUILD_AND_RELEASE.md").is_file():
        errors.append("The consolidated maintainer build guide is missing")

    tauri_path = ROOT / "src-tauri" / "tauri.conf.json"
    try:
        tauri = json.loads(tauri_path.read_text(encoding="utf-8"))
        resources = tauri.get("bundle", {}).get("resources", {})
        if not isinstance(resources, dict):
            errors.append("Tauri bundle.resources must be a source-to-destination object")
            resources = {}
        else:
            for source in resources:
                # PyInstaller creates this generated directory immediately before
                # Tauri bundling; it is intentionally absent from a clean source checkout.
                if source in {
                    "../python/runtime_bundle/az_worker/",
                    "../python/runtime_bundle/training_runtime/",
                }:
                    continue
                if not (tauri_path.parent / source).resolve().exists():
                    errors.append(f"Tauri resource source does not exist: {source}")
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Cannot inspect Tauri resource map: {exc}")
        resources = {}

    release = (ROOT / "tools" / "build_release.ps1").read_text(encoding="utf-8-sig")

    expected_modules = ("compute_backends.py", "image_runtime.py", "training_runtime.py", "training_environment.py", "native_lora_trainer.py")
    for name in expected_modules:
        if not (ROOT / "python" / name).is_file():
            errors.append(f"Migrated runtime module is missing: python/{name}")
    lora_tool = ROOT / "python" / "lora_adapter_tools.py"
    if not lora_tool.is_file():
        errors.append("LoRA export/merge utility is missing: python/lora_adapter_tools.py")
    duplicate_worker_resources = {
        "../python/az_worker.py", "../python/launch_config_evaluator.py",
        "../python/compute_backends.py", "../python/image_runtime.py",
        "../python/training_runtime.py", "../python/native_lora_trainer.py",
    }
    duplicated = sorted(duplicate_worker_resources.intersection(resources))
    if duplicated:
        errors.append("Tauri bundle duplicates frozen Worker source files: " + ", ".join(duplicated))
    worker_resource_source = "../python/runtime_bundle/az_worker/"
    if worker_resource_source not in resources or resources.get(worker_resource_source) != "python-runtime/az_worker/":
        errors.append("Tauri must map the generated Worker folder explicitly to python-runtime/az_worker/")
    license_file = ROOT / "docs" / "legal" / "SHORT_AGREEMENT.txt"
    if not license_file.is_file():
        errors.append("A short installer agreement is required under docs/legal/SHORT_AGREEMENT.txt")
    else:
        agreement_sentences = [part.strip() for part in license_file.read_text(encoding="utf-8-sig").replace("\n", " ").split(".") if part.strip()]
        if not (5 <= len(agreement_sentences) <= 7):
            errors.append("The installer agreement must contain 5–7 short sentences")
    installer_config = json.loads((ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    nsis_config = installer_config.get("bundle", {}).get("windows", {}).get("nsis", {})
    if nsis_config.get("displayLanguageSelector") is not False:
        errors.append("The NSIS installer must use the Windows locale automatically without an extra language picker")
    if installer_config.get("bundle", {}).get("licenseFile") != "../docs/legal/SHORT_AGREEMENT.txt":
        errors.append("Tauri must show the short agreement page in the installer")

    training_runtime_source = "../python/runtime_bundle/training_runtime/"
    if training_runtime_source not in resources or resources.get(training_runtime_source) != "training-runtime/":
        errors.append("Tauri must bundle the managed Python training runtime under training-runtime/ relative to the install/resource root")
    training_runtime_builder = ROOT / "tools" / "prepare_training_runtime.ps1"
    if not training_runtime_builder.is_file():
        errors.append("Build is missing tools/prepare_training_runtime.ps1 for the managed Python runtime")
    else:
        runtime_builder = training_runtime_builder.read_text(encoding="utf-8-sig")
        for required in (
            "3.13.17-embeddable-amd64.zip", "RuntimeArchiveSha256", "PipWheelSha256",
            "python313._pth", "Lib\\site-packages", "import site", "Expand-Archive",
            "python.exe", "python313.dll", "modifies_registry = $false",
        ):
            if required not in runtime_builder:
                errors.append(f"Training runtime staging script is missing required setting: {required}")
        if "python-3.13.17-amd64.exe" in runtime_builder or "Start-Process" in runtime_builder:
            errors.append("Training runtime staging must not invoke the per-user Python installer; use the verified embeddable ZIP")
    if "../python/lora_adapter_tools.py" not in resources:
        errors.append("Tauri bundle does not include the externally launched LoRA adapter utility")

    if (ROOT / "compat").exists():
        errors.append("Legacy compat directory must be removed after runtime migration")

    worker = (ROOT / "python" / "az_worker.py").read_text(encoding="utf-8")
    spec = (ROOT / "python" / "az_worker.spec").read_text(encoding="utf-8")
    for module_name in ("compute_backends", "image_runtime", "training_runtime", "training_environment", "launch_config_evaluator"):
        if f'"{module_name}"' not in spec:
            errors.append(f"PyInstaller spec does not include runtime module {module_name}")
    for name in ("compute_backends.py", "native_lora_trainer.py"):
        if f'"{name}"' not in spec:
            errors.append(f"PyInstaller spec does not retain required physical trainer data file {name}")
    for duplicate in ("python\\az_worker.py", "python\\launch_config_evaluator.py", "python\\compute_backends.py", "python\\image_runtime.py", "python\\training_runtime.py", "python\\native_lora_trainer.py"):
        if duplicate in release:
            errors.append(f"Release builder stages a duplicate frozen Worker source file: {duplicate}")
    for stale in ("compat/v0_4", "legacy_app.pyw", "SourceFileLoader", "load_legacy_module"):
        if stale in worker or stale in spec or stale in release:
            errors.append(f"Active worker/build path still references legacy compatibility code: {stale}")

    if any("START_ASKOZERO_WITH_DIAGNOSTICS" in str(value) for value in resources.values()):
        errors.append("Developer diagnostic launchers must not be copied into the user installer")
    if "$portableZipStaging" in release or "Compress-Archive" in release:
        errors.append("Standard Windows release must not create a portable duplicate package")
    if "verify_installed_setup.ps1" not in release:
        errors.append("Release must smoke-test the exact NSIS package after installation")
    if "prepare_training_runtime.ps1" not in release:
        errors.append("Release must stage the app-bundled Python training runtime before Tauri bundling")
    if "finalize_release_output.ps1" not in release:
        errors.append("Release must normalize the user-facing output to one canonical Setup EXE and checksum")
    if "asko_zero_portable.zip" in release.lower() or "create_portable_archive" in release.lower():
        errors.append("The Release pipeline must not create a separate portable ZIP")
    finalizer = ROOT / "tools" / "finalize_release_output.ps1"
    if not finalizer.is_file():
        errors.append("Release is missing tools/finalize_release_output.ps1")
    elif "ASKOZEROAIHub_Setup.exe" not in finalizer.read_text(encoding="utf-8-sig") or "SHA256SUMS.txt" not in finalizer.read_text(encoding="utf-8-sig"):
        errors.append("Release finalizer must publish exactly one canonical Setup and SHA-256 file")
    build_scripts = "\n".join((ROOT / path).read_text(encoding="utf-8-sig") for path in (
        "tools/build_release.ps1", "tools/build_test.ps1", "tools/generate_build_locks.ps1"
    ))
    if re.search(r"training_env[\\/]Scripts[\\/]python\.exe", build_scripts, re.IGNORECASE):
        errors.append("Build scripts must not depend on the sibling training_env directory")
    if "release\\windows-x64" not in release:
        errors.append("Release output must use the single canonical release/windows-x64 folder")
    if "cargo.exe' @('clean'" not in release:
        errors.append("After a verified package, Release must clean generated Cargo target artifacts")

    branded_icon = ROOT / "src-tauri" / "icons" / "icon.ico"
    if not branded_icon.is_file():
        errors.append("The branded multi-resolution Windows ICO source is missing")
    bundle_icons = tauri.get("bundle", {}).get("icon", [])
    build_script = (ROOT / "src-tauri" / "build.rs").read_text(encoding="utf-8")
    if "icons/icon.ico" not in bundle_icons or '.window_icon_path("icons/icon.ico")' not in build_script:
        errors.append("Windows executable must embed the branded multi-resolution ICO as its single runtime icon source")
    if isinstance(resources, dict) and any(str(target).replace("\\", "/") == "icons/ASKOZERO.ico" for target in resources.values()):
        errors.append("Duplicate runtime ICO copy must not be installed; Shell and shortcuts use the embedded EXE icon")
    icon_hook_path = ROOT / "src-tauri" / "nsis" / "installer-hooks.nsh"
    if icon_hook_path.is_file():
        icon_hook = icon_hook_path.read_text(encoding="utf-8-sig")
        expected_exe_icon = '"$INSTDIR\\${MAINBINARYNAME}.exe" 0'
        if expected_exe_icon not in icon_hook:
            errors.append("NSIS shortcuts must source their icon from the main executable's embedded PE resource")
    else:
        errors.append("NSIS installer icon hook is missing")

    for relative in ("src-tauri/tauri.conf.json", "python/az_worker.spec", "tools/build_release.ps1"):
        content = (ROOT / relative).read_text(encoding="utf-8-sig")
        if "compat/v0_4" in content or "compat\\v0_4" in content:
            errors.append(f"Retired compat runtime path remains in active build config: {relative}")

    if "_VENDOR_DIR" in worker or ' / "vendor"' in worker:
        errors.append("Worker still prepends the unpopulated python/vendor path")

    # Build 84 cleanup guards: keep one canonical Windows build path and do not
    # reintroduce packages that have no active runtime call site.
    for obsolete in (
        "BUILD_INSTALLER.bat",
        "PREPARE_PYTHON_DEPS.bat",
        "docs/DEEPSEEK_HANDOFF.md",
        "docs/PROJECT_ESTIMATE.md",
    ):
        if (ROOT / obsolete).exists():
            errors.append(f"Obsolete/unreferenced project file was reintroduced: {obsolete}")

    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    spec_lower = spec.lower()
    if "ddgs" in requirements or "ddgs" in spec_lower:
        errors.append("Unused ddgs dependency must not be installed or bundled")

    active_python = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "python").glob("*.py"))
    runtime_dependency_imports = {
        "requests": "import requests",
        "requests-toolbelt": "from requests_toolbelt",
        "pillow": "from pil",
        "pypdf": "from pypdf",
        "python-docx": "from docx",
        "psutil": "import psutil",
    }
    for distribution, marker in runtime_dependency_imports.items():
        if distribution in requirements and marker not in active_python.lower():
            errors.append(f"Runtime dependency has no active Python import: {distribution}")

    if list(ROOT.glob("BUILD*_UPDATE_INSTRUCTIONS.txt")):
        errors.append("Per-build update instructions must not remain in the project root")

    try:
        manifest = json.loads((ROOT / "release_manifest.json").read_text(encoding="utf-8"))
        metadata_script = (ROOT / "tools" / "update_release_metadata.py").read_text(encoding="utf-8")
        if not re.fullmatch(r"\d+ R\d+", str(manifest.get("development_build", ""))):
            errors.append("release_manifest.json development_build must use '<number> R<number>' format")
        if manifest.get("installer_filename") != "ASKOZEROAIHub_Setup.exe":
            errors.append("Release manifest does not declare the sole canonical Setup filename")
        if "GITHUB_RELEASE_BODY.md" not in metadata_script:
            errors.append("Release metadata generator does not generate the GitHub release body")
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Cannot inspect release metadata: {exc}")

    if errors:
        print("Project hygiene audit FAILED:")
        for error in errors:
            print(" - " + error)
        return 1
    print(f"Project hygiene audit passed: consolidated docs, {len(expected_modules)} migrated Python runtime modules, and {len(resources)} Tauri resources present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
