#!/usr/bin/env python3
"""Static acceptance checks for the ASKOZERO branded Windows installer."""
from __future__ import annotations
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
conf = json.loads((ROOT / "src-tauri/tauri.conf.json").read_text(encoding="utf-8"))
manifest = json.loads((ROOT / "release_manifest.json").read_text(encoding="utf-8"))
nsis = conf["bundle"]["windows"]["nsis"]
assert conf["bundle"]["licenseFile"] == "../docs/legal/SHORT_AGREEMENT.txt"
agreement_path = (ROOT / "src-tauri" / conf["bundle"]["licenseFile"]).resolve()
assert agreement_path.is_file(), f"Installer agreement file is missing: {agreement_path}"
assert nsis["installerIcon"] == "icons/icon.ico"
assert nsis["uninstallerIcon"] == "icons/icon.ico"
assert nsis["headerImage"] == "icons/installer-header.bmp"
assert nsis["sidebarImage"] == "icons/installer-sidebar.bmp"
assert nsis["displayLanguageSelector"] is False
assert nsis["installMode"] == "currentUser"
assert nsis["languages"][0] == "English", "English must be the fallback when Windows locale is unsupported"
expected_languages = {
    "Arabic", "Bulgarian", "Dutch", "English", "Farsi", "French", "German", "Hebrew",
    "Italian", "Japanese", "Korean", "Norwegian", "Polish", "Portuguese", "PortugueseBR",
    "Russian", "SimpChinese", "Spanish", "SpanishInternational", "Swedish", "TradChinese",
    "Turkish", "Ukrainian", "Vietnamese",
}
assert set(nsis["languages"]) == expected_languages
assert conf["bundle"]["windows"]["webviewInstallMode"] == {"type": "embedBootstrapper", "silent": True}
assert manifest["installer_filename"] == "ASKOZEROAIHub_Setup.exe"
assert conf["bundle"]["resources"].get("../python/runtime_bundle/az_worker/") == "python-runtime/az_worker/"


# Tauri's Windows NSIS template installs each bundle.resources target directly
# below $INSTDIR; Windows resource_dir() is the executable directory. Keep the
# installer hook and post-install smoke verifier on that exact layout.
hooks = (ROOT / "src-tauri/nsis/installer-hooks.nsh").read_text(encoding="utf-8-sig")
smoke = (ROOT / "tools/verify_installed_setup.ps1").read_text(encoding="utf-8-sig")
assert "$INSTDIR\\python-runtime\\az_worker" in hooks
assert "$INSTDIR\\training-runtime\\python\\python.exe" in hooks
assert '"$INSTDIR\\${MAINBINARYNAME}.exe" 0' in hooks
assert "$resourceRoot = $InstallRoot" in smoke
assert "$INSTDIR\\resources\\python-runtime" not in hooks
assert "Join-Path $InstallRoot 'resources'" not in smoke

hooks = (ROOT / "src-tauri/nsis/installer-hooks.nsh").read_text(encoding="utf-8")
for code in (
    "AZI-SETUP-1101", "AZI-SETUP-1102", "AZI-SETUP-1103",
    "AZI-SETUP-1201", "AZI-SETUP-1202", "AZI-SETUP-1203", "AZI-SETUP-1204", "AZI-SETUP-1205",
    "AZI-SETUP-1301", "AZI-SETUP-1000",
):
    if code.startswith("AZI-SETUP-11"):
        assert code in "\n".join((ROOT / f"src-tauri/nsis/languages/{lang}.nsh").read_text(encoding="utf-8") for lang in ("English", "Russian", "Swedish"))
    else:
        assert code in hooks
assert "ASKOZERO-Setup-Error.log" in hooks
assert "Function .onInstFailed" in hooks
assert "aziUnexpectedFailure" in hooks
assert "Var ASKOZEROErrorHandled" in hooks
assert "StrCpy $DeleteAppDataCheckboxState 0" in hooks
assert "Call ASKOZERO_RollbackFailedInstall" in hooks
assert "Function ASKOZERO_RollbackFailedInstall" in hooks
assert "StrCmp $R5 \"\\\" asko_reject_data_target" in hooks
assert "StrCmp $R2 $R3 asko_reject_data_target" in hooks
assert "StrCpy $R3 $R1 $R2" not in hooks, "Do not use ambiguous raw-prefix path overlap checks"

# Custom diagnostic strings are defined for each NSIS language ID, including explicit English fallback.
lang_defs = re.findall(r"(?m)^LangString (azi\w+) (\d+) \"", hooks)
lang_id_set = {int(lang_id) for _, lang_id in lang_defs}
required_lang_ids = {
    1025, 1026, 1043, 1033, 1065, 1036, 1031, 1037, 1040, 1041, 1042, 1044,
    1045, 2070, 1046, 1049, 2052, 1034, 3082, 1053, 1028, 1055, 1058, 1066,
}
assert required_lang_ids.issubset(lang_id_set), f"Custom installer diagnostics are missing language IDs: {required_lang_ids - lang_id_set}"
for lang in ("English", "Russian", "Swedish"):
    content = (ROOT / f"src-tauri/nsis/languages/{lang}.nsh").read_text(encoding="utf-8")
    for key in ("webview2AbortError", "webview2DownloadError", "webview2InstallError"):
        assert re.search(rf"(?m)^LangString {key} .*AZI-SETUP-11", content), f"{lang}: {key} has no AZI error code"

agreement = agreement_path.read_text(encoding="utf-8")
assert 5 <= len([sentence for sentence in agreement.replace("!", ".").split(".") if sentence.strip()]) <= 7, "The installer agreement must stay short (5–7 sentences)."
for image in ("installer-header.bmp", "installer-sidebar.bmp"):
    path = ROOT / "src-tauri/icons" / image
    assert path.is_file() and path.stat().st_size > 1000

workflow = (ROOT / ".github/workflows/release-windows.yml").read_text(encoding="utf-8")
assert "workflow_dispatch:" in workflow
assert "release/windows-x64/ASKOZEROAIHub_Setup.exe" in workflow
assert "release/windows-x64/*.exe" not in workflow
assert "Publish manually requested Windows Pre-Release" in workflow
rust = (ROOT / "src-tauri/src/lib.rs").read_text(encoding="utf-8")
assert "ensure_data_root_is_separate_from_installation" in rust
assert "storage_paths_overlap(data_root, install_dir)" in rust
assert "prepare_user_selected_storage_root" in rust

print("Installer design contract: PASS")
print("  one canonical Setup name, OS-locale NSIS UI, install-folder page and agreement")
print("  bundled WebView2 bootstrapper, numbered errors for all 24 installer locales")
print("  data-root isolation, rollback for incomplete installs and uninstall preservation")
print("  GitHub Actions publishes only the canonical Setup and SHA-256")
