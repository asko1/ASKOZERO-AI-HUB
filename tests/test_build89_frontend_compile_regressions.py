from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_system_monitor_effect_uses_user_requested_global_panel_and_declared_state() -> None:
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    monitor_effect_start = app.index('useEffect(() => {\n    if (!monitorRequested')
    monitor_effect_end = app.index("\n  }, [monitorRequested, invoke, ui.monitorStartFailed]);", monitor_effect_start)
    monitor_effect = app[monitor_effect_start:monitor_effect_end]

    state_declaration = app.index('const [liveWorkspaceMode, setLiveWorkspaceMode]')
    ui_declaration = app.index("const ui = getAppUiCopy(config.language)")
    requested_declaration = app.index('const monitorRequested = section === "monitor" || liveWorkspaceOpen || liveWorkspaceDetached;')
    assert state_declaration < requested_declaration < monitor_effect_start
    assert ui_declaration < monitor_effect_start
    assert 'if (!monitorRequested || !isTauriRuntime()) return;' in monitor_effect
    assert "ui.monitorStartFailed" in monitor_effect
    assert "}, [monitorRequested, invoke, ui.monitorStartFailed]);" in app[monitor_effect_start:]


def test_icon_name_union_paths_and_jsx_usages_are_synchronized() -> None:
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    type_match = re.search(r"type IconName = (.*?);", app)
    assert type_match, "IconName union not found"
    declared = set(re.findall(r'"([a-z-]+)"', type_match.group(1)))

    paths_match = re.search(
        r"const paths: Record<IconName, ReactNode> = \{(.*?)\n  \};", app, re.S
    )
    assert paths_match, "IconName path map not found"
    mapped = set(re.findall(r'(?:^|,)\s*"?([a-z-]+)"?\s*:', paths_match.group(1)))
    used = set(re.findall(r'<Icon\s+name="([a-z-]+)"', app))

    assert declared == mapped, f"IconName/path mismatch: missing paths={declared - mapped}, undeclared paths={mapped - declared}"
    assert used <= declared, f"JSX uses undeclared icon names: {used - declared}"
    assert "layers" in declared and "close" in declared
    assert '<Icon name="x"' not in app
