from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_light_theme_restores_dark_theme_like_nested_surface_edges():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R13 — match the original dark-theme structure in Light Blue."):]
    assert "--line-strong: rgba(43, 76, 116, .39);" in block
    for selector in (".training-compute-panel", ".training-validation-panel", ".training-data-category", ".hardware-summary-item", ".monitor-metric-card", ".generated-item"):
        assert selector in block


def test_light_theme_range_sliders_have_defined_tracks_and_thumbs():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R13 — match the original dark-theme structure in Light Blue."):]
    assert 'input[type="range"]::-webkit-slider-runnable-track' in block
    assert 'input[type="range"]::-webkit-slider-thumb' in block
    assert 'input[type="range"]::-moz-range-track' in block
    assert 'input[type="range"]::-moz-range-thumb' in block


def test_training_log_and_expanded_overlay_use_light_surfaces():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R13 — match the original dark-theme structure in Light Blue."):]
    assert '.app-shell[data-theme="light-blue"] .training-page .training-log-panel.expanded' in block
    assert '.app-shell[data-theme="light-blue"] .training-page .training-live-log' in block
    assert "background: #f5f8fc;" in block


def test_training_process_journal_is_explicitly_light_themed():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R13 — match the original dark-theme structure in Light Blue."):]
    for selector in (".journal-filter-button", ".journal-search-v2", ".journal-table th", ".journal-table td", ".journal-row-details p"):
        assert f'.app-shell[data-theme="light-blue"] .journal-page {selector}' in block


def test_training_model_folder_label_is_short_and_localized():
    labels = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    row = next(line for line in labels.splitlines() if "trainingModelIdLabel:" in line)
    assert "Папка локальной модели" in row
    assert "Hugging Face" not in row
    assert "Local model folder" in row
