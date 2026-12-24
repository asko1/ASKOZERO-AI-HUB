from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_asko_protector_is_software_only_and_unifies_existing_confirmations():
    policy = (ROOT / "src" / "asko_protector.ts").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    rust = (ROOT / "src-tauri" / "src" / "protector.rs").read_text(encoding="utf-8")
    assert "has no UI" in policy
    assert "pendingApprovals" in policy
    assert "requestProtectorApproval" in app
    assert "canonical_file_inside_roots" in rust
    assert "existing_directory_without_symlink" in rust
    journal = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert "existing_directory_without_symlink(&log_dir" in journal
    assert "validate_cache_directory" in rust
    assert "ASKO PROTECTOR" in rust
    assert "Safety Guard" not in policy


def test_sensitive_ui_actions_use_one_existing_approval_flow():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    expected = {
        "clear_cache", "delete_generated_media", "clear_activity_log", "start_training",
        "send_files_to_remote_endpoint", "run_media_workflow", "enable_training_data_collection",
    }
    found = set(re.findall(r'requestProtectorApproval\("([a-z_]+)"', app))
    assert expected <= found


def test_storage_refresh_runs_only_while_storage_pages_are_visible():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "setInterval(refresh, 30000)" in app
    assert 'section === "settings" || section === "about"' in app
    assert 'document.addEventListener("visibilitychange", onVisibility)' in app
    assert 'window.addEventListener("focus", onFocus)' in app
    assert "storageRefreshInFlightRef.current" in app
    assert "setStorageLastSuccessfulAt(Date.now())" in app
    assert "retaining the last successful snapshot" in app


def test_storage_freshness_label_is_localized_for_all_fifteen_locales():
    source = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    match = re.search(r"^\s*storageLastUpdated:\s*\[(.*?)\],?$", source, re.MULTILINE)
    assert match, "missing storageLastUpdated translation row"
    # All entries in this row are quoted, and no translation contains a comma.
    values = re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', match.group(1))
    assert len(values) == 15
    assert all(value.strip() for value in values)


def test_media_studio_preview_has_no_duplicate_css_block():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert css.count("Build 98: compact canvas preview") == 1
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "studio-stage-strip" in app
    assert "studio-preview-frame" in app
    assert "studio-stage-engine" in app
    assert "config.image.enginePath" in app and "config.image.modelPath" in app


def test_protector_error_is_available_in_all_application_locales():
    source = (ROOT / "src" / "backend_errors.ts").read_text(encoding="utf-8")
    assert source.count("unsafe_path:") == 15
    assert 'return "unsafe_path"' in source
