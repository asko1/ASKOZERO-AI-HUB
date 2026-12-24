from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
CSS = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")


def test_responsive_navigation_is_a_real_drawer_not_a_permanent_rail():
    assert 'className="sidebar-backdrop"' in APP
    assert 'aria-controls="app-sidebar"' in APP
    assert 'aria-expanded={isSidebarOpen}' in APP
    assert 'aria-hidden={!isSidebarOpen && window.innerWidth <= 900}' in APP
    assert 'window.innerWidth <= 900) setSidebarOpen(false)' in APP
    assert 'event.key === "Escape"' in APP
    assert "transform: translateX(-105%)" in CSS
    assert ".app-shell.sidebar-open .sidebar { transform: translateX(0); visibility: visible; }" in CSS
    assert ".sidebar-backdrop {" in CSS


def test_sidebar_navigation_is_semantically_labeled():
    assert 'aria-label={sidebarCopy.workspace}' in APP
    assert 'aria-current={section === item.id ? "page" : undefined}' in APP
    assert 'aria-label={isSidebarOpen ? sidebarCopy.collapse : sidebarCopy.expand}' in APP
    assert '<Icon name={isSidebarOpen ? "close" : "menu"}/>' in APP


def test_design_refinement_has_shared_surface_tokens_and_legible_controls():
    assert "--surface-input: #0f191d" in CSS
    assert "--focus-ring:" in CSS
    assert "min-height: 42px" in CSS
    assert ".panel {" in CSS
    assert ".page-heading h1, .chat-heading h1" in CSS
    assert ".models-page .model-card" in CSS
    assert ".training-page .method-card" in CSS
    assert ".settings-page .settings-layout" in CSS


def test_small_screen_topbar_and_workspace_have_dedicated_layouts():
    assert "@media (max-width: 900px)" in CSS
    assert "@media (max-width: 640px)" in CSS
    assert "@media (max-width: 380px)" in CSS
    assert "topbar-resource-strip" not in CSS
    assert ".content-area.chat-content-area { padding: 14px 10px 8px; }" in CSS


def test_reduced_motion_and_keyboard_focus_are_preserved():
    assert ":focus-visible" in CSS
    assert "prefers-reduced-motion: reduce" in CSS


def test_mobile_drawer_uses_modal_semantics_and_inerts_background():
    assert 'role={isSidebarOpen && window.innerWidth <= 900 ? "dialog" : undefined}' in APP
    assert 'aria-modal={isSidebarOpen && window.innerWidth <= 900 ? true : undefined}' in APP
    assert '<main ref={mainAreaRef} className="main-area" inert={isSidebarOpen && window.innerWidth <= 900}>' in APP


def test_mobile_drawer_traps_focus_and_restores_trigger_focus():
    assert 'sidebarRef.current?.querySelector<HTMLElement>(".nav-item")?.focus()' in APP
    assert 'mobileMenuRef.current?.focus()' in APP
    assert 'event.shiftKey && document.activeElement === first' in APP
    assert 'document.activeElement === last' in APP
    assert "event.preventDefault();\n        last.focus();" in APP
    assert "event.preventDefault();\n        first.focus();" in APP


def test_sidebar_actions_use_explicit_button_types_and_names():
    assert '<button type="button" className="history-item"' in APP
    assert '<button type="button" className="history-delete"' in APP
    assert 'aria-label={sidebarCopy.deleteConversation}' in APP
    assert 'aria-label={ui.parameters}' in APP


def test_sidebar_ref_uses_a_real_dom_type_for_aside_elements():
    assert 'useRef<HTMLElementTagNameMap["aside"] | null>(null)' in APP
    assert "HTMLAsideElement" not in APP

def test_topbar_keeps_connection_model_selectors_and_refresh_but_has_no_extra_chevron():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    topbar = app.split('<header className="topbar">', 1)[1].split('</header>', 1)[0]
    assert 'aria-label={ui.connectionProfile}' in topbar
    assert 'aria-label={ui.activeLanguageModel}' in topbar
    assert 'onClick={() => void refreshAllModels()}' in topbar
    assert '<Icon name="chevron" size={14}/>' not in topbar

def test_chat_generation_status_and_final_metrics_are_shown_next_to_assistant_identity():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "ui.chatStatusThinking" in app
    assert "ui.chatStatusGenerating" in app
    assert "ui.chatStatusCompleted" in app
    assert "ui.chatTokensPerSecond" in app
    assert 'Date.now() - chatStartedAtRef.current' in app
    assert "chat-generation-live" in app and "chat-generation-result" in app
    assert 'className="chat-generation-placeholder"' not in app

