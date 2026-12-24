from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_qa_core_is_internal_and_registered():
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "mod qa_core;" in lib
    assert "qa_get_status" in lib
    assert "qa_core::run_startup_checks(&startup_app)" in lib
    assert "tokio::task::spawn_blocking" in lib


def test_qa_core_persists_structured_report_without_user_tab():
    qa = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
    assert '"qa_latest.json"' in qa
    assert '"healthy"' in qa and '"degraded"' in qa and '"critical"' in qa
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "QA Core" not in app
    assert 'invoke<QaStatusReport>("qa_get_status")' in app
    assert 'section === "about"' in app
    assert "locale.qa.title" in app and "locale.qa.description" in app
    nav = app[app.index("const NAV:"):app.index("const DISCOVERY_KIND_ORDER")]
    assert 'id: "qa"' not in nav


def test_qa_core_validates_json_structure_and_chat_history_without_mutating_user_files():
    qa = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
    for token in (
        '"config_primary_json"', '"config_backup_json"', '"chat_history"',
        '"diagnostics_directory"', '"application_executable"',
        'Некорректный JSON', '"chat_history" => value.is_object()',
        'pub duration_ms: u64', 'pub remediation: Option<String>',
    ):
        assert token in qa
    assert "remove_dir_all" not in qa
    assert "remove_file(&config_file)" not in qa


def test_qa_report_schema_v2_has_explicit_result_counters():
    qa = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
    assert "schema_version: 2" in qa
    assert "pub passed: usize" in qa
    assert "pub failed: usize" in qa
    assert "pub skipped: usize" in qa


def test_runtime_qa_event_registry_is_internal_bounded_and_exposed_through_existing_command():
    qa = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
    state = (ROOT / "src-tauri" / "src" / "state.rs").read_text(encoding="utf-8")
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "pub const EVENT_LIMIT: usize = 200" in qa
    assert "pub struct QaEvent" in qa
    assert "buffer.drain(0..excess)" in qa
    assert "pub qa_events: Arc<Mutex<Vec<QaEvent>>>" in state
    assert "record_runtime_event(&state.qa_events" in tasks
    assert "attach_runtime_events(&mut report, events)" in lib
    assert "async fn qa_get_status" in lib
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "QA Core" not in app
    assert 'invoke<QaStatusReport>("qa_get_status")' in app
    assert 'section === "about"' in app
    assert "locale.qa.title" in app and "locale.qa.description" in app
    nav = app[app.index("const NAV:"):app.index("const DISCOVERY_KIND_ORDER")]
    assert 'id: "qa"' not in nav


def test_runtime_qa_event_severity_and_source_classification_are_explicit():
    qa = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
    for token in ('"error" | "critical"', '"warning" | "warn"', '"server" | "network"', '"voice" | "speech_to_text" | "text_to_speech" => "media"', '"training" => "training"'):
        assert token in qa
    assert 'message.chars().take(2000)' in qa


def test_runtime_qa_deduplicates_repeated_identical_observations():
    qa = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
    assert "Repeated polling often reports the same healthy state" in qa
    assert "event.source == source && event.status == status && event.message == safe_message" in qa
    assert "existing.last_seen = timestamp.to_string()" in qa
    assert "repeated_identical_runtime_observations_refresh_instead_of_flooding" in qa


def test_catalog_cache_reads_are_bounded_on_both_read_and_update_paths():
    source = (ROOT / "src-tauri" / "src" / "model_hub.rs").read_text(encoding="utf-8")
    assert "fn read_catalog_cache_file" in source
    assert "file.take(CATALOG_CACHE_MAX_BYTES + 1).read_to_end(&mut bytes)" in source
    assert "read_catalog_cache_file(cache_file)" in source
    assert "oversized_cache_is_replaced_with_a_bounded_valid_entry" in source
    assert "catalog_cache_file_is_valid(cache_file)" in source
    assert "CATALOG_CACHE_MAX_BYTES as usize" in source
    assert "catalog_cache_atomic_write_rotates_only_a_valid_previous_cache" in source
    assert "catalog_cache_atomic_write_preserves_good_backup_when_primary_is_corrupt" in source


def test_runtime_qa_classifies_media_and_all_generation_task_names():
    source = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
    assert '"voice" | "speech_to_text" | "text_to_speech" => "media"' in source
    assert '"image_generation" | "video_generation" | "audio_generation"' in source


def test_runtime_diagnostic_events_redact_credentials_before_persistence():
    source = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
    assert "pub(crate) fn sanitize_diagnostic_message" in source
    assert "let safe_message = sanitize_diagnostic_message(message);" in source
    assert "runtime_event_messages_redact_url_credentials_and_secret_parameters" in source
    for key in ('"cookie"', '"set-cookie"', '"session_id"'):
        assert key in source
    assert 'authorization_delimiter' in source
    assert "Basic dXNlcjpwYXNzd29yZA==" in source
    for key in ("api_key", "access_token", "authorization", "password", "client_secret", "x-api-key"):
        assert key in source



