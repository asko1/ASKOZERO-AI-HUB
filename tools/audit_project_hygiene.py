#!/usr/bin/env python3
"""Verify shipped resources, migrated worker modules, and documentation hygiene."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    errors: list[str] = []
    verification_docs = sorted((ROOT / "docs").glob("BUILD_*_VERIFICATION.md"))
    hashes: dict[str, Path] = {}
    for path in verification_docs:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in hashes:
            errors.append(f"Duplicate verification documents: {hashes[digest].relative_to(ROOT)} and {path.relative_to(ROOT)}")
        hashes[digest] = path
    root_reports = sorted(ROOT.glob("BUILD_*_VERIFICATION.md"))
    if root_reports:
        errors.append("Verification reports must live under docs/: " + ", ".join(p.name for p in root_reports))

    tauri_path = ROOT / "src-tauri" / "tauri.conf.json"
    try:
        tauri = json.loads(tauri_path.read_text(encoding="utf-8"))
        resources = tauri.get("bundle", {}).get("resources", {})
        if not isinstance(resources, dict):
            errors.append("Tauri bundle.resources must be a source-to-destination object")
            resources = {}
        else:
            for source in resources:
                if not (tauri_path.parent / source).resolve().exists():
                    errors.append(f"Tauri resource source does not exist: {source}")
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Cannot inspect Tauri resource map: {exc}")
        resources = {}

    release = (ROOT / "tools" / "build_release.ps1").read_text(encoding="utf-8-sig")

    expected_modules = ("compute_backends.py", "image_runtime.py", "training_runtime.py", "native_lora_trainer.py")
    for name in expected_modules:
        if not (ROOT / "python" / name).is_file():
            errors.append(f"Migrated runtime module is missing: python/{name}")
    lora_tool = ROOT / "python" / "lora_adapter_tools.py"
    if not lora_tool.is_file():
        errors.append("LoRA export/merge utility is missing: python/lora_adapter_tools.py")
    if "../python/lora_adapter_tools.py" not in resources:
        errors.append("Tauri bundle does not include python/lora_adapter_tools.py")
    if "../python/compute_backends.py" not in resources:
        errors.append("Tauri bundle does not include python/compute_backends.py")
    if "python\\lora_adapter_tools.py" not in release:
        errors.append("Release builder does not stage python/lora_adapter_tools.py")

    if (ROOT / "compat").exists():
        errors.append("Legacy compat directory must be removed after runtime migration")

    worker = (ROOT / "python" / "az_worker.py").read_text(encoding="utf-8")
    spec = (ROOT / "python" / "az_worker.spec").read_text(encoding="utf-8")
    for name in expected_modules:
        for label, content in (("PyInstaller spec", spec), ("Release builder", release)):
            if name not in content:
                errors.append(f"{label} does not package {name}")
    for stale in ("compat/v0_4", "legacy_app.pyw", "SourceFileLoader", "load_legacy_module"):
        if stale in worker or stale in spec or stale in release:
            errors.append(f"Active worker/build path still references legacy compatibility code: {stale}")

    if "START_ASKOZERO_WITH_DIAGNOSTICS.ps1" not in resources.values():
        errors.append("Tauri bundle must include the live diagnostics PowerShell launcher")
    if "START_ASKOZERO_WITH_DIAGNOSTICS.ps1" not in release:
        errors.append("Release builder must publish the live diagnostics PowerShell launcher")

    branded_icon = ROOT / "src-tauri" / "icons" / "icon.ico"
    if not branded_icon.is_file():
        errors.append("The branded multi-resolution Windows ICO source is missing")
    if "Join-Path $Root 'src-tauri\\icons\\icon.ico'" not in release:
        errors.append("Release builder must stage the branded ICO from src-tauri/icons/icon.ico")
    if "Join-Path $resourcesStaging 'icons'" not in release or "Join-Path $iconResourceDirectory 'ASKOZERO.ico'" not in release:
        errors.append("Portable/root Release resources must contain resources/icons/ASKOZERO.ico")
    if "$sourceIconHash -ne $stagedIconHash" not in release:
        errors.append("Release builder must verify the staged ICO hash before publishing")
    icon_target = resources.get("icons/icon.ico") if isinstance(resources, dict) else None
    if icon_target != "icons/ASKOZERO.ico":
        errors.append("Tauri resource map must install the branded ICO as icons/ASKOZERO.ico below $RESOURCE")
    icon_hook_path = ROOT / "src-tauri" / "nsis" / "installer-hooks.nsh"
    if icon_hook_path.is_file():
        icon_hook = icon_hook_path.read_text(encoding="utf-8-sig")
        expected_nsis_path = "$INSTDIR\\resources\\" + str(icon_target).replace("/", "\\")
        if expected_nsis_path not in icon_hook:
            errors.append("NSIS shortcut icon path does not match Tauri $RESOURCE mapping: " + expected_nsis_path)
    else:
        errors.append("NSIS installer icon hook is missing")
    if "$sourceIconHash -ne $publishedIconHash" not in release:
        errors.append("Release builder must verify the published resources ICO before publishing ASKOZERO.exe")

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

    for build_guide in ("BUILD98_UPDATE_INSTRUCTIONS.txt", "BUILD99_UPDATE_INSTRUCTIONS.txt", "BUILD101_UPDATE_INSTRUCTIONS.txt", "BUILD107_UPDATE_INSTRUCTIONS.txt", "BUILD108_UPDATE_INSTRUCTIONS.txt", "BUILD109_UPDATE_INSTRUCTIONS.txt"):
        archived_guide = ROOT / "docs" / "archive" / build_guide
        root_guide = ROOT / build_guide
        if not archived_guide.is_file():
            errors.append(f"Historical {build_guide} is missing from docs/archive")
        if root_guide.exists():
            errors.append(f"Historical {build_guide} must not remain in the project root")
    for root_guide in ROOT.glob("BUILD*_UPDATE_INSTRUCTIONS.txt"):
        if root_guide.name != "BUILD110_UPDATE_INSTRUCTIONS.txt":
            errors.append(f"Historical update guide must be archived, not left in the project root: {root_guide.name}")
    if not (ROOT / "BUILD110_UPDATE_INSTRUCTIONS.txt").is_file():
        errors.append("Current Build 110 update instructions are missing from the project root")
    if not (ROOT / "docs" / "BUILD_101_VERIFICATION.md").is_file():
        errors.append("Historical Build 101 verification report is missing")
    if not (ROOT / "docs" / "BUILD_101_ENGINEERING_STATUS.md").is_file():
        errors.append("Historical Build 101 engineering status is missing")
    if not (ROOT / "docs" / "adr" / "ADR-0103-vendor-neutral-compute-backend-registry.md").is_file():
        errors.append("Vendor-neutral compute backend ADR is missing")
    if not (ROOT / "docs" / "ADAPTER_ARCHITECTURE.md").is_file():
        errors.append("Adapter architecture contract is missing")
    if not (ROOT / "docs" / "BUILD_99_VERIFICATION.md").is_file():
        errors.append("Historical Build 99 verification report is missing")
    if not (ROOT / "docs" / "BUILD_99_ENGINEERING_STATUS.md").is_file():
        errors.append("Historical Build 99 engineering status is missing")
    if not (ROOT / "docs" / "adr" / "ADR-0099-media-studio-explicit-model-paths.md").is_file():
        errors.append("Build 99 Media Studio path-resolution ADR is missing")
    if not (ROOT / "docs" / "archive" / "BUILD97_UPDATE_INSTRUCTIONS.txt").is_file():
        errors.append("Historical Build 97 update instructions are missing from docs/archive")
    if (ROOT / "BUILD97_UPDATE_INSTRUCTIONS.txt").exists():
        errors.append("Historical Build 97 update instructions should not remain in the project root")

    if errors:
        print("Project hygiene audit FAILED:")
        for error in errors:
            print(" - " + error)
        return 1
    print(f"Project hygiene audit passed: {len(verification_docs)} unique verification reports, "
          f"{len(expected_modules)} migrated Python runtime modules, and {len(resources)} Tauri resources present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
