from pathlib import Path
import os
import sys
import unittest
from tempfile import TemporaryDirectory

ROOT = Path(__file__).parents[1]


class TrainingRuntimeBuilderContractTests(unittest.TestCase):
    def test_builder_uses_official_embeddable_archive_and_pinned_pip_wheel(self):
        script = (ROOT / "tools" / "prepare_training_runtime.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("python-3.13.17-embeddable-amd64.zip", script)
        self.assertIn("0ba1ee4bfcbdc3a559d27e2e9ce76d04a7839947a23f46375872c755c0d463b8", script)
        self.assertIn("pythonembed-3.13-64", script)
        self.assertIn("windows-3.13.17.json", script)
        self.assertIn("pip-26.3.1-py3-none-any.whl", script)
        self.assertIn("5a08f47025d7d2502ca1434017098ba9ad26ab253cbfde8065aa4accc0d22afb", script)

    def test_builder_extracts_to_exact_private_resource_directory_without_installer(self):
        script = (ROOT / "tools" / "prepare_training_runtime.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("python\\runtime_bundle\\training_runtime\\python", script)
        self.assertIn("Expand-Archive", script)
        self.assertIn("python313._pth", script)
        self.assertIn("python313.dll", script)
        self.assertIn("python313.zip", script)
        self.assertNotIn("Start-Process", script)
        self.assertNotIn("python-3.13.17-amd64.exe", script)
        self.assertIn("modifies_path = $false", script)
        self.assertIn("modifies_registry = $false", script)

    def test_embedded_python_site_hook_exposes_only_explicit_workspace_package_path(self):
        hook = ROOT / "python" / "runtime_support" / "sitecustomize.py"
        source = hook.read_text(encoding="utf-8")
        compile(source, str(hook), "exec")
        self.assertIn("ASKOZERO_TRAINING_SITE_PACKAGES", source)
        self.assertIn("os.pathsep", source)

    def test_site_hook_adds_only_existing_explicit_workspace_paths(self):
        hook = ROOT / "python" / "runtime_support" / "sitecustomize.py"
        source = hook.read_text(encoding="utf-8")
        old_value = os.environ.get("ASKOZERO_TRAINING_SITE_PACKAGES")
        old_path = list(sys.path)
        try:
            with TemporaryDirectory() as temporary:
                os.environ["ASKOZERO_TRAINING_SITE_PACKAGES"] = temporary
                exec(compile(source, str(hook), "exec"), {})
                self.assertIn(temporary, sys.path)
        finally:
            sys.path[:] = old_path
            if old_value is None:
                os.environ.pop("ASKOZERO_TRAINING_SITE_PACKAGES", None)
            else:
                os.environ["ASKOZERO_TRAINING_SITE_PACKAGES"] = old_value

    def test_workspace_site_packages_probe_uses_script_file_not_powershell_fragile_dash_c(self):
        script = (ROOT / "tools" / "prepare_training_runtime.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("training-runtime-site-probe.py", script)
        self.assertIn("WriteAllText($probeScriptPath", script)
        self.assertIn("Invoke-NativeCapture $PythonExe @($probeScriptPath)", script)
        self.assertNotIn("@('-c',", script)
        self.assertIn("ASKOZERO_TRAINING_SITE_PACKAGES was not provided", script)
        self.assertIn("The explicit workspace site-packages directory is missing from sys.path", script)


if __name__ == "__main__":
    unittest.main()
