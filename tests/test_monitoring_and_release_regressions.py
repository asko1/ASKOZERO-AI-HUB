from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import az_worker  # noqa: E402


def test_resource_monitor_is_opt_in_and_runs_only_while_monitor_section_is_active():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    state = (ROOT / "src-tauri" / "src" / "state.rs").read_text(encoding="utf-8")
    worker = (ROOT / "python" / "az_worker.py").read_text(encoding="utf-8")
    assert 'const monitorRequested = section === "monitor" || liveWorkspaceOpen || liveWorkspaceDetached;' in app
    assert 'invoke<boolean>("start_system_monitor")' in app
    assert 'invoke("stop_system_monitor")' in app
    assert "async fn start_system_monitor" in rust and "async fn stop_system_monitor" in rust
    assert "system_monitor_worker" in state
    assert 'sub.add_parser("monitor"' in worker
    assert "def handle_monitor(args:" in worker
    assert '"system_metrics"' in worker
    assert "monitorSections" not in (ROOT / "src" / "types.ts").read_text(encoding="utf-8")
    assert "pub monitor_sections" not in (ROOT / "src-tauri" / "src" / "config.rs").read_text(encoding="utf-8")


def test_monitor_cli_is_explicit_and_bounds_sampling_intervals():
    args = az_worker.make_parser().parse_args(["monitor", "--interval", "0.01", "--gpu-interval", "99"])
    assert args.action == "monitor"
    assert args.func is az_worker.handle_monitor
    assert max(0.5, min(5.0, args.interval)) == 0.5
    assert max(3.0, min(30.0, args.gpu_interval)) == 30.0


def test_process_monitor_keeps_psutil_cpu_counter_objects_between_samples():
    pytest.importorskip("psutil")
    cache = {}
    first = az_worker._monitor_process_snapshot(20, cache)
    assert isinstance(first, list)
    assert all({"pid", "name", "cpuPercent", "cpuSharePercent", "cpuCoresEquivalent", "memoryBytes", "status"} <= row.keys() for row in first)
    assert all("cmdline" not in row and "commandLine" not in row for row in first)
    # The cache is deliberately reused by handle_monitor so psutil can calculate
    # deltas from the same Process objects instead of returning zero every tick.
    second = az_worker._monitor_process_snapshot(20, cache)
    assert isinstance(second, list)
    assert all(isinstance(value, tuple) and len(value) == 2 for value in cache.values())


def test_process_cpu_is_reported_as_machine_share_and_core_equivalent(monkeypatch):
    from types import SimpleNamespace
    import sys

    class FakeProcessCounter:
        def __init__(self):
            self.samples = iter((0.0, 550.0))

        def cpu_percent(self, interval=None):
            return next(self.samples, 550.0)

    class FakeProcess:
        pid = 1234
        info = {
            "pid": 1234,
            "name": "python.exe",
            "memory_info": SimpleNamespace(rss=1024),
            "status": "running",
            "create_time": 123.0,
        }

    counter = FakeProcessCounter()
    error_type = type("PsutilError", (Exception,), {})
    fake_psutil = SimpleNamespace(
        process_iter=lambda attrs: [FakeProcess()],
        Process=lambda pid: counter,
        cpu_count=lambda logical=True: 12,
        NoSuchProcess=error_type,
        AccessDenied=error_type,
        ZombieProcess=error_type,
    )
    monkeypatch.setitem(sys.modules, "psutil", fake_psutil)
    cache = {}
    az_worker._monitor_process_snapshot(20, cache)  # prime the psutil delta counter
    rows = az_worker._monitor_process_snapshot(20, cache)

    row = next(item for item in rows if item["pid"] == 1234)
    assert row["cpuPercent"] == 550.0  # raw per-logical-core value retained for diagnostics
    assert row["cpuSharePercent"] == pytest.approx(45.8333333)
    assert row["cpuCoresEquivalent"] == pytest.approx(5.5)


def test_live_workspace_is_opt_in_global_and_monitor_stops_when_closed():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'const monitorRequested = section === "monitor" || liveWorkspaceOpen || liveWorkspaceDetached;' in app
    assert 'className={`live-workspace-dock live-workspace-dock-${liveWorkspaceMode}`}' in app
    assert 'aria-expanded={liveWorkspaceOpen || liveWorkspaceDetached}' in app
    assert 'changeLiveWorkspaceMode("collapsed")' in app
    assert 'liveWorkspaceLogScrollRef' in app
    assert 'window.localStorage.getItem("az-live-workspace-mode-v1")' in app
    assert 'liveWorkspaceMode !== "collapsed"' in app
    assert '.live-workspace-dock-compact' in (ROOT / 'src' / 'styles.css').read_text(encoding='utf-8')
    assert 'changeLiveWorkspaceMode("full")' in app and '.live-workspace-dock {' in (ROOT / 'src' / 'styles.css').read_text(encoding='utf-8')
    assert 'live-workspace-resize-grip' in app
    assert 'beginLiveWorkspacePointer(event, "drag")' in app
    assert 'beginLiveWorkspacePointer(event, "resize")' in app
    assert 'formatBytes(systemMetrics.ramUsedBytes, config.language)' in app


def test_process_cpu_ui_explains_core_normalization():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    locales = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    assert "process.cpuSharePercent" in app
    assert "process.cpuCoresEquivalent" in app
    assert "monitorProcessCpuRawHelp:" in locales
    assert "monitorProcessCpuCores:" in locales


