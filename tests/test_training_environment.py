import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

import training_environment as managed_training
import training_runtime as training_runtime_module
from unittest.mock import patch


class ManagedTrainingEnvironmentTests(unittest.TestCase):
    def test_managed_runtime_is_inside_the_selected_workspace(self):
        with TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            self.assertEqual(
                managed_training.training_runtime_root(workspace),
                workspace / "Training" / "Runtime",
            )
            self.assertEqual(
                managed_training.training_site_packages(workspace),
                workspace / "Training" / "Runtime" / "site-packages",
            )

    def test_training_runtime_resolver_does_not_search_a_sibling_training_env(self):
        original = getattr(sys, "frozen", None)
        had_value = hasattr(sys, "frozen")
        try:
            sys.frozen = True
            self.assertEqual(managed_training.resolve_bundled_training_python(), "")
        finally:
            if had_value:
                sys.frozen = original
            else:
                delattr(sys, "frozen")

    def test_legacy_training_env_setting_uses_bundled_runtime_instead(self):
        with TemporaryDirectory() as temporary:
            bundled_python = Path(temporary) / "python.exe"
            bundled_python.write_bytes(b"stub")
            with patch.object(training_runtime_module, "resolve_bundled_training_python", return_value=str(bundled_python)):
                resolved = training_runtime_module.resolve_training_python(
                    r"D:\askozero_ai_hub\training_env\Scripts\python.exe",
                    allow_system=False,
                )
            self.assertEqual(resolved, str(bundled_python.resolve()))

    def test_native_training_packages_are_version_pinned(self):
        self.assertIn("transformers==4.57.3", managed_training.TRAINING_PACKAGES)
        self.assertIn("peft==0.18.0", managed_training.TRAINING_PACKAGES)
        self.assertIn("safetensors==0.7.0", managed_training.TRAINING_PACKAGES)
        self.assertIn("accelerate==1.12.0", managed_training.TRAINING_PACKAGES)
        self.assertEqual(managed_training.TRAINING_TORCH_VERSION, "2.14.1")

    def test_runtime_environment_uses_workspace_for_python_and_huggingface_paths(self):
        with TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            env = managed_training.training_python_environment(workspace)
            self.assertEqual(env["PYTHONPATH"].split(managed_training.os.pathsep)[0], str(managed_training.training_site_packages(workspace)))
            self.assertEqual(
                env["ASKOZERO_TRAINING_SITE_PACKAGES"].split(managed_training.os.pathsep)[0],
                str(managed_training.training_site_packages(workspace)),
            )
            self.assertTrue(env["HF_HOME"].startswith(str(workspace)))
            self.assertTrue(env["PIP_CACHE_DIR"].startswith(str(workspace)))


if __name__ == "__main__":
    unittest.main()
