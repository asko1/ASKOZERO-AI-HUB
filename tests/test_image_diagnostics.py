import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from image_runtime import LocalVulkanEngine


class ImageFailureDiagnosticsTests(unittest.TestCase):
    def test_missing_engine_or_model_returns_components_error_without_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = LocalVulkanEngine(Path(tmp))
            engine.resolve_binary = lambda: None
            engine.resolve_model = lambda: None
            output = Path(tmp) / "Images" / "failed.png"

            result = engine.generate("test", output, width=512, height=512)

            self.assertFalse(result[2])
            self.assertEqual(result[4], "missing_components")
            self.assertIn("sd-cli.exe", result[1])
            self.assertFalse(output.exists())

    def test_renderer_exit_code_and_output_tail_are_returned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "sd-cli.exe"
            model = root / "model.safetensors"
            binary.touch()
            model.touch()
            engine = LocalVulkanEngine(root)
            engine.resolve_binary = lambda: binary
            engine.resolve_model = lambda: model
            engine._build_cmd = lambda *args, **kwargs: [str(binary)]
            engine._run_streaming_proc = lambda *args, **kwargs: (5, "unknown argument --init-img", "completed")
            output = root / "Images" / "failed.png"

            result = engine.generate("test", output, width=512, height=512)

            self.assertFalse(result[2])
            self.assertEqual(result[4], "render_failed")
            self.assertIn("exit code: 5", result[1])
            self.assertIn("unknown argument --init-img", result[1])
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
