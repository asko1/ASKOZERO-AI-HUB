"""Qwen Image 2.1 must be launched with diffusion, Qwen3-VL and VAE roles."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from image_runtime import LocalImageEngine


class QwenImageComponentMappingTests(unittest.TestCase):
    def test_qwen_image_model_family_is_recognized_from_its_filename(self):
        self.assertTrue(LocalImageEngine.is_qwen_image_model(Path("Qwen-Image-2.1-Q4_0.gguf")))
        self.assertTrue(LocalImageEngine.is_qwen_image_model(Path("qwen_image_2.1.safetensors")))
        self.assertFalse(LocalImageEngine.is_qwen_image_model(Path("flux1-schnell-Q4.gguf")))
        self.assertFalse(LocalImageEngine.is_qwen_image_model(None))

    def test_qwen_command_uses_diffusion_model_llm_and_vae_not_sd_or_flux_roles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "sd-cli.exe"
            model = root / "qwen_image_2.1-Q4_0.gguf"
            llm = root / "Qwen3VL-8B-Instruct-Q4_K_M.gguf"
            vae = root / "qwen_image_2.1_vae_bf16.safetensors"
            cmd = LocalImageEngine(root)._build_cmd(
                binary, model, "a test prompt", 768, 768, 42, root / "out.png",
                (None, llm, vae), offload_to_cpu=True, opt_level=0,
            )
            self.assertIn("--diffusion-model", cmd)
            self.assertEqual(cmd[cmd.index("--diffusion-model") + 1], str(model))
            self.assertIn("--llm", cmd)
            self.assertEqual(cmd[cmd.index("--llm") + 1], str(llm))
            self.assertIn("--vae", cmd)
            self.assertEqual(cmd[cmd.index("--vae") + 1], str(vae))
            self.assertIn("--offload-to-cpu", cmd)
            self.assertNotIn("-m", cmd)
            self.assertNotIn("--clip_l", cmd)
            self.assertNotIn("--t5xxl", cmd)

    def test_qwen_components_are_discovered_beside_the_selected_diffusion_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "qwen_image_2.1-Q4_0.gguf"
            llm = root / "Qwen3VL-8B-Instruct-Q4_K_M.gguf"
            vae = root / "qwen_image_2.1_vae_bf16.safetensors"
            model.touch()
            llm.touch()
            vae.touch()
            engine = LocalImageEngine(root)
            engine.configure(model_path=str(model))
            found_llm, found_vae = engine._find_qwen_aux_files(model)
            self.assertEqual(found_llm, llm.resolve())
            self.assertEqual(found_vae, vae.resolve())

    def test_explicit_qwen_encoder_and_vae_are_respected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "diffusion"
            component_dir = root / "components"
            model_dir.mkdir()
            component_dir.mkdir()
            model = model_dir / "qwen_image_2.1-Q4_0.gguf"
            llm = component_dir / "Qwen3VL-8B-Instruct-Q4_K_M.gguf"
            vae = component_dir / "qwen_image_2.1_vae_bf16.safetensors"
            model.touch()
            llm.touch()
            vae.touch()
            engine = LocalImageEngine(root)
            engine.configure(model_path=str(model), text_encoder_path=str(llm), vae_path=str(vae))
            self.assertEqual(engine._find_qwen_aux_files(model), (llm.resolve(), vae.resolve()))

    def test_qwen_generation_fails_early_with_actionable_missing_component_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "qwen_image_2.1-Q4_0.gguf"
            model.touch()
            engine = LocalImageEngine(root)
            engine.configure(model_path=str(model), text_encoder_path="", vae_path="")
            result = engine.generate("test", root / "Generated" / "test.png", width=512, height=512)
            self.assertFalse(result[2])
            self.assertEqual(result[4], "missing_components")
            self.assertIn("Qwen3VL-8B-Instruct", result[1])
            self.assertIn("qwen_image_2.1_vae_bf16.safetensors", result[1])


if __name__ == "__main__":
    unittest.main()
