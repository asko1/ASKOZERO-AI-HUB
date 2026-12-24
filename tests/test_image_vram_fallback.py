"""VRAM-aware image generation safeguards and deterministic retry coverage."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from image_runtime import LocalVulkanEngine, _is_gpu_memory_error, _oom_fallback_dimensions


class ImageVramFallbackTests(unittest.TestCase):
    def test_oom_fallback_sizes_step_down_and_preserve_aspect_ratio(self):
        self.assertEqual(_oom_fallback_dimensions(1024, 1024), [(768, 768), (512, 512)])
        self.assertEqual(_oom_fallback_dimensions(1280, 720), [(960, 512), (640, 384)])
        self.assertEqual(_oom_fallback_dimensions(512, 512), [(384, 384), (256, 256)])
        self.assertEqual(_oom_fallback_dimensions(512, 512)[0][0], _oom_fallback_dimensions(512, 512)[0][1])

    def test_gpu_memory_error_detection_does_not_match_generic_failures(self):
        self.assertTrue(_is_gpu_memory_error("vk::Device::allocateMemory: ErrorOutOfDeviceMemory"))
        self.assertTrue(_is_gpu_memory_error("ggml_vulkan: failed to allocate Vulkan0 buffer"))
        self.assertTrue(_is_gpu_memory_error("CUDA out of memory"))
        self.assertFalse(_is_gpu_memory_error("could not open model file"))
        self.assertFalse(_is_gpu_memory_error("host out of memory while parsing prompt"))

    def test_engine_help_options_are_detected_and_cached(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "sd-cli.exe"
            binary.touch()
            engine = LocalVulkanEngine(Path(tmp))
            help_output = """CLI Options:\n  --max-vram <string> optional per-device memory budget\n  --max-ram <string> optional host memory budget\n  --offload-to-cpu place weights in RAM\n"""
            completed = SimpleNamespace(stdout=help_output, returncode=0)
            with patch("image_runtime.subprocess.run", return_value=completed) as run:
                first = engine._supported_engine_options(binary)
                second = engine._supported_engine_options(binary)
            self.assertIn("--max-vram", first)
            self.assertIn("--max-ram", first)
            self.assertIn("--offload-to-cpu", first)
            self.assertEqual(first, second)
            run.assert_called_once()

    def test_build_command_adds_only_detected_memory_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = LocalVulkanEngine(root)
            binary = root / "sd-cli.exe"
            model = root / "model.safetensors"
            raw_out = root / "raw.png"
            cmd = engine._build_cmd(
                binary, model, "test prompt", 512, 512, 123, raw_out, (None, None, None),
                max_vram_budget_gib=6.5, max_ram_gib=12, offload_to_cpu=True,
            )
            self.assertIn("--max-vram", cmd)
            budget_index = cmd.index("--max-vram")
            self.assertEqual(cmd[budget_index + 1], "6.5")
            self.assertIn("--offload-to-cpu", cmd)
            self.assertIn("--max-ram", cmd)
            ram_index = cmd.index("--max-ram")
            self.assertEqual(cmd[ram_index + 1], "12")

    def test_legacy_negative_reserve_contract_remains_backward_compatible(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = LocalVulkanEngine(root)
            binary = root / "sd-cli.exe"
            model = root / "model.safetensors"
            binary.touch()
            model.touch()
            cmd = engine._build_cmd(
                binary, model, "test prompt", 512, 512, 123, root / "raw.png", (None, None, None),
                max_vram_reserve_gib=1,
            )
            index = cmd.index("--max-vram")
            self.assertEqual(cmd[index + 1], "-1")

    def test_positive_gpu_budget_is_preferred_over_legacy_reserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = LocalVulkanEngine(root)
            binary = root / "sd-cli.exe"
            model = root / "model.safetensors"
            raw_out = root / "raw.png"
            binary.touch()
            model.touch()
            cmd = engine._build_cmd(
                binary, model, "test prompt", 512, 512, 123, raw_out, (None, None, None),
                max_vram_budget_gib=6.5, max_vram_reserve_gib=1,
            )
            index = cmd.index("--max-vram")
            self.assertEqual(cmd[index + 1], "6.5")
            self.assertEqual(cmd.count("--max-vram"), 1)

    def test_resource_limits_are_clamped_and_configurable(self):
        engine = LocalVulkanEngine(Path.cwd())
        engine.configure(vram_budget_gib=70, vram_reserve_gib=20, ram_limit_gib=300)
        self.assertEqual(engine.vram_budget_gib, 64.0)
        self.assertEqual(engine.vram_reserve_gib, 8.0)
        self.assertEqual(engine.ram_limit_gib, 256.0)
        engine.configure(vram_budget_gib=-1, vram_reserve_gib=-1, ram_limit_gib=-5)
        self.assertEqual(engine.vram_budget_gib, 0.0)
        self.assertEqual(engine.vram_reserve_gib, 0.0)
        self.assertEqual(engine.ram_limit_gib, 0.0)

    def test_gpu_oom_retries_lower_resolution_and_upscales_to_requested_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "sd-cli.exe"
            model = root / "v1-5-pruned-emaonly-fp16.safetensors"
            binary.touch()
            model.touch()
            engine = LocalVulkanEngine(root)
            engine.configure(vram_budget_gib=6.5)
            engine.resolve_binary = lambda: binary
            engine.resolve_model = lambda: model
            engine._supported_engine_options = lambda _binary: frozenset({"--max-vram", "--offload-to-cpu"})

            commands: list[tuple[int, int, bool, float | None]] = []
            run_sizes: list[tuple[int, int]] = []
            logs: list[str] = []
            events: list[tuple[str, int, int]] = []

            def fake_build_cmd(
                _binary, _model, _prompt, width, height, _seed, raw_out, _aux_files, **kwargs
            ):
                commands.append((width, height, bool(kwargs.get("offload_to_cpu")), kwargs.get("max_vram_budget_gib")))
                return [str(_binary), str(width), str(height), str(raw_out)]

            def fake_run(cmd, _cwd, **_kwargs):
                width, height, raw_path = int(cmd[1]), int(cmd[2]), Path(cmd[3])
                run_sizes.append((width, height))
                if len(run_sizes) == 1:
                    return 1, (
                        "ggml_vulkan: Device memory allocation failed\\n"
                        "vk::Device::allocateMemory: ErrorOutOfDeviceMemory\\n"
                        "ggml_gallocr_reserve_n_impl: failed to allocate Vulkan0 buffer"
                    ), "completed"
                raw_path.parent.mkdir(parents=True, exist_ok=True)
                pixels = os.urandom(width * height * 3)
                Image.frombytes("RGB", (width, height), pixels).save(raw_path, format="PNG")
                return 0, "image saved successfully", "completed"

            engine._build_cmd = fake_build_cmd
            engine._run_streaming_proc = fake_run
            output = root / "Generated" / "result.png"

            result = engine.generate(
                "A test image", output, width=1024, height=1024, fixed_seed=123,
                log_cb=logs.append,
                event_cb=lambda key, value_a, value_b: events.append((key, value_a, value_b)),
            )

            self.assertTrue(result[2], result[1])
            self.assertEqual(result[4], "ok")
            self.assertEqual(run_sizes, [(1024, 1024), (768, 768)])
            self.assertEqual(commands[0][3], 6.5, "the positive managed budget must reach sd-cli")
            self.assertFalse(commands[0][2])
            self.assertTrue(commands[1][2], "CPU weight offload should be enabled after GPU OOM")
            self.assertEqual(commands[1][3], 6.5)
            self.assertTrue(any("managed GPU memory budget: 6.5 GiB" in line for line in logs))
            self.assertEqual(events, [("imageVramFallback", 768, 768), ("imageVramFallbackSuccess", 768, 768)])
            with Image.open(output) as generated:
                self.assertEqual(generated.size, (1024, 1024))

    def test_non_gpu_failure_does_not_trigger_resolution_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "sd-cli.exe"
            model = root / "model.safetensors"
            binary.touch()
            model.touch()
            engine = LocalVulkanEngine(root)
            engine.resolve_binary = lambda: binary
            engine.resolve_model = lambda: model
            engine._supported_engine_options = lambda _binary: frozenset()
            sizes: list[tuple[int, int]] = []
            engine._build_cmd = lambda _b, _m, _p, w, h, *_a, **_kw: (sizes.append((w, h)) or [str(binary)])
            engine._run_streaming_proc = lambda *_a, **_kw: (2, "could not open model file", "completed")

            result = engine.generate("test", root / "failed.png", width=1024, height=1024)

            self.assertFalse(result[2])
            self.assertEqual(result[4], "render_failed")
            self.assertEqual(sizes, [(1024, 1024)])


if __name__ == "__main__":
    unittest.main()
