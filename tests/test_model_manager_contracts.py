from pathlib import Path
import re
import subprocess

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


def test_model_scanner_is_bounded_and_read_only():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    body = _rust_function(source, "async fn scan_local_models(")
    budget = _rust_function(source, "fn validate_local_model_scan_budget(")
    assert "MAX_MODEL_FILES: usize = 1_000" in budget
    assert "MAX_SCANNED_DIRECTORIES: usize = 2_000" in budget
    assert "MAX_SCANNED_ENTRIES: usize = 30_000" in budget
    assert "MAX_DEPTH: usize = 4" in body
    assert "MAX_ROOTS: usize = 64" in body
    assert "symlink_metadata(&folder)" in body
    assert "file_type().is_symlink()" in body
    assert "metadata.len()" in body
    assert "modified().ok()" in body
    assert not re.search(r"std::fs::(?:remove|rename|write|copy|create_dir|create_file)", body)


def test_scanner_rejects_root_symlink_before_canonicalization():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    body = _rust_function(source, "async fn scan_local_models(")
    assert body.index("symlink_metadata(&folder)") < body.index("folder.canonicalize()")


def test_model_manager_ui_uses_read_only_scan_and_profile_draft():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'invoke<LocalModelFile[]>("scan_local_models", { paths: roots })' in app
    assert "chooseDirectory()" in app
    assert "updateProfileDraft(activeProfile, { modelPath: item.path })" in app
    assert "getModelManagerCopy(config.language)" in app
    assert "modelInventoryBusy" in app
    assert "disabled={!activeProfile}" in app


def test_scan_command_is_registered_and_metadata_contract_is_serializable():
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    types = (ROOT / "src" / "types.ts").read_text(encoding="utf-8")
    assert "search_model_catalog, scan_local_models" in lib
    assert "size_bytes: u64" in lib
    assert "modified_at_unix: Option<u64>" in lib
    assert "sizeBytes: number" in types
    assert "modifiedAtUnix: number | null" in types


