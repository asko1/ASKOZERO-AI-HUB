from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BridgeLocalizationContracts(unittest.TestCase):
    def test_native_file_picker_filter_uses_selected_application_language(self):
        bridge = (ROOT / "src" / "bridge.ts").read_text(encoding="utf-8")
        catalog = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
        self.assertIn('import { getAppUiCopy } from "./ui_localization";', bridge)
        self.assertIn('multiple = true, language = "en"', bridge)
        self.assertIn('getAppUiCopy(language).fileListLabel', bridge)
        self.assertNotIn('name: "Файлы"', bridge)
        self.assertIn('fileListLabel: ["Files",', catalog)
        self.assertIn('"Файлы"', catalog)

    def test_model_refresh_failure_is_never_displayed_as_raw_backend_text(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertNotIn('refreshProfileModels(activeProfile).catch((e) => notify(String(e)))', app)
        self.assertIn('refreshProfileModels(activeProfile).catch((error) => notify(getBackendErrorMessageWithDetail(error, configRef.current.language), "error"))', app)

    def test_voice_folder_failures_keep_a_localized_message_and_safe_error_category(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn('ui.voiceModelsFolderOpenFailed} ${getBackendErrorMessage(error, configRef.current.language)', app)
        self.assertIn('ui.voiceAudioFolderOpenFailed} ${getBackendErrorMessage(error, configRef.current.language)', app)


if __name__ == "__main__":
    unittest.main()
