from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_runtime_capability_intelligence_is_bundled_and_used_by_image_engine():
    runtime = (ROOT / "python" / "runtime_intelligence.py").read_text(encoding="utf-8")
    image = (ROOT / "python" / "image_runtime.py").read_text(encoding="utf-8")
    spec = (ROOT / "python" / "az_worker.spec").read_text(encoding="utf-8")
    assert "def inspect_engine_capabilities" in runtime
    assert "def plan_execution" in runtime
    assert "from .runtime_intelligence import inspect_engine_capabilities" in image
    assert 'inspect_engine_capabilities("stable-diffusion.cpp"' in image
    assert '"runtime_intelligence"' in spec


def test_runtime_planner_never_infers_vendor_or_combines_distinct_gpu_memory_pools():
    runtime = (ROOT / "python" / "runtime_intelligence.py").read_text(encoding="utf-8")
    assert "vendorInferenceUsed" in runtime
    assert "separate GPU memory pools are never summed" in runtime
    assert 'item.get("memoryEvidence") == "measured"' in runtime


def test_training_ui_and_runtime_use_generic_accelerator_devices_with_legacy_fallback():
    runtime = (ROOT / "python" / "training_runtime.py").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    trainer = (ROOT / "python" / "native_lora_trainer.py").read_text(encoding="utf-8")
    assert '"acceleratorDevices"' in runtime
    assert 'environment.get("acceleratorDevices")' in runtime
    assert 'trainingEnvironment?.acceleratorDevices ?? trainingEnvironment?.cudaDevices' in app
    assert '"xpu"' in app
    assert 'device.type in ("cuda", "xpu")' in trainer
    assert 'getattr(accelerator_api, "memory", accelerator_api)' in trainer


def test_xpu_catalog_is_shared_but_does_not_become_a_stable_diffusion_default():
    py = (ROOT / "python" / "compute_backends.py").read_text(encoding="utf-8")
    ts = (ROOT / "src" / "compute_backends.ts").read_text(encoding="utf-8")
    rust = (ROOT / "src-tauri" / "src" / "compute_backends.rs").read_text(encoding="utf-8")
    assert '{"id": "xpu"' in py
    assert '"xpu"' in ts
    assert '"xpu"' in rust
    assert '"pytorch_native_trainer"' in py
    assert '"xpu"' not in ts[ts.index("export const IMAGE_BACKEND_OPTIONS"):]


def test_light_theme_r23_overrides_are_scoped_and_preserve_dark_theme():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = css[css.index("/* Build 115 R23 — final Light Blue component consistency pass."):]
    assert '.app-shell[data-theme="light-blue"] .welcome-panel' in block
    assert '.app-shell[data-theme="light-blue"] .live-workspace-dock' in block
    assert '.app-shell[data-theme="light-blue"] .toast-message.error' in block
    assert '.app-shell[data-theme="dark-emerald"]' not in block
    assert '.app-shell[data-theme="light-blue"] .live-workspace-log' in block


def test_image_oom_recovery_retries_original_size_before_resolution_reduction():
    image = (ROOT / "python" / "image_runtime.py").read_text(encoding="utf-8")
    assert "retrying the same resolution with the engine-advertised CPU offload option" in image
    assert 'can_retry_offload = "--offload-to-cpu" in supported_options and not base_offload' in image
    assert 'self.compute_backend == "auto"' in image
    assert '"cpu" in advertised_backend_choices' in image
    assert 'active_backend_args = ["--backend", "cpu"] if cpu_backend_attempt else backend_args' in image
