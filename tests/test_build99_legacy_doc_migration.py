from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_known_legacy_root_guides_are_safely_archived_before_build_checks():
    helper_path = ROOT / "tools" / "migrate_legacy_build_docs.ps1"
    assert helper_path.is_file()
    helper = helper_path.read_text(encoding="utf-8-sig")
    for guide in (
        "BUILD98_UPDATE_INSTRUCTIONS.txt",
        "BUILD99_UPDATE_INSTRUCTIONS.txt",
        "BUILD101_UPDATE_INSTRUCTIONS.txt",
        "BUILD107_UPDATE_INSTRUCTIONS.txt",
        "BUILD108_UPDATE_INSTRUCTIONS.txt",
        "BUILD109_UPDATE_INSTRUCTIONS.txt",
    ):
        assert guide in helper
    assert "docs\\archive" in helper
    assert "Get-FileHash" in helper
    assert "Move-Item" in helper
    assert "Remove-Item" in helper
    assert "legacy-" in helper
    assert "BUILD*_UPDATE_INSTRUCTIONS.txt" in helper
    assert "^BUILD\\d+(?:_R\\d+)?_UPDATE_INSTRUCTIONS\\.txt$" in helper
    assert "BUILD110_UPDATE_INSTRUCTIONS.txt" in helper

    for relative in ("tools/build_test.ps1", "tools/build_release.ps1"):
        script = (ROOT / relative).read_text(encoding="utf-8-sig")
        assert "migrate_legacy_build_docs.ps1" in script
        migration_call = script.index("& $legacyDocsMigration -ProjectRoot $Root")
        first_pytest_call = script.find("@('-m', 'pytest'")
        assert first_pytest_call == -1 or migration_call < first_pytest_call
