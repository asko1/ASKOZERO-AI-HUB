from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_managed_audio_ready_event_uses_unambiguous_string_argument():
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    expected = (
        'record_event(app, state, "audio", "info", "managed_audio_server_ready", '
        '"Локальный ACE-Step API готов к работе.").await;'
    )
    assert expected in tasks
    assert '"Локальный ACE-Step API готов к работе.".into()' not in tasks


def test_unix_only_cache_symlink_test_import_is_platform_gated():
    protector = (ROOT / "src-tauri" / "src" / "protector.rs").read_text(encoding="utf-8")
    assert "#[cfg(unix)]\n    use super::validate_cache_directory;" in protector
    assert "use super::{canonical_file_inside_roots, existing_directory_without_symlink};" in protector
