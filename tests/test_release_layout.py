from pathlib import Path
import json
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseLayoutTests(unittest.TestCase):
    def test_release_outputs_are_one_canonical_setup_and_checksum(self):
        launcher = (ROOT / 'BUILD_RELEASE.bat').read_text(encoding='utf-8')
        script = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        manifest = json.loads((ROOT / 'release_manifest.json').read_text(encoding='utf-8'))
        self.assertIn('tools\\build_release.ps1', launcher)
        self.assertIn('release\\windows-x64', script)
        self.assertIn('release/windows-x64', (ROOT / '.github' / 'workflows' / 'release-windows.yml').read_text(encoding='utf-8'))
        self.assertEqual(manifest['installer_filename'], 'ASKOZEROAIHub_Setup.exe')
        self.assertIn('$InstallerFileName', script)
        self.assertIn("'SHA256SUMS.txt'", script)
        self.assertNotIn('Compress-Archive', script)
        self.assertNotIn("Publish-ReleaseFile -Source $stagedAppExe", script)
        self.assertNotIn("Publish-ReleaseFile -Source $portableZipStaging", script)

    def test_npm_dependency_install_accepts_a_generated_lockfile(self):
        release_script = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        test_script = (ROOT / 'tools' / 'build_test.ps1').read_text(encoding='utf-8-sig')
        for script in (release_script, test_script):
            self.assertIn('function Install-NpmDependencies', script)
            self.assertIn("'package-lock.json'", script)
            self.assertIn("@('ci', '--no-audit', '--no-fund')", script)
            self.assertIn("@('install', '--no-audit', '--no-fund')", script)

        # npm install creates this file on the first build. Its presence must not
        # make the next test/build fail or cause the lockfile to be deleted.
        package = json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))
        lock_path = ROOT / 'package-lock.json'
        if lock_path.exists():
            lock = json.loads(lock_path.read_text(encoding='utf-8'))
            self.assertEqual(lock.get('name'), package['name'])
            self.assertEqual(lock.get('version'), package['version'])
            self.assertIn('', lock.get('packages', {}))


    def test_diagnostic_launchers_are_developer_recovery_tools_and_not_shipped(self):
        test_script = (ROOT / 'tools' / 'build_test.ps1').read_text(encoding='utf-8-sig')
        release_script = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        self.assertIn('Ensure-AsciiDiagnosticLauncher', test_script)
        self.assertTrue((ROOT / 'START_ASKOZERO_WITH_DIAGNOSTICS.ps1').is_file())
        self.assertTrue((ROOT / 'START_ASKOZERO_WITH_DIAGNOSTICS.bat').is_file())
        self.assertNotIn('START_ASKOZERO_WITH_DIAGNOSTICS', release_script)
        config = json.loads((ROOT / 'src-tauri' / 'tauri.conf.json').read_text(encoding='utf-8'))
        self.assertNotIn('START_ASKOZERO_WITH_DIAGNOSTICS', json.dumps(config))
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        live_window = (ROOT / 'src' / 'LiveWorkspaceWindow.tsx').read_text(encoding='utf-8')
        self.assertIn('LiveWorkspaceWindow', app)
        self.assertIn('az-live-workspace-activity-state-v1', live_window)
        self.assertIn('activityFilter', live_window)

    def test_build_scripts_handle_native_stderr_by_exit_code_not_error_text(self):
        test_script = (ROOT / 'tools' / 'build_test.ps1').read_text(encoding='utf-8-sig')
        release_script = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        for script in (test_script, release_script):
            self.assertIn("$previousErrorActionPreference = $ErrorActionPreference", script)
            self.assertIn("$ErrorActionPreference = 'Continue'", script)
            self.assertIn('@Arguments 2>&1 | ForEach-Object', script)
            self.assertIn('$code = $LASTEXITCODE', script)
            self.assertIn('if ($null -eq $code) { $code = 1 }', script)
            self.assertIn("$ErrorActionPreference = $previousErrorActionPreference", script)
        self.assertIn('function Test-NpmDependencyTree', test_script)
        self.assertIn('& npm.cmd ls --depth=0 2>&1 | Out-Null', test_script)

    def test_build_scripts_run_full_pytest_suite_and_localization_gates(self):
        release = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        developer = (ROOT / 'tools' / 'build_test.ps1').read_text(encoding='utf-8-sig')
        requirements = (ROOT / 'test-requirements.txt').read_text(encoding='utf-8')
        for script in (release, developer):
            self.assertIn("'-m', 'pytest'", script)
            self.assertNotIn("compat\\v0_4\\tests", script)
            self.assertIn("'tests'", script)
            self.assertIn("'test-requirements.txt'", script)
            self.assertIn("tools\\audit_backend_localization.cjs", script)
            self.assertIn("tools\\run_node_contract_tests.cjs", script)
        self.assertIn("'--strict-ui'", release)
        self.assertIn("'--strict-ui'", developer)
        self.assertIn('pytest>=8.3,<9', requirements)

    def test_release_workflow_uploads_only_canonical_setup_and_generated_body(self):
        workflow = (ROOT / '.github' / 'workflows' / 'release-windows.yml').read_text(encoding='utf-8')
        self.assertIn('release/windows-x64/ASKOZEROAIHub_Setup.exe', workflow)
        self.assertIn('release/windows-x64/SHA256SUMS.txt', workflow)
        self.assertIn('body_path: GITHUB_RELEASE_BODY.md', workflow)
        self.assertNotIn('ASKOZERO_Portable.zip', workflow)
        self.assertNotIn('ASKOZERO.exe', workflow)

    def test_development_launcher_is_not_mislabeled_as_normal_app_launcher(self):
        self.assertFalse((ROOT / 'START_ASKOZERO.bat').exists())

    def test_release_application_uses_windows_gui_subsystem(self):
        main_rs = (ROOT / 'src-tauri' / 'src' / 'main.rs').read_text(encoding='utf-8')
        self.assertIn('windows_subsystem = "windows"', main_rs)

    def test_release_pipeline_resolves_nsis_outside_path_and_can_install_it(self):
        script = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        finder = ROOT / 'tools' / 'find_nsis.ps1'
        self.assertTrue(finder.is_file())
        self.assertIn('Find-NSIS', script)
        self.assertIn("'NSIS.NSIS'", script)
        self.assertIn("$env:PATH = $nsisDirectory + ';' + $env:PATH", script)
        finder_text = finder.read_text(encoding='utf-8')
        self.assertIn(r'Microsoft\WinGet\Packages', finder_text)
        self.assertIn('App Paths', finder_text)

    def test_build_scripts_remove_stale_development_launcher_from_in_place_upgrade(self):
        test_script = (ROOT / 'tools' / 'build_test.ps1').read_text(encoding='utf-8')
        release_script = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        self.assertIn("'START_ASKOZERO.bat'", test_script)
        self.assertIn('Remove-Item', test_script)
        self.assertIn("'START_ASKOZERO.bat'", release_script)
        self.assertIn('Remove-Item', release_script)

    def test_release_batch_does_not_pause_in_github_actions(self):
        launcher = (ROOT / 'BUILD_RELEASE.bat').read_text(encoding='utf-8')
        self.assertIn('if not defined GITHUB_ACTIONS pause', launcher)

    def test_runtime_assessment_is_cleared_when_relevant_profile_inputs_change(self):
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        start = app.index('const updateProfileDraft = useCallback')
        end = app.index('const saveProfileSettings = useCallback', start)
        body = app[start:end]
        for field in ('modelPath', 'contextLength', 'gpuLayers', 'kvOffload', 'cpuMoe', 'moeCacheMiB'):
            self.assertIn(f'"{field}"', body)
        self.assertIn('setRuntimeAssessment((current)', body)

    def test_runtime_evaluation_ui_distinguishes_base_memory_from_full_estimate(self):
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        self.assertIn('ui.runtimeRamBase', app)
        self.assertIn('ui.runtimeVramBase', app)
        self.assertIn('modelContextLimit', app)
        self.assertIn('cpuName', app)
        self.assertIn('gpuLayers: selected.gpuLayers', app)
        self.assertIn('kvOffload: selected.kvOffload', app)
        self.assertIn('ui.runtimeGpuLayers', app)
        self.assertIn('ui.runtimeKvLocation', app)
        self.assertNotIn('Фактический KV-cache offload', app)

    def test_context_input_matches_evaluator_bounds(self):
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        self.assertIn('min={256} max={262144}', app)
        self.assertIn('emptyValue={4096}', app)
        self.assertIn('Math.max(256, Math.min(262144, Math.trunc(value)))', app)

    def test_developer_test_batch_is_a_small_powershell_launcher(self):
        launcher = (ROOT / 'BUILD_TEST.bat').read_text(encoding='utf-8')
        script = ROOT / 'tools' / 'build_test.ps1'
        self.assertTrue(script.is_file())
        self.assertIn('tools\\build_test.ps1', launcher)
        self.assertIn('powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass', launcher)
        self.assertNotIn('python -c', launcher)
        self.assertNotIn('for /f', launcher.lower())
        self.assertIn("'3.11', '3.12', '3.13'", script.read_text(encoding='utf-8'))

    def test_release_batch_is_a_small_powershell_launcher(self):
        launcher = (ROOT / 'BUILD_RELEASE.bat').read_text(encoding='utf-8')
        self.assertIn('powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass', launcher)
        self.assertNotIn('python -c', launcher)
        self.assertNotIn('for /f', launcher.lower())

    def test_powershell_release_script_builds_worker_and_tauri_bundle(self):
        script = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        self.assertIn('PyInstaller', script)
        self.assertIn("'python\\runtime_bundle\\az_worker'", script)
        self.assertIn("'--bundles', 'nsis'", script)
        self.assertIn('--version 2>&1', script)
        self.assertNotIn('$venvPython -c', script)
        config = json.loads((ROOT / 'src-tauri' / 'tauri.conf.json').read_text(encoding='utf-8'))
        self.assertEqual(config['bundle']['resources']['../python/runtime_bundle/az_worker/'], 'python-runtime/az_worker/')

    def test_release_builder_smoke_tests_the_frozen_training_worker_before_tauri(self):
        script = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        verifier = ROOT / 'tools' / 'verify_release_worker.py'
        self.assertTrue(verifier.is_file())
        call = "tools\\verify_release_worker.py"
        self.assertIn(call, script)
        self.assertIn("'--worker'", script)
        self.assertIn("'--training-python'", script)
        self.assertLess(script.index(call), script.index("Write-Stage '[5/7] Frontend и Rust-проверки'"))
        verifier_source = verifier.read_text(encoding='utf-8')
        self.assertIn('inspect-pipeline', verifier_source)
        self.assertIn('trainerAvailable', verifier_source)
        self.assertIn('asko-native-lora-v1', verifier_source)
        self.assertIn('engine.get("kind") != "native"', verifier_source)
        self.assertNotIn('engine.get("name") != "ASKOZERO Native Trainer"', verifier_source)
        self.assertIn('compute_backends.py', verifier_source)
        spec = (ROOT / 'python' / 'az_worker.spec').read_text(encoding='utf-8')
        self.assertIn('"compute_backends.py"', spec)

    def test_powershell_test_script_uses_safe_python_version_probe(self):
        script = (ROOT / 'tools' / 'build_test.ps1').read_text(encoding='utf-8')
        self.assertIn('--version 2>&1', script)
        self.assertNotIn('$venvPython -c', script)

    def test_release_builder_serializes_builds_and_cleans_locked_nsis_output(self):
        script = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        self.assertIn('.askozero-release-build.lock', script)
        self.assertIn('[System.IO.FileShare]::None', script)
        self.assertIn('function Clear-StaleNsisInstallers', script)
        self.assertIn("-Filter '*-setup.exe'", script)
        self.assertIn('FileAccess]::ReadWrite', script)
        self.assertIn("$lockPath = Join-Path $lockDirectory '.askozero-release-build.lock'", script)
        self.assertIn("$script:BuildLockPath = $lockPath", script)

    def test_release_builder_retries_tauri_once_after_windows_file_lock(self):
        script = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        self.assertIn('function Invoke-TauriBundleWithRetry', script)
        self.assertIn('for ($attempt = 1; $attempt -le 2; $attempt++)', script)
        self.assertIn('os error 32', script)
        self.assertIn('Clear-StaleNsisInstallers -WaitSeconds 45', script)
        self.assertIn('Invoke-TauriBundleWithRetry', script)

    def test_dev09_version_is_synchronized(self):
        expected = '0.9.9'
        self.assertEqual(json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))['version'], expected)
        self.assertEqual(json.loads((ROOT / 'src-tauri' / 'tauri.conf.json').read_text(encoding='utf-8'))['version'], expected)
        self.assertIn(f'version = "{expected}"', (ROOT / 'src-tauri' / 'Cargo.toml').read_text(encoding='utf-8'))
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        self.assertIn('APP_VERSION', app)
        self.assertIn(f'APP_VERSION = "{expected}"', (ROOT / 'src' / 'build_info.ts').read_text(encoding='utf-8'))

    def test_training_data_collection_is_opt_in_on_a_clean_install(self):
        types = (ROOT / 'src' / 'types.ts').read_text(encoding='utf-8')
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        for field in ('trainingDataCollectChat', 'trainingDataCollectImages', 'trainingDataCollectVideo', 'trainingDataCollectAudio', 'trainingDataCollectMedia'):
            self.assertRegex(types, rf'{field}: false')
        self.assertIn('training-data-category-grid', app)
        self.assertIn('training-data-folder', app)
        localization = (ROOT / 'src' / 'localization.ts').read_text(encoding='utf-8')
        self.assertIn('collectionOff:"Сбор выключен"', localization)

    def test_required_pre_release_copy_is_present_for_all_15_locales(self):
        localization = (ROOT / 'src' / 'localization.ts').read_text(encoding='utf-8')
        for key in ('trainingTitle', 'trainingDescription', 'collectionOn', 'collectionOff', 'folderLabel', 'chooseFolder', 'sourceButton', 'sourceOpenError', 'discoveryTitle', 'autoMode', 'manualMode', 'startDiscovery', 'resultsHeading', 'toneNone', 'discoveryDetails', 'locationLabel', 'detailsLabel', 'discoveryAction', 'statusHint', 'notDesktop', 'driveListError', 'skippedFolder', 'unknownDetails', 'unknownWarning', 'statusUnknown'):
            self.assertEqual(localization.count(key + ':'), 16, f'{key} must exist in the type and all 15 locale dictionaries')

    def test_discovery_detail_variants_are_translated_in_all_locales(self):
        localization = (ROOT / 'src' / 'localization.ts').read_text(encoding='utf-8')
        import re
        detail_catalogs = re.findall(r'discoveryDetails:\{(.*?)\},skippedFolder:', localization)
        self.assertEqual(len(detail_catalogs), 15)
        for key in ('model_component', 'model_weights', 'llama_server', 'ollama_server', 'image_engine', 'ffmpeg', 'python_runtime', 'comfyui', 'workflow', 'preliminary_llama_gguf', 'safetensors_with_llama', 'llama_server_without_model'):
            self.assertTrue(all(re.search(rf'[\"\']{re.escape(key)}[\"\']\s*:', catalog) for catalog in detail_catalogs), f'{key} must be present in all 15 locale descriptions')

    def test_tauri_opener_minimum_rust_is_checked_by_both_builders(self):
        for path in (ROOT / 'tools' / 'build_release.ps1', ROOT / 'tools' / 'build_test.ps1'):
            source = path.read_text(encoding='utf-8-sig')
            self.assertIn("[version]'1.94.0'", source)
            self.assertIn('tauri-plugin-opener', (ROOT / 'src-tauri' / 'Cargo.toml').read_text(encoding='utf-8'))

    def test_legacy_compatibility_runtime_was_migrated_out_of_the_worker(self):
        self.assertFalse((ROOT / 'compat').exists())
        for module in ('image_runtime.py', 'training_runtime.py', 'native_lora_trainer.py'):
            self.assertTrue((ROOT / 'python' / module).is_file())
        worker = (ROOT / 'python' / 'az_worker.py').read_text(encoding='utf-8')
        self.assertNotIn('SourceFileLoader', worker)
        self.assertNotIn('load_legacy_module', worker)
        self.assertIn('from image_runtime import LocalImageEngine', worker)
        self.assertIn('from training_runtime import DatasetLogger, ModelTrainingLauncher, SynthesisDatasetManager', worker)
        tauri = (ROOT / 'src-tauri' / 'tauri.conf.json').read_text(encoding='utf-8')
        spec = (ROOT / 'python' / 'az_worker.spec').read_text(encoding='utf-8')
        release = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8')
        for module in ('image_runtime', 'training_runtime', 'compute_backends', 'launch_config_evaluator'):
            self.assertIn(f'"{module}"', spec)
        for module in ('native_lora_trainer.py', 'compute_backends.py'):
            self.assertIn(f'"{module}"', spec)
        self.assertIn('"../python/lora_adapter_tools.py": "python/lora_adapter_tools.py"', tauri)
        self.assertNotIn('python\\runtime_bundle\\az_worker\\native_lora_trainer.py', release)
        for module in ('az_worker.py', 'launch_config_evaluator.py', 'compute_backends.py', 'image_runtime.py', 'training_runtime.py', 'native_lora_trainer.py'):
            self.assertNotIn(f'"../python/{module}"', tauri)
            self.assertNotIn(f"python\\{module}", release)
        self.assertNotIn('compat/v0_4', tauri + spec + release)
        self.assertIn('excludes=[', spec)
        self.assertIn('\"tkinter\"', spec)
        hiddenimports = spec.split('hiddenimports = [', 1)[1].split(']', 1)[0]
        self.assertNotIn('\"tkinter\"', hiddenimports)




    def test_installer_contains_only_runtime_assets_not_developer_build_scripts(self):
        import json
        config = json.loads((ROOT / 'src-tauri' / 'tauri.conf.json').read_text(encoding='utf-8'))
        resources = config['bundle']['resources']
        serialized = json.dumps(resources)
        self.assertNotIn('BUILD_RELEASE', serialized)
        self.assertNotIn('BUILD_TEST', serialized)
        self.assertNotIn('build_release.ps1', serialized)
        self.assertNotIn('build_test.ps1', serialized)
        hook = (ROOT / 'src-tauri' / 'nsis' / 'installer-hooks.nsh').read_text(encoding='utf-8-sig')
        self.assertIn('native_lora_trainer.py', hook)
        self.assertIn('compute_backends.py', hook)
        self.assertIn('$INSTDIR\\python-runtime\\az_worker', hook)
        self.assertNotIn('START_ASKOZERO_WITH_DIAGNOSTICS', serialized)

    def test_release_profile_is_size_optimized_without_changing_features(self):
        cargo = (ROOT / 'src-tauri' / 'Cargo.toml').read_text(encoding='utf-8')
        self.assertIn('[profile.release]', cargo)
        self.assertIn('opt-level = "s"', cargo)
        self.assertIn('lto = "thin"', cargo)
        self.assertIn('strip = "symbols"', cargo)

    def test_release_cleanup_runs_only_after_installed_setup_smoke_test_and_removes_compiler_caches(self):
        release = (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig')
        smoke_at = release.index('verify_installed_setup.ps1')
        finalize_at = release.index("$finalizer = Join-Path $PSScriptRoot 'finalize_release_output.ps1'")
        cleanup_at = release.index('[Cleanup] Очистка компиляционных и временных ресурсов')
        self.assertLess(smoke_at, finalize_at)
        self.assertLess(finalize_at, cleanup_at)
        self.assertIn("@('clean', '--manifest-path', 'src-tauri\\Cargo.toml')", release)
        self.assertIn("Join-Path $Root 'python\\runtime_bundle'", release)
        self.assertIn("Join-Path $Root 'dist'", release)
        self.assertNotIn("target\\release'", release[cleanup_at:])

    def test_worker_bundle_path_is_identical_in_tauri_rust_and_nsis(self):
        config = json.loads((ROOT / 'src-tauri' / 'tauri.conf.json').read_text(encoding='utf-8'))
        hook = (ROOT / 'src-tauri' / 'nsis' / 'installer-hooks.nsh').read_text(encoding='utf-8-sig')
        tasks = (ROOT / 'src-tauri' / 'src' / 'tasks.rs').read_text(encoding='utf-8')
        self.assertEqual(config['bundle']['resources']['../python/runtime_bundle/az_worker/'], 'python-runtime/az_worker/')
        self.assertIn('$INSTDIR\\python-runtime\\az_worker', hook)
        self.assertIn('PathBuf::from("python-runtime").join("az_worker")', tasks)
        self.assertIn('verify_installed_setup.ps1', (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig'))

    def test_nsis_installed_resource_root_matches_tauri_windows_resource_dir(self):
        hook = (ROOT / 'src-tauri' / 'nsis' / 'installer-hooks.nsh').read_text(encoding='utf-8-sig')
        verifier = (ROOT / 'tools' / 'verify_installed_setup.ps1').read_text(encoding='utf-8-sig')
        shell = (ROOT / 'src-tauri' / 'src' / 'windows_shell.rs').read_text(encoding='utf-8')
        self.assertIn('$INSTDIR\\python-runtime\\az_worker', hook)
        self.assertIn('$INSTDIR\\training-runtime\\python\\python.exe', hook)
        self.assertNotIn('$INSTDIR\\resources\\python-runtime', hook)
        self.assertIn('$resourceRoot = $InstallRoot', verifier)
        self.assertNotIn("Join-Path $InstallRoot 'resources'", verifier)
        self.assertIn('LoadImageW(module, resource_name, IMAGE_ICON', shell)
        self.assertIn('relaunch_icon_resource(executable_path)', shell)
        self.assertNotIn('.join("resources")\n        .join("icons")', shell)

    def test_release_metadata_is_generated_from_one_manifest(self):
        manifest = json.loads((ROOT / 'release_manifest.json').read_text(encoding='utf-8'))
        self.assertRegex(manifest['development_build'], r'^115 R\d+$')
        build_info = (ROOT / 'src' / 'build_info.ts').read_text(encoding='utf-8')
        self.assertIn(f'APP_DEVELOPMENT_BUILD = "{manifest["development_build"]}"', build_info)
        self.assertEqual(manifest['version'], json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))['version'])
        generator = ROOT / 'tools' / 'update_release_metadata.py'
        self.assertTrue(generator.is_file())
        import subprocess, sys
        completed = subprocess.run([sys.executable, str(generator), '--check'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertTrue((ROOT / 'GITHUB_RELEASE_BODY.md').is_file())

    def test_current_build_and_github_docs_are_manifest_generated_and_not_legacy(self):
        build_doc = (ROOT / 'docs' / 'BUILD_WINDOWS.md').read_text(encoding='utf-8')
        github_doc = (ROOT / 'docs' / 'GITHUB_PUBLISH.md').read_text(encoding='utf-8')
        generator = (ROOT / 'tools' / 'update_release_metadata.py').read_text(encoding='utf-8')
        self.assertIn('docs" / "BUILD_WINDOWS.md', generator)
        self.assertIn('docs" / "GITHUB_PUBLISH.md', generator)
        self.assertIn('ASKOZEROAIHub_Setup.exe', build_doc)
        self.assertIn('ASKOZERO-Windows-x64-Setup', github_doc)
        self.assertIn('preserve `.git`', github_doc)
        self.assertNotIn('ASKOZERO_Portable.zip', build_doc + github_doc)
        self.assertNotIn('ASKOZERO_Setup.exe', build_doc + github_doc)


    def test_installer_has_localized_generic_error_code_fallback(self):
        hooks = (ROOT / 'src-tauri' / 'nsis' / 'installer-hooks.nsh').read_text(encoding='utf-8-sig')
        self.assertIn('Function .onInstFailed', hooks)
        self.assertIn('AZI-SETUP-1000', hooks)
        required_ids = {1025, 1026, 1043, 1033, 1065, 1036, 1031, 1037, 1040, 1041, 1042, 1044, 1045, 2070, 1046, 1049, 2052, 1034, 3082, 1053, 1028, 1055, 1058, 1066}
        import re
        ids = {int(value) for value in re.findall(r'(?m)^LangString aziUnexpectedFailure (\d+)', hooks)}
        self.assertTrue(required_ids.issubset(ids))
        self.assertIn('StrCpy $ASKOZEROErrorHandled 1', hooks)

    def test_installed_setup_verifier_checks_the_packaged_worker(self):
        verifier = (ROOT / 'tools' / 'verify_installed_setup.ps1').read_text(encoding='utf-8-sig')
        self.assertIn("'/S /D=", verifier)
        self.assertIn('python-runtime\\az_worker\\az_worker.exe', verifier)
        self.assertIn('verify_release_worker.py', (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig'))
        self.assertIn('ASKOZERO-Setup-Smoke-', (ROOT / 'tools' / 'build_release.ps1').read_text(encoding='utf-8-sig'))
        self.assertIn('$installedBytes', verifier)
        self.assertIn('$workerBytes', verifier)
        self.assertIn('$setupBytes', verifier)
        self.assertIn('Get-NsisInstallDirectoryArgument', verifier)

    def test_assistant_scenario_is_the_only_chat_behavior_control(self):
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        chat = (ROOT / 'src-tauri' / 'src' / 'chat.rs').read_text(encoding='utf-8')
        prompt_localization = (ROOT / 'src-tauri' / 'src' / 'prompt_localization.rs').read_text(encoding='utf-8')
        self.assertIn('assistantSystemPrompt', app)
        self.assertNotIn('getToneInstruction', app)
        self.assertNotIn('build_tone_instruction', chat)
        self.assertNotIn('tone_instruction', prompt_localization)
        self.assertIn('assistant_prompt(&config.language, &config.assistant_system_prompt)', chat)

    def test_discovery_results_are_grouped_and_each_result_has_separate_fields(self):
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        styles = (ROOT / 'src' / 'styles.css').read_text(encoding='utf-8')
        self.assertIn('const discoveryGroups = useMemo', app)
        self.assertIn('discovery-group-heading', app)
        self.assertIn('discovery-asset-field', app)
        self.assertIn('.discovery-asset-card', styles)
        self.assertIn('.discovery-asset-field code', styles)

    def test_obsolete_training_consent_layout_rules_are_removed(self):
        styles = (ROOT / 'src' / 'styles.css').read_text(encoding='utf-8')
        self.assertNotIn('.training-media-consent-grid', styles)
        self.assertNotIn('.training-consent-option', styles)
        self.assertIn('.training-data-category-grid', styles)

    def test_powershell_scripts_with_non_ascii_text_are_utf8_bom_encoded(self):
        for path in (ROOT / 'tools').rglob('*.ps1'):
            data = path.read_bytes()
            text = data.decode('utf-8-sig')
            if any(ord(character) > 127 for character in text):
                self.assertTrue(data.startswith(b'\xef\xbb\xbf'), f'{path} must have UTF-8 BOM for Windows PowerShell 5.1')


    def test_build61_chat_code_and_model_selector_contracts(self):
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        styles = (ROOT / 'src' / 'styles.css').read_text(encoding='utf-8')
        localization = (ROOT / 'src' / 'localization.ts').read_text(encoding='utf-8')
        self.assertIn('splitChatContent(message.content)', app)
        self.assertIn('chat-code-window', app)
        self.assertIn('navigator.clipboard.writeText', app)
        self.assertIn('chat-code-copy', styles)
        self.assertIn('{section !== "models" && <>', app)
        self.assertIn('profile-model-select', app)
        self.assertNotIn('localizationNote', app + localization)
        self.assertNotIn('START_ASKOZERO_WITH_DIAGNOSTICS.ps1', (ROOT / 'src-tauri' / 'tauri.conf.json').read_text(encoding='utf-8'))

    def test_build61_diagnostics_are_available_inside_the_application(self):
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        live_window = (ROOT / 'src' / 'LiveWorkspaceWindow.tsx').read_text(encoding='utf-8')
        self.assertIn('LiveWorkspaceWindow', app)
        self.assertIn('activity', live_window.lower())
        self.assertIn('training', live_window.lower())
        self.assertNotIn('START_ASKOZERO_WITH_DIAGNOSTICS', app + live_window)
        self.assertNotIn('START_ASKOZERO_WITH_DIAGNOSTICS', app + live_window)

    def test_build61_model_expert_fields_and_automatic_preset_are_wired_end_to_end(self):
        types = (ROOT / 'src' / 'types.ts').read_text(encoding='utf-8')
        app = (ROOT / 'src' / 'App.tsx').read_text(encoding='utf-8')
        config = (ROOT / 'src-tauri' / 'src' / 'config.rs').read_text(encoding='utf-8')
        tasks = (ROOT / 'src-tauri' / 'src' / 'tasks.rs').read_text(encoding='utf-8')
        evaluator = (ROOT / 'python' / 'launch_config_evaluator.py').read_text(encoding='utf-8')
        worker = (ROOT / 'python' / 'az_worker.py').read_text(encoding='utf-8')
        for field in ('threads', 'threadsBatch', 'batchSize', 'ubatchSize'):
            self.assertIn(field, types)
            self.assertIn(field, app)
            self.assertIn(field, evaluator)
        for field in ('threads', 'threads_batch', 'batch_size', 'ubatch_size'):
            self.assertIn(field, config)
            self.assertIn(field, tasks)
            self.assertIn(field.replace('_', '-'), worker)
        self.assertIn('recommendedConfig": preset_config', evaluator)
        self.assertIn('updateProfileDraft(profile,{contextLength:r.contextLength', app)
        self.assertIn('supports(long_flag) || supports(short_flag)', tasks)

if __name__ == '__main__':
    unittest.main()
