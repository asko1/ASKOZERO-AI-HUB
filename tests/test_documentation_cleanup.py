from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_build_preflight_cleans_only_generated_per_build_documentation():
    helper_path = ROOT / "tools" / "cleanup_build_history.ps1"
    assert helper_path.is_file()
    helper = helper_path.read_text(encoding="utf-8-sig")
    assert "^BUILD\\d+(?:_R\\d+)?_UPDATE_INSTRUCTIONS\\.txt$" in helper
    assert "^BUILD_\\d+.*\\.md$" in helper
    assert "Remove-Item" in helper
    assert "Get-ChildItem" in helper
    assert "does not" not in helper.lower() or "user data" in helper.lower()
    assert "$archiveDirectory = Join-Path $docsRoot 'archive'" in helper

    for relative in ("tools/build_test.ps1", "tools/build_release.ps1"):
        script = (ROOT / relative).read_text(encoding="utf-8-sig")
        assert "cleanup_build_history.ps1" in script
        cleanup_call = script.index("& $docsCleanup -ProjectRoot $Root")
        first_pytest_call = script.find("@('-m', 'pytest'")
        assert first_pytest_call == -1 or cleanup_call < first_pytest_call
        assert "migrate_legacy_build_docs.ps1" not in script
