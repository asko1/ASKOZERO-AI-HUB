from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")


def test_endpoint_helper_text_is_larger_and_wraps_safely():
    assert "font-size: 9.5px" in CSS
    assert "line-height: 1.45" in CSS
    assert ".models-page .add-profile-grid label small { font-size: 8.5px" in CSS


def test_bottom_connection_notes_have_room_and_do_not_clip():
    r4_css = CSS.split("/* Build 84 R4:", 1)[1]
    block = r4_css.split(".models-page .add-profile-note {", 1)[1].split("}", 1)[0]
    assert "min-height: 44px" in block
    assert "padding: 10px 12px 11px" in block
    assert "font-size: 8.5px" in block
    assert ".models-page .add-profile-panel { gap: 10px; padding-bottom: 15px; }" in r4_css


def test_helper_text_increase_is_limited_to_explanatory_copy():
    assert ".panel-title small { font-size: 11px" in CSS
    assert ".faq-item > p,\n.model-advanced-details .helper-note { font-size: 11px" in CSS
    # Compact badges and telemetry values intentionally retain their own rules.
    assert ".connection-badge" in CSS
    assert ".progress-meta" in CSS


def test_button_spacer_matches_label_row_and_is_removed_on_tablet():
    r4_css = CSS.split("/* Build 84 R4:", 1)[1]
    spacer = r4_css.split(".models-page .add-profile-grid > .profile-submit-field::before {", 1)[1].split("}", 1)[0]
    assert "min-height: 22px" in spacer
    tablet = r4_css.split("@media (max-width: 1040px)", 1)[1].split("}", 2)[0]
    assert "display: flex" in tablet
    assert ".models-page .add-profile-grid > .profile-submit-field::before { display: none; }" in r4_css


def test_explanatory_text_overrides_do_not_target_status_badges_or_metrics():
    # Scope this historical contract to the Build 84 R4 override block. Later
    # theme-specific presentation rules may legitimately style a badge's color.
    r4_css = CSS.split("/* Build 84 R4:", 1)[1].split("/* Build 84 R5:", 1)[0]
    assert ".connection-badge" not in r4_css
    assert ".progress-meta" not in r4_css
    assert ".panel-title small { font-size: 11px" in r4_css