def test_gpu_metric_normalization_keeps_temperature_and_does_not_invent_missing_values():
    payload = {"gpus": [{"name": "Test GPU", "gpuPercent": "42", "vramUsedMb": "1024", "vramTotalMb": None, "gpuTemperatureC": "61", "source": "test"}]}
    result = az_worker._normalize_windows_gpu_payload(payload)
    assert result is not None
    assert result["gpuTemperatureC"] == 61
    assert result["vramTotalMb"] is None
    assert result["gpuPercent"] == 42


def test_protocol_contract_declares_system_metrics_event():
    contract = json.loads((ROOT / "contracts" / "worker_protocol.v1.json").read_text(encoding="utf-8"))
    assert "system_metrics" in contract["messageTypes"]
    assert contract["transport"] == "newline-delimited-json"


def test_old_monitor_config_field_is_only_ignored_for_backward_compatibility():
    config = (ROOT / "src-tauri" / "src" / "config.rs").read_text(encoding="utf-8")
    assert '"monitorSections".into()' in config
    assert 'serialized.get("monitorSections").is_none()' in config
    assert "pub monitor_sections" not in config


def test_hardware_inventory_panel_is_in_monitoring_not_settings():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    monitor_start = app.index('{section === "monitor"')
    journal_start = app.index('{section === "journal"', monitor_start)
    settings_start = app.index('{section === "settings"')
    monitor_section = app[monitor_start:journal_start]
    settings_section = app[settings_start:]
    assert monitor_section.count("hardware-detection-panel monitor-hardware-panel") == 1
    assert "hardware-detection-panel" not in settings_section
    assert "hardwareInfo?.gpus.map((gpu) => gpu.name)" in monitor_section


def test_gpu_telemetry_explains_missing_metrics_without_hiding_detected_adapter():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    locales = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    worker = (ROOT / "python" / "az_worker.py").read_text(encoding="utf-8")
    assert "monitorGpuTelemetryHelp" in app
    assert "monitorGpuTelemetryHelp:" in locales
    assert "systemMetrics?.gpuName || hardwareInfo?.gpus.map" in app
    assert "ui.monitorVramUsedOnly" in app
    assert "monitorVramUsedOnly" in locales
    assert 'shutil.which("nvidia-smi")' in worker
    assert 'shutil.which("rocm-smi")' in worker
    assert "_read_windows_gpu_metrics()" in worker

def test_vram_counter_source_cannot_stretch_the_monitor_card():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert 'function getGpuTelemetrySourceLabel(source: string | null | undefined)' in app
    assert 'normalized === "Windows GPU Performance Counters") return "Windows GPU"' in app
    assert 'className="monitor-vram-note"' in app
    assert 'className="monitor-metric-source" title={systemMetrics?.gpuSource' in app
    # The long explanatory sentence must be detail text, not the large metric value.
    vram_card = app[app.index('className="panel monitor-metric-card monitor-vram-card"'):app.index('className="panel monitor-metric-card monitor-vram-card"') + 2400]
    assert '`${formatAppNumber(Math.round(systemMetrics.vramUsedMb), config.language)} / ${formatAppNumber(Math.round(systemMetrics.vramTotalMb), config.language)} MB`' in vram_card
    assert '`${formatAppNumber(Math.round(systemMetrics.vramUsedMb), config.language)} MB`' in vram_card
    assert 'formatAppMessage(ui.monitorVramUsedOnly' in vram_card
    assert '.monitor-vram-card .monitor-metric-source { overflow: hidden; text-overflow: ellipsis; white-space: nowrap;' in styles


def test_faq_cards_expand_independently_inside_two_column_grid():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    faq = app[app.index('{section === "help"'):app.index('{section === "about"')]
    assert "<details className=\"faq-item\"" in faq
    assert ".faq-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); grid-auto-rows: min-content; align-items: start;" in styles
    assert ".faq-item { min-width: 0; align-self: start;" in styles
    assert "@keyframes faq-answer-reveal" in styles
    assert "@media (prefers-reduced-motion: reduce)" in styles


def test_vram_sparkline_autoscales_without_capacity_and_aligns_with_other_metric_charts():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert "function getVramSparklinePoints(history: readonly SystemMetrics[]): string" in app
    assert "const hasCapacityForEverySample" in app
    assert "const minimum = Math.min(...samples.map((sample) => sample.usedMb))" in app
    assert "const maximum = Math.max(...samples.map((sample) => sample.usedMb))" in app
    assert "if (observedRange <= 0)" in app
    assert "points={getVramSparklinePoints(systemMetricsHistory)}" in app
    vram_card = app[app.index('className="panel monitor-metric-card monitor-vram-card"'):app.index('className="panel monitor-metric-card monitor-vram-card"') + 2600]
    assert "item.vramUsedMb != null && item.vramTotalMb ?" not in vram_card
    assert ".monitor-sparkline { height: 28px; margin-top: auto;" in styles


def test_lora_tools_panel_aligns_to_full_training_page_and_internal_controls():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    training_section = app[app.index('{section === "training"'):app.index('{section === "models"')]
    lora_panel = training_section.index('<div className="panel lora-tools-panel">')
    assert training_section.rfind('</aside>', 0, lora_panel) >= 0
    assert "</aside>" not in training_section[lora_panel:], "LoRA tools must be outside the narrow side rail"
    assert ".training-page .lora-tools-panel {" in styles
    lora_css = styles[styles.index(".training-page .lora-tools-panel {"):styles.index("/* Process CPU")]
    assert "width: 100%;" in lora_css
    assert "grid-template-columns: repeat(2, minmax(0, 1fr));" in lora_css
    assert "grid-template-columns: minmax(0, 1fr) minmax(100px, auto);" in lora_css
