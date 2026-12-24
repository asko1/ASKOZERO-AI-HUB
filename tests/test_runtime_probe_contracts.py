from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_monitor_configuration_is_removed_without_breaking_legacy_config_loading():
    types = (ROOT / "src" / "types.ts").read_text(encoding="utf-8")
    config = (ROOT / "src-tauri" / "src" / "config.rs").read_text(encoding="utf-8")
    assert "version: 13," in types
    assert "monitorSections" not in types
    assert "version: 13," in config
    assert "pub monitor_sections" not in config
    assert '"monitorSections".into()' in config
    assert 'serialized.get("monitorSections").is_none()' in config
    assert 'self.video.provider_id = "workflow_api".into()' in config
    assert 'self.audio.provider_id = "workflow_api".into()' in config


def test_probe_fingerprint_covers_connection_and_selection_identity():
    source = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    start = source.index("function profileProbeFingerprint")
    end = source.index("\n}", start)
    function = source[start:end]
    for field in ("providerId", "apiProtocol", "baseUrl", "apiKeyEnv", "model", "enabled"):
        assert field in function


def test_endpoint_discovery_does_not_claim_model_load_or_generation():
    source = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    start = source.index("const refreshProfileModels")
    end = source.index("const refreshAllModels", start)
    function = source[start:end]
    assert 'modelLoad: "not_verified"' in function
    assert 'generation: "not_tested"' in function
    assert "A model listed by the endpoint is not proof that it is loaded." in function


def test_probe_refresh_ignores_stale_results_and_releases_the_old_spinner():
    source = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "const profileProbeRequestRef = useRef<Record<string, number>>({});" in source
    start = source.index("const refreshProfileModels")
    end = source.index("const refreshAllModels", start)
    function = source[start:end]
    assert "const requestId = (profileProbeRequestRef.current[profile.id] ?? 0) + 1;" in function
    assert "const isLatestRequest = () => profileProbeRequestRef.current[profile.id] === requestId;" in function
    assert "const releaseStaleCheckingState = () =>" in function
    assert 'next[profile.id] = "not_checked"' in function
    assert "if (!stillCurrent()) {" in function
    assert "releaseStaleCheckingState();" in function
    # Stale endpoint failures are discarded instead of surfacing misleading notifications.
    assert "return { models: [], applied: false };" in function


def test_probe_request_tokens_prevent_older_calls_from_clearing_newer_check_state():
    source = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    body = source.split("const refreshProfileModels", 1)[1].split("const refreshAllModels", 1)[0]
    assert "if (!isLatestRequest()) return;" in body
    assert "if (old[profile.id] !== \"checking\") return old;" in body
    assert "if (!stillCurrent()) {" in body


def test_all_model_refresh_paths_are_probe_only_and_never_start_a_managed_server():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "const refreshAllModels = useCallback(async () => {" in app
    refresh = app.split("const refreshProfileModels", 1)[1].split("const refreshAllModels", 1)[0]
    assert 'invoke<ModelInfo[]>("discover_models"' in refresh
    assert 'invoke<ModelInfo[]>("start_profile_and_discover_models"' not in refresh
    assert 'get_managed_llama_server_status' in refresh
    assert 'onClick={() => void refreshAllModels()}' in app
    discover = rust.split("async fn discover_models", 1)[1].split("async fn start_profile_and_discover_models", 1)[0]
    assert "model_hub::discover_models(&profile).await" in discover
    assert "ensure_profile_server" not in discover
