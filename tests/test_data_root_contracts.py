"""Regression contracts: storage is usable only after an explicit user choice."""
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

    def test_active_windows_storage_requires_an_explicit_registry_choice(self):
        body = self.lib[self.lib.index("pub(crate) fn app_data_dir") : self.lib.index("fn files_are_identical")]
        windows_branch = body[body.index("match selected_data_root_override()") :]
        self.assertIn("Some(path) if path.is_dir() => Ok(path)", windows_branch)
        self.assertIn("None => Err(DATA_ROOT_NOT_SELECTED.into())", windows_branch)
        self.assertNotIn("legacy_executable_volume_root()", body)
        self.assertNotIn("app.path().app_data_dir()", body)
        self.assertNotIn("std::env::current_exe()", body)

    def test_executable_drive_is_used_only_as_read_only_legacy_migration_source(self):
        legacy = self.lib[self.lib.index("fn legacy_executable_volume_root") : self.lib.index("#[cfg(windows)]\nfn data_root_override_cache")]
        app_data = self.lib[self.lib.index("pub(crate) fn app_data_dir") : self.lib.index("fn files_are_identical")]
        migration = self.lib[self.lib.index("fn migrate_legacy_sources_into") : self.lib.index("fn migrate_legacy_app_data")]
        self.assertIn("std::env::current_exe()", legacy)
        self.assertIn("legacy_executable_volume_root()", migration)
        self.assertIn('volume.join("ASKOZERO_DATA")', migration)
        self.assertIn("legacy_root.is_dir()", migration)
        self.assertNotIn("legacy_executable_volume_root()", app_data)
        self.assertNotIn("create_dir_all(&legacy_root)", migration)

    def test_absent_registry_value_has_no_implicit_drive_or_appdata_fallback(self):
        selected = self.lib[self.lib.index("fn selected_data_root_override") : self.lib.index("pub(crate) fn app_data_dir")]
        app_data = self.lib[self.lib.index("pub(crate) fn app_data_dir") : self.lib.index("fn files_are_identical")]
        crash = self.lib[self.lib.index("fn install_crash_diagnostics") :]
        self.assertIn("None => Err(DATA_ROOT_NOT_SELECTED.into())", app_data)
        self.assertNotIn("executable_volume_root()", app_data)
        self.assertNotIn("app.path().app_data_dir()", app_data)
        self.assertNotIn("std::env::temp_dir()", app_data)
        self.assertIn("Ok(None) | Err(_) => None", crash)
        self.assertIn("windows_volume_root(&path)?", selected)

    def test_selected_parent_folder_is_honored_instead_of_discarding_it_for_drive_root(self):
        start = self.lib.index("fn data_root_for_selected_path")
        body = self.lib[start : self.lib.index("#[tauri::command]", start)]
        self.assertIn("selected_path.canonicalize()", body)
        self.assertIn("selected.join(\"ASKOZERO_DATA\")", body)
        self.assertIn("eq_ignore_ascii_case(\"ASKOZERO_DATA\")", body)
        self.assertNotIn("windows_volume_root(selected_path)?.join(\"ASKOZERO_DATA\")", body)


    def test_pending_storage_migration_keeps_original_root_for_thread_spawn_failure(self):
        body = self.lib[self.lib.index("fn request_pending_storage_migration") : self.lib.index("fn request_user_storage_root")]
        self.assertIn("let previous_root_for_worker = previous_root.clone();", body)
        self.assertIn("previous_root_for_worker.as_deref()", body)
        self.assertIn("let previous_root_for_retry = previous_root_for_worker.clone();", body)
        self.assertIn("), previous_root);", body)

    def test_first_run_does_not_run_qa_or_load_storage_before_user_choice(self):
        body = self.lib[self.lib.index("async fn get_app_state") : self.lib.index("async fn detach_live_workspace")]
        guard = body[:body.index("// Startup QA")]
        self.assertIn("selected_data_root_override()?.is_none()", guard)
        self.assertIn("AppConfig::default()", guard)
        self.assertIn("journal: Vec::new()", guard)
        self.assertNotIn("run_startup_checks", guard)
        self.assertNotIn("migrate_legacy_app_data", guard)

    def test_data_root_change_is_two_phase_and_never_commits_before_migration(self):
        set_body = self.lib[self.lib.index("async fn set_data_root") : self.lib.index("fn prepare_user_selected_storage_root")]
        bootstrap = self.lib[self.lib.index("fn prepare_user_selected_storage_root") : self.lib.index("fn show_storage_bootstrap_error_and_retry")]
        self.assertIn("write_pending_data_root(&canonical)", set_body)
        self.assertNotIn("write_data_root_override", set_body)
        self.assertNotIn("migrate_legacy_sources_into", set_body)
        self.assertIn("migrate_legacy_sources_into(&target, previous_root)", bootstrap)
        self.assertLess(bootstrap.index("migrate_legacy_sources_into"), bootstrap.index("write_data_root_override"))
        self.assertIn("askozero-write-test-", bootstrap)
        self.assertIn("clear_pending_data_root()", bootstrap)

    def test_differing_migration_files_are_preserved_without_aborting_the_tree(self):
        copy = self.lib[self.lib.index("fn copy_tree_preserving_conflicts") : self.lib.index("fn migrate_legacy_sources_into")]
        self.assertIn("files_are_identical(source, &destination)", copy)
        self.assertIn("unique_conflict_path", copy)
        self.assertIn('join("migration_conflicts")', self.lib)
        self.assertIn("CONFLICT_PRESERVED", copy)
        self.assertNotIn("Ничего не перезаписано", copy)

    def test_get_data_root_returns_empty_until_a_user_choice_exists(self):
        body = self.lib[self.lib.index("async fn get_data_root") : self.lib.index("async fn set_data_root")]
        self.assertIn("selected_data_root_override()?", body)
        self.assertIn("unwrap_or_default()", body)
        self.assertNotIn("app_data_dir", body)

    def test_chat_history_is_not_loaded_or_saved_before_storage_is_selected(self):
        load = self.lib[self.lib.index("async fn load_chat_history") : self.lib.index("async fn save_chat_history")]
        self.assertIn("selected_data_root_override()?.is_none()", load)
        self.assertIn('"threads": [], "activeId": ""', load)
        self.assertIn("historyLoadedRootRef.current !== dataRoot", self.app)
        self.assertIn("if (!historyReady) return", self.app)
        self.assertIn("if (!dataRoot.trim())", self.app)

    def test_first_run_cannot_be_completed_until_data_folder_is_selected(self):
        complete = self.app[self.app.index("const completeFirstRun") : self.app.index("const addChatFiles")]
        self.assertIn("!dataRoot.trim()", complete)
        self.assertIn("ui.dataRootRequired", complete)
        self.assertIn("disabled={setupSaving || !dataRoot.trim()}", self.app)
        self.assertIn("setSetupOpen(true)", self.app)

    def test_settings_offer_a_folder_choice_and_explain_no_automatic_drive(self):
        self.assertIn('invoke<string>("get_data_root")', self.app)
        self.assertIn('invoke<string>("set_data_root", { selectedPath: selected })', self.app)
        self.assertEqual(self.app.count("ui.dataRootLabel"), 2)
        self.assertEqual(self.app.count("ui.dataRootChooseDrive"), 2)
        self.assertIn("never selects a drive automatically", self.locale)
        self.assertIn("не выбирает диск автоматически", self.locale)

    def test_data_root_labels_tooltips_and_required_message_exist_in_all_15_locales(self):
        for key in ("dataRootChanged", "dataRootLabel", "dataRootChooseDrive", "dataRootRequired", "storageAndDataDescription"):
            match = re.search(rf"^  {key}: (\[.*\]),$", self.locale, flags=re.M)
            self.assertIsNotNone(match, key)
            values = json.loads(match.group(1))
            self.assertEqual(len(values), 15, key)

    def test_runtime_storage_call_sites_share_the_explicit_data_root_helper(self):
        for source in (self.tasks, self.qa):
            self.assertIn("crate::app_data_dir(", source)
        for source in (self.tasks, self.qa):
            self.assertNotIn("app.path().app_data_dir()", source)

    def test_diagnostic_launcher_never_infers_a_data_root_from_exe_drive(self):
        self.assertIn("HKCU:\\Software\\ASKOZERO\\AIHub", self.launcher)
        self.assertIn("Get-SelectedDataRoot", self.launcher)
        self.assertNotIn("GetPathRoot", self.launcher)
        self.assertNotIn("Join-Path $driveRoot 'ASKOZERO_DATA'", self.launcher)
        self.assertIn("No default drive is used", self.launcher)


    def test_main_window_is_not_created_before_explicit_storage_selection(self):
        config = json.loads((ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
        main = next(window for window in config["app"]["windows"] if window["label"] == "main")
        self.assertFalse(main["create"])
        run = self.lib[self.lib.index("pub fn run()") :]
        self.assertIn("request_user_storage_root(app.handle().clone()", run)
        self.assertIn("window.create = false", run)

    def test_tauri_managed_directories_are_redirected_under_selected_root(self):
        helper = self.lib[self.lib.index("fn selected_tauri_directory_override") : self.lib.index("fn build_tauri_context_on_large_stack")]
        for field in ("config", "data", "local_data", "cache", "log"):
            self.assertIn(f"{field}: Some(root", helper)
        self.assertIn('root.join("webview2")', helper)
        self.assertIn("app_directories_override = Some(selected_tauri_directory_override(root))", self.lib)

    def test_common_runtime_temp_and_model_caches_follow_user_selected_root(self):
        helper = self.lib[self.lib.index("fn prepare_selected_runtime_directories") : self.lib.index("fn files_are_identical")]
        for variable in ("TEMP", "TMP", "TMPDIR", "XDG_CACHE_HOME", "HF_HOME", "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE", "HF_DATASETS_CACHE", "HF_MODULES_CACHE", "HF_ASSETS_CACHE", "TRANSFORMERS_CACHE", "DIFFUSERS_CACHE", "TORCH_HOME", "TORCHINDUCTOR_CACHE_DIR", "TORCH_EXTENSIONS_DIR", "TRITON_CACHE_DIR", "NUMBA_CACHE_DIR", "CUPY_CACHE_DIR", "CUDA_CACHE_PATH", "SENTENCE_TRANSFORMERS_HOME", "PYTHONPYCACHEPREFIX", "MPLCONFIGDIR", "YOLO_CONFIG_DIR", "PIP_CACHE_DIR", "UV_CACHE_DIR"):
            self.assertIn(f'("{variable}",', helper)
        self.assertIn('cache.join("model-repositories")', helper)
        self.assertIn('legacy_model_repositories.is_dir()', helper)
        self.assertNotIn('create_dir_all(legacy_model_repositories)', helper)
        self.assertIn('cache.join("torch")', helper)

    def test_legacy_default_workspace_is_rebased_after_user_selects_new_root(self):
        body = self.lib[self.lib.index("fn normalize_default_workspace_path") : self.lib.index("fn load_config(app:")]
        self.assertIn("legacy_executable_volume_root()", body)
        self.assertIn('volume.join("ASKOZERO_DATA").join("workspace")', body)
        self.assertIn('drive))', body)
        self.assertIn("legacy_roaming_app_data_dir()", body)
        self.assertIn('new_root.join("workspace")', body)

    def test_subsystem_path_overlap_is_rejected_to_prevent_copy_into_itself(self):
        migration = self.lib[self.lib.index("fn migrate_legacy_sources_into_once") : self.lib.index("fn migrate_legacy_sources_into(")]
        self.assertIn("storage_paths_overlap(previous, target)", migration)
        self.assertIn("storage_paths_overlap(&legacy_root, target)", migration)
        self.assertIn("storage_paths_overlap(&legacy_appdata, target)", migration)
        self.assertIn("storage_paths_overlap(&legacy_local_data, &webview_target)", migration)

    def test_installer_and_data_root_are_separate_user_choices(self):
        instructions = (ROOT / "docs" / "USER_INSTALLATION.md").read_text(encoding="utf-8-sig")
        self.assertIn("choose a separate folder for ASKOZERO data", instructions)
        self.assertIn("Do not select the application installation folder", instructions)
        self.assertIn("Uninstall removes program files only", instructions)


if __name__ == "__main__":
    unittest.main()
