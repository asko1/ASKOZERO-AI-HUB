from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_theme_picker_has_one_selected_state_and_only_selected_checkmark():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")

    assert 'config.theme !== "light-blue" ? "selected" : ""' in app
    assert 'config.theme === "light-blue" ? "selected" : ""' in app
    assert '.theme-choice:not(.selected) .theme-choice-check' in css
    assert '.theme-choice.selected .theme-choice-check' in css
    assert 'Build 115 R27' in css


def test_light_theme_raises_surface_and_text_contrast_and_restores_faq_edges():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert '--line-strong: rgba(37, 65, 94, .50)' in css
    assert '--text-primary: #1b3148' in css
    assert '.faq-grid .faq-item' in css
    assert 'border: 1px solid #7f96ad' in css


def test_chat_scroll_position_is_saved_and_restored_per_conversation():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'useRef<Map<string, { top: number; atBottom: boolean }>>(new Map())' in app
    assert 'chatScrollPositionsRef.current.set(activeConversationId, { top: node.scrollTop, atBottom })' in app
    assert 'const saved = chatScrollPositionsRef.current.get(activeConversationId);' in app
    assert 'const atBottom = saved?.atBottom ?? true;' in app
    assert 'container.scrollTop = atBottom' in app
    assert '[section, activeConversationId]' in app


def test_opening_a_saved_conversation_keeps_its_saved_follow_state():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'const savedPosition = chatScrollPositionsRef.current.get(thread.id);' in app
    assert 'chatAtBottomRef.current = savedPosition?.atBottom ?? true;' in app
    assert 'chatScrollPositionsRef.current.delete(id);' in app
