from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AssessmentOptionalMoeArgumentTests(unittest.TestCase):
    def test_rust_command_accepts_optional_moe_cache(self):
        source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        command = source.split("async fn assess_local_model(", 1)[1].split(") -> Result<Value, String>", 1)[0]
        self.assertIn("cpu_moe_layers: Option<u32>", command)
        self.assertIn("moe_cache_mib: Option<u32>", command)
        self.assertIn("normalize_optional_moe_value(cpu_moe_layers)", source)
        self.assertIn("normalize_optional_moe_value(moe_cache_mib)", source)

    def test_frontend_always_sends_a_numeric_moe_cache_default(self):
        source = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn("moeCacheMib: Math.max(0, Math.trunc(Number(selected.moeCacheMiB) || 0))", source)

    def test_add_connection_button_is_centered_in_its_grid_row(self):
        source = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
        block = source.split(".models-page .add-profile-grid > .profile-submit-field {", 1)[1].split("}", 1)[0]
        self.assertIn("align-items: center", block)
        self.assertIn("padding-top: 0", block)
        self.assertNotIn("align-items: flex-end", block)
        self.assertNotIn("calc(2.8em", block)

    def test_policy_note_explains_it_is_not_a_file_path_or_security_setting(self):
        source = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
        self.assertIn("Необязательная заметка об условиях провайдера, обработке данных или лимитах запросов. Настройки безопасности она не меняет.", source)


if __name__ == "__main__":
    unittest.main()
