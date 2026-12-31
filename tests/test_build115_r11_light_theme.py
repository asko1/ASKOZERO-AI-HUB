from pathlib import Path
import re

ROOT = Path(__file__).parents[1]


def test_about_theme_picker_is_accessible_and_presents_real_previews():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'className="theme-choice-grid" role="group"' in app
    assert 'className={`theme-choice ${config.theme !== "light-blue" ? "selected" : ""}`}' in app
    assert 'aria-pressed={config.theme === "light-blue"}' in app
    assert 'onClick={() => updateConfig({ theme: "light-blue" })}' in app
    assert "theme-preview-dark" in app and "theme-preview-light" in app
    assert "darkDescription" in app and "lightDescription" in app
    assert "<select value={config.theme" not in app


def test_theme_descriptions_exist_for_all_supported_locales():
    theme_copy = (ROOT / "src" / "theme_localization.ts").read_text(encoding="utf-8")
    locales = ("en", "zh", "hi", "es", "ar", "fr", "bn", "pt", "id", "ur", "ru", "de", "ja", "pcm", "arz")
    for locale in locales:
        match = re.search(rf"(?m)^  {locale}: \{{([^\n]+)\}},$", theme_copy)
        assert match, f"Missing appearance translations for {locale}"
        assert "darkDescription:" in match.group(1)
        assert "lightDescription:" in match.group(1)


def test_light_theme_defines_shared_tokens_for_feature_surfaces_and_text():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    required_tokens = ("--surface-panel", "--surface-control", "--text-primary", "--text-secondary", "--text-tertiary", "--border-subtle", "--accent", "--focus-ring")
    for token in required_tokens:
        assert token in styles, f"Missing shared light-theme token {token}"
    required_surfaces = (".model-card", ".training-data-category", ".generated-item", ".monitor-metric-card", ".journal-table", ".first-run-dialog", ".discovery-dialog", ".chat-code-window")
    light_theme = styles[styles.index('/* Build 115 R11 — complete light-blue visual system.'):]
    for selector in required_surfaces:
        assert selector in light_theme, f"Light theme does not cover {selector}"


def test_media_pixels_are_not_filtered_in_light_theme():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    light_theme = styles[styles.index('/* Build 115 R11 — complete light-blue visual system.'):]
    assert ".generated-media-open img" in light_theme
    assert "filter:" not in light_theme
    # The full-size viewer is portaled to document.body, outside .app-shell.
    assert ".media-viewer-content {" in styles
    assert ".media-viewer-image, .media-viewer-video" in styles
    assert "object-fit: contain; object-position: center;" in styles


def test_detached_live_workspace_tracks_saved_theme_between_windows():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    detached = (ROOT / "src" / "LiveWorkspaceWindow.tsx").read_text(encoding="utf-8")
    key = "az-live-workspace-theme-v1"
    assert key in app and key in detached
    assert 'data-theme={theme}' in detached
    assert 'event.key === "az-live-workspace-theme-v1"' in detached


def test_theme_preference_is_persisted_through_application_config():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'updateConfig({ theme: "dark-emerald" })' in app
    assert 'updateConfig({ theme: "light-blue" })' in app
    assert "saveAppConfig(next, next.language)" in app


def test_shared_semantic_tokens_keep_dark_theme_and_light_theme_components_valid():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    root_tokens = styles[styles.index("/* Shared semantic aliases keep component tokens valid in both appearances. */"):styles.index("/* Build 115 R11 — complete light-blue visual system.")]
    for token in ("--text-primary", "--text-secondary", "--text-tertiary", "--border", "--surface-2", "--surface-3", "--accent", "--focus-ring"):
        assert token in root_tokens
    assert "var(--text)" in root_tokens and "var(--muted)" in root_tokens
