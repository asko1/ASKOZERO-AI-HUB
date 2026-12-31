from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _rust_function(source: str, signature: str) -> str:
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[opening + 1:index]
    raise AssertionError(f"Unclosed Rust function: {signature}")


def test_runtime_generation_verification_is_a_real_bounded_request():
    source = (ROOT / "src-tauri" / "src" / "chat.rs").read_text(encoding="utf-8")
    body = _rust_function(source, "pub async fn verify_profile_generation(")
    assert "make_client_builder()" in body
    assert "connect_timeout(Duration::from_secs(5))" in body
    assert ".timeout(Duration::from_secs(35))" in body
    assert "reqwest::redirect::Policy::none()" in body
    assert "read_bounded_response(response, 128 * 1024" in body
    assert '"stream": false' in body
    assert '"max_tokens": 16' in body
    assert '"num_predict": 16' in body
    assert "extract_response_text(&value, ollama_protocol)" in body
    assert "response_chars == 0" in body
    assert '"responseChars"' in body and '"durationMs"' in body
    assert "app.emit(\"az:chat-delta\"" not in body
    assert "chat_history" not in body


def test_runtime_generation_command_does_not_fake_success_or_auto_select_ambiguous_model():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    body = _rust_function(source, "async fn verify_model_generation(")
    assert "tasks::ensure_profile_server(&app, &state, &profile).await" in body
    assert "AppErrorCode::classify_message(&error)" in body
    assert "discover_models_with_timeout" in body
    assert "[] => return Err" in body
    assert "_ => return Err" in body
    assert "chat::verify_profile_generation(&profile).await" in body
    assert '"generation_verified"' in body
    assert '"generation_failed"' in body
    assert "Ok(value)" in body
    assert "protect_native_command(async" in body


def test_frontend_does_not_report_success_for_an_unverified_or_malformed_result():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    start = app.index("const verifyProfileGeneration = useCallback(async (profile: ModelProfile) => {")
    end = app.index("const assessLocalModel = useCallback", start)
    body = app[start:end]
    assert "result.verified === true" in body
    assert "Number.isSafeInteger(result.responseChars)" in body
    assert "result.responseChars > 0" in body
    assert "Number.isFinite(result.durationMs)" in body
    assert "if (!verifiedResult)" in body
    assert "notify(copy.runtimeTestFailed, \"error\")" in body
    verified_gate = body.index("if (!verifiedResult)")
    success_state = body.index("setRuntimeTestResults((current) => ({ ...current, [profile.id]: { ...result, fingerprint } }))")
    success_notice = body.index("notify(`${copy.runtimeVerified}")
    assert verified_gate < success_state
    assert verified_gate < success_notice


def test_runtime_generation_is_user_initiated_and_bound_to_current_profile_configuration():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'invoke<RuntimeGenerationResult>("verify_model_generation", { profileId: profile.id })' in app
    assert "onClick={() => void verifyProfileGeneration(profile)}" in app
    assert "const fingerprint = runtimeVerificationFingerprint(profile);" in app
    assert "String(profile.allowInsecureHttp)" in app and "String(profile.enabled)" in app
    assert "getBackendErrorMessage(error, configRef.current.language)" in app
    assert "if (profileEdits[profile.id])" in app
    assert "saveBeforeRuntimeTest" in app
    assert "!profileEdits[profile.id] && runtimeTestResults" in app
    assert "setRuntimeTestResults((current) => { const next = { ...current }; delete next[profile.id]; return next; })" in app


def test_all_chat_http_paths_respect_the_users_default_network_route():
    source = (ROOT / "src-tauri" / "src" / "chat.rs").read_text(encoding="utf-8")
    builder = _rust_function(source, "fn make_client_builder()")
    assert "Client::builder()" in builder
    assert "connect_timeout(Duration::from_secs(10))" in builder
    assert "timeout(Duration::from_secs(900))" in builder
    assert ".no_" + "proxy()" not in source
    assert "Proxy::" + "none()" not in source
    assert "make_client(profile)" in source
    assert "make_client(&profile)" in source
    assert "let final_client = make_client(&final_profile)?" in source
    assert "let client = make_client_builder()" in source


def test_frontend_and_native_crash_diagnostics_are_registered_and_bounded():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert 'window.addEventListener("error", onWindowError)' in app
    assert 'window.addEventListener("unhandledrejection", onUnhandledRejection)' in app
    assert 'tauriInvoke("record_frontend_error"' in app
    command = _rust_function(lib, "async fn record_frontend_error(")
    assert '"webview_error" | "unhandled_rejection"' in command
    assert "sanitize_diagnostic_message" in command
    assert "record_frontend_error" in lib[lib.index("tauri::generate_handler!"):]
    hook = _rust_function(lib, "fn install_crash_diagnostics(")
    assert "std::panic::set_hook" in lib
    assert "MAX_CRASH_LOG_BYTES" in hook
    assert 'join("panic.log")' in hook
    assert "sanitize_diagnostic_message" in hook


