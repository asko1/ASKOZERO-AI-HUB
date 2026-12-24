from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")


def test_endpoint_security_help_is_more_readable():
    selector = ".models-page .add-profile-grid > .endpoint-url-field #model-endpoint-url-help"
    assert selector in CSS
    block = CSS.split(selector, 1)[1].split("}", 1)[0]
    assert "font-size: 9.5px" in block
    assert "line-height: 1.4" in block


def test_add_connection_button_matches_input_height_and_alignment():
    parent = ".models-page .add-profile-grid > .profile-submit-field"
    button = ".models-page .add-profile-grid > .profile-submit-field > .add-profile-submit"
    assert parent in CSS
    r4_css = CSS.split("/* Build 84 R4:", 1)[1]
    parent_block = r4_css.split(parent + " {", 1)[1].split("}", 1)[0]
    assert "display: grid" in parent_block
    assert "grid-template-rows: minmax(22px, auto) 33px" in parent_block
    assert button in r4_css
    button_block = r4_css.split(button + " {", 1)[1].split("}", 1)[0]
    assert "height: 33px" in button_block
    assert "min-height: 33px" in button_block
    assert "max-height: 33px" in button_block
    assert "width: 100%" in button_block
