"""Regression tests for user-selected image engine and model paths."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from image_runtime import LocalVulkanEngine


class ImagePathResolutionTests(unittest.TestCase):
    def test_explicit_sd15_safetensors_path_is_preserved_and_resolved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "Models" / "v1-5-pruned-emaonly-fp16.safetensors"
            model.parent.mkdir()
            model.touch()

            engine = LocalVulkanEngine(root)
            engine.configure(model_path=str(model))

            self.assertEqual(engine.model_path, str(model))
            self.assertEqual(engine.resolve_model(), model.resolve())

    def test_automatic_model_discovery_includes_sd15(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "models" / "v1-5-pruned-emaonly-fp16.safetensors"
            model.parent.mkdir()
            model.touch()

            engine = LocalVulkanEngine(root)

            self.assertEqual(engine.resolve_model(), model.resolve())

    def test_explicit_model_directory_discovers_supported_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "custom-models"
            model_dir.mkdir()
            model = model_dir / "v1-5-pruned-emaonly-fp16.safetensors"
            model.touch()

            engine = LocalVulkanEngine(root)
            engine.configure(model_path=str(model_dir))

            self.assertEqual(engine.resolve_model(), model.resolve())

    def test_explicit_missing_model_does_not_silently_select_another_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fallback = root / "models" / "unselected-model.safetensors"
            fallback.parent.mkdir()
            fallback.touch()
            missing = root / "external" / "selected-model.safetensors"

            engine = LocalVulkanEngine(root)
            engine.configure(model_path=str(missing))

            self.assertEqual(engine.model_path, str(missing))
            self.assertIsNone(engine.resolve_model())

    def test_existing_onedrive_model_path_is_not_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "OneDrive" / "Models" / "v1-5-pruned-emaonly-fp16.safetensors"
            model.parent.mkdir(parents=True)
            model.touch()

            engine = LocalVulkanEngine(root)
            engine.configure(model_path=str(model))

            self.assertEqual(engine.resolve_model(), model.resolve())

    def test_existing_onedrive_engine_path_is_not_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "OneDrive" / "Engines" / "sd-cli.exe"
            binary.parent.mkdir(parents=True)
            binary.touch()

            engine = LocalVulkanEngine(root)
            engine.configure(engine_path=str(binary))

            self.assertEqual(engine.resolve_binary(), binary.resolve())

    def test_explicit_missing_engine_does_not_fall_back_to_another_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fallback = root / "engine" / "sd-cli.exe"
            fallback.parent.mkdir()
            fallback.touch()
            missing = root / "external" / "sd-cli.exe"

            engine = LocalVulkanEngine(root)
            engine.configure(engine_path=str(missing))

            self.assertEqual(engine.engine_path, str(missing))
            self.assertIsNone(engine.resolve_binary())

    def test_explicit_engine_directory_finds_supported_cli_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine_dir = root / "custom-engine"
            engine_dir.mkdir()
            binary = engine_dir / "sd-cli.exe"
            binary.touch()

            engine = LocalVulkanEngine(root)
            engine.configure(engine_path=str(engine_dir))

            self.assertEqual(engine.resolve_binary(), binary.resolve())

    def test_auto_discovery_skips_partial_downloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "models"
            model_dir.mkdir()
            (model_dir / "a-model.safetensors.crdownload").touch()
            complete = model_dir / "z-model.safetensors"
            complete.touch()

            engine = LocalVulkanEngine(root)

            self.assertEqual(engine.resolve_model(), complete.resolve())

    def test_unsupported_explicit_model_extension_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "model.bin"
            model.touch()
            engine = LocalVulkanEngine(root)
            engine.configure(model_path=str(model))

            self.assertIsNone(engine.resolve_model())

    def test_missing_explicit_paths_are_retained_for_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "missing-model.safetensors"
            binary = root / "missing-sd-cli.exe"
            engine = LocalVulkanEngine(root)

            engine.configure(engine_path=str(binary), model_path=str(model))

            self.assertEqual(engine.engine_path, str(binary))
            self.assertEqual(engine.model_path, str(model))

    def test_missing_component_diagnostics_report_the_selected_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "missing" / "sd-cli.exe"
            model = root / "missing" / "v1-5-pruned-emaonly-fp16.safetensors"
            engine = LocalVulkanEngine(root)
            engine.configure(engine_path=str(binary), model_path=str(model))
            output = root / "Generated" / "failed.png"
            messages: list[str] = []

            result = engine.generate("test", output, width=512, height=512, log_cb=messages.append)

            self.assertFalse(result[2])
            self.assertEqual(result[4], "missing_components")
            self.assertIn(str(binary), result[1])
            self.assertIn(str(model), result[1])
            self.assertTrue(any("RENDER NOT READY" in message for message in messages))
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
