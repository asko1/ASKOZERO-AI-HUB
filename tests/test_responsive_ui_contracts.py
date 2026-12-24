from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
APP = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")


class ResponsiveUiContractTests(unittest.TestCase):
    def test_all_primary_workspaces_have_responsive_layout_guards(self):
        for selector in (
            ".studio-page .studio-grid",
            ".training-layout",
            ".models-page .model-cards-grid",
            ".voice-page .voice-tool-card",
            ".journal-page .journal-table-scroll",
            ".settings-layout",
            ".about-page .about-panel",
        ):
            with self.subTest(selector=selector):
                self.assertIn(selector, CSS)
        self.assertIn("@media (max-width: 900px)", CSS)
        self.assertIn("@media (max-width: 760px)", CSS)
        self.assertIn("@media (max-width: 520px)", CSS)

    def test_rtl_uses_logical_edges_for_direction_sensitive_controls(self):
        self.assertIn('.app-shell[dir="rtl"] .topbar-actions', CSS)
        self.assertIn("inset-inline-end: 10px", CSS)
        self.assertIn("border-inline-start", CSS)
        self.assertIn("margin-inline-start: auto", CSS)
        self.assertIn('.app-shell[dir="rtl"] .journal-table th', CSS)
        self.assertIn('.app-shell[dir="rtl"] .training-state-overview .training-state-title', CSS)

    def test_mixed_direction_diagnostics_remain_ltr(self):
        self.assertIn('.app-shell[dir="rtl"] .log-preview', CSS)
        self.assertIn("direction: ltr", CSS)
        self.assertIn("unicode-bidi: plaintext", CSS)

    def test_keyboard_focus_and_reduced_motion_are_supported(self):
        self.assertIn(":focus-visible", CSS)
        self.assertIn("prefers-reduced-motion: reduce", CSS)

    def test_all_primary_sections_remain_in_the_main_navigation(self):
        for section in ('"chat"', '"studio"', '"voice"', '"training"', '"models"', '"journal"', '"settings"', '"about"'):
            with self.subTest(section=section):
                self.assertIn(f'id: {section}', APP)


if __name__ == "__main__":
    unittest.main()
