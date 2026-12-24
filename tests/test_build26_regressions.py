from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_model_assessment_uses_on_demand_gpu_and_memory_snapshot_not_background_polling():
    worker = (ROOT / "python" / "az_worker.py").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "def handle_evaluate_launch_config" in worker
    assert "gpu = _read_gpu_metrics()" in worker
    assert 'const monitorRequested = section === "monitor" || liveWorkspaceOpen || liveWorkspaceDetached;' in app
    assert 'if (!monitorRequested || !isTauriRuntime()) return;' in app
    assert 'invoke<boolean>("start_system_monitor")' in app
    assert "systemMetricsHistory" in app

def test_clean_install_is_neutral_without_mutating_existing_user_image_paths():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    types = (ROOT / "src" / "types.ts").read_text(encoding="utf-8")
    assert 'enginePath: "", modelPath: ""' in types
    assert "clearObsoleteBundledImagePreset" not in app
    assert "saveAppConfig(normalizedConfig" not in app
    assert "const loadedConfig = snapshot.config" in app

def test_connection_submit_uses_localized_complete_label_and_stable_layout():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert 'className="primary-button add-profile-submit"' in app
    assert '{ui.connectionPanelTitle}' in app
    assert ".models-page .add-profile-panel > .add-profile-submit" in css

def test_russian_copy_uses_consistent_user_facing_terms():
    ui = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    loc = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
    assert "Запись обрабатывается компонентом, который вы выбрали и настроили." in ui
    assert "Входной текст передаётся через {{ASKOZERO_PROMPT}}." in ui
    assert "Добавьте в рабочий процесс узел сохранения результата" in ui
    assert '"version":"Version"' in loc

def test_first_run_and_discovered_connections_have_no_guessed_local_endpoints():
    discovery = (ROOT / "src" / "model_discovery.ts").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'baseUrl: "http://127.0.0.1:' not in discovery
    assert 'placeholder="http://127.0.0.1:' not in app
    assert 'placeholder="OPENAI_API_KEY"' not in app
    assert 'placeholder="COMFYUI_API_KEY"' not in app
    assert 'baseUrl: ""' in discovery