def test_model_manager_copy_is_checked_in_all_locales():
    result = subprocess.run(
        ["node", "tools/test_model_manager_localization.cjs"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "15 locales, 19 keys" in result.stdout


def test_model_manager_handles_nonstandard_locale_tags_for_date_and_size_formatting():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    localization = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
    assert 'function formatBytes(bytes: number, language = "en")' in app
    assert "formatAppDateTime(item.modifiedAtUnix * 1000, config.language)" in app
    assert "new Intl.NumberFormat(getIntlLocale(language)" in app
    assert 'arz: "ar-EG"' in localization
    assert 'pcm: "en-NG"' in localization
    assert "export function formatAppDateTime(" in localization
    assert "export function formatAppNumber(" in localization


def test_model_scanner_has_global_entry_directory_and_result_budgets():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    helper = _rust_function(source, "fn validate_local_model_scan_budget(")
    assert "MAX_SCANNED_ENTRIES: usize = 30_000" in helper
    assert "MAX_SCANNED_DIRECTORIES: usize = 2_000" in helper
    assert "MAX_MODEL_FILES: usize = 1_000" in helper
    assert "scanned_entries > MAX_SCANNED_ENTRIES" in helper
    assert "scanned_directories > MAX_SCANNED_DIRECTORIES" in helper
    assert "model_files > MAX_MODEL_FILES" in helper
    scan = _rust_function(source, "async fn scan_local_models(")
    assert "let mut scanned_entries = 0usize;" in scan
    assert "scanned_entries = scanned_entries.saturating_add(1);" in scan
    assert "validate_local_model_scan_budget(scanned_entries, scanned_directories, found.len())?;" in scan
    assert "found.len().saturating_add(1)" in scan
    assert "command_error(AppErrorCode::ScanLimitExceeded)" in scan
    assert "if depth > MAX_DEPTH { return Err(\"model scan depth limit exceeded\"); }" in scan
    assert 'return Err("model scan depth limit exceeded")' in scan
    assert "scanned_directories >= MAX_SCANNED_DIRECTORIES" not in scan
    assert "found.len() >= MAX_MODEL_FILES" not in scan


def test_model_scanner_has_a_real_time_budget_and_does_not_hide_unreadable_roots():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    scan = _rust_function(source, "async fn scan_local_models(")
    assert "MAX_SCAN_DURATION: std::time::Duration = std::time::Duration::from_secs(45)" in scan
    assert "std::time::Instant::now() >= scan_deadline" in scan
    assert 'return Err("model scan root is unavailable")' in scan
    assert 'map_err(|_| "model scan directory cannot be enumerated")' in scan
    assert 'command_error(AppErrorCode::ReadFailed)' in scan
    assert 'command_error(AppErrorCode::ScanLimitExceeded)' in scan


def test_model_scanner_validates_root_count_and_path_length_before_walking():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    body = _rust_function(source, "fn validate_local_model_scan_paths(")
    assert "MAX_ROOTS: usize = 64" in body
    assert "MAX_PATH_BYTES: usize = 32 * 1024" in body
    assert "paths.len() > MAX_ROOTS" in body
    assert "root_count == 0" in body
    scan = _rust_function(source, "async fn scan_local_models(")
    assert scan.index("validate_local_model_scan_paths(&paths)") < scan.index("spawn_blocking")
    assert "command_error(AppErrorCode::InvalidInput)" in scan


def test_model_scanner_preserves_case_sensitive_filesystem_identity():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    identity = _rust_function(source, "fn local_model_scan_path_identity(")
    assert "cfg!(windows)" in identity
    assert "value.to_lowercase()" in identity
    scan = _rust_function(source, "async fn scan_local_models(")
    assert "local_model_scan_path_identity(&canonical_folder)" in scan


def test_endpoint_catalog_probe_never_starts_a_managed_server_as_a_side_effect():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    discover_one = _rust_function(source, "async fn discover_models(")
    discover_all = _rust_function(source, "async fn discover_all_models(")
    for body in (discover_one, discover_all):
        assert "model_hub::discover_models(&profile).await" in body
        assert "record_model_endpoint_probe" in body
        assert "ensure_profile_server" not in body


def test_endpoint_catalog_probe_preserves_user_and_system_proxy_configuration():
    source = (ROOT / "src-tauri" / "src" / "model_hub.rs").read_text(encoding="utf-8")
    probe = _rust_function(source, "pub async fn discover_models_with_timeout(")
    assert "reqwest::Client::builder()" in probe
    assert "connect_timeout(connect_timeout)" in probe
    assert "timeout(request_timeout)" in probe
    assert "redirect(reqwest::redirect::Policy::none())" in probe
    assert ".no_" + "proxy()" not in source
    assert "Proxy::" + "none()" not in source


def test_add_connection_url_field_is_explicitly_a_url_and_documents_loopback_probe_behavior():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    field_start = app.index('className="endpoint-url-field"')
    field_end = app.index('</label>', field_start)
    field = app[field_start:field_end]
    assert 'type="url"' in field
    assert 'inputMode="url"' in field
    assert "aria-description={ui.localEndpointPlaceholder}" in field
    assert "placeholder=" not in field
    assert 'aria-describedby="model-endpoint-url-help"' in field
    assert 'const value = event.currentTarget.value' in field
    assert "setProfileDraft((current) => ({...current,baseUrl:value}))" in field
    assert "ui.endpointProbeOnlyHelp" in field



def test_adding_or_editing_a_connection_never_triggers_an_implicit_endpoint_probe():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "const initialModelProbeStartedRef = useRef(false);" in app
    effect_start = app.index("useEffect(() => {\n    if (isLoading || setupOpen || initialModelProbeStartedRef.current")
    effect_end = app.index("}, [isLoading, setupOpen, refreshAllModels]);", effect_start)
    effect = app[effect_start:effect_end]
    assert "initialModelProbeStartedRef.current = true" in effect
    assert "configRef.current.profiles.some((profile) => profile.enabled)" in effect
    assert "modelProfilesKey" not in app
    assert "Adding or editing an endpoint must never trigger an implicit network request" in effect


def test_localhost_9931_is_validated_without_requiring_remote_http_override():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    add_profile = app[app.index("const addProfile = useCallback(async () => {"):app.index("const deleteProfile = useCallback", app.index("const addProfile = useCallback(async () => {"))]
    assert "new URL(profileDraft.baseUrl.trim())" in add_profile
    assert 'endpointUrl.protocol !== "http:" && endpointUrl.protocol !== "https:"' in add_profile
    assert "const localEndpoint = isLoopbackEndpoint(endpointUrl.toString())" in add_profile
    assert 'endpointUrl.protocol === "http:" && !localEndpoint && !profileDraft.allowInsecureHttp' in add_profile
    assert "ui.urlInvalidMessage" in add_profile


def test_add_connection_panel_uses_a_single_flow_two_column_form_and_collapses_cleanly():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    final_rules = css[css.index("/* Build 47 — stable, placeholder-free Model Hub connection form."): ]
    assert ".models-page .add-profile-panel {" in final_rules
    assert "grid-template-columns: minmax(0, 1fr);" in final_rules
    assert ".models-page .add-profile-grid {" in final_rules
    assert "grid-template-columns: repeat(2, minmax(0, 1fr));" in final_rules
    assert ".profile-name-field" in final_rules
    assert ".profile-provider-field" in final_rules
    assert ".profile-api-key-field" in final_rules
    assert ".models-page .add-profile-grid .endpoint-url-input" in final_rules
    assert "@media (max-width: 760px)" in final_rules
    assert "grid-template-columns: minmax(0, 1fr);" in final_rules[final_rules.index("@media (max-width: 760px)"): ]


def test_connection_form_uses_explicit_grid_slots_and_has_no_visible_placeholder_props():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    section_start = app.index('<form className="panel add-profile-panel"')
    section_end = app.index("</form>", section_start)
    connection_form = app[section_start:section_end]
    assert "placeholder=" not in connection_form
    for class_name in (
        "profile-name-field", "profile-provider-field", "profile-protocol-field",
        "profile-model-name-field", "profile-api-key-field", "profile-policy-field",
    ):
        assert class_name in app
        assert f".{class_name}" in css
    assert 'aria-description={ui.localEndpointPlaceholder}' in app
    assert 'aria-description={ui.modelFetchFromApiPlaceholder}' in app
    assert 'aria-label={ui.chatPlaceholder}' in app


def test_add_connection_fields_have_no_visible_placeholder_or_browser_autofill_text():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    section_start = app.index('<form className="panel add-profile-panel"')
    section_end = app.index('</form>', section_start)
    form = app[section_start:section_end]
    assert 'placeholder="' not in form
    assert 'autoComplete="url"' not in form
    assert 'autoComplete="off" noValidate' in form
    for field in (
        'className="profile-name-field"',
        'className="endpoint-url-field"',
        'className="profile-model-name-field"',
        'className="profile-api-key-field"',
        'className="profile-policy-field"',
        'profile-model-path-field',
    ):
        start = form.index(field)
        end = form.index('</label>', start)
        label = form[start:end]
        assert 'placeholder=' not in label
        assert 'autoComplete="off"' in label
        assert 'autoComplete="off"' in label


def test_add_connection_form_has_one_deterministic_responsive_grid():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    final_rules = css[css.rfind('/* Build 47 — stable, placeholder-free Model Hub connection form.') :]
    assert '.profile-name-field { grid-column: 1; grid-row: 1; }' in final_rules
    assert '.profile-provider-field { grid-column: 2; grid-row: 1; }' in final_rules
    assert '.endpoint-url-field' in final_rules
    assert '@media (max-width: 760px)' in final_rules
    assert 'color: transparent !important;' in final_rules


def test_local_llama_server_alias_matches_the_saved_profile_model_identifier():
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    body = _rust_function(tasks, "fn llama_runtime_options(")
    assert 'supports("--alias")' in body
    assert 'args.extend(["--alias".into(), profile.model.trim().to_string()])' in body
    assert "configured_model_alias_is_used_only_when_the_server_supports_it" in tasks


def test_active_model_dropdown_retains_selected_id_when_catalog_has_not_loaded():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert app.count('!(modelsByProfile[activeProfile.id] ?? []).some((model) => model.id === activeProfile.model || model.name === activeProfile.model)') == 2
    assert "<option value={activeProfile.model}>{activeProfile.model}</option>" in app


def test_connection_form_final_override_uses_compact_equal_size_controls():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    final_rules = css[css.rfind("/* Build 56 — compact, consistent Model Hub connection form. */"):]
    assert "grid-template-columns: repeat(3, minmax(0, 1fr));" in final_rules
    assert "grid-template-columns: repeat(2, minmax(0, 1fr));" in final_rules
    assert 'height: 33px;\n  min-height: 33px;\n  max-height: 33px;' in final_rules
    assert "flex: 0 0 28px;" in final_rules
    assert "width: 28px;" in final_rules and "height: 28px;" in final_rules
    assert "@media (max-width: 1040px)" in final_rules
    assert "@media (max-width: 760px)" in final_rules
