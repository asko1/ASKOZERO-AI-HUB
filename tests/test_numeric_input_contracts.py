"""Regression contracts for the shared draft-preserving numeric editor."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")


class NumericInputContractTests(unittest.TestCase):
    def test_all_numeric_controls_use_the_shared_editor(self):
        # The sole native number input is intentionally encapsulated by NumberField.
        self.assertEqual(APP.count('type="number"'), 1)
        self.assertIn("function NumberField(", APP)
        self.assertNotRegex(APP, r"Number\(\s*(?:event|e)\.target\.value\s*\)\s*\|\|")

    def test_empty_draft_is_preserved_while_typing(self):
        self.assertIn("const focused = useRef(false);", APP)
        self.assertIn("if (!focused.current) setDraft(String(value));", APP)
        self.assertIn('if (next.trim() === "") return;', APP)
        self.assertIn("onFocus={() => { focused.current = true; }}", APP)
        self.assertIn("focused.current = false;", APP)

    def test_empty_and_out_of_range_values_are_normalized_on_blur(self):
        self.assertIn("const fallback = emptyValue ?? min ?? 0;", APP)
        self.assertIn("Math.max(min ?? Number.NEGATIVE_INFINITY, Math.min(max ?? Number.POSITIVE_INFINITY, fallback))", APP)
        self.assertIn("const normalized = normalize(draft);", APP)
        self.assertIn("step >= 1", APP)
        self.assertIn("const snapped = base + Math.round((normalized - base) / step) * step;", APP)
        self.assertIn("onBlur={() => {", APP)

    def test_model_assessment_inputs_keep_safe_context_and_gpu_defaults(self):
        self.assertIn("emptyValue={4096}", APP)
        self.assertIn("<NumberField min={-1} max={512} step={1}", APP)
        self.assertIn("updateProfileDraft(profile,{contextLength:", APP)
        self.assertIn("updateProfileDraft(profile,{gpuLayers:", APP)

    def test_zero_valued_settings_remain_editable(self):
        self.assertIn("value={config.image.cpuThreads}", APP)
        self.assertIn("value={config.training.seed}", APP)
        self.assertIn("value={config.video.seed}", APP)
        self.assertIn("min={0}", APP)


if __name__ == "__main__":
    unittest.main()
