from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")


def test_connection_helper_note_container_has_no_extra_frame():
    marker = "/* Build 84 R5: remove decorative frames and separators around connection helper notes. */"
    assert marker in CSS
    block = CSS.split(marker, 1)[1]
    container = block.split(".models-page .add-profile-panel > .add-profile-note {", 1)[1].split("}", 1)[0]
    assert "border: 0" in container
    assert "background: transparent" in container
    assert "box-shadow: none" in container


def test_connection_helper_notes_have_no_internal_vertical_or_mobile_horizontal_rule():
    marker = "/* Build 84 R5: remove decorative frames and separators around connection helper notes. */"
    block = CSS.split(marker, 1)[1]
    item = block.split(".models-page .add-profile-note p + p {", 1)[1].split("}", 1)[0]
    assert "border-left: 0" in item
    assert "border-top: 0" in item
    mobile = block.split("@media (max-width: 760px)", 1)[1]
    mobile_item = mobile.split(".models-page .add-profile-note p + p {", 1)[1].split("}", 1)[0]
    assert "border-top: 0" in mobile_item
