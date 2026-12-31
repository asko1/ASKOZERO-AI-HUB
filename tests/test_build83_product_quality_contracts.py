"""Build 83 regression guards for endpoint, training UX and app navigation."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_model_refresh_is_probe_only_and_explicit_start_is_not_called_from_refresh():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    start = app.index("const refreshProfileModels = useCallback")
    end = app.index("const refreshLlamaServerStatus = useCallback", start)
    refresh = app[start:end]
    assert 'invoke<ModelInfo[]>("discover_models"' in refresh
    assert 'get_managed_llama_server_status' in refresh
    assert "start_profile_and_discover_models" not in refresh
    assert 'controlLlamaServer(profile, "start")' not in refresh
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    command_start = rust.index("async fn discover_models(")
    command = rust[command_start:rust.index("#[tauri::command]", command_start)]
    assert "model_hub::discover_models(&profile).await" in command
    assert "ensure_profile_server" not in command


def test_native_trainer_compute_selection_matches_actual_runtime_support():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    trainer = (ROOT / "python" / "native_lora_trainer.py").read_text(encoding="utf-8")
    runtime = (ROOT / "python" / "training_runtime.py").read_text(encoding="utf-8")
    # The selector is vendor-neutral: each device receives the canonical
    # prefix from its runtime API (CUDA/ROCm/HIP/XPU), while CPU remains available.
    assert "trainingAcceleratorDevices" in app
    assert 'option value="cpu"' in app
    assert 'const devicePrefix = deviceBackend === "rocm_hip" ? "rocm_hip" : deviceBackend === "xpu" ? "xpu" : "cuda"' in app
    assert 'value={`${devicePrefix}:${device.index}`}' in app
    assert 'trainingTorchBackend === "rocm_hip"' in app
    assert 'requestedPrefix === "xpu"' in app
    assert "gpuMemoryFraction" in app and "cpuThreads" in app
    assert "resolve_torch_training_device" in trainer
    assert "probe_torch_runtime" in trainer
    assert "model.to(device)" in trainer
    assert 'getattr(torch, device.type, None)' in trainer
    assert 'getattr(memory_api, "set_per_process_memory_fraction", None)' in trainer
    assert 'requested_device.split(":", 1)' in runtime
    catalog = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    assert "trainingComputeHybridNote:" in catalog


def test_auto_accelerator_selection_can_edit_memory_budget_when_runtime_exists():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'selectedTrainingDevice === "auto" && trainingAcceleratorDevices.length > 0' in app
    assert 'disabled={!trainingUsesAccelerator}' in app


def test_training_card_groups_compatibility_dataset_and_status_in_one_panel():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    start = app.index('<div className="training-validation-panel">')
    end = app.index("</div>\n                  {trainingCapabilities?.engine?.environment", start)
    panel = app[start:end]
    assert "checkCompatibility" in panel
    assert "trainingDemoDatasetCount" in panel
    assert "trainingCreateDemoDataset" in panel
    assert "training-validation-status" in panel
    assert "min={1} max={128}" in panel


def test_navigation_faq_tab_has_all_required_sections():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert '{ id: "help", icon: "book" }' in app
    faq = app[app.index('{section === "help"'):app.index('{section === "about"')]
    for key in (
        "faqChatTitle", "faqModelsTitle", "faqRefreshTitle", "faqMediaTitle",
        "faqVoiceTitle", "faqTrainingTitle", "faqJournalTitle", "faqSettingsTitle",
    ):
        assert key in faq


def test_server_settings_and_connection_fields_have_short_tooltips():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    keys = (
        "llamaServerPathTooltip", "llamaModelFileTooltip", "llamaContextTooltip",
        "llamaGpuLayersTooltip", "llamaThreadsTooltip", "llamaBatchThreadsTooltip",
        "llamaBatchSizeTooltip", "llamaMicrobatchSizeTooltip", "llamaDeviceTooltip",
        "llamaFlashAttentionTooltip", "llamaFitTooltip", "llamaLoadModeTooltip",
        "llamaKvCacheKTooltip", "llamaKvCacheVTooltip", "llamaKvOffloadTooltip",
        "llamaMoeCpuLayersTooltip", "llamaMoeGpuCacheTooltip", "llamaMoeAllExpertsTooltip",
        "apiKeyEnvironmentTooltip", "policyNoteTooltip",
    )
    for key in keys:
        assert key in app


def test_add_connection_button_is_in_same_grid_as_api_environment_and_policy_note():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    start = app.index('<div className="add-profile-grid">')
    end = app.index('</div><div className="add-profile-note">', start)
    form_grid = app[start:end]
    for field in ("profile-api-key-field", "profile-policy-field", "profile-submit-field"):
        assert field in form_grid
    assert ".models-page .add-profile-grid > .profile-submit-field" in css
    assert "grid-column: 4" in css[css.index(".models-page .add-profile-grid > .profile-submit-field"):]


def test_assessment_uses_exact_tauri_argument_casing():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    start = app.index("const assessLocalModel = useCallback")
    end = app.index("const completeFirstRun = useCallback", start)
    call = app[start:end]
    assert "moeCacheMib: Math.max(0, Math.trunc(Number(selected.moeCacheMiB) || 0))" in call
    assert "moeCacheMiB: selected.moeCacheMiB" not in call


def test_demo_dataset_range_and_defaults_remain_bounded_and_truthful():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "useState(12)" in app
    assert "min={1} max={128}" in app
    assert "const TRAINING_DEMO_SAMPLES: [(&str, &str); 128]" in rust
    assert "setTrainingDemoDatasetInfo({ examples: result.examples, format: result.format || \"chatml\" })" in app
