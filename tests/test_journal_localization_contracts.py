from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def test_journal_catalog_is_executable_and_complete_in_all_locales():
    result = subprocess.run(
        ["node", "tools/test_journal_localization.cjs"],
        cwd=ROOT, capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "15 locales, 47 keys" in result.stdout


def test_runtime_journal_ui_uses_localized_labels_and_safe_error_headlines():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'getJournalEventFallback' in app
    assert 'getJournalCopy' in app and 'getJournalStatusLabel' in app and 'getJournalTaskLabel' in app
    assert "const journalCopy = getJournalCopy(config.language)" in app
    assert "getBackendErrorMessageForCode(entry.errorCode, config.language)" in app
    assert "getJournalStatusLabel(entry.status, journalCopy)" in app
    assert "getJournalTaskLabel(entry.taskType, journalCopy)" in app
    assert "journalCopy.clearConfirm" in app
    assert "formatAppDateTime(new Date(entry.timestamp), config.language)" in app
