from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]

def test_navigation_help_label_is_faq_in_every_supported_locale():
    source = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
    labels = re.findall(r'"help":"([^"]*)"', source)
    assert len(labels) == 15
    assert labels == ["FAQ"] * 15
