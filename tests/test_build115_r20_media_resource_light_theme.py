from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_media_resource_panel_overrides_all_dark_emerald_child_colors_in_light_theme():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R20 — complete Media Studio resource panel palette"):]
    required_selectors = (
        ".studio-resource-panel",
        ".studio-resource-heading strong",
        ".studio-resource-heading small",
        ".studio-resource-heading .studio-resource-estimate",
        ".studio-resource-control > span",
        ".studio-resource-control > span b",
        '.studio-resource-control input[type="range"]',
        ".studio-resource-control > small",
        '.studio-resource-control > input[type="number"]',
        ".studio-resource-recommendation",
        ".studio-resource-recommendation > div > span",
        ".studio-resource-recommendation > div > span svg",
        ".studio-resource-recommendation > div > span strong",
        ".studio-resource-recommendation > div > small",
        ".studio-resource-recommendation .text-button",
        ".studio-resource-recommendation .text-button:hover",
        ".studio-resource-note",
    )
    for selector in required_selectors:
        assert f'.app-shell[data-theme="light-blue"] {selector}' in block


def test_media_resource_panel_light_palette_uses_readable_blue_gray_text_and_controls():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R20 — complete Media Studio resource panel palette"): ]
    for declaration in (
        "background: linear-gradient(145deg, #f8fbff 0%, #edf3f9 100%);",
        "border: 1px solid #8da4bb;",
        "color: #294762;",
        "color: #526a80;",
        "color: #203449;",
        "accent-color: #356fa7;",
        "background: #ffffff;",
        "background: #e4eef8;",
    ):
        assert declaration in block


def test_resource_panel_dark_theme_rules_and_runtime_markup_remain_unchanged():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R20 — complete Media Studio resource panel palette"): ]
    assert '.app-shell[data-theme="dark-emerald"] .studio-resource-panel' not in block
    assert '<div className="studio-resource-panel">' in app
    assert "updateImageSettings({vramBudgetGb:mediaResourceRecommendation.vramBudgetGb" in app
