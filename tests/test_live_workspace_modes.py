from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_live_workspace_has_three_user_selected_modes_and_persists_mode():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert 'type LiveWorkspaceMode = "full" | "compact" | "collapsed"' in app
    assert 'az-live-workspace-mode-v1' in app
    assert 'changeLiveWorkspaceMode("full")' in app
    assert 'changeLiveWorkspaceMode("compact")' in app
    assert 'changeLiveWorkspaceMode("collapsed")' in app
    assert '.live-workspace-dock-compact' in css
    assert '.live-workspace-dock-full' not in css or '.live-workspace-dock {' in css


def test_live_workspace_drag_resize_and_bounds_are_persisted():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert 'az-live-workspace-bounds-v1' in app
    assert 'setPointerCapture(event.pointerId)' in app
    assert 'if (pointer.action === "drag")' in app and 'pointer.startWidth + dx' in app
    assert 'live-workspace-resize-grip' in app
    assert 'cursor: nwse-resize' in css
    assert 'cursor: grab' in css


def test_compact_workspace_hides_sparklines_and_shows_ram_used_total():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert 'live-workspace-metric-detail' in app
    assert 'systemMetrics.ramUsedBytes' in app and 'systemMetrics.ramTotalBytes' in app
    assert '.live-workspace-dock-compact .live-workspace-metric svg { display: none; }' in css
    assert 'grid-template-rows: minmax(46px,3fr) minmax(0,7fr)' in css


def test_compact_mode_minimum_geometry_preserves_readable_resource_strip():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert "Math.max(560, parsed.width as number)" in app
    assert 'liveWorkspaceMode === "compact" ? 560 : 520' in app
    assert 'liveWorkspaceMode === "compact" ? 210 : 260' in app
    assert "min-width: 560px; min-height: 210px" in css


def test_detached_window_geometry_is_persisted_and_offscreen_restore_is_prevented():
    popout = (ROOT / "src" / "LiveWorkspaceWindow.tsx").read_text(encoding="utf-8")
    capability = (ROOT / "src-tauri" / "capabilities" / "live-workspace.json").read_text(encoding="utf-8")
    assert "az-live-workspace-window-bounds-v1" in popout
    assert "availableMonitors()" in popout
    assert "boundsIntersectMonitor(saved, monitor)" in popout
    assert "outerPosition()" in popout and "outerSize()" in popout
    assert "PhysicalPosition(saved.x, saved.y)" in popout
    assert "core:window:allow-set-position" in capability
    assert "core:window:allow-set-size" in capability


def test_detached_window_can_return_to_main_app_and_uses_native_window_events():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "live-workspace-return" in app
    assert 'invoke("reattach_live_workspace")' in app
    assert rust.index(".build()") < rust.index("window.on_window_event(move |event|")
    assert ".min_inner_size(600.0, 360.0)" in rust
