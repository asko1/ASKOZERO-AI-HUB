"""Static safety contracts for Rust-side filesystem and worker routing."""
from pathlib import Path
import json
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RustSourceContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        cls.chat = (ROOT / "src-tauri" / "src" / "chat.rs").read_text(encoding="utf-8")
        cls.tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
        cls.model_hub = (ROOT / "src-tauri" / "src" / "model_hub.rs").read_text(encoding="utf-8")
        cls.config = (ROOT / "src-tauri" / "src" / "config.rs").read_text(encoding="utf-8")

    def _function_body(self, source: str, signature: str, next_signature: str) -> str:
        start = source.index(signature)
        end = source.index(next_signature, start)
        return source[start:end]


    def test_ambiguous_model_layout_errors_are_classified_as_invalid_input(self):
        error_source = (ROOT / "src-tauri" / "src" / "error.rs").read_text(encoding="utf-8")
        self.assertIn("набор файлов модели неполный", error_source)
        self.assertIn("несколько отдельных каталогах", error_source)
        self.assertIn("AppErrorCode::InvalidInput", error_source)
        self.assertIn("ambiguous_model_directories_and_incomplete_shards_are_invalid_input", error_source)

    def test_model_endpoint_urls_reject_inline_credentials_and_query_secrets(self):
        body = self._function_body(self.model_hub, "pub fn normalize_base_url", "/// Parse only protocol-conforming")
        self.assertIn("parsed.username()", body)
        self.assertIn("parsed.password()", body)
        self.assertIn("parsed.query()", body)
        self.assertIn("parsed.fragment()", body)

    def test_model_catalog_cache_uses_the_bounded_atomic_json_writer_signature(self):
        body = self._function_body(self.model_hub, "fn write_catalog_cache", "pub async fn search_public_model_catalog")
        self.assertIn("catalog_cache_file_is_valid(cache_file)", body)
        self.assertIn("CATALOG_CACHE_MAX_BYTES as usize", body)
        self.assertIn("previous_is_valid", body)
        self.assertIn("crate::write_json_atomic(", body)
        self.assertNotIn("crate::write_json_atomic(cache_file, &value)", body)
        validator = self._function_body(self.model_hub, "fn catalog_cache_file_is_valid", "fn read_catalog_cache(")
        self.assertIn("read_catalog_cache_file(cache_file)", validator)
        self.assertIn("rows.len() <= 200", validator)
        self.assertIn("entry.as_array()", validator)
        self.assertIn('entry.get("rows")', validator)


    def test_model_discovery_is_probe_only_and_does_not_launch_managed_llama_server(self):
        discover_one = self._function_body(self.lib, "async fn discover_models(", "#[tauri::command]")
        discover_all = self._function_body(self.lib, "async fn discover_all_models(", "#[derive(Debug, Clone, Serialize)]")
        for body in (discover_one, discover_all):
            self.assertIn("model_hub::discover_models(&profile).await", body)
            self.assertIn("record_model_endpoint_probe", body)
            self.assertNotIn("ensure_profile_server", body)

    def test_explicit_profile_refresh_starts_only_the_selected_managed_local_server(self):
        body = self._function_body(self.lib, "async fn start_profile_and_discover_models(", "#[tauri::command]")
        self.assertIn('profile.provider_id.eq_ignore_ascii_case("llama_cpp")', body)
        self.assertIn('host.eq_ignore_ascii_case("localhost")', body)
        self.assertIn('tasks::ensure_profile_server(&app, &state, &profile).await?', body)
        self.assertIn('model_hub::discover_models_with_timeout', body)
        self.assertIn('start_profile_and_discover_models', self.lib[self.lib.index('tauri::generate_handler!'):])
        passive = self._function_body(self.lib, "async fn discover_models(", "#[tauri::command]")
        self.assertNotIn('ensure_profile_server', passive)

    def test_hardware_inventory_degrades_to_partial_results_when_a_cim_class_fails(self):
        body = self._function_body(self.lib, "async fn get_hardware_inventory_inner(", "#[tauri::command]")
        self.assertIn("$ErrorActionPreference = 'Continue'", body)
        for cim_class in ("Win32_Processor", "Win32_OperatingSystem", "Win32_ComputerSystem", "Win32_VideoController", "Win32_LogicalDisk"):
            self.assertIn(cim_class, body)
        self.assertGreaterEqual(body.count('catch {'), 5)
        self.assertIn('warningCodes', body)
        self.assertIn('ramTotalMb', body)
        self.assertIn('gpus: Vec<HardwareGpuInfo>', self.lib)

    def test_generation_check_has_stage_breadcrumbs_and_sanitized_detail(self):
        body = self._function_body(self.lib, "async fn verify_model_generation(", "#[tauri::command]")
        for stage in ("generation_check_profile_loaded", "generation_check_endpoint_ready", "generation_check_request_started", "generation_check_request_completed"):
            self.assertIn(stage, body)
        self.assertIn('command_error_with_detail(AppErrorCode::classify_message(&error), &error)', body)
        self.assertIn('qa_core::sanitize_diagnostic_message(&error)', body)

    def test_model_discovery_requires_a_protocol_conforming_bounded_payload(self):
        self.assertIn("fn parse_model_rows(body: &Value, ollama: bool)", self.model_hub)
        self.assertIn('let field = if ollama { "models" } else { "data" };', self.model_hub)
        self.assertIn("MODEL_LIST_RESPONSE_MAX_BYTES", self.model_hub)
        self.assertIn("read_bounded_response_body(response, MODEL_LIST_RESPONSE_MAX_BYTES)", self.model_hub)
        self.assertIn("unrelated JSON object must never be shown as an empty, healthy model server", self.model_hub)

    def test_model_endpoint_probe_is_recorded_in_internal_runtime_qa(self):
        body = self._function_body(self.lib, "async fn record_model_endpoint_probe", "#[tauri::command]")
        self.assertIn('"model_endpoint"', body)
        self.assertIn('"catalog_available"', body)
        self.assertIn('"catalog_empty"', body)
        self.assertIn('"catalog_probe_failed"', body)
        self.assertIn("record_runtime_event", body)

    def test_local_model_assessment_passes_best_effort_hardware_inventory(self):
        body = self._function_body(self.lib, "async fn assess_local_model", "async fn save_training_sample")
        self.assertIn("get_hardware_inventory().await", body)
        self.assertIn('"--hardware-json"', body)
        self.assertIn("serde_json::to_string(&inventory)", body)

    def test_local_model_assessment_preserves_versioned_worker_error_codes(self):
        body = self._function_body(self.lib, "async fn assess_local_model", "async fn save_training_sample")
        self.assertIn('value.get("errorCode")', body)
        self.assertIn('.and_then(AppErrorCode::from_str)', body)
        self.assertIn('command_error_with_detail(code, message)', body)
        self.assertIn('AppErrorCode::ProcessFailed', body)
        self.assertNotIn('return Err(message.to_string())', body)

    def test_local_model_assessment_passes_actual_profile_runtime_settings(self):
        body = self._function_body(self.lib, "async fn assess_local_model", "async fn save_training_sample")
        for name in ("gpu_layers", "compute_device", "kv_offload", "cpu_moe", "cpu_moe_layers", "moe_cache_mib"):
            self.assertIn(name, body)
        for flag in ("--gpu-layers", "--compute-device", "--kv-offload", "--no-kv-offload", "--cpu-moe", "--no-cpu-moe", "--cpu-moe-layers", "--moe-cache-mib"):
            self.assertIn(flag, body)

    def test_local_model_assessment_has_a_real_timeout_and_capped_worker_output(self):
        body = self._function_body(self.lib, "async fn assess_local_model", "async fn save_training_sample")
        self.assertIn("Duration::from_secs(60)", body)
        self.assertIn("wait_for_process_output_capped", body)
        self.assertIn("1024 * 1024, 256 * 1024", body)
        self.assertIn("output.stdout_exceeded || output.stderr_exceeded", body)
        self.assertNotIn("command.output()", body)

    def test_hardware_inventory_is_bounded_and_live_resource_monitor_has_a_single_opt_in_worker(self):
        inventory = self._function_body(self.lib, "async fn get_hardware_inventory", "async fn verify_model_generation")
        self.assertIn("wait_for_process_output_capped", inventory)
        self.assertIn("1024 * 1024, 256 * 1024", inventory)
        self.assertNotIn(".output()", inventory)
        self.assertIn("Duration::from_secs(15)", inventory)
        self.assertIn("async fn start_system_monitor", self.lib)
        self.assertIn("async fn stop_system_monitor", self.lib)
        self.assertIn("system_monitor_worker", self.lib)
        self.assertIn("Duration::from_secs(8)", self.lib)

    def test_fresh_profile_and_media_adapters_have_no_provider_or_endpoint_favorites(self):
        config = (ROOT / "src-tauri" / "src" / "config.rs").read_text(encoding="utf-8")
        types = (ROOT / "src" / "types.ts").read_text(encoding="utf-8")
        self.assertIn('base_url: String::new(),', config)
        self.assertIn('gpu_layers: -1,', config)
        self.assertIn('provider_id: "workflow_api".into(),', config)
        self.assertIn('providerId: "workflow_api"', types)
        self.assertIn('gpuLayers: -1,', types)
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn('const [setupEndpoint, setSetupEndpoint] = useState("")', app)
        self.assertIn('const [setupProfileName, setSetupProfileName] = useState("")', app)

    def test_voice_components_are_never_auto_discovered_or_preselected(self):
        self.assertNotIn("discover_voice_components", self.lib)
        self.assertNotIn("download_whisper_large_v3_turbo", self.lib)
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn('setSection("models")', app)
        self.assertNotIn("discoverVoiceComponents", app)
        self.assertNotIn("downloadWhisperModel", app)

    def test_open_voice_folder_is_read_only(self):
        body = self._function_body(
            self.lib,
            "async fn open_voice_models_folder",
            "fn install_crash_diagnostics(",
        )
        code = "\n".join(line.split("//", 1)[0] for line in body.splitlines())
        self.assertNotIn("create_dir_all", code)
        self.assertNotIn("resolve_workspace", code)
        self.assertIn("if !folder.is_dir()", code)

    def test_debug_build_uses_current_python_worker_source(self):
        body = self._function_body(
            self.tasks,
            "pub fn worker_command_parts",
            "pub fn resolve_workspace",
        )
        self.assertIn("if !cfg!(debug_assertions)", body)
        self.assertIn("let script = worker_script(app)?", body)

    def test_short_worker_and_generic_speech_calls_suppress_windows_console(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        chat = (ROOT / "src-tauri" / "src" / "chat.rs").read_text(encoding="utf-8")
        self.assertIn("inspect-pipeline", lib)
        self.assertIn("render_speech_arguments", lib)
        self.assertIn("выбранный компонент распознавания речи", lib)
        self.assertNotIn("tasks::inspect_external_executable_help", lib)
        self.assertGreaterEqual(lib.count("const CREATE_NO_WINDOW: u32 = 0x08000000;"), 5)
        self.assertIn("const CREATE_NO_WINDOW: u32 = 0x08000000;", chat)
        self.assertIn(".kill_on_drop(true)", chat)

    def test_training_pipeline_inspection_has_time_and_memory_bounds(self):
        body = self._function_body(self.lib, "async fn inspect_training_pipeline", "#[derive(Debug, Serialize)]")
        self.assertIn("MAX_PIPELINE_INSPECT_STDOUT_BYTES", body)
        self.assertIn("MAX_PIPELINE_INSPECT_STDERR_BYTES", body)
        self.assertIn("wait_for_bounded_process_output", body)
        self.assertIn("Duration::from_secs(30)", body)
        self.assertIn("stdout_exceeded", body)
        self.assertIn("stderr_exceeded", body)
        self.assertIn(".kill_on_drop(true)", body)
        self.assertIn("async fn read_process_pipe_capped", self.lib)

    def test_training_pipeline_inspection_preserves_worker_error_contracts_and_validates_capabilities(self):
        helper = self._function_body(
            self.lib,
            "fn worker_error_code_from_output",
            "async fn wait_for_bounded_process_output",
        )
        self.assertIn('value.get("type").and_then(Value::as_str) != Some("error")', helper)
        self.assertIn('value.get("errorCode")', helper)
        self.assertIn('AppErrorCode::from_str', helper)
        self.assertIn('AppErrorCode::classify_message', helper)
        self.assertIn('Some(code) if code != AppErrorCode::Unknown', helper)

        body = self._function_body(self.lib, "async fn inspect_training_pipeline", "#[derive(Debug, Serialize)]")
        self.assertIn("worker_error_details_from_output(&stdout_bytes, &request_id)", body)
        self.assertIn("command_error_with_detail(AppErrorCode::Timeout", body)
        self.assertIn("command_error_with_detail(AppErrorCode::ResourceExhausted", body)
        self.assertIn('Some("capabilities")', body)
        self.assertIn("worker_protocol::is_v1_envelope(&value, Some(&request_id))", body)
        self.assertIn('valid_strings("flags")', body)
        self.assertIn('valid_strings("methodChoices")', body)
        self.assertIn('valid_strings("optimizerChoices")', body)
        self.assertIn("AppErrorCode::CorruptData", body)
        self.assertIn("mod training_pipeline_error_contract_tests", self.lib)
        self.assertIn("worker_error_code_prefers_a_known_explicit_code", self.lib)
        self.assertIn("worker_unknown_code_falls_back_to_message_classification", self.lib)
        self.assertIn("non_error_worker_records_do_not_become_errors", self.lib)

    def test_empty_training_script_is_omitted_for_the_native_trainer(self):
        body = self._function_body(self.lib, "async fn inspect_training_pipeline", "#[derive(Debug, Serialize)]")
        self.assertIn('if !pipeline_path.trim().is_empty()', body)
        self.assertIn('command.arg("--pipeline").arg(pipeline_path.trim());', body)
        self.assertLess(body.index('if !pipeline_path.trim().is_empty()'), body.index('.arg("--training-python")'))

    def test_release_worker_does_not_silently_fall_back_to_system_python(self):
        body = self._function_body(self.tasks, "pub fn worker_command_parts", "pub fn resolve_workspace")
        self.assertIn("В release-пакете не найден автономный Python worker", body)
        self.assertIn("if !cfg!(debug_assertions)", body)
        self.assertIn("release_worker_candidates(&resource_dir, executable_dir.as_deref())", body)
        release_branch = body.split("let script = worker_script(app)?", 1)[0]
        self.assertNotIn('PathBuf::from("python")', release_branch)

    def test_release_worker_resolves_both_tauri_resource_and_portable_resource_layouts(self):
        helper = self._function_body(
            self.tasks,
            "fn release_worker_candidates",
            "/// Returns the executable and prefix arguments for the worker.",
        )
        self.assertIn('PathBuf::from("python-runtime").join("az_worker").join("az_worker.exe")', helper)
        self.assertIn('PathBuf::from("resources").join("python-runtime").join("az_worker").join("az_worker.exe")', helper)
        self.assertIn("resource_dir.parent()", helper)
        self.assertIn("executable_dir", helper)

    def test_llama_advanced_flags_are_gated_by_selected_binary_help(self):
        self.assertIn("inspect_llama_help(&executable)", self.tasks)
        self.assertIn("fn llama_runtime_options", self.tasks)
        for flag in ["--flash-attn", "--cache-type-k", "--cache-type-v", "--load-mode", "--cpu-moe", "--n-cpu-moe", "--moe-cache-mib", "--fit"]:
            self.assertIn(flag, self.tasks)

    def test_external_help_probe_has_timeout_and_bounded_streaming_output(self):
        body = self._function_body(self.tasks, "pub(crate) async fn inspect_external_executable_help", "async fn inspect_llama_help")
        self.assertIn("command.spawn()", body)
        self.assertIn("EXTERNAL_HELP_TIMEOUT", body)
        self.assertIn("wait_for_process_output_capped(child, MAX_EXTERNAL_HELP_STDOUT_BYTES, MAX_EXTERNAL_HELP_STDERR_BYTES, component_label)", body)
        self.assertIn("output.stdout_exceeded || output.stderr_exceeded", body)
        self.assertNotIn("command.output()", body)
        self.assertIn("MAX_EXTERNAL_HELP_STDOUT_BYTES: usize = 1024 * 1024", self.tasks)
        self.assertIn("MAX_EXTERNAL_HELP_STDERR_BYTES: usize = 256 * 1024", self.tasks)
        self.assertIn("read_process_pipe_capped", self.tasks)
        self.assertIn("process_output_is_capped_and_reports_overflow", self.tasks)
        self.assertIn("process_output_accepts_exact_limit", self.tasks)

    def test_generic_speech_setup_validates_user_argument_templates_without_assuming_an_engine(self):
        body = self._function_body(self.lib, "async fn check_speech_recognition_setup", "const MAX_AUDIO_UPLOAD_BYTES")
        self.assertIn("render_speech_arguments", body)
        self.assertIn("recognition_arguments_json", body)
        self.assertNotIn("tasks::inspect_external_executable_help", body)
        self.assertNotIn("whisper", body.lower())
        self.assertNotIn("piper", body.lower())

    def test_profile_log_filename_is_safe_for_untrusted_profile_ids(self):
        self.assertIn("fn llama_server_log_file_name(profile_id: &str)", self.tasks)
        self.assertIn("let file_name = llama_server_log_file_name(profile_id)", self.tasks)
        self.assertIn("profile_id_cannot_escape_the_server_log_directory", self.tasks)
        self.assertIn("server_log_filename_is_stable_and_distinguishes_profile_ids", self.tasks)
        self.assertNotIn('format!("llama-{}.log", profile.id)', self.tasks)
        self.assertGreaterEqual(self.tasks.count("log_dir.join(llama_server_log_file_name(&profile.id))"), 4)

    def test_llama_runtime_exposes_native_fit_option_with_capability_gate(self):
        self.assertIn('profile.fit_mode != "auto"', self.tasks)
        self.assertIn('supports("--fit")', self.tasks)
        self.assertIn('"--fit".into()', self.tasks)

    def test_gpu_layers_can_be_auto_without_reinterpreting_legacy_zero(self):
        self.assertIn('fn gpu_layers_arg(value: i32)', self.tasks)
        self.assertIn('Ok("auto".into())', self.tasks)
        self.assertIn('arg("-ngl").arg(gpu_layers_arg(profile.gpu_layers)?)', self.tasks)

    def test_gpu_layers_auto_range_is_accepted_by_config_validation_and_ui(self):
        self.assertIn('!(-1..=512).contains(&profile.gpu_layers)', self.lib)
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn('min={-1} max={512} step={1}', app)
        self.assertIn('if (next.trim() === "") return;', app)
        self.assertIn('if (Number.isFinite(parsed)) onChange(parsed);', app)
        self.assertIn('ui.runtimeKvLocation', app)
        self.assertNotIn('Фактический KV-cache offload', app)

    def test_config_schema_v9_migrates_profiles_to_ui_and_runtime_limits(self):
        self.assertIn("version: 13,", self.config)
        self.assertIn("if self.version < 9", self.config)
        self.assertIn("profile.context_length.clamp(256, 262_144)", self.config)
        self.assertIn("profile.gpu_layers.clamp(-1, 512)", self.config)
        self.assertIn("profile.cpu_moe_layers = profile.cpu_moe_layers.min(512)", self.config)
        self.assertIn("profile.moe_cache_mib = profile.moe_cache_mib.min(131_072)", self.config)
        self.assertIn("if profile.cpu_moe && profile.cpu_moe_layers > 0", self.config)
        self.assertIn("!(256..=262_144).contains(&profile.context_length)", self.lib)
        self.assertIn("profile.cpu_moe_layers > 512", self.lib)
        self.assertIn("profile.moe_cache_mib > 131_072", self.lib)

    def test_legacy_migration_model_profile_uses_safe_defaults_for_new_fields(self):
        migration = self._function_body(
            self.lib,
            "async fn migrate_v04_data",
            "async fn read_image_preview",
        )
        self.assertIn("let new_profile = ModelProfile {", migration)
        self.assertIn("..ModelProfile::default()", migration)

    def test_llama_optional_args_binding_is_not_mutable_without_need(self):
        self.assertIn("let optional_args = llama_runtime_options(profile, &help_text)?;", self.tasks)
        self.assertNotIn("let mut optional_args = llama_runtime_options(profile, &help_text)?;", self.tasks)

    def test_model_hub_has_protocol_adapter_registry(self):
        for provider in ["llama_cpp", "ollama", "openai_compatible", "lm_studio", "vllm"]:
            self.assertIn(f'"{provider}"', self.model_hub)

    def test_process_journal_clear_only_removes_process_journal_files(self):
        body = self._function_body(
            self.tasks,
            "pub async fn clear_process_journal",
            "#[cfg(test)]",
        )
        self.assertIn('name == "processes.jsonl"', body)
        self.assertIn('name.starts_with("processes-")', body)
        self.assertIn("state.journal_cache.clone().lock_owned().await", body)
        self.assertIn("tokio::task::spawn_blocking", body)
        self.assertIn("journal_cache.clear()", body)
        self.assertNotIn("remove_dir_all", body)
        self.assertIn("clear_process_journal", self.lib)



    def test_storage_and_journal_filesystem_work_stays_off_async_runtime(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
        app_state = lib.split("async fn get_app_state", 1)[1].split("#[tauri::command]", 1)[0]
        qa_status = lib.split("async fn qa_get_status", 1)[1].split("#[tauri::command]", 1)[0]
        storage_info = lib.split("async fn get_storage_info", 1)[1].split("#[tauri::command]", 1)[0]
        prepare = lib.split("async fn prepare_workspace_folders", 1)[1].split("#[tauri::command]", 1)[0]
        clear_cache = lib.split("async fn clear_workspace_cache", 1)[1].split("#[tauri::command]", 1)[0]
        clear_journal = tasks.split("pub async fn clear_process_journal", 1)[1].split("#[cfg(test)]", 1)[0]
        for block in (app_state, qa_status, storage_info, prepare, clear_cache, clear_journal):
            self.assertIn("tokio::task::spawn_blocking", block)
        self.assertIn("journal_cache.clone().lock_owned().await", app_state)
        self.assertIn("(journal, journal_cache_guard)", app_state)
        load_journal = tasks.split("pub fn load_journal", 1)[1].split("#[cfg(test)]", 1)[0]
        append_journal = tasks.split("async fn append_journal_to", 1)[1].split("async fn append_journal(", 1)[0]
        self.assertIn("state.journal_cache.clone().lock_owned().await", app_state)
        self.assertNotIn("JOURNAL_FILE_LOCK.lock()", load_journal)
        self.assertIn("journal_cache.clone().lock_owned().await", append_journal)
        self.assertIn("tokio::task::spawn_blocking", append_journal)
        self.assertIn("write_journal_file(&app_for_write, &entry_for_write)?", append_journal)
        self.assertLess(append_journal.index("write_journal_file(&app_for_write, &entry_for_write)?"), append_journal.index("cache.push(entry_for_write)"))
        self.assertIn("Ok(Err(error)) => eprintln!", append_journal)
        self.assertIn("Ok(Ok(())) => { let _ = app.emit(\"az:journal-entry\", &safe_entry); }", append_journal)
        self.assertIn("fn write_journal_entry_to_dir(log_dir: &Path, entry: &JournalEntry, file_limit_bytes: u64) -> Result<(), String>", tasks)
        self.assertIn("journal_writer_creates_directory_and_appends_valid_jsonl", tasks)
        self.assertIn("journal_writer_propagates_directory_creation_errors", tasks)
        self.assertIn("journal_rotation_prunes_backups_and_keeps_the_previous_active_log", tasks)
        self.assertIn("MAX_STORAGE_SCAN_ENTRIES: usize = 100_000", lib)
        journal_loader = tasks.split("pub fn load_journal", 1)[1].split("#[cfg(test)]", 1)[0]
        self.assertIn("std::collections::VecDeque::with_capacity(500)", journal_loader)
        self.assertIn("if records.len() == 500 { records.pop_front(); }", journal_loader)
        self.assertNotIn("records.extend(content.lines()", journal_loader)
        self.assertIn('("models", workspace.join("Models"), false)', lib)
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn("models: ui.storageModels", app)
        self.assertIn("MAX_STORAGE_SCAN_DEPTH: usize = 64", lib)
        self.assertIn("MAX_STORAGE_SCAN_DURATION: Duration = Duration::from_secs(15)", lib)
        self.assertIn("let mut pending = vec![(path.to_path_buf(), 0usize)]", lib)
        self.assertIn("storage_size_fails_explicitly_when_entry_budget_is_exceeded", lib)

    def test_managed_llama_logs_have_a_shared_hard_size_limit_and_bounded_rotation(self):
        self.assertIn("const SERVER_LOG_FILE_LIMIT_BYTES: u64 = 20 * 1024 * 1024", self.tasks)
        self.assertIn("const SERVER_LOG_BACKUP_LIMIT: usize = 3", self.tasks)
        self.assertIn("fn reserve_server_log_bytes(counter: &AtomicU64, bytes: u64) -> bool", self.tasks)
        self.assertIn("counter.try_update(Ordering::AcqRel, Ordering::Acquire", self.tasks)
        self.assertIn("rotate_server_log_if_needed(&log_path)?", self.tasks)
        self.assertIn("written_bytes.clone(), limit_notice_written.clone()", self.tasks)
        self.assertIn("Continue draining the child pipe even after the log budget is exhausted", self.tasks)
        self.assertIn("server_log_budget_is_atomic_and_never_reserves_past_the_limit", self.tasks)
        self.assertIn("server_log_rotation_keeps_only_the_configured_number_of_backups", self.tasks)

    def test_windows_release_script_builds_worker_before_tauri_bundle(self):
        root = Path(__file__).parents[1]
        script = (root / "tools" / "build_release.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("PyInstaller", script)
        self.assertIn("runtime_bundle", script)
        self.assertIn("az_worker", script)
        self.assertIn("verify_release_worker.py", script)
        self.assertIn("Invoke-TauriBundleWithRetry", script)
        config = json.loads((root / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
        resources = config["bundle"]["resources"]
        self.assertEqual(resources.get("../python/runtime_bundle/az_worker/"), "python-runtime/az_worker/")

        worker_build = script.find("PyInstaller")
        worker_verify = script.find("verify_release_worker.py")
        tauri_bundle = script.rfind("Invoke-TauriBundleWithRetry")
        self.assertGreaterEqual(worker_build, 0, "Release must build the PyInstaller Worker.")
        self.assertGreaterEqual(worker_verify, 0, "Release must verify the staged Worker before Tauri bundling.")
        self.assertGreaterEqual(tauri_bundle, 0, "Release must run the Tauri bundle command.")
        self.assertLess(worker_build, tauri_bundle)
        self.assertLess(worker_verify, tauri_bundle)

    def test_discovery_results_expose_real_sources_and_use_tauri_opener(self):
        rust = (ROOT / 'src-tauri' / 'src' / 'lib.rs').read_text(encoding='utf-8')
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        types = (ROOT / 'src' / 'types.ts').read_text(encoding='utf-8')
        cargo = (ROOT / 'src-tauri' / 'Cargo.toml').read_text(encoding='utf-8')
        package = (ROOT / 'package.json').read_text(encoding='utf-8')
        capability = json.loads((ROOT / 'src-tauri' / 'capabilities' / 'default.json').read_text(encoding='utf-8'))
        self.assertIn('source_url: Option<String>', rust)
        self.assertIn('https://huggingface.co/models?search=', rust)
        self.assertIn('https://github.com/ggml-org/llama.cpp', rust)
        self.assertIn('https://github.com/ollama/ollama', rust)
        self.assertIn('https://github.com/leejet/stable-diffusion.cpp', rust)
        self.assertIn('https://github.com/Comfy-Org/ComfyUI', rust)
        self.assertIn('fn discovery_source_url(kind: &str, name: &str, path: &Path) -> String', rust)
        self.assertIn('fn huggingface_cached_repo_url(path: &Path) -> Option<String>', rust)
        self.assertIn('https://huggingface.co/{owner}/{model}', rust)
        self.assertIn('source_url: Some(source_url)', rust)
        self.assertIn('.plugin(tauri_plugin_opener::init())', rust)
        self.assertIn('tauri-plugin-opener = "=2.7.3"', cargo)
        self.assertEqual(json.loads(package)['dependencies']['@tauri-apps/plugin-opener'], '2.7.3')
        self.assertIn('import { openUrl } from "@tauri-apps/plugin-opener"', app)
        self.assertIn('await openUrl(sourceUrl)', app)
        self.assertNotIn('open_external_url', app)
        self.assertNotIn('open_external_url', rust)
        self.assertIn('sourceUrl?: string', types)
        self.assertIn('detailsKey?: string', types)
        self.assertIn('detailsKey?: string', types)
        permissions = capability['permissions']
        opener = next(p for p in permissions if isinstance(p, dict) and p.get('identifier') == 'opener:allow-open-url')
        urls = {entry['url'] for entry in opener['allow']}
        self.assertIn('https://huggingface.co/**', urls)
        self.assertIn('https://github.com/**', urls)
        self.assertIn('https://www.python.org/**', urls)
        self.assertIn('https://ffmpeg.org/**', urls)

    def test_native_model_catalog_adapter_is_bounded_and_https(self):
        source = (Path(__file__).parents[1] / "src-tauri" / "src" / "model_hub.rs").read_text(encoding="utf-8")
        self.assertIn("search_public_model_catalog", source)
        self.assertIn("https://huggingface.co/api/models", source)
        self.assertIn("connect_timeout(Duration::from_secs(5))", source)
        self.assertIn("timeout(Duration::from_secs(12))", source)
        self.assertIn("for attempt in 0..2", source)
        self.assertIn("Локальный кэш (офлайн)", source)
        self.assertNotIn("builtin_model_index", source)
        self.assertNotIn("Qwen/", source)
        self.assertIn("Каталог моделей временно недоступен", source)
        self.assertIn("limit.clamp(1, 30)", source)

    def test_external_llmfit_support_is_removed_from_runtime_sources(self):
        root = Path(__file__).parents[1]
        active = [root / "src" / "App.tsx", root / "src" / "types.ts", root / "src-tauri" / "src" / "config.rs", root / "src-tauri" / "src" / "lib.rs"]
        for path in active:
            self.assertNotIn("llmfit", path.read_text(encoding="utf-8").lower(), str(path))


    def test_chat_streams_and_json_responses_are_bounded(self):
        chat = (ROOT / "src-tauri" / "src" / "chat.rs").read_text(encoding="utf-8")
        for token in (
            "MAX_CHAT_JSON_RESPONSE_BYTES", "MAX_CHAT_SUMMARY_RESPONSE_BYTES",
            "MAX_CHAT_ERROR_RESPONSE_BYTES", "MAX_CHAT_STREAM_BYTES",
            "MAX_CHAT_STREAM_BUFFER_BYTES", "MAX_CHAT_WORKER_STDOUT_BYTES",
            "read_bounded_response", "read_pipe_capped", "read_local_file_bounded",
            "image_signature_matches", "bounded_local_file_reader_rejects_growth_past_limit",
            "Поток завершился без маркера завершения",
        ):
            self.assertIn(token, chat)
        self.assertNotIn("response.json().await", chat)

    def test_chat_stream_completion_uses_fields_from_stream_outcome(self):
        body = self._function_body(
            self.chat,
            "let outcome = consume_stream(",
            "fn text_value(",
        )
        self.assertIn("outcome.reasoning_seen", body)
        self.assertIn("if outcome.completed", body)
        self.assertNotRegex(body, r"\bif reasoning_seen\b")
        self.assertNotRegex(body, r"\bif completed\b")

    def test_speech_setup_validation_keeps_rendered_arguments_intentionally_unused(self):
        body = self._function_body(
            self.lib,
            "async fn check_speech_recognition_setup(",
            "const MAX_AUDIO_UPLOAD_BYTES",
        )
        self.assertIn("let _arguments = render_speech_arguments(", body)
        self.assertNotIn("arguments.iter()", body)

    def test_chat_generation_metrics_use_server_token_counts_and_duration_only(self):
        chat = (ROOT / "src-tauri" / "src" / "chat.rs").read_text(encoding="utf-8")
        self.assertIn("usage/completion_tokens", chat)
        self.assertIn('value.get("eval_count")', chat)
        self.assertIn("should_retry_without_stream_usage", chat)
        self.assertIn('"stream_options": {"include_usage": true}', chat)
        self.assertIn('"tokensPerSecond":tokens_per_second', chat)
        self.assertIn("completion_tokens.zip(outcome.generation_duration_ms)", chat)
        self.assertNotIn("visible_chars as f64", chat)

    def test_duplicate_chat_and_synthesis_request_ids_cannot_overwrite_cancel_tokens(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        helper = lib[lib.index("async fn register_request_cancellation"):lib.index("fn app_data_dir")]
        self.assertIn("tokens.contains_key(request_id)", helper)
        self.assertIn("command_error(AppErrorCode::AlreadyRunning)", helper)
        error_catalog = (ROOT / "src" / "backend_errors.ts").read_text(encoding="utf-8")
        self.assertIn('already_running: "This operation is already running.', error_catalog)
        self.assertIn('already_running: "Эта операция уже выполняется.', error_catalog)
        self.assertIn("register_request_cancellation(&state, &request_id).await?", lib)
        self.assertIn("unregister_request_cancellation(&state, &request_id).await", lib)

    def test_chat_attachments_and_synthesis_requests_have_explicit_bounds(self):
        chat = (ROOT / "src-tauri" / "src" / "chat.rs").read_text(encoding="utf-8")
        for token in (
            "MAX_CHAT_IMAGE_BYTES", "MAX_CHAT_TOTAL_IMAGE_BYTES",
            "MAX_CHAT_TEXT_FILE_BYTES", "MAX_CHAT_DOCUMENT_BYTES",
            "MAX_CHAT_EXTRACTED_TEXT_BYTES", "MAX_SYNTHESIS_PROFILES",
            "MAX_SYNTHESIS_QUESTION_CHARS", "validate_synthesis_request(&request)?",
            "MAX_SUMMARY_INPUT_MESSAGES", "MAX_SUMMARY_INPUT_CHARS",
        ):
            self.assertIn(token, chat)

    def test_model_discovery_and_catalog_clients_do_not_follow_redirects(self):
        self.assertGreaterEqual(
            self.model_hub.count(".redirect(reqwest::redirect::Policy::none())"), 2
        )
        self.assertIn("credential-bearing probe", self.model_hub)
        self.assertIn("redirects are reported, not followed", self.model_hub)


    def test_rust_sources_have_balanced_delimiters_even_without_host_rust_toolchain(self):
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        from check_rust_delimiters import delimiter_errors
        for path in sorted((ROOT / "src-tauri" / "src").glob("*.rs")) + [ROOT / "src-tauri" / "build.rs"]:
            self.assertEqual(delimiter_errors(path.read_text(encoding="utf-8")), [], str(path))



    def test_managed_llama_readiness_uses_one_real_45_second_deadline(self):
        body = self._function_body(self.tasks, "pub async fn ensure_profile_server", "pub async fn restart_managed_profile_server")
        self.assertIn("let startup_deadline = tokio::time::Instant::now() + std::time::Duration::from_secs(45);", body)
        self.assertIn("startup_deadline.saturating_duration_since(tokio::time::Instant::now())", body)
        self.assertIn("remaining.min(std::time::Duration::from_secs(2))", body)
        self.assertIn("tokio::time::timeout(\n            remaining,", body)
        self.assertIn("tokio::time::Instant::now() >= startup_deadline", body)
        self.assertNotIn("for _ in 0..90", body)

    def test_managed_llama_crash_is_reported_to_embedded_runtime_qa(self):
        watcher = self._function_body(self.tasks, "fn watch_managed_llama_server", "pub fn load_journal")
        self.assertIn("qa_events: std::sync::Arc", watcher)
        self.assertIn('record_runtime_event(', watcher)
        self.assertIn('&qa_events, "server", level, status', watcher)
        self.assertIn("state.qa_events.clone()", self.tasks)


class AudioInputLimitSourceTests(unittest.TestCase):
    def test_voice_payload_is_size_checked_before_base64_decode(self):
        source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        inner = source.split("async fn transcribe_audio_inner(", 1)[1].split("#[tauri::command]", 1)[0]
        self.assertLess(inner.index("validate_audio_base64_size(encoded_audio.len())"), inner.index("STANDARD.decode(encoded_audio)"))
        self.assertIn("MAX_AUDIO_UPLOAD_BYTES: usize = 64 * 1024 * 1024", source)
        self.assertIn("MAX_AUDIO_BASE64_CHARS + 1", source)

    def test_video_server_object_info_response_is_streamed_with_a_hard_limit(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        hub = (ROOT / "src-tauri" / "src" / "model_hub.rs").read_text(encoding="utf-8")
        video = lib.split("async fn check_video_server", 1)[1].split("async fn record_model_endpoint_probe", 1)[0]
        reader = hub.split("pub(crate) async fn read_bounded_response_body", 1)[1].split("fn headers_for", 1)[0]
        self.assertIn("read_bounded_response_body(response, 32 * 1024 * 1024).await", video)
        self.assertIn("response.bytes_stream()", reader)
        self.assertIn("output.len().saturating_add(chunk.len()) > max_bytes", reader)
        self.assertNotIn("response.json::<Value>()", video)

    def test_persistent_json_and_preview_reads_have_explicit_memory_bounds(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        def body(signature, next_signature):
            return lib.split(signature, 1)[1].split(next_signature, 1)[0]
        load_config = body("fn load_config(app", "#[tauri::command]")
        config_reader = body("fn read_app_config_file", "fn load_config_from_files")
        chat_history = body("fn load_chat_history(app", "#[tauri::command]")
        video = body("async fn check_video_server", "async fn assess_local_model")
        preview = body("async fn read_image_preview", "fn generated_media_roots")
        migration = body("async fn migrate_v04_data", "async fn read_image_preview")
        history_reader = body("fn read_chat_history_file", "fn load_chat_history_from_files")
        for body in (config_reader, migration, history_reader):
            self.assertIn("read_file_bounded", body)
        self.assertIn("load_chat_history_from_files", chat_history)
        self.assertIn("read_file_capped", video)
        self.assertIn("MAX_CONFIG_JSON_BYTES", load_config)
        self.assertIn("MAX_CHAT_HISTORY_JSON_BYTES", chat_history)
        self.assertIn("read_file_capped(&path, 16 * 1024 * 1024, \"workflow JSON\").await", video)
        self.assertIn("MAX_IMAGE_PREVIEW_BYTES: usize = 64 * 1024 * 1024", preview)
        self.assertIn("read_file_capped(&file, MAX_IMAGE_PREVIEW_BYTES", preview)
        self.assertNotIn("std::fs::read(&file)", preview)

    def test_process_journal_load_is_bounded_even_for_legacy_oversized_logs(self):
        tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
        reader = tasks.split("fn read_journal_tail(", 1)[1].split("pub fn load_journal", 1)[0]
        loader = tasks.split("pub fn load_journal", 1)[1].split("fn worker_message_metadata", 1)[0]
        self.assertIn("JOURNAL_READ_FILE_LIMIT_BYTES", reader)
        self.assertIn("symlink_metadata(path)", reader)
        self.assertIn("file_type().is_symlink()", reader)
        self.assertIn("SeekFrom::Start(offset)", reader)
        self.assertIn("starts_at_record_boundary", reader)
        self.assertIn("Drop only the first partial record", reader)
        self.assertIn("oversized_journal_keeps_a_record_when_tail_starts_on_a_line_boundary", tasks)
        self.assertIn("let max_files = JOURNAL_BACKUP_LIMIT + 1", loader)
        self.assertIn("read_journal_tail(&path)", loader)
        self.assertNotIn("read_to_string(path)", loader)

    def test_voice_outputs_are_bounded_on_disk_and_in_memory(self):
        source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
        transcribe = source.split("async fn transcribe_audio_inner(", 1)[1].split("#[tauri::command]", 1)[0]
        synthesize = source.split("async fn synthesize_speech(", 1)[1].split("fn endpoint_is_loopback", 1)[0]
        reader = source.split("async fn read_file_capped(", 1)[1].split("fn config_path", 1)[0]
        monitor = tasks.split("pub(crate) async fn wait_for_process_output_capped_with_file_limit(", 1)[1].split("pub(crate) async fn inspect_external_executable_help", 1)[0]
        self.assertIn("4 * 1024 * 1024", transcribe)
        self.assertIn("wait_for_process_output_capped_with_file_limit", transcribe)
        self.assertIn("48 * 1024 * 1024", synthesize)
        self.assertIn("wait_for_process_output_capped_with_file_limit", synthesize)
        self.assertIn("tokio::join!(write_input, process)", synthesize)
        self.assertIn('synthesis_arguments_json.contains("{text}")', synthesize)
        self.assertIn("Engines may accept text as a command argument ({text}) or from stdin.", synthesize)
        self.assertIn("Stdio::null()", synthesize)
        self.assertIn("Stdio::piped()", synthesize)
        self.assertIn("Duration::from_secs(180)", synthesize)
        self.assertIn("file.take((max_bytes as u64).saturating_add(1))", reader)
        self.assertIn("metadata.len() > max_file_bytes", monitor)
        self.assertIn("tokio::time::sleep(std::time::Duration::from_millis(50))", monitor)
        self.assertIn("capped_file_reader_accepts_exact_limit_and_rejects_larger_files", source)

    def test_config_loading_falls_back_to_backup_for_corrupt_or_oversized_primary(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        reader = lib.split("fn read_app_config_file", 1)[1].split("fn load_config_from_files", 1)[0]
        loader = lib.split("fn load_config_from_files", 1)[1].split("fn load_config(app", 1)[0]
        self.assertIn("read_file_bounded", reader)
        self.assertIn("Err(primary_error) if backup.is_file()", loader)
        self.assertIn("read_app_config_file(backup, max_bytes)", loader)
        self.assertIn("oversized_primary_config_recovers_from_valid_backup", lib)
        self.assertIn("corrupt_primary_config_recovers_without_rewriting_backup", lib)

    def test_chat_history_load_recovers_from_bounded_backup_without_mutating_sources(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        reader = lib.split("fn read_chat_history_file", 1)[1].split("fn save_chat_history", 1)[0]
        loader = lib.split("fn load_chat_history_from_files", 1)[1].split("#[tauri::command]", 1)[0]
        self.assertIn("MAX_CHAT_HISTORY_JSON_BYTES", lib)
        self.assertIn("if !history.is_object()", reader)
        self.assertIn("backup.is_file()", loader)
        self.assertIn("read_chat_history_file(backup, max_bytes)", loader)
        self.assertIn("rewriting or deleting either source file", loader)
        self.assertIn("corrupt_primary_history_recovers_from_backup_without_rewriting_sources", lib)
        self.assertIn("oversized_primary_history_recovers_from_bounded_backup", lib)

    def test_large_persistent_json_io_runs_on_tokio_blocking_pool(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        app_state = lib.split("async fn get_app_state", 1)[1].split("#[tauri::command]", 1)[0]
        history_load = lib.split("async fn load_chat_history", 1)[1].split("#[tauri::command]", 1)[0]
        history_save = lib.split("async fn save_chat_history", 1)[1].split("#[tauri::command]", 1)[0]
        config_save = lib.split("async fn save_app_config", 1)[1].split("#[derive(Debug, Serialize)]", 1)[0]
        migration = lib.split("async fn migrate_v04_data", 1)[1].split("#[tauri::command]", 1)[0]
        for block in (app_state, history_load, history_save, config_save, migration):
            self.assertIn("tokio::task::spawn_blocking", block)
        self.assertLess(app_state.index("state.config_save_lock.clone().lock_owned().await"), app_state.index("let (migration_result, qa_result, config_result, config_io_guard, history_io_guard) = tokio::task::spawn_blocking"))
        self.assertLess(history_load.index("state.chat_history_save_lock.clone().lock_owned().await"), history_load.index("tokio::task::spawn_blocking"))
        self.assertLess(history_save.index("state.chat_history_save_lock.clone().lock_owned().await"), history_save.index("tokio::task::spawn_blocking"))
        self.assertLess(config_save.index("state.config_save_lock.clone().lock_owned().await"), config_save.index("tokio::task::spawn_blocking"))

    def test_owned_persistence_guards_move_into_blocking_tasks(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        app_state = lib.split("async fn get_app_state", 1)[1].split("#[tauri::command]", 1)[0]
        history_load = lib.split("async fn load_chat_history", 1)[1].split("#[tauri::command]", 1)[0]
        history_save = lib.split("async fn save_chat_history", 1)[1].split("#[tauri::command]", 1)[0]
        config_save = lib.split("async fn save_app_config", 1)[1].split("#[derive(Debug, Serialize)]", 1)[0]
        migration = lib.split("async fn migrate_v04_data", 1)[1].split("#[tauri::command]", 1)[0]
        self.assertIn("(migration_result, qa_result, config_result, config_io_guard, history_io_guard)", app_state)
        self.assertIn("state.chat_history_save_lock.clone().lock_owned().await", app_state)
        self.assertIn("let _history_io_guard = history_io_guard", history_load)
        self.assertIn("let _history_save_guard = history_save_guard", history_save)
        self.assertIn("(result, config_save_guard)", config_save)
        self.assertIn("(result, config_save_guard)", migration)
        self.assertIn("owned_io_guard_stays_held_until_blocking_task_finishes_after_join_handle_drop", lib)

    def test_chat_history_load_and_save_share_the_same_io_lock(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        loader = lib.split("async fn load_chat_history", 1)[1].split("#[tauri::command]", 1)[0]
        saver = lib.split("async fn save_chat_history", 1)[1].split("#[tauri::command]", 1)[0]
        self.assertIn("state.chat_history_save_lock.clone().lock_owned().await", loader)
        self.assertIn("state.chat_history_save_lock.clone().lock_owned().await", saver)
        self.assertIn('data_dir.join("chats").join("history.sqlite3")', loader)
        self.assertIn("history_io_guard", loader)
        self.assertIn("chat_store::load_history(&connection)", loader)

    def test_config_initial_load_is_serialized_with_config_commits(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        loader = lib.split("async fn get_app_state", 1)[1].split("#[tauri::command]", 1)[0]
        saver = lib.split("async fn save_app_config", 1)[1].split("#[derive(Debug, Serialize)]", 1)[0]
        self.assertIn("state.config_save_lock.clone().lock_owned().await", loader)
        self.assertIn("state.config_save_lock.clone().lock_owned().await", saver)
        self.assertLess(loader.index("state.config_save_lock.clone().lock_owned().await"), loader.index("let (migration_result, qa_result, config_result, config_io_guard, history_io_guard) = tokio::task::spawn_blocking"))
        self.assertLess(loader.index("state.chat_history_save_lock.clone().lock_owned().await"), loader.index("let (migration_result, qa_result, config_result, config_io_guard, history_io_guard) = tokio::task::spawn_blocking"))

    def test_chat_history_saves_are_serialized_to_protect_primary_and_backup_rotation(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        state = (ROOT / "src-tauri" / "src" / "state.rs").read_text(encoding="utf-8")
        saver = lib.split("async fn save_chat_history", 1)[1].split("#[tauri::command]", 1)[0]
        self.assertIn("pub chat_history_save_lock: Arc<Mutex<()>>", state)
        self.assertIn("state.chat_history_save_lock.clone().lock_owned().await", saver)
        self.assertLess(saver.index("state.chat_history_save_lock.clone().lock_owned().await"), saver.index("tokio::task::spawn_blocking"))
        self.assertIn("let _history_save_guard = history_save_guard", saver)
        self.assertIn('join("history.sqlite3")', saver)
        self.assertIn("chat_store::save_history(&mut connection, &history", saver)
        self.assertIn("chat_store::legacy_import_completed(&connection)", saver)

    def test_config_persistence_validates_existing_primary_before_backup_rotation(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        saver = lib.split("async fn save_app_config", 1)[1].split("#[derive(Debug, Serialize)]", 1)[0]
        migration = lib.split("async fn migrate_v04_data", 1)[1].split("#[tauri::command]", 1)[0]
        self.assertIn("read_app_config_file(&config_file, qa_core::MAX_CONFIG_JSON_BYTES).is_ok()", saver)
        self.assertIn("read_app_config_file(&config_file, qa_core::MAX_CONFIG_JSON_BYTES).is_ok()", migration)
        self.assertIn("write_json_atomic(&config_file, &config_to_persist, qa_core::MAX_CONFIG_JSON_BYTES, previous_is_valid)", saver)
        self.assertIn("write_json_atomic(&config_file, &config_to_persist, qa_core::MAX_CONFIG_JSON_BYTES, previous_is_valid)", migration)

    def test_persistent_json_writes_are_bounded_before_replacing_existing_data(self):
        lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        writer = lib.split("struct BoundedJsonBuffer", 1)[1].split("fn config_path", 1)[0]
        history = lib.split("fn save_chat_history", 1)[1].split("#[tauri::command]", 1)[0]
        config = lib.split("async fn save_app_config", 1)[1].split("#[derive(Debug, Serialize)]", 1)[0]
        self.assertIn("max_bytes.saturating_sub(self.bytes.len())", writer)
        self.assertIn("serde_json::to_writer_pretty", writer)
        self.assertIn("if buffer.exceeded", writer)
        self.assertIn("command_error(AppErrorCode::ResourceExhausted)", writer)
        self.assertIn("qa_core::MAX_CHAT_HISTORY_JSON_BYTES", history)
        self.assertIn("qa_core::MAX_CONFIG_JSON_BYTES", config)
        self.assertIn("let _temp_cleanup = TemporaryFileCleanup::new(temp.clone())", writer)
        self.assertIn("drop(file); // Windows requires the handle to be closed before rename.", writer)
        self.assertLess(writer.index("let _temp_cleanup = TemporaryFileCleanup::new(temp.clone())"), writer.index("if let Err(error) = std::fs::rename(&temp, path)"))
        self.assertIn("bounded_json_buffer_accepts_exact_limit_and_rejects_next_write", lib)
        self.assertIn("oversized_json_does_not_replace_existing_data_or_leave_temp_files", lib)
        self.assertIn("successful_json_commit_keeps_a_backup_and_removes_temp_file", lib)
        self.assertIn("invalid_primary_is_preserved_and_does_not_replace_a_valid_backup", lib)
        self.assertIn("previous_is_valid: bool", writer)
        self.assertIn("Never rotate an untrusted/corrupt primary over a known-good .bak", writer)
        self.assertIn("corrupt_archive", writer)

    def test_voice_temporary_files_have_scope_bound_cleanup(self):
        source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        transcribe = source.split("async fn transcribe_audio_inner(", 1)[1].split("#[tauri::command]", 1)[0]
        synthesize = source.split("async fn synthesize_speech(", 1)[1].split("fn endpoint_is_loopback", 1)[0]
        self.assertIn("impl Drop for TemporaryFileCleanup", source)
        self.assertIn("TemporaryFileCleanup::new(wav_path.clone())", transcribe)
        self.assertIn("TemporaryFileCleanup::new(output_text.clone())", transcribe)
        self.assertIn("TemporaryFileCleanup::new(output_path.clone())", synthesize)
        self.assertIn("wait_for_process_output_capped", transcribe)
        self.assertIn("1024 * 1024, 256 * 1024", transcribe)
        self.assertIn("Duration::from_secs(600)", transcribe)
        self.assertIn("wait_for_process_output_capped", synthesize)
        self.assertIn("Duration::from_secs(180)", synthesize)
        self.assertIn("temporary_files_are_removed_when_the_operation_exits", source)


    def test_release_verifies_setup_before_normalizing_output_and_removing_target(self):
        root = Path(__file__).parents[1]
        script = (root / "tools" / "build_release.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("prepare_training_runtime.ps1", script)
        self.assertIn("verify_installed_setup.ps1", script)
        self.assertIn("finalize_release_output.ps1", script)
        self.assertIn("src-tauri\\target", script)
        verify_index = script.find("verify_installed_setup.ps1")
        finalize_index = script.find("finalize_release_output.ps1")
        target_cleanup_index = script.find("$cargoTargetRoot")
        self.assertGreaterEqual(verify_index, 0)
        self.assertGreater(finalize_index, verify_index)
        self.assertGreater(target_cleanup_index, finalize_index)

    def test_tauri_bundles_the_private_training_python_runtime(self):
        root = Path(__file__).parents[1]
        import json
        config = json.loads((root / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
        resources = config["bundle"]["resources"]
        self.assertEqual(resources.get("../python/runtime_bundle/training_runtime/"), "training-runtime/")
        hook = (root / "src-tauri" / "nsis" / "installer-hooks.nsh").read_text(encoding="utf-8-sig")
        self.assertIn("training-runtime\\python\\python.exe", hook)
        self.assertIn("AZI-SETUP-1206", hook)
        verifier = (root / "tools" / "verify_installed_setup.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("training-runtime\\python\\python.exe", verifier)
        self.assertIn(r"pip\s+26\.3\.1", verifier)

    def test_light_blue_theme_is_saved_and_localized(self):
        root = Path(__file__).parents[1]
        app = (root / "src" / "App.tsx").read_text(encoding="utf-8")
        theme_copy = (root / "src" / "theme_localization.ts").read_text(encoding="utf-8")
        styles = (root / "src" / "styles.css").read_text(encoding="utf-8")
        self.assertIn("about-theme-field", app)
        self.assertIn("data-theme=", app)
        self.assertIn('"light-blue"', app)
        self.assertIn("light-blue", styles)
        for locale in ("en", "zh", "hi", "es", "ar", "fr", "bn", "pt", "id", "ur", "ru", "de", "ja", "pcm", "arz"):
            self.assertRegex(theme_copy, rf"\b{locale}: ")

if __name__ == "__main__":
    unittest.main()



def test_worker_payload_sanitizer_uses_heap_worklist_not_recursive_calls():
    lib = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    start = lib.index("fn sanitize_worker_payload(value: &mut Value) {")
    end = lib.index("\n}\n\nasync fn append_journal_to", start)
    body = lib[start:end]
    assert "let mut pending: Vec<&mut Value>" in body
    assert "while let Some(current) = pending.pop()" in body
    assert "sanitize_worker_payload(" not in body.split("{", 1)[1]
    assert "deeply_nested_worker_payload_is_sanitized_without_native_stack_recursion" in lib


def test_tauri_and_tokio_threads_use_explicit_stack_budgets():
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "const TOKIO_WORKER_STACK_SIZE: usize = 8 * 1024 * 1024;" in lib
    assert "const TAURI_CONTEXT_STACK_SIZE: usize = 8 * 1024 * 1024;" in lib
    assert ".thread_stack_size(TOKIO_WORKER_STACK_SIZE)" in lib
    assert "tauri::async_runtime::set(handle);" in lib
    assert "OnceLock<tokio::runtime::Runtime>" in lib
    assert ".stack_size(TAURI_CONTEXT_STACK_SIZE)" in lib
    assert ".spawn(|| tauri::generate_context!())" in lib
    assert ".run(context)" in lib


def test_windows_binary_linker_reserves_eight_mib_stack():
    build_script = (ROOT / "src-tauri" / "build.rs").read_text(encoding="utf-8")
    assert 'CARGO_CFG_TARGET_OS' in build_script
    assert 'is_ok_and(|target| target == "windows")' in build_script
    assert 'cargo:rustc-link-arg-bins=/STACK:8388608' in build_script

def test_tauri_context_panic_resume_uses_explicit_result_type():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    body = source.split("fn build_tauri_context_on_large_stack()", 1)[1].split("#[cfg_attr(mobile", 1)[0]
    assert ".unwrap_or_else(|payload| -> tauri::Context<tauri::Wry> {" in body
    assert "std::panic::resume_unwind(payload)" in body
    assert ".unwrap_or_else(std::panic::resume_unwind)" not in body

