from pathlib import Path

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


def test_current_build_docs_are_at_project_root_and_previous_instructions_archived():
    assert (ROOT / "docs" / "archive" / "BUILD95_UPDATE_INSTRUCTIONS.txt").is_file()
    assert not (ROOT / "BUILD95_UPDATE_INSTRUCTIONS.txt").exists()
    assert (ROOT / "docs" / "archive" / "BUILD97_UPDATE_INSTRUCTIONS.txt").is_file()
    assert not (ROOT / "BUILD97_UPDATE_INSTRUCTIONS.txt").exists()
    assert (ROOT / "docs" / "archive" / "BUILD94_UPDATE_INSTRUCTIONS.txt").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD90_UPDATE_INSTRUCTIONS.txt").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD93_UPDATE_INSTRUCTIONS.txt").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD92_UPDATE_INSTRUCTIONS.txt").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD_92_VERIFICATION.md").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD_92_ENGINEERING_STATUS.md").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD89_UPDATE_INSTRUCTIONS.txt").is_file()
    assert not (ROOT / "BUILD89_UPDATE_INSTRUCTIONS.txt").exists()
    assert (ROOT / "docs" / "archive" / "BUILD87_UPDATE_INSTRUCTIONS.txt").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD88_UPDATE_INSTRUCTIONS.txt").is_file()
    assert not (ROOT / "BUILD87_UPDATE_INSTRUCTIONS.txt").exists()
    assert not (ROOT / "BUILD88_UPDATE_INSTRUCTIONS.txt").exists()
    assert (ROOT / "docs" / "archive" / "BUILD86_UPDATE_INSTRUCTIONS.txt").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD84_UPDATE_INSTRUCTIONS.txt").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD85_UPDATE_INSTRUCTIONS.txt").is_file()
    assert not (ROOT / "BUILD84_UPDATE_INSTRUCTIONS.txt").exists()
    assert not (ROOT / "BUILD85_UPDATE_INSTRUCTIONS.txt").exists()


def test_localization_inventory_reflects_current_audit():
    import json

    inventory = json.loads((ROOT / "docs" / "LOCALIZATION_INVENTORY.json").read_text(encoding="utf-8"))
    assert inventory["migratedUiCatalog"]["keyCount"] == 986
    assert len(inventory["migratedUiCatalog"]["appReferences"]) == inventory["migratedUiCatalog"]["keyCount"]
    assert inventory["migratedUiCatalog"]["localeCount"] == 15
    assert inventory["backendErrorCatalog"]["codeCount"] == 17


def test_previous_build_91_reports_are_preserved_as_history():
    assert (ROOT / "docs" / "BUILD_91_VERIFICATION.md").is_file()
    assert (ROOT / "docs" / "BUILD_91_ENGINEERING_STATUS.md").is_file()
    assert (ROOT / "docs" / "BUILD_94_VERIFICATION.md").is_file()
    assert (ROOT / "docs" / "BUILD_94_ENGINEERING_STATUS.md").is_file()
    assert (ROOT / "docs" / "BUILD_95_VERIFICATION.md").is_file()
    assert (ROOT / "docs" / "BUILD_95_ENGINEERING_STATUS.md").is_file()


def test_historical_build_99_reports_and_update_instructions_are_archived():
    assert (ROOT / "docs" / "archive" / "BUILD99_UPDATE_INSTRUCTIONS.txt").is_file()
    assert not (ROOT / "BUILD99_UPDATE_INSTRUCTIONS.txt").exists()
    assert (ROOT / "docs" / "BUILD_99_VERIFICATION.md").is_file()
    assert (ROOT / "docs" / "BUILD_99_ENGINEERING_STATUS.md").is_file()
    assert (ROOT / "docs" / "adr" / "ADR-0099-media-studio-explicit-model-paths.md").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD98_UPDATE_INSTRUCTIONS.txt").is_file()
    assert (ROOT / "docs" / "archive" / "BUILD107_UPDATE_INSTRUCTIONS.txt").is_file()
    assert not (ROOT / "BUILD107_UPDATE_INSTRUCTIONS.txt").exists()
    assert (ROOT / "docs" / "archive" / "BUILD108_UPDATE_INSTRUCTIONS.txt").is_file()
    assert not (ROOT / "BUILD108_UPDATE_INSTRUCTIONS.txt").exists()
    assert not (ROOT / "BUILD98_UPDATE_INSTRUCTIONS.txt").exists()


def test_historical_build_101_backend_architecture_docs_are_archived():
    assert (ROOT / "docs" / "archive" / "BUILD101_UPDATE_INSTRUCTIONS.txt").is_file()
    assert not (ROOT / "BUILD101_UPDATE_INSTRUCTIONS.txt").exists()
    assert (ROOT / "docs" / "BUILD_101_VERIFICATION.md").is_file()
    assert (ROOT / "docs" / "BUILD_101_ENGINEERING_STATUS.md").is_file()
    assert (ROOT / "docs" / "adr" / "ADR-0103-vendor-neutral-compute-backend-registry.md").is_file()
    assert (ROOT / "python" / "compute_backends.py").is_file()
    assert (ROOT / "src" / "compute_backends.ts").is_file()


def test_only_current_build_update_instructions_remain_at_project_root():
    root_guides = sorted(path.name for path in ROOT.glob("BUILD*_UPDATE_INSTRUCTIONS.txt"))
    assert root_guides == ["BUILD110_UPDATE_INSTRUCTIONS.txt"]
    assert (ROOT / "docs" / "archive" / "BUILD109_UPDATE_INSTRUCTIONS.txt").is_file()
