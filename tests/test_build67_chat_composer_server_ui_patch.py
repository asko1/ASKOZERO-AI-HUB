from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_inner_chat_composer_control_keeps_the_workspace_base_surface():
    """The bordered text-entry control keeps the Build 70 base surface."""
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    matches = list(re.finditer(r"(?m)^\.composer-box\s*\{([^}]*)\}", css))
    assert matches, "composer panel rule missing"
    assert "background: var(--surface-base);" in matches[-1].group(1)
    assert ".chat-content-area .composer-wrap" in css
    assert "background: linear-gradient(180deg, transparent, #0b1215 20%);" in css
    # The textarea remains a transparent child of the single outer panel.
    assert ".composer-box textarea" in css
    assert "background:transparent;box-shadow:none" in css


def test_external_llama_server_is_labeled_and_never_offers_managed_stop():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    hub = app.split('className="llama-server-control"', 1)[1].split('className="profile-model-select"', 1)[0]
    assert 'state === "runningExternal" ? ui.serverRunningExternal' in hub
    assert 'state === "runningExternal"\n                    ? null' in hub

    localization = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    assert "Внешний сервер активен · ASKOZERO им не управляет" in localization


def test_backend_never_claims_external_server_as_managed_or_kills_it():
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    status = tasks.split("pub async fn managed_profile_server_status", 1)[1].split(
        "pub async fn start_managed_profile_server", 1
    )[0]
    stop = tasks.split("pub async fn stop_managed_profile_server", 1)[1].split(
        "pub async fn restart_managed_profile_server", 1
    )[0]
    assert '"runningExternal"' in status
    assert "pid: None" in status
    assert 'if status.state == "runningExternal"' in stop
    assert "не завершает внешние процессы" in stop
