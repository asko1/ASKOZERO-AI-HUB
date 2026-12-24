from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")


def test_composer_panel_uses_workspace_surface_without_changing_wrapper():
    # The last simple .composer-box rule must override earlier legacy fills.
    matches = list(re.finditer(r"(?m)^\.composer-box\s*\{([^}]*)\}", CSS))
    assert matches, "composer panel rule missing"
    assert "background: var(--surface-base);" in matches[-1].group(1)
    # Keep the sticky wrapper's fade independent; only the panel tone changes.
    assert ".chat-content-area .composer-wrap" in CSS
    assert "background: linear-gradient(180deg, transparent, #0b1312 18%);" in CSS


def test_composer_controls_and_focus_rules_remain_present():
    for selector in (".composer-box textarea", ".composer-toolbar", ".composer-tools", ".composer-submit", ".send-button"):
        assert selector in CSS
    assert ":focus-visible" in CSS



def test_build71_full_chat_composer_wrapper_inherits_workspace_backdrop():
    # The complete area (context meter + random-topic row + text composer + disclaimer)
    # is the .chat-content-area .composer-wrap node. It must not paint a separate block.
    rules = list(re.finditer(r"(?m)^\.chat-content-area \.composer-wrap\s*\{([^}]*)\}", CSS))
    assert rules, "complete Chat composer wrapper rule missing"
    assert "background: transparent;" in rules[-1].group(1)
    assert "background: #0d1717" not in rules[-1].group(1)
    # Its children remain in place and keep their own visual/functional styles.
    for selector in (".context-usage-meter", ".chat-composer-aux", ".composer-box", ".composer-disclaimer"):
        assert selector in CSS

