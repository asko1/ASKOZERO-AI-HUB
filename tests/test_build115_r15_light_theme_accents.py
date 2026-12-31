from pathlib import Path
import re

ROOT = Path(__file__).parents[1]


def _styles() -> str:
    return (ROOT / "src" / "styles.css").read_text(encoding="utf-8")


def test_light_monitor_uses_az_blue_for_live_state_meters_and_sparklines():
    styles = _styles()
    block = styles[styles.index("/* Build 115 R15 —") :]
    required = (
        '.app-shell[data-theme="light-blue"] .monitor-page .monitor-live-state.is-live i',
        '.app-shell[data-theme="light-blue"] .monitor-page .monitor-meter i',
        '.app-shell[data-theme="light-blue"] .monitor-page .monitor-sparkline',
        '.app-shell[data-theme="light-blue"] .live-workspace-log > div > span',
        '.live-workspace-popout-root[data-theme="light-blue"] .live-workspace-popout-log > div > span',
    )
    for selector in required:
        assert selector in block
    assert "background: linear-gradient(90deg, #347db9 0%, #587fc1 58%, #7169ad 100%);" in block
    assert "background: #347db9;" in block


def test_training_idle_and_collection_off_are_neutral_not_green_success_states():
    block = _styles().split("/* Build 115 R15 —", 1)[1]
    for selector in (
        '.app-shell[data-theme="light-blue"] .training-page .training-state-pill.idle',
        '.app-shell[data-theme="light-blue"] .training-page .training-state-pill.idle i',
        '.app-shell[data-theme="light-blue"] .training-data-state:not(.enabled)',
        '.app-shell[data-theme="light-blue"] .training-data-state:not(.enabled) > i',
        '.app-shell[data-theme="light-blue"] .training-data-heading-icon',
    ):
        assert selector in block
    assert "background: #7189a1;" in block


def test_context_meter_has_a_light_surface_and_blue_indigo_fill():
    block = _styles().split("/* Build 115 R15 —", 1)[1]
    assert '.app-shell[data-theme="light-blue"] .context-usage-meter' in block
    assert "background: #f5f8fc;" in block
    assert '.app-shell[data-theme="light-blue"] .context-usage-track span' in block
    assert "background: linear-gradient(90deg, #347db9, #6b63a6);" in block
    assert '.app-shell[data-theme="light-blue"] .context-usage-meter.critical' in block


def test_selects_control_icons_and_selection_use_az_identity():
    block = _styles().split("/* Build 115 R15 —", 1)[1]
    assert '.app-shell[data-theme="light-blue"] select option' in block
    assert '.app-shell[data-theme="light-blue"] .field-block > span svg' in block
    assert '.app-shell[data-theme="light-blue"] input[type="range"]' in block
    assert '.app-shell[data-theme="light-blue"] ::selection' in block
    assert "background: #356fa7;" in block


def test_dark_theme_rules_are_not_overridden_by_r15_light_scope():
    block = _styles().split("/* Build 115 R15 —", 1)[1]
    assert '.app-shell[data-theme="dark-emerald"]' not in block
    assert '.app-shell[data-theme="light-blue"]' in block


def test_release_manifest_and_about_build_identifier_are_synchronized():
    import json

    manifest = json.loads((ROOT / "release_manifest.json").read_text(encoding="utf-8"))
    build_info = (ROOT / "src" / "build_info.ts").read_text(encoding="utf-8")
    assert manifest["development_build"] == re.search(r'APP_DEVELOPMENT_BUILD = "([^"]+)"', build_info).group(1)
    assert f'APP_DEVELOPMENT_BUILD = "{manifest["development_build"]}"' in build_info


def test_audio_studio_icons_and_section_labels_use_az_accent():
    block = _styles().split("/* Build 115 R15 —", 1)[1]
    assert '.app-shell[data-theme="light-blue"] .voice-page .voice-overview-mark' in block
    assert '.app-shell[data-theme="light-blue"] .voice-page .voice-tool-icon' in block
    assert '.app-shell[data-theme="light-blue"] .voice-page .voice-section-label > span' in block

def test_generic_live_indicators_use_blue_in_light_theme():
    block = _styles().split("/* Build 115 R15 —", 1)[1]
    assert '.app-shell[data-theme="light-blue"] .status-indicator' in block
    assert '.app-shell[data-theme="light-blue"] .live-dot' in block
    assert 'background: #347db9;' in block
