from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_redundant_build_wrappers_and_stale_handoffs_are_removed():
    for relative in (
        "BUILD_INSTALLER.bat",
        "PREPARE_PYTHON_DEPS.bat",
        "docs/DEEPSEEK_HANDOFF.md",
        "docs/PROJECT_ESTIMATE.md",
    ):
        assert not (ROOT / relative).exists(), relative


def test_unused_ddgs_dependency_is_not_installed_or_frozen():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    spec = (ROOT / "python" / "az_worker.spec").read_text(encoding="utf-8").lower()
    assert "ddgs" not in requirements
    assert "ddgs" not in spec


def test_per_build_verification_and_update_note_piles_are_removed():
    obsolete = re.compile(
        r"^(?:BUILD\d+(?:_R\d+)?_UPDATE_INSTRUCTIONS\.txt|"
        r"BUILD_\d+.*\.md|"
        r"LOCALIZATION_BUILD_\d+_STATUS\.md|CHANGELOG_BUILD\d+(?:_R\d+)?\.md)$"
    )
    for directory in (ROOT, ROOT / "docs", ROOT / "docs" / "archive"):
        if directory.exists():
            leftovers = [path.relative_to(ROOT).as_posix() for path in directory.iterdir() if path.is_file() and obsolete.match(path.name)]
            assert leftovers == [], leftovers
    assert not (ROOT / "docs" / "archive").exists()
    assert (ROOT / "docs" / "development" / "BUILD_AND_RELEASE.md").is_file()
    assert (ROOT / "docs" / "development" / "QUALITY_REPORT.md").is_file()
    assert (ROOT / "docs" / "USER_INSTALLATION.md").is_file()
    assert (ROOT / "docs" / "adr" / "ADR-0099-media-studio-explicit-model-paths.md").is_file()
    assert (ROOT / "docs" / "adr" / "ADR-0103-vendor-neutral-compute-backend-registry.md").is_file()
    assert (ROOT / "docs" / "adr" / "ADR-0114-explicit-user-selected-storage-root.md").is_file()


def test_localization_inventory_reflects_current_audit():
    import json

    inventory = json.loads((ROOT / "docs" / "LOCALIZATION_INVENTORY.json").read_text(encoding="utf-8"))
    assert inventory["migratedUiCatalog"]["keyCount"] == 986
    assert len(inventory["migratedUiCatalog"]["appReferences"]) == inventory["migratedUiCatalog"]["keyCount"]
    assert inventory["migratedUiCatalog"]["localeCount"] == 15
    assert inventory["backendErrorCatalog"]["codeCount"] == 17


def test_compute_backend_architecture_remains_documented_and_implemented():
    assert (ROOT / "docs" / "adr" / "ADR-0103-vendor-neutral-compute-backend-registry.md").is_file()
    assert (ROOT / "python" / "compute_backends.py").is_file()
    assert (ROOT / "src" / "compute_backends.ts").is_file()


def test_no_version_specific_update_guide_is_kept_in_the_project_root():
    assert list(ROOT.glob("BUILD*_UPDATE_INSTRUCTIONS.txt")) == []
