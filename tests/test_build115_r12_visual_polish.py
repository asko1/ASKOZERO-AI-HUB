from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_in_app_monitor_uses_active_theme_for_shell_cards_and_log():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert '--monitor-dock-bg:' in styles
    assert '--monitor-card-bg:' in styles
    assert '--monitor-log-bg:' in styles
    assert '.app-shell .live-workspace-dock {' in styles
    assert '.app-shell .live-workspace-metric {' in styles
    assert '.app-shell .live-workspace-log {' in styles
    assert 'background: var(--monitor-log-bg);' in styles


def test_detached_monitor_has_complete_independent_dark_and_light_palettes():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    for theme in ("dark-emerald", "light-blue"):
        root = f'.live-workspace-popout-root[data-theme="{theme}"]'
        assert root in styles
    for token in ("--popout-card:", "--popout-log:", "--popout-log-text:", "--popout-control:", "--popout-selected:", "--popout-accent:"):
        assert token in styles
    assert '.live-workspace-popout-root .live-workspace-popout-log' in styles
    assert '.live-workspace-popout-root .live-workspace-popout-search' in styles


def test_detached_monitor_receives_explicit_theme_events_not_only_storage_events():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    detached = (ROOT / "src" / "LiveWorkspaceWindow.tsx").read_text(encoding="utf-8")
    assert 'emit("az:live-workspace-theme", { theme })' in app
    assert 'listen("az:live-workspace-theme-request"' in app
    assert 'listen<{ theme?: string }>("az:live-workspace-theme"' in detached
    assert 'emit("az:live-workspace-theme-request")' in detached
    assert 'offTheme?.()' in detached


def test_chat_history_and_message_participants_use_theme_aware_icons():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert 'className="history-chat-icon"' in app
    assert 'message.role === "assistant" ? "brain" : "user"' in app
    assert 'user: <><circle cx="12" cy="8"' in app
    assert ".app-shell .history-chat-icon" in styles
    assert ".app-shell .message-avatar" in styles
    assert '.app-shell[data-theme="light-blue"] .message-avatar.user' in styles


def test_r12_visual_hierarchy_strengthens_edges_in_both_themes():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert '.app-shell[data-theme="dark-emerald"] {' in styles
    assert '.app-shell[data-theme="light-blue"] {' in styles
    assert '--line-strong: rgba(165, 205, 190, .27);' in styles
    assert '--line-strong: rgba(39, 78, 118, .30);' in styles
    assert '.app-shell .page-section > .page-heading' in styles
    assert '.app-shell .message-row:last-child' in styles