def test_primary_generation_actions_are_protected_from_rust_unwinds():
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    for signature in (
        "async fn chat_stream(",
        "async fn summarize_chat(",
        "async fn deep_synthesis(",
        "async fn verify_model_generation(",
        "async fn assess_local_model(",
        "async fn get_hardware_inventory()",
        "async fn restart_managed_llama_profile(",
        "async fn discover_models(",
        "async fn discover_all_models(",
    ):
        body = _rust_function(lib, signature)
        assert "protect_native_command" in body, signature

    chat = _rust_function(lib, "async fn chat_stream(")
    assert chat.index("register_request_cancellation") < chat.index("protect_native_command")
    assert chat.index("protect_native_command") < chat.index("unregister_request_cancellation")

    synthesis = _rust_function(lib, "async fn deep_synthesis(")
    assert synthesis.index("protect_native_command") < synthesis.index("unregister_request_cancellation")

    hardware = _rust_function(lib, "async fn get_hardware_inventory()")
    assert "protect_native_command(get_hardware_inventory_inner()).await" in hardware


def test_gpu_queue_wait_and_cancellation_cleanup_stay_inside_panic_boundary():
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    for signature in ("async fn chat_stream(", "async fn deep_synthesis("):
        body = _rust_function(lib, signature)
        protected = body.index("let result = protect_native_command(async {")
        queue_wait = body.index("tokio::select!", protected)
        cleanup = body.index("unregister_request_cancellation", protected)
        assert protected < queue_wait < cleanup, signature
        assert body.count("unregister_request_cancellation") == 1, signature


def test_rust_panic_boundary_has_runtime_regression_coverage():
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    boundary = _rust_function(lib, "async fn protect_native_command<")
    tests = lib[lib.index("mod command_panic_boundary_tests") : lib.index("fn app_data_dir(")]
    assert "AssertUnwindSafe(operation).catch_unwind().await" in boundary
    assert "Err(payload)" in boundary
    assert "command_error_with_detail(" in boundary
    assert "AppErrorCode::ProcessFailed" in boundary
    assert "Native operation failed unexpectedly" in boundary
    assert "panic_inside_a_protected_native_action_becomes_a_command_error" in tests
    assert "ordinary_native_errors_are_preserved_by_the_panic_boundary" in tests


def test_rust_panic_boundary_qualifies_command_error_helper_through_error_module():
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    boundary = _rust_function(lib, "async fn protect_native_command<")
    assert "error::command_error_with_detail(" in boundary
    assert "Err(command_error_with_detail(" not in boundary


def test_global_model_refresh_is_read_only_and_reports_probe_failures():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    start = app.index("const refreshAllModels = useCallback(async () => {")
    end = app.index("const refreshLlamaServerStatus", start)
    body = app[start:end]
    assert "const results = await Promise.allSettled(enabled.map((profile) => refreshProfileModels(profile)))" in body
    assert "const failedResults = results.flatMap" in body
    assert "getBackendErrorMessageWithDetail(error, configRef.current.language)" in body
    assert "ensure_profile_server" not in body
    assert "start_profile_and_discover_models" not in body


def test_endpoint_model_selector_keeps_local_gguf_identifier_visible_before_catalog_refresh():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "function localModelIdentifierFromPath(value: string): string" in app
    assert 'fileName.toLowerCase().endsWith(".gguf")' in app
    assert "model: profileDraft.model.trim() || inferredLocalModel" in app
    assert "selectedIsListed" in app
    assert "profile.modelPath.trim()" in app[app.index("function profileProbeFingerprint"):app.index("function runtimeVerificationFingerprint")]


def test_high_stack_tauri_command_futures_are_boxed_before_dispatch():
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    commands = {
        "chat_stream": "async fn chat_stream(",
        "deep_synthesis": "async fn deep_synthesis(",
        "assess_local_model": "async fn assess_local_model(",
    }
    for name, signature in commands.items():
        body = _rust_function(lib, signature)
        assert "Box::pin(async move" in body, f"{name} command future must be heap-backed"
        assert "}).await" in body, f"{name} command must await its boxed operation"


def test_stack_sensitive_ipc_handlers_remain_registered():
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    registered = lib[lib.index("tauri::generate_handler!"): ]
    for name in ("chat_stream", "deep_synthesis", "assess_local_model"):
        assert name in registered


