import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import az_worker  # noqa: E402


class WorkerProtocolTests(unittest.TestCase):
    def test_argparse_flag_discovery_ignores_comments(self):
        source = "import argparse\np = argparse.ArgumentParser()\n# p.add_argument('--qlora', action='store_true')\np.add_argument('--resume-from-checkpoint', type=str)\np.add_argument('--cpu', action='store_true')"
        self.assertEqual(az_worker.declared_flags(source), {"--resume-from-checkpoint", "--cpu"})

    def test_argparse_method_choices_are_detected_only_when_literal(self):
        source = "import argparse\np=argparse.ArgumentParser()\np.add_argument('--method', choices=('LoRA','DoRA','Full Fine-Tuning'))"
        self.assertEqual(az_worker.flag_choices(source, "--method"), ["LoRA", "DoRA", "Full Fine-Tuning"])
        self.assertEqual(az_worker.flag_choices(source, "--missing"), [])

    def test_flag_value_detection(self):
        source = "import argparse\np = argparse.ArgumentParser()\np.add_argument('--qlora', action='store_true')\np.add_argument('--resume', type=str)"
        self.assertFalse(az_worker.flag_takes_value(source, "--qlora"))
        self.assertTrue(az_worker.flag_takes_value(source, "--resume"))
        self.assertIsNone(az_worker.flag_takes_value(source, "--missing"))

    def test_training_pipeline_inspection_reads_normal_python_source(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as directory:
            pipeline = Path(directory) / "train.py"
            pipeline.write_text(
                "import argparse\nparser = argparse.ArgumentParser()\nparser.add_argument('--epochs', type=int)\n",
                encoding="utf-8",
            )
            stream = io.StringIO()
            with redirect_stdout(stream):
                result = az_worker.handle_inspect(SimpleNamespace(pipeline=str(pipeline)))

        payload = json.loads(stream.getvalue())
        self.assertEqual(result, 0)
        self.assertEqual(payload["type"], "capabilities")
        self.assertIn("--epochs", payload["flags"])

    def test_training_pipeline_inspection_rejects_non_python_files(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as directory:
            pipeline = Path(directory) / "train.txt"
            pipeline.write_text("not a Python pipeline", encoding="utf-8")
            stream = io.StringIO()
            with redirect_stdout(stream):
                result = az_worker.handle_inspect(SimpleNamespace(pipeline=str(pipeline)))

        payload = json.loads(stream.getvalue())
        self.assertEqual(result, 2)
        self.assertEqual(payload["type"], "error")
        self.assertEqual(payload["errorCode"], "invalid_input")
        self.assertIn("расширением .py", payload["message"])

    def test_training_pipeline_inspection_missing_file_uses_not_found_contract(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as directory:
            pipeline = Path(directory) / "missing.py"
            stream = io.StringIO()
            with redirect_stdout(stream):
                result = az_worker.handle_inspect(SimpleNamespace(pipeline=str(pipeline)))

        payload = json.loads(stream.getvalue())
        self.assertEqual(result, 2)
        self.assertEqual(payload["errorCode"], "not_found")

    def test_training_pipeline_inspection_rejects_oversized_source_before_full_read(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as directory:
            pipeline = Path(directory) / "train.py"
            pipeline.write_bytes(b"0123456789")
            stream = io.StringIO()
            with patch.object(az_worker, "MAX_TRAINING_PIPELINE_SOURCE_BYTES", 8), redirect_stdout(stream):
                result = az_worker.handle_inspect(SimpleNamespace(pipeline=str(pipeline)))

        payload = json.loads(stream.getvalue())
        self.assertEqual(result, 2)
        self.assertEqual(payload["type"], "error")
        self.assertEqual(payload["errorCode"], "resource_exhausted")
        self.assertIn("16 МиБ", payload["message"])

    def test_worker_json_protocol_is_ascii_safe_for_windows_code_pages(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            az_worker.emit("test", message="Проверка русской строки — ASKOZERO")
        line = stream.getvalue().strip()
        self.assertTrue(line.isascii())
        payload = json.loads(line)
        self.assertEqual(payload["message"], "Проверка русской строки — ASKOZERO")

    def test_worker_error_events_emit_stable_versioned_error_codes(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            az_worker.emit("error", message="CUDA out of video memory")
        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["errorNamespace"], "askozero.worker-error")
        self.assertEqual(payload["errorVersion"], 1)
        self.assertEqual(payload["errorCode"], "resource_exhausted")
        self.assertEqual(payload["message"], "CUDA out of video memory")

    def test_vram_fallback_messages_use_existing_localized_worker_envelope(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            az_worker.emit(
                "log", level="warning", messageKey="imageVramFallback",
                messageValueA=768, messageValueB=768,
            )
        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["type"], "log")
        self.assertEqual(payload["messageNamespace"], "askozero.worker-message")
        self.assertEqual(payload["messageVersion"], 1)
        self.assertEqual(payload["messageKey"], "imageVramFallback")
        self.assertEqual(payload["messageValueA"], 768)
        self.assertEqual(payload["messageValueB"], 768)
        self.assertEqual(payload["protocolNamespace"], az_worker.WORKER_PROTOCOL_NAMESPACE)
        self.assertEqual(payload["protocolVersion"], az_worker.WORKER_PROTOCOL_VERSION)

    def test_worker_error_classifier_covers_runtime_dependencies_and_processes(self):
        cases = {
            "insufficient VRAM": "resource_exhausted",
            "Не хватает видеопамяти": "resource_exhausted",
            "No module named 'torch'": "dependency_missing",
            "Отсутствует необходимый компонент или пакет Python. Установите и повторите попытку.": "dependency_missing",
            "Системные показатели недоступны: отсутствует psutil и не сработал системный резервный сборщик.": "dependency_missing",
            "PermissionError: access denied": "permission_denied",
            "Connection refused": "network_unavailable",
            "Model generation failed": "process_failed",
            "Не удалось получить системные показатели: unknown": "process_failed",
            "HTTP 401 Unauthorized": "permission_denied",
            "HTTP 404 Not Found": "not_found",
            "Не удалось найти запрошенный файл, модель, профиль или ресурс.": "not_found",
            "Профиль не найден: local-profile": "not_found",
            "The requested model could not be found.": "not_found",
            "Unable to locate the requested resource.": "not_found",
            "HTTP 429 rate limit": "rate_limited",
            "HTTP 503 service unavailable": "network_unavailable",
            "HTTP 504 gateway timeout": "timeout",
            "В выбранной папке найдены веса в нескольких отдельных каталогах. Укажите файл модели или папку одного набора весов.": "invalid_input",
            "Набор файлов модели неполный или содержит повторяющиеся части.": "invalid_input",
            "В папке смешаны части модели и отдельные файлы.": "invalid_input",
            "Multiple model variants were found in the selected directory.": "invalid_input",
            "An unrelated diagnostic": "unknown",
        }
        for message, expected in cases.items():
            with self.subTest(message=message):
                self.assertEqual(az_worker.classify_worker_error(message), expected)

    def test_error_level_log_events_receive_the_same_localizable_contract(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            az_worker.emit("log", level="error", message="Ошибка генерации: backend failed")
        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["errorNamespace"], "askozero.worker-error")
        self.assertEqual(payload["errorVersion"], 1)
        self.assertEqual(payload["errorCode"], "process_failed")

    def test_worker_progress_messages_emit_versioned_localization_contract(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            az_worker.emit("progress", progress=25.0, messageKey="trainingStep", messageValueA=2, messageValueB=8)
        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["messageNamespace"], "askozero.worker-message")
        self.assertEqual(payload["messageVersion"], 1)
        self.assertEqual(payload["messageKey"], "trainingStep")

        frame_stream = io.StringIO()
        with redirect_stdout(frame_stream):
            az_worker.emit("log", level="info", messageKey="frameCreated", messageValueA=1, messageValueB=3)
        frame_payload = json.loads(frame_stream.getvalue())
        self.assertEqual(frame_payload["messageKey"], "frameCreated")
        self.assertEqual(frame_payload["messageNamespace"], "askozero.worker-message")
        self.assertEqual(payload["messageValueA"], 2)
        self.assertEqual(payload["messageValueB"], 8)

    def test_diagnostic_cleanup_warning_uses_localized_worker_message_key_and_keeps_detail(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            az_worker.emit("log", level="warning", messageKey="diagnosticFileCleanupFailed", diagnostic="frame-001.png: access denied")
        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["messageNamespace"], "askozero.worker-message")
        self.assertEqual(payload["messageVersion"], 1)
        self.assertEqual(payload["messageKey"], "diagnosticFileCleanupFailed")
        self.assertEqual(payload["diagnostic"], "frame-001.png: access denied")

    def test_comfy_queue_messages_use_localized_worker_keys(self):
        for key in ("videoTaskQueued", "audioTaskQueued"):
            stream = io.StringIO()
            with redirect_stdout(stream):
                az_worker.emit("log", level="info", messageKey=key)
            payload = json.loads(stream.getvalue())
            self.assertEqual(payload["messageNamespace"], "askozero.worker-message")
            self.assertEqual(payload["messageVersion"], 1)
            self.assertEqual(payload["messageKey"], key)
            self.assertNotIn("message", payload)

    def test_worker_rejects_unknown_or_unsafe_message_keys_and_bounds_parameters(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            az_worker.emit("stage", messageKey="../../secret", messageValueA=2)
        payload = json.loads(stream.getvalue())
        self.assertNotIn("messageNamespace", payload)
        self.assertNotIn("messageKey", payload)
        stream = io.StringIO()
        with redirect_stdout(stream):
            az_worker.emit("stage", messageKey="trainingStep", messageValueA=2_000_000, messageValueB=8)
        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["messageNamespace"], "askozero.worker-message")
        self.assertNotIn("messageValueA", payload)
        self.assertEqual(payload["messageValueB"], 8)

    def test_non_error_worker_events_do_not_receive_error_contract(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            az_worker.emit("log", message="normal progress")
        payload = json.loads(stream.getvalue())
        self.assertNotIn("errorNamespace", payload)
        self.assertNotIn("errorCode", payload)

    def test_hardware_telemetry_includes_cpu_identity(self):
        telemetry = az_worker._build_launch_telemetry({
            "cpuName": "AMD Ryzen 5 7500F 6-Core Processor",
            "cpuArchitecture": "x64",
            "physicalCores": 6,
            "logicalCores": 12,
        })
        self.assertEqual(telemetry["cpuName"], "AMD Ryzen 5 7500F 6-Core Processor")
        self.assertEqual(telemetry["cpuArchitecture"], "x64")

    def test_metric_number_parsing(self):
        self.assertEqual(az_worker._parse_metric_number("62.5 %"), 62.5)
        self.assertEqual(az_worker._parse_metric_number("1024 MB"), 1024.0)
        self.assertIsNone(az_worker._parse_metric_number("N/A"))

    def test_gpu_fallback_is_explicit_not_fabricated(self):
        # Block every supported telemetry provider. On Windows, GPU counters
        # may be available even when nvidia-smi/rocm-smi are absent, so mocking
        # shutil.which() alone does not mean that no GPU metrics can be read.
        with patch.object(az_worker.shutil, "which", return_value=None), \
             patch.object(az_worker, "_read_windows_gpu_metrics", return_value=None):
            value = az_worker._read_gpu_metrics()
        self.assertFalse(value["gpuAvailable"])
        self.assertIsNone(value["gpuPercent"])
        self.assertIsNone(value["vramTotalMb"])
        self.assertIn("не удалось прочитать", value["gpuMessage"])

    def test_gpu_uses_windows_counters_when_vendor_cli_is_missing(self):
        windows_payload = {
            "gpuAvailable": True,
            "gpuName": "Windows Adapter",
            "gpuPercent": 42.0,
            "vramUsedMb": 1024.0,
            "vramTotalMb": None,
            "gpuSource": "Windows GPU Performance Counters",
            "gpuMessage": "Windows GPU counters are available.",
            "gpuDevices": [],
        }
        with patch.object(az_worker.shutil, "which", return_value=None), \
             patch.object(az_worker, "_read_windows_gpu_metrics", return_value=windows_payload) as windows_reader:
            value = az_worker._read_gpu_metrics()
        windows_reader.assert_called_once_with()
        self.assertTrue(value["gpuAvailable"])
        self.assertEqual(value["gpuName"], "Windows Adapter")
        self.assertEqual(value["gpuPercent"], 42.0)


    def test_windows_gpu_counter_payload_keeps_unknown_capacity_unknown(self):
        value = az_worker._normalize_windows_gpu_payload({
            "gpus": [
                {"name": "Adapter A", "gpuPercent": 31, "vramUsedMb": 1024, "vramTotalMb": None,
                 "source": "Windows GPU Performance Counters", "detail": "busiest engine"},
                {"name": "Adapter B", "gpuPercent": 72, "vramUsedMb": 2048, "vramTotalMb": None,
                 "source": "Windows GPU Performance Counters", "detail": "busiest engine"},
            ]
        })
        self.assertIsNotNone(value)
        self.assertTrue(value["gpuAvailable"])
        self.assertEqual(value["gpuName"], "Adapter B")
        self.assertEqual(value["gpuPercent"], 72)
        self.assertEqual(value["vramUsedMb"], 2048)
        self.assertIsNone(value["vramTotalMb"])
        self.assertEqual(len(value["gpuDevices"]), 2)

    def test_windows_gpu_counter_payload_does_not_invent_utilization(self):
        value = az_worker._normalize_windows_gpu_payload({
            "gpus": [{"name": "Adapter", "gpuPercent": None, "vramUsedMb": 512, "vramTotalMb": None}]
        })
        self.assertIsNotNone(value)
        self.assertFalse(value["gpuAvailable"])
        self.assertIsNone(value["gpuPercent"])
        self.assertEqual(value["vramUsedMb"], 512)

    def test_windows_gpu_counter_script_isolates_engine_and_memory_provider_failures(self):
        script = az_worker._windows_gpu_counter_script()
        self.assertIn("$ErrorActionPreference = 'Stop'", script)
        self.assertIn("$engineRows = @(Get-CimInstance", script)
        self.assertIn("$memoryRows = @(Get-CimInstance", script)
        self.assertIn("GPU Engine counters are unavailable.", script)
        self.assertIn("GPU Adapter Memory counters are unavailable.", script)
        self.assertGreaterEqual(script.count("-ErrorAction Stop"), 3)
        self.assertIn("warnings = @($counterWarnings.ToArray())", script)

    def test_windows_gpu_counter_reader_accepts_final_json_after_diagnostic_line(self):
        from types import SimpleNamespace

        completed = SimpleNamespace(
            returncode=1,
            stdout='WARNING: GPU Engine counter provider is warming up.\n'
                   '{"gpus":[{"name":"AMD Adapter","gpuPercent":24,"vramUsedMb":768,"vramTotalMb":null}],"warnings":[]}',
        )
        with patch.object(az_worker.os, "name", "nt"), \
             patch.object(az_worker.subprocess, "run", return_value=completed) as run:
            value = az_worker._read_windows_gpu_metrics()
        self.assertIsNotNone(value)
        self.assertEqual(value["gpuName"], "AMD Adapter")
        self.assertEqual(value["gpuPercent"], 24)
        self.assertEqual(value["vramUsedMb"], 768)
        kwargs = run.call_args.kwargs
        self.assertEqual(kwargs["timeout"], 8.0)
        self.assertIs(kwargs["stdin"], az_worker.subprocess.DEVNULL)

    def test_fresh_training_cli_does_not_preselect_a_base_model(self):
        args = az_worker.make_parser().parse_args(["train", "--workspace", "workspace"])
        self.assertEqual(args.base_model, "")

    def test_training_worker_stops_with_clear_error_when_base_model_is_missing(self):
        from types import SimpleNamespace
        with patch.object(az_worker, "emit") as emit:
            result = az_worker.handle_train(SimpleNamespace(base_model=""))
        self.assertEqual(result, 2)
        self.assertIn("Не выбрана базовая модель", emit.call_args.kwargs["message"])

    def test_generation_failure_does_not_report_waiting_as_root_cause(self):
        detail = az_worker._generation_failure_detail((), "Ожидание ()")
        self.assertIn("не вернул причину ошибки", detail)
        self.assertIn("stderr", detail)
        self.assertEqual(az_worker._generation_failure_detail("File not found", "failed"), "File not found")

    def test_generation_failure_classifies_vulkan_device_memory_errors(self):
        detail = az_worker._generation_failure_detail(
            "sd-cli завершился с кодом 1: ggml_vulkan: Device memory allocation of size 79762432 failed; ErrorOutOfDeviceMemory",
            "flux segment 22/59 failed during weight preparation",
        )
        self.assertIn("Недостаточно доступной видеопамяти", detail)
        self.assertIn("76.1 МиБ", detail)
        self.assertIn("квантованную модель", detail)

    def test_frozen_worker_spec_includes_launch_config_evaluator(self):
        spec = (ROOT / "python" / "az_worker.spec").read_text(encoding="utf-8")
        self.assertIn('"launch_config_evaluator"', spec)
        self.assertIn('str(ROOT / "python")', spec)

    def test_extract_rejects_source_file_larger_than_32_mib_before_parsing(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "oversized.txt"
            with path.open("wb") as stream:
                stream.truncate(32 * 1024 * 1024 + 1)
            with patch.object(az_worker, "emit") as emit:
                result = az_worker.handle_extract(SimpleNamespace(path=str(path)))
            self.assertEqual(result, 2)
            self.assertIn("32 МиБ", emit.call_args.kwargs["message"])

    def test_extract_rejects_text_output_larger_than_8_mib(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "oversized.txt"
            with path.open("wb") as stream:
                stream.truncate(8 * 1024 * 1024 + 1)
            with patch.object(az_worker, "emit") as emit:
                result = az_worker.handle_extract(SimpleNamespace(path=str(path)))
            self.assertEqual(result, 2)
            self.assertIn("8 МиБ", emit.call_args.kwargs["message"])

    def test_audio_output_collection_ignores_non_audio_and_deduplicates(self):
        payload = {
            "node_a": {"audio": [{"filename": "track.wav", "subfolder": "", "type": "output"}]},
            "node_b": {"files": [{"filename": "track.wav", "subfolder": "", "type": "output"}, {"filename": "cover.png"}]},
        }
        found = az_worker._collect_audio_outputs(payload)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["filename"], "track.wav")


    def test_launch_evaluator_has_source_and_frozen_bundle_fallbacks(self):
        source = (ROOT / "python" / "az_worker.py").read_text(encoding="utf-8")
        self.assertIn("def _load_launch_config_evaluator", source)
        self.assertIn("launch_config_evaluator.py", source)
        self.assertIn('importlib.import_module("launch_config_evaluator")', source)
        loader_body = source.split("def _load_launch_config_evaluator():", 1)[1].split("def _build_launch_telemetry", 1)[0]
        self.assertNotIn("_load_launch_config_evaluator()", loader_body)
        tauri = (ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8")
        spec = (ROOT / "python" / "az_worker.spec").read_text(encoding="utf-8")
        self.assertNotIn('"../python/launch_config_evaluator.py": "python/launch_config_evaluator.py"', tauri)
        self.assertIn('"launch_config_evaluator"', spec)

    def test_launch_evaluator_loader_returns_callable_without_recursion(self):
        evaluator = az_worker._load_launch_config_evaluator()
        self.assertTrue(callable(evaluator))
        self.assertEqual(evaluator.__name__, "evaluate_launch_config")

    def test_hardware_telemetry_marks_wmi_four_gib_ceiling_as_untrusted(self):
        telemetry = az_worker._build_launch_telemetry({
            "ramAvailableMb": 8192,
            "ramTotalMb": 32768,
            "physicalCores": 6,
            "logicalCores": 12,
            "gpus": [{"name": "AMD Radeon RX 580 Series", "reportedAdapterRamMb": 4095}],
        })
        self.assertEqual(telemetry["gpuName"], "AMD Radeon RX 580 Series")
        self.assertTrue(telemetry["reportedVramMayBeTruncated"])
        self.assertIsNone(telemetry.get("vramAvailableBytes"))
        self.assertEqual(telemetry["cpuPhysicalCores"], 6)
        self.assertEqual(telemetry["cpuLogicalCores"], 12)
        self.assertIn("32-битного", telemetry["gpuMemoryNote"])

    def test_worker_exposes_standalone_launch_config_evaluator(self):
        import argparse
        from python import az_worker
        parser = az_worker.make_parser()
        args = parser.parse_args([
            "evaluate-launch-config", "--model-path", "C:/models/test.gguf",
            "--hardware-json", '{"ramAvailableMb":8192}',
            "--context-length", "8192", "--engine", "llama.cpp",
            "--flash-attention", "on", "--fit-mode", "off",
            "--load-mode", "mmap", "--kv-cache-type-k", "q8_0",
            "--kv-cache-type-v", "q4_0",
        ])
        self.assertEqual(args.func.__name__, "handle_evaluate_launch_config")
        self.assertEqual(args.threads, 0)
        self.assertEqual(args.threads_batch, 0)
        self.assertEqual(args.batch_size, 0)
        self.assertEqual(args.ubatch_size, 0)
        self.assertEqual(args.hardware_json, '{"ramAvailableMb":8192}')
        self.assertEqual(args.kv_cache_type_k, "q8_0")

    def test_launch_evaluator_parser_accepts_runtime_placement_options(self):
        args = az_worker.make_parser().parse_args([
            "evaluate-launch-config", "--model-path", "C:/models/test.gguf",
            "--gpu-layers", "-1", "--compute-device", "Vulkan0",
            "--no-kv-offload", "--cpu-moe", "--cpu-moe-layers", "4", "--moe-cache-mib", "512",
        ])
        self.assertEqual(args.gpu_layers, -1)
        self.assertEqual(args.compute_device, "Vulkan0")
        self.assertFalse(args.kv_offload)
        self.assertTrue(args.cpu_moe)
        self.assertEqual(args.cpu_moe_layers, 4)
        self.assertEqual(args.moe_cache_mib, 512)

    def test_worker_exposes_audio_generation_subcommand(self):
        args = az_worker.make_parser().parse_args(["audio", "--task-id", "t", "--base-url", "http://127.0.0.1:8188", "--workflow", "workflow.json", "--output-dir", "Audio", "--prompt", "ambient"])
        self.assertEqual(args.action, "audio")
        self.assertIs(args.func, az_worker.handle_audio)

    def test_video_output_collection_ignores_non_video_and_deduplicates(self):
        payload = {
            "node_a": {"gifs": [{"filename": "clip.mp4", "subfolder": "", "type": "output"}]},
            "node_b": {"files": [{"filename": "clip.mp4", "subfolder": "", "type": "output"}, {"filename": "still.png"}]},
        }
        found = az_worker._collect_video_outputs(payload)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["filename"], "clip.mp4")

    def test_workflow_tokens_preserve_large_user_values(self):
        workflow = {"1": {"inputs": {"text": "{{ASKOZERO_PROMPT}}", "frames": "{{ASKOZERO_FRAMES}}"}}}
        result = az_worker._replace_workflow_tokens(workflow, {
            "{{ASKOZERO_PROMPT}}": "very large " * 10000,
            "{{ASKOZERO_FRAMES}}": 250000,
        })
        self.assertEqual(result["1"]["inputs"]["frames"], 250000)
        self.assertEqual(len(result["1"]["inputs"]["text"]), len("very large " * 10000))


if __name__ == "__main__":
    unittest.main()