def test_task_journal_and_worker_events_are_sanitized_before_persistence_or_emit():
    source = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert "safe_entry.message = crate::qa_core::sanitize_diagnostic_message(&entry.message);" in source
    append = source.split("async fn append_journal_to", 1)[1].split("async fn append_journal(", 1)[0]
    assert "let mut safe_entry = entry.clone();" in append
    assert "safe_entry.message = crate::qa_core::sanitize_diagnostic_message(&entry.message);" in append
    assert "let entry_for_write = safe_entry.clone();" in append
    assert "write_journal_file(&app_for_write, &entry_for_write)?;" in append
    assert "cache.push(entry_for_write);" in append
    assert append.index("write_journal_file(&app_for_write, &entry_for_write)?;") < append.index("cache.push(entry_for_write);")
    assert "Ok(Err(error)) => eprintln!" in append
    assert 'Ok(Ok(())) => { let _ = app.emit("az:journal-entry", &safe_entry); }' in append
    writer = source.split("fn write_journal_file", 1)[1].split("fn is_sensitive_payload_key", 1)[0]
    assert "-> Result<(), String>" in writer
    assert "file.flush().map_err" in writer
    assert "fn write_journal_entry_to_dir(log_dir: &Path, entry: &JournalEntry, file_limit_bytes: u64) -> Result<(), String>" in source
    assert "journal_writer_creates_directory_and_appends_valid_jsonl" in source
    assert "journal_writer_propagates_directory_creation_errors" in source
    assert "journal_rotation_prunes_backups_and_keeps_the_previous_active_log" in source
    assert "tokio::task::spawn_blocking" in append
    assert "fn sanitize_worker_payload(value: &mut Value)" in source
    assert "sanitize_worker_payload(&mut parsed);" in source
    assert 'crate::qa_core::sanitize_diagnostic_message(&line)' in source
    assert "worker_event_payload_redacts_credentials_recursively" in source


def test_worker_payload_redacts_standalone_secret_values_by_sensitive_json_key():
    source = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert "fn is_sensitive_payload_key(key: &str) -> bool" in source
    assert '"apikey" | "xapikey" | "token" | "accesstoken"' in source
    assert '"authorization" | "password" | "passwd" | "secret"' in source
    assert '*field = Value::String("[REDACTED]".into());' in source
    assert "worker_payload_redacts_plain_secret_values_by_json_key" in source


def test_legacy_journal_records_are_sanitized_on_read_not_only_on_write():
    source = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert "fn sanitize_loaded_journal_entry(mut entry: JournalEntry) -> JournalEntry" in source
    loader = source.split("pub fn load_journal", 1)[1].split("#[cfg(test)]", 1)[0]
    assert "let Ok(entry) = serde_json::from_str::<JournalEntry>(line) else { continue; };" in loader
    assert "records.push_back(sanitize_loaded_journal_entry(entry));" in loader
    assert "std::collections::VecDeque::with_capacity(500)" in loader
    assert "historical_journal_entries_are_sanitized_when_loaded" in source


def test_managed_llama_server_logs_are_redacted_before_being_written():
    source = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert "const SERVER_LOG_LINE_LIMIT: usize = 64 * 1024" in source
    assert "stdout(Stdio::piped()).stderr(Stdio::piped())" in source
    assert 'drain_sanitized_server_stream(stdout, log_file.clone(), written_bytes.clone(), limit_notice_written.clone(), "stdout")' in source
    assert 'drain_sanitized_server_stream(stderr, log_file.clone(), written_bytes.clone(), limit_notice_written.clone(), "stderr")' in source
    assert "sanitize_diagnostic_message(&line)" in source
    launch = source.split("pub async fn ensure_profile_server", 1)[1].split("pub async fn restart_managed_profile_server", 1)[0]
    assert "stdout(Stdio::from(log_file))" not in launch


def test_diagnostic_redactor_covers_camel_case_and_extended_secret_keys():
    source = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
    for key in ("clientsecret", "refreshtoken", "id-token", "privatekey", "webhooksecret", "signingkey"):
        assert key in source
    assert "diagnostic_redaction_covers_camel_case_and_extended_credential_names" in source


def test_managed_llama_logs_are_size_bounded_and_rotated_without_touching_other_data():
    source = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert "SERVER_LOG_FILE_LIMIT_BYTES: u64 = 20 * 1024 * 1024" in source
    assert "SERVER_LOG_BACKUP_LIMIT: usize = 3" in source
    assert "rotate_server_log_if_needed(&log_path)?" in source
    assert "reserve_server_log_bytes" in source
    assert "server_log_rotation_keeps_only_the_configured_number_of_backups" in source
    assert "remove_dir_all(root)" in source  # isolated temporary test directory only