def test_voice_runtime_uses_user_defined_generic_cli_argument_templates():
    root = Path(__file__).resolve().parents[1]
    config = (root / "src-tauri" / "src" / "config.rs").read_text(encoding="utf-8")
    lib = (root / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    types = (root / "src" / "types.ts").read_text(encoding="utf-8")
    app = (root / "src" / "App.tsx").read_text(encoding="utf-8")
    for key in ("recognitionArgumentsJson", "synthesisArgumentsJson"):
        assert key in types
        assert key in app
    assert "render_speech_arguments" in lib
    assert "Command::new(&executable)" in lib
    assert "command.args(args)" in lib
    assert 'recognition_arguments_json = r#"' in config
    assert "if self.version < 13" in config
    assert "No shell is used" in (root / "src" / "ui_localization.ts").read_text(encoding="utf-8")


def test_user_stopped_llama_server_is_not_automatically_restarted():
    config = (ROOT / "src-tauri" / "src" / "config.rs").read_text(encoding="utf-8")
    types = (ROOT / "src" / "types.ts").read_text(encoding="utf-8")
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "server_auto_start: bool" in config
    assert 'default = "default_server_auto_start"' in config
    assert "server_auto_start: default_server_auto_start()" in config
    assert "serverAutoStart: boolean" in types and "serverAutoStart: true" in types
    ensure = _rust_function(tasks, "pub async fn ensure_profile_server(")
    assert "if !profile.server_auto_start" in ensure
    status = _rust_function(tasks, "pub async fn managed_profile_server_status(")
    assert 'else if !profile.server_auto_start { "stoppedByUser" }' in status
    start = _rust_function(tasks, "pub async fn start_managed_profile_server(")
    assert "if !profile.server_auto_start" in start
    stop = _rust_function(tasks, "pub async fn stop_managed_profile_server(")
    assert "managed_profile_server_status(profile, state).await" in stop
    assert "manually_stopped_llama_servers" not in tasks
    assert "serverAutoStart: nextAutoStart" in app
    assert "await persistConfig({ ...current, profiles })" in app
    assert '"stoppedByUser"' in app
    assert "serverConfigurePaths" in app


def test_endpoint_save_reports_user_paused_server_without_claiming_restart():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "serverStatus?.state === \"stoppedByUser\"" in app
    assert "ui.profileServerStoppedByUser" in app


def test_endpoint_restart_preflights_new_settings_before_stopping_working_server():
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    start = tasks.index("pub async fn restart_managed_profile_server(")
    end = tasks.index("pub async fn start_training(", start)
    restart = tasks[start:end]
    preflight_end = restart.index("let mut managed = state.managed_llama_servers.lock().await;")
    destructive_step = restart.index("child.kill().await")
    preflight = restart[:preflight_end]
    assert destructive_step > preflight_end
    assert "url::Url::parse(&profile.base_url)" in preflight
    assert "normalize_base_url(&profile.base_url)" in preflight
    assert "executable.is_file()" in preflight
    assert "model_file.is_file()" in preflight
    assert "inspect_llama_help(&executable).await" in preflight
    assert "llama_runtime_options(profile, &help_text)" in preflight
    assert "Текущий процесс оставлен работающим" in preflight


def test_chat_context_meter_uses_active_profile_limit_and_threshold_warnings():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "config.profiles.find((profile) => profile.id === config.activeProfileId)?.contextLength" in app
    assert "estimateConversationTokens(contextWindowMessages, contextSystemPrompt)" in app
    assert "contextUsagePercent >= 80" in app
    assert "contextUsagePercent >= 90" in app
    assert "contextUsagePercent >= 95" in app
    assert "ui.contextEstimateNote" in app
    locale = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    for key in ("contextUsage", "contextWarning80", "contextWarning90", "contextWarning95"):
        assert key in locale


def test_saving_an_older_profile_draft_preserves_latest_server_autostart_choice():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    save = app.split("const saveProfileSettings = useCallback", 1)[1].split("const trainingTaskActive", 1)[0]
    assert "const latestServerAutoStart = current.profiles.find" in save
    assert "serverAutoStart: latestServerAutoStart" in save


def test_local_llama_server_status_is_polled_read_only_while_models_page_is_open():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    start = app.index('if (section !== "models" || !isTauriRuntime()) return;', app.index('const refreshLlamaServerStatus'))
    end = app.index('\n  }, [config.profiles, invoke, section]);', start)
    body = app[start:end]
    assert 'window.setInterval(() => { void pollStatuses(); }, 3000)' in body
    assert 'get_managed_llama_server_status' in body
    assert 'isLoopbackEndpoint(profile.baseUrl)' in body
    assert 'start_managed_llama_profile' not in body
    assert 'start_managed_profile_server' not in body
    assert 'return () => { current = false; window.clearInterval(timer); }' in body
