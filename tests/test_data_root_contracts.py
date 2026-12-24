"""Regression contracts for the single, drive-root ASKOZERO data directory."""
from pathlib import Path
import json
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DataRootContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        cls.tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
        cls.qa = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
        cls.app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        cls.locale = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
        cls.launcher = (ROOT / "START_ASKOZERO_WITH_DIAGNOSTICS.ps1").read_text(encoding="utf-8-sig")

    def test_default_root_comes_from_executable_volume_not_executable_parent(self):
        body = self.lib[self.lib.index("fn executable_volume_root") : self.lib.index("#[cfg(windows)]\nfn read_data_root_override")]
        root_helper = self.lib[self.lib.index("fn windows_volume_root") : self.lib.index("/// The default data folder")]
        storage = self.lib[self.lib.index("pub(crate) fn app_data_dir") : self.lib.index("fn files_are_identical")]
        self.assertIn("std::env::current_exe()", body)
        self.assertIn("windows_volume_root(&executable)", body)
        self.assertIn('join("ASKOZERO_DATA")', storage)
        self.assertNotIn("executable.parent()", body)
        self.assertIn("Prefix::Disk(drive) | std::path::Prefix::VerbatimDisk(drive)", root_helper)

    def test_selected_folder_is_normalized_to_its_drive_root(self):
        body = self.lib[self.lib.index("fn data_root_for_selected_path") : self.lib.index("fn migrate_legacy_app_data")]
        self.assertIn("windows_volume_root(selected_path)", body)
        self.assertIn('join("ASKOZERO_DATA")', body)

    def test_windows_storage_does_not_fall_back_to_tauri_appdata(self):
        body = self.lib[self.lib.index("pub(crate) fn app_data_dir") : self.lib.index("fn files_are_identical")]
        windows_branch = body[body.index("#[cfg(windows)]") : body.index("#[cfg(not(windows))]")]
        self.assertIn("selected_data_root_override()?", windows_branch)
        self.assertIn("executable_volume_root()", windows_branch)
        self.assertNotIn("app.path().app_data_dir()", windows_branch)

    def test_invalid_saved_drive_preference_does_not_silently_fall_back(self):
        body = self.lib[self.lib.index("fn selected_data_root_override") : self.lib.index("pub(crate) fn app_data_dir")]
        self.assertIn("Result<Option<PathBuf>, String>", body)
        self.assertIn("windows_volume_root(&path)?", body)
        crash = self.lib[self.lib.index("fn install_crash_diagnostics") : self.lib.index("fn run") if "fn run" in self.lib[self.lib.index("fn install_crash_diagnostics"):] else len(self.lib)]
        self.assertIn("Err(_) => None", crash)

    def test_migration_is_read_only_for_legacy_appdata_and_keeps_old_copy(self):
        body = self.lib[self.lib.index("fn migrate_legacy_app_data") : self.lib.index("/// Read an external worker")]
        self.assertIn("app.path().app_data_dir()", body)
        self.assertIn("copy_missing_tree(&legacy, &current, 0)", body)
        self.assertIn(".legacy_appdata_imported", body)
        self.assertNotIn("remove_dir_all(&legacy)", body)
        self.assertNotIn("remove_file(&legacy", body)

    def test_conflicting_files_are_never_silently_overwritten_or_ignored(self):
        compare = self.lib[self.lib.index("fn files_are_identical") : self.lib.index("/// Copies files")]
        copy = self.lib[self.lib.index("fn copy_missing_tree") : self.lib.index("fn write_data_root_override")]
        self.assertIn("files_are_identical(source, destination)", copy)
        self.assertIn("Ничего не перезаписано", copy)
        self.assertIn("create_new(true)", copy)
        self.assertIn("std::io::copy(&mut input, &mut output)", copy)
        self.assertIn("64 * 1024", compare)

    def test_settings_offer_a_drive_choice_and_explain_root_normalization(self):
        self.assertIn('invoke<string>("get_data_root")', self.app)
        self.assertIn('invoke<string>("set_data_root", { selectedPath: selected })', self.app)
        self.assertEqual(self.app.count("ui.dataRootLabel"), 2)
        self.assertEqual(self.app.count("ui.dataRootChooseDrive"), 2)
        self.assertIn("defaultWorkspacePath", self.app)
        self.assertIn("workspacePathDisplay", self.app)
        self.assertIn("setupWorkspacePathDisplay", self.app)
        self.assertIn("choose any folder on it", self.locale)
        self.assertIn("выберите на нём любую папку", self.locale)

    def test_data_root_labels_and_tooltips_are_present_in_all_15_locales(self):
        for key in ("dataRootLabel", "dataRootChooseDrive", "storageAndDataDescription", "dataRootChanged"):
            match = re.search(rf"^  {key}: (\[.*\]),$", self.locale, flags=re.M)
            self.assertIsNotNone(match, key)
            values = json.loads(match.group(1))
            self.assertEqual(len(values), 15, key)
        self.assertIn('| "dataRootChanged" | "dataRootLabel"', self.locale)

    def test_runtime_storage_call_sites_share_the_data_root_helper(self):
        for source in (self.tasks, self.qa):
            self.assertIn("crate::app_data_dir(", source)
        for source in (self.tasks, self.qa):
            self.assertNotIn("app.path().app_data_dir()", source)

    def test_diagnostics_launcher_uses_selected_drive_or_executable_drive(self):
        self.assertNotIn("$env:APPDATA", self.launcher)
        self.assertNotIn("com.askozero.aihub", self.launcher)
        self.assertIn("HKCU:\\Software\\ASKOZERO\\AIHub", self.launcher)
        self.assertIn("GetPathRoot", self.launcher)
        self.assertIn("ASKOZERO_DATA", self.launcher)

    def test_selected_root_is_committed_only_after_copy_succeeds(self):
        body = self.lib[self.lib.index("async fn set_data_root") : self.lib.index("async fn get_storage_info")]
        self.assertLess(body.index("copy_missing_tree(&active"), body.index("write_data_root_override(&target_clone)"))
        self.assertIn("create_dir_all(&target_clone)", body)
        self.assertIn("askozero-write-test-", body)
        same_drive = body[body.index("if same_storage_path(&current, &target)") : body.index("let app_clone = app.clone();")]
        self.assertIn("write_data_root_override(&target)", same_drive)


if __name__ == "__main__":
    unittest.main()
