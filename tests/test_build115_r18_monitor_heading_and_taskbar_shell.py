from pathlib import Path
import re
import json

ROOT = Path(__file__).resolve().parents[1]


def test_light_monitor_hardware_inventory_uses_blue_not_inherited_emerald_text():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    required = (
        '.app-shell[data-theme="light-blue"] .monitor-page .hardware-gpu-list > strong',
        '.app-shell[data-theme="light-blue"] .monitor-page .hardware-gpu-row > svg',
        '.app-shell[data-theme="light-blue"] .monitor-page .hardware-gpu-row small',
        '.app-shell[data-theme="light-blue"] .monitor-page .hardware-tools-row',
        '.app-shell[data-theme="light-blue"] .monitor-page .hardware-tools-row small',
    )
    for selector in required:
        assert selector in css
    block = css[css.index("/* Build 115 R18"):]
    assert "color: #2d5f8a;" in block
    assert "color: #356fa7;" in block
    assert "color: #526a80;" in block


def test_page_eyebrows_share_chat_typography_without_forced_uppercase():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    block = css[css.index("/* Build 115 R18"): ]
    assert '.app-shell .page-heading > div > .eyebrow' in block
    assert 'letter-spacing: .2px;' in block
    assert 'text-transform: none;' in block
    assert 'journalCopy.eventHistory.toLocaleUpperCase()' not in app


def test_russian_section_eyebrows_are_sentence_case():
    ui = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    loc = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
    assert '"Рабочее пространство аудио"' in ui
    assert '"Справка по приложению"' in ui
    assert '"Информация о приложении"' in loc


def test_windows_shell_supplies_relaunch_command_display_name_and_embedded_exe_icon():
    shell = (ROOT / "src-tauri" / "src" / "windows_shell.rs").read_text(encoding="utf-8")
    assert "PKEY_RELAUNCH_COMMAND" in shell
    assert "PKEY_RELAUNCH_DISPLAY_NAME" in shell
    assert 'let relaunch_display_name = "ASKOZERO AI Hub";' in shell
    assert "set_shell_window_identity(root_hwnd, &icon_cache.executable_path)" in shell
    assert "LoadImageW(module, resource_name, IMAGE_ICON" in shell
    assert "TAURI_WINDOWS_APP_ICON_RESOURCE_ID: usize = 32_512" in shell
    assert "relaunch_icon_resource(executable_path)" in shell
    assert "TAURI_WINDOWS_APP_ICON_RESOURCE_ID: i32 = 32_512" in shell


def test_installer_refreshes_only_existing_askozero_taskbar_pin():
    hook = (ROOT / "src-tauri" / "nsis" / "installer-hooks.nsh").read_text(encoding="utf-8")
    assert '${PRODUCTNAME}.lnk' in hook
    assert 'User Pinned\\TaskBar' in hook
    assert 'SHChangeNotify' in hook
    assert 'SetLnkAppUserModelId "$2"' in hook
    assert 'CreateShortcut "$2" "$INSTDIR\\${MAINBINARYNAME}.exe" "" "$INSTDIR\\${MAINBINARYNAME}.exe" 0' in hook


def test_release_manifest_and_about_build_identifier_are_synchronized():
    manifest = json.loads((ROOT / "release_manifest.json").read_text(encoding="utf-8"))
    build_info = (ROOT / "src" / "build_info.ts").read_text(encoding="utf-8")
    assert manifest["development_build"] == re.search(r'APP_DEVELOPMENT_BUILD = "([^"]+)"', build_info).group(1)
    assert f'APP_DEVELOPMENT_BUILD = "{manifest["development_build"]}"' in build_info
