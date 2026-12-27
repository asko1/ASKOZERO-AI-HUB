from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_smoke_cleanup_rechecks_install_root_after_uninstaller():
    source = (ROOT / "tools" / "verify_installed_setup.ps1").read_text(encoding="utf-8-sig")
    cleanup = source.split("} finally {", 1)[1].split("if (-not [string]::IsNullOrWhiteSpace($failureMessage))", 1)[0]
    uninstall_at = cleanup.index("Invoke-SilentUninstall -Root $InstallRoot")
    retry_check_at = cleanup.index("if (Test-Path -LiteralPath $InstallRoot)", uninstall_at)
    remove_at = cleanup.index("Remove-Item -LiteralPath $InstallRoot", retry_check_at)
    assert uninstall_at < retry_check_at < remove_at
    assert "if (Test-Path -LiteralPath $InstallRoot) {" in cleanup


def test_smoke_cleanup_treats_already_missing_directory_as_success():
    source = (ROOT / "tools" / "verify_installed_setup.ps1").read_text(encoding="utf-8-sig")
    cleanup = source.split("} finally {", 1)[1].split("if (-not [string]::IsNullOrWhiteSpace($failureMessage))", 1)[0]
    assert "Another cleanup path can remove the directory" in cleanup
    assert "if (Test-Path -LiteralPath $InstallRoot) {" in cleanup
    assert "Временный каталог smoke-test остался после очистки" in cleanup


def test_smoke_pass_is_reported_only_after_temporary_directory_cleanup():
    source = (ROOT / "tools" / "verify_installed_setup.ps1").read_text(encoding="utf-8-sig")
    cleanup_end = source.index("if (-not [string]::IsNullOrWhiteSpace($failureMessage))")
    success_report = source.index("Установочный smoke-test: PASS")
    assert cleanup_end < success_report
