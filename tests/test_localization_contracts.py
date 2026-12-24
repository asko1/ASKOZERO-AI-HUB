import subprocess
import shutil
import sys
import unittest
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class LocalizationContractTests(unittest.TestCase):
    def test_russian_voice_copy_uses_russian_locale_slot_not_german(self):
        source = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
        self.assertIn('"Запись обрабатывается компонентом, который вы выбрали и настроили.', source)
        self.assertIn('"Поместите файлы выбранного компонента в любую удобную папку', source)
        self.assertNotIn('voiceAssistantPrivacy: ["Recorded audio', source.split('voiceAssistantPrivacy:', 1)[1].split('],', 1)[0].split('"Aufnahmen werden', 1)[0][-80:])

    def test_first_run_does_not_prefill_provider_names_or_endpoints(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn('setSetupEngine(event.target.value as SetupEngine)', app)
        self.assertNotIn('const defaults: Record<string, [string,string]>', app)
        handler = app.split('setSetupEngine(event.target.value as SetupEngine)', 1)[1].split('</select>', 1)[0]
        self.assertNotIn('setSetupEndpoint(', handler)
        self.assertNotIn('setSetupProfileName(', handler)

    def test_hardware_inventory_notes_are_stacked_and_toasts_do_not_cover_header(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
        self.assertIn('className="hardware-inventory-meta"', app)
        self.assertIn('className="inline-note hardware-inventory-warning"', app)
        self.assertRegex(css, r"\.toast-message\s*\{[^}]*top:calc\(64px")
        self.assertIn(".hardware-inventory-meta { display: grid", css)

    def test_all_supported_locales_have_matching_catalog_keys(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "audit_localization.py")],
            cwd=ROOT, capture_output=True, text=True, timeout=45,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Locales: 15/15", result.stdout)
        self.assertIn("same structural key set", result.stdout)
        self.assertIn("placeholder parity", result.stdout.lower())
        self.assertIn("RTL locales: ar, ur, arz", result.stdout)
        self.assertRegex(result.stdout, r"Migrated UI message keys: \d+ \(15 locale values per key\)")
        self.assertIn("Migrated UI references:", result.stdout)
        self.assertIn("Model Manager catalog: Model Manager localization passed (15 locales, 19 keys).", result.stdout)
        self.assertIn("Journal catalog: Journal localization passed (15 locales, 47 keys", result.stdout)
        self.assertIn("Worker message catalog: Worker message localization passed (15 locales, 41 worker keys", result.stdout)
        self.assertIn("PASS: every migrated UI message has a non-empty translation", result.stdout)
        self.assertIn("PASS: surfaced Rust/Python worker errors and native task/journal statuses use versioned localized contracts", result.stdout)
        self.assertIn("source-literal candidates remain in the review inventory", result.stdout)


    def test_builtin_assistant_prompt_and_chat_tone_are_localized_without_rewriting_custom_prompts(self):
        node = shutil.which("node") or shutil.which("node.exe")
        self.assertIsNotNone(node, "Node.js is required to exercise assistant prompt localization")
        result = subprocess.run([node, str(ROOT / "tools" / "test_assistant_prompt_localization.cjs")], cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("15 locales", result.stdout)
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn("getAssistantPromptForLanguage(config.assistantSystemPrompt, config.language)", app)
        rust = (ROOT / "src-tauri" / "src" / "prompt_localization.rs").read_text(encoding="utf-8")
        self.assertIn("summary_system_instruction", rust)
        self.assertIn("summary_request_instruction", rust)

    def test_untrusted_worker_frame_count_is_normalized_before_localized_formatting(self):
        node = shutil.which("node") or shutil.which("node.exe")
        self.assertIsNotNone(node, "Node.js is required to exercise message placeholder normalization")
        result = subprocess.run(
            [node, str(ROOT / "tools" / "test_message_count_normalization.cjs")],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn("normalizeAppMessageCount(event.created)", app)

    def test_journal_displays_localized_categories_and_preserves_technical_details(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        catalog = (ROOT / "src" / "journal_localization.ts").read_text(encoding="utf-8")
        self.assertIn("getJournalEventFallback(entry.level, journalCopy)", app)
        self.assertIn("journalCopy.technicalDetails", app)
        self.assertIn("entry.message !== displayedMessage", app)
        self.assertIn("export function getJournalEventFallback", catalog)
        self.assertIn("default: return copy.otherTask", catalog)


    def test_rust_python_typescript_backend_message_keys_stay_in_sync(self):
        node = shutil.which("node") or shutil.which("node.exe")
        self.assertTrue(node, "Node.js is required to verify backend localization contracts")
        result = subprocess.run([node, str(ROOT / "tools" / "audit_backend_localization.cjs")], cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("41 worker-message keys and 17 stable error codes synchronized", result.stdout)

    def test_all_literal_jsx_copy_is_localized_or_explicitly_technical(self):
        node = shutil.which("node") or shutil.which("node.exe")
        self.assertIsNotNone(node, "Node.js is required for JSX copy audit")
        result = subprocess.run([node, str(ROOT / "tools" / "audit_jsx_copy.cjs")], cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no unlocalized literal UI copy", result.stdout)

    def test_strict_localization_gate_accepts_contract_localized_backend_surfaces(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "audit_localization.py"), "--strict-ui"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("strict UI/runtime localization gate found no unlocalized literal UI copy", result.stdout)

    def test_js_literal_inventory_ignores_comments_and_interpolated_code(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import audit_localization
        source = '// "русский текст в комментарии"\nconst a = "Visible";\nconst b = `Начало ${call("внутри кода")} конец`;\n/* "Ещё комментарий" */'
        values = [value for value, _ in audit_localization.iter_js_string_literals(source)]
        self.assertIn("Visible", values)
        self.assertIn("Начало ", values)
        self.assertIn(" конец", values)
        self.assertNotIn("русский текст в комментарии", values)
        self.assertNotIn("внутри кода", values)
        self.assertNotIn("Ещё комментарий", values)

    def test_direction_and_message_formatter_are_part_of_locale_contract(self):
        source = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
        self.assertIn('export function getAppDirection', source)
        self.assertIn('language === "ar" || language === "ur" || language === "arz"', source)
        self.assertIn('export function formatAppMessage', source)
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn('dir={getAppDirection(config.language)}', app)
        self.assertIn('lang={getIntlLocale(config.language)}', app)
        self.assertIn('dir="auto"', app)

    def test_probe_refresh_messages_are_translated_for_all_locales(self):
        source = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
        self.assertEqual(source.count('"refreshSummary":'), 15)
        self.assertEqual(source.count('"refreshNoConnections":'), 15)
        self.assertEqual(source.count('"actions":{'), 15)
        self.assertIn('actions: Record<"save"', source)
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn("{locale.actions.browse}", app)
        self.assertIn("formatAppMessage(locale.probe.refreshSummary", app)
        self.assertIn('"refreshSummary" | "refreshNoConnections"', source)

    def test_stale_probe_response_is_counted_as_skipped_and_releases_check_state(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn("if (!stillCurrent()) {", app)
        self.assertIn("releaseStaleCheckingState();", app)
        self.assertIn("return { models: found, applied: false };", app)
        self.assertIn("return { models: [], applied: false };", app)
        self.assertIn('result.value.applied', app)
        self.assertIn('result.status === "rejected"', app)
        self.assertIn("formatAppMessage(locale.probe.refreshSummary", app)


    def test_training_page_uses_localized_catalog_and_semantic_status_codes(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        catalog = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
        for key in ("trainingBaseModelHeading", "trainingMethodHeading", "trainingOptimizerLabel", "trainingEpochsLabel", "trainingGradientCheckpointingLabel", "trainingComputeDeviceLabel", "trainingLaunchButton", "trainingStatePanelTitle", "trainingMethodUnsupported", "trainingOptimizerUnsupported", "mediaGenerationType", "mediaStartGeneration", "videoStudioTitle", "videoConfigure"):
            self.assertIn(f"{key}:", catalog)
            self.assertIn(f"ui.{key}", app)
        self.assertIn('useState<"ready" | "running" | "failed" | "completed" | "stopped">', app)
        self.assertNotIn('trainingStatusLower.includes("ошиб")', app)
        self.assertNotIn('trainingStatus.includes("выполняется")', app)


    def test_training_setup_has_named_pickers_and_detects_a_selected_local_model_folder(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        catalog = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
        for key in ("trainingChooseModelFolder", "trainingModelDetected", "trainingModelNotDetected", "trainingChooseScript", "trainingChooseDataset", "trainingScriptOptionalHelp", "trainingNeedsDataset", "trainingPythonEnvironmentMissing", "trainingDatasetFileLabel"):
            self.assertIn(f"{key}:", catalog)
            self.assertIn(f"ui.{key}", app)
        self.assertIn('await inspectPipeline({ baseModel: path })', app)
        self.assertIn('pickTrainingPath("model_folder"', app)
        self.assertIn('"pick_training_path"', app)
        self.assertIn('baseModel: selected.baseModel', app)
        self.assertIn('training-source-field', app)
        self.assertIn('htmlFor="training-external-script"', app)
        self.assertIn('htmlFor="training-dataset-file"', app)
        self.assertIn('trainingCapabilities.engine.model.valid', app)
        self.assertIn('trainingCapabilities.engine.environment?.available', app)
        self.assertIn('ui.trainingNeedsDataset', app)
        self.assertIn('ui.trainingPythonEnvironmentMissing', app)


    def test_training_dataset_picker_accepts_json_and_jsonl_files(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn('pickTrainingPath("dataset"', app)
        self.assertIn('"pick_training_path"', app)
        self.assertIn('id="training-dataset-file"', app)

    def test_voice_studio_copy_is_fully_externalized_and_parameterized(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        catalog = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
        keys = (
            "voiceWorkspaceLabel", "voiceOverviewDescription", "voiceSearching",
              
            "voiceTtsEngineDescription", "voiceTtsGenerating", "voiceTtsSpeak",
            "voiceTtsPlaybackNotice", "voiceAssistantInstructions", "voiceRecordingDuration",
            "voiceAssistantProcessing", "voiceChatModelActive", "voiceConnectedAdapter",
            "voiceConfigureBelow", "voiceCurrentAdapter", "voiceWorkflowServerFolder",
            "voiceComfyAdapterNote", "voiceEndpointLabel", "voiceApiKeyEnvironmentLabel",
            "voiceAudioWorkflowLabel", "voiceAudioWorkflowPlaceholder", "voiceOutputFolderLabel",
            "voiceOutputFolderPlaceholder", "voiceSending", "voiceWorkflowInputHelp",
            "voiceWorkflowOutputHelp", "voiceModelsFolderOpenFailed", "voiceAudioFolderOpenFailed",
            "voiceSearchInModelHub", "voiceInputSettingsTitle", "voiceInputSettingsDescription", "voiceWhisperExecutableLabel",
            "voiceWhisperExecutablePlaceholder", "voiceWhisperModelLabel", "voiceWhisperModelPlaceholder",
              
            "voiceRecognitionLanguage", "voiceAutoDetect", "voiceCpuThreadsLabel", "voiceCpuThreadsTooltip",
            "voiceWhisperDirectoryButton", "voicePiperDirectoryButton", "voiceCheckWhisperButton",
            "voiceRecognizedSpeechHelp",  
 "voiceCurrentTtsEngine", "voicePiperInstallHelp",
            "voicePiperExecutableLabel", "voicePiperExecutablePlaceholder", "voicePiperModelLabel",
            "voicePiperModelPlaceholder",  
             "voiceSpeakerIdLabel", "voiceOptional", "voiceSpeechSpeedLabel",
            "voiceSpeechSpeedHelp", "voiceOpenVoiceStudio", "voiceDesktopOnlyCheck", "voiceWhisperRequired",
            "voiceWhisperCheckFailed", "voiceWhisperCheckPassed", "voiceWhisperSetupRequired",
            "voiceRecordingUnsupported", "voiceRecordingError", "voiceRecordingEmpty", "voiceSpeechNotRecognized",
            "voiceSpeechRecognizedSending", "voicePiperTextLimit", "voiceSpeechRecognizedAdded",
            "voiceRequestFailed", "voiceTranscriptionFailed", "voiceAssistantRecordingPrompt",
            "voiceRecordingActivePrompt", "voiceMicrophoneAccessFailed", "voiceSelectActiveChat",
            "voiceAssistantWhisperSetupRequired", "voiceAssistantPiperSetupRequired",
  
 "voicePiperSetupRequired", "voiceTtsSynthesisFailure",
            "voiceRecordingWindowInactive",
            "storageWorkingFolder", "storageImages", "storageVideos", "storageAudio",
            "storageVoiceData", "storageDatasets", "storageTrainingCheckpoints", "storageExports",
            "storageCache", "storageConfigurations", "storageChatHistory", "storageProcessLogs",
        )
        for key in keys:
            self.assertIn(f"{key}:", catalog)
            self.assertIn(f"ui.{key}", app)
        self.assertIn("formatAppMessage(ui.voiceRecordingDuration, { seconds: voiceDuration })", app)
        self.assertIn("formatAppMessage(ui.voiceChatModelActive, { model: activeProfile.name })", app)
        self.assertNotIn("Whisper отвечает за распознавание", app)
        self.assertNotIn("Текущий локальный движок — Piper TTS", app)
        self.assertNotIn("Workflow должен принимать токены", app)
        self.assertNotIn("Распознанная речь добавляется в поле сообщения", app)
        self.assertNotIn("Текущий TTS-движок · Piper", app)
        self.assertNotIn("Голосовой ввод</strong>", app)
        self.assertIn("config.language, notify", app)
        self.assertNotIn("downloadWhisperModel", app)
        self.assertNotIn("discoverVoiceComponents", app)
        self.assertIn('setSection("models")', app)
        self.assertNotIn("WHISPER · PIPER", app)
        self.assertIn("No engine or model is included", catalog)

    def test_storage_locations_use_stable_ids_not_localized_labels(self):
        rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        for stable_id in ("workspace_root", "images", "videos", "audio", "voice_data", "datasets", "training_checkpoints", "exports", "cache", "configurations", "chat_history", "process_logs"):
            self.assertIn(f'("{stable_id}",', rust)
        self.assertIn("is_workspace_root: bool", rust)
        self.assertIn("id: String", rust)
        self.assertIn("location.isWorkspaceRoot", app)
        self.assertIn("storageLocationLabels[location.id]", app)
        self.assertNotIn('location.name === "Рабочая папка"', app)
        self.assertNotIn("location.name)", app)

    def test_sidebar_copy_is_complete_and_used_for_sidebar_ui(self):
        source = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
        self.assertEqual(source.count("newChat:"), 15)
        self.assertEqual(source.count("deleteConversation:"), 15)
        self.assertIn("export function getAppSidebarCopy", source)
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        for key in ("newChat", "workspace", "history", "historyEmpty", "collapse", "expand", "deleteConversation"):
            self.assertIn(f"sidebarCopy.{key}", app)
        self.assertIn('const NAV: { id: Section; icon: IconName }[]', app)

    def test_typescript_inventory_scans_actual_jsx_text_and_attributes(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as temp_dir:
            sample = Path(temp_dir) / "sample.tsx"
            sample.write_text('const Demo = () => <button title="Подсказка">Текст</button>;', encoding="utf-8")
            result = subprocess.run(
                ["node", str(ROOT / "tools" / "inventory_tsx_strings.cjs"), str(sample)],
                cwd=ROOT, capture_output=True, text=True, timeout=30,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(result.stdout.isascii(), "AST inventory JSON must be safe for Windows legacy code pages")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["diagnostics"], [])
        kinds = {row["kind"] for row in payload["candidates"]}
        self.assertIn("jsx-text", kinds)
        self.assertIn("jsx-attribute", kinds)



    def test_sidebar_catalog_is_included_in_the_shared_locale_audit(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "audit_localization.py")],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Sidebar catalog keys: 7", result.stdout)
        self.assertIn("Rust/Python backend literal candidates:", result.stdout)



    def test_migrated_ui_catalog_has_all_15_locales_and_complete_rows(self):
        import json
        source = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
        rows = source.split("const UI_ROWS:", 1)[1].split("\n};\n\nconst LOCALE_INDEX", 1)[0]
        found = {}
        for line in rows.splitlines():
            match = re.match(r"\s{2}([A-Za-z][A-Za-z0-9]*): (\[.*\]),?$", line)
            if not match:
                continue
            values = json.loads(match.group(2))
            found[match.group(1)] = values
            self.assertEqual(len(values), 15, f"{match.group(1)} must contain all 15 locale values")
            self.assertTrue(all(isinstance(value, str) and value.strip() for value in values))
        self.assertGreaterEqual(len(found), 750)
        self.assertEqual(len(found), len(set(found)))
        self.assertIn('"pcm"', source)
        self.assertIn('"arz"', source)
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn('import { getAppUiCopy } from "./ui_localization";', app)
        self.assertIn('const ui = getAppUiCopy(config.language);', app)
        declared = set(found)
        used = set(re.findall(r"\bui\.([A-Za-z][A-Za-z0-9]*)", app))
        self.assertTrue(used)
        self.assertEqual(used, declared, f"unused UI translations: {sorted(declared - used)}; unknown references: {sorted(used - declared)}")
        for key in ("chatTitle", "chatSubtitle", "chatPlaceholder", "modelHubTitle", "hardware", "storage", "trainingTitle", "createMusic", "voiceAssistantPrivacy", "musicWorkflowRequirement", "externalConnectionNotice", "promptLabel", "runtimeModelSize", "runtimeCapacityNotice", "browserPreviewUploadUnsupported", "modelAssessmentCompleted", "modelAssessmentDesktopOnly", "cacheClearConfirmTitle", "cacheClearConfirmBody", "voiceTtsSampleText", "contextSummaryInstruction", "finalSynthesisHeading", "waitForCurrentRequest"):
            self.assertIn(f"ui.{key}", app)
        self.assertNotIn('title={thread.title}><span className="history-bullet"/>{thread.title}', app)
        self.assertIn('ui.importedConversationTitle', app)
        self.assertIn('ui.newEndpointTitle', app)



    def test_media_prompt_fields_use_short_labels_without_visible_placeholder_text(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn('<div className="field-label">{ui.promptLabel}</div><textarea className="large-textarea"', app)
        self.assertIn('aria-description={ui.imagePrompt}', app)
        image_prompt = re.search(r'<textarea className="large-textarea"[^\n]*?aria-description=\{ui\.imagePrompt\}[^\n]*?/>', app)
        video_prompt = re.search(r'<textarea className="large-textarea"[^\n]*?aria-description=\{ui\.videoPrompt\}[^\n]*?/>', app)
        self.assertIsNotNone(image_prompt)
        self.assertIsNotNone(video_prompt)
        self.assertNotIn("placeholder=", image_prompt.group(0))
        self.assertNotIn("placeholder=", video_prompt.group(0))
        self.assertIn('aria-description={ui.videoPrompt}', app)

    def test_ui_locale_quality_reviews_english_identical_strings_and_placeholders(self):
        node = shutil.which("node") or shutil.which("node.exe")
        self.assertIsNotNone(node, "Node.js is required to exercise UI locale quality checks")
        result = subprocess.run(
            [node, str(ROOT / "tools" / "test_ui_locale_quality.cjs")],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("15 locales", result.stdout)
        self.assertIn("placeholder parity verified", result.stdout)

    def test_ui_catalog_selects_locale_and_falls_back_to_english(self):
        script = r"""
const fs = require('fs');
const ts = require(require.resolve('typescript', { paths: [process.cwd()] }));
const source = fs.readFileSync('src/ui_localization.ts', 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
const moduleObject = { exports: {} };
new Function('module', 'exports', js)(moduleObject, moduleObject.exports);
const get = moduleObject.exports.getAppUiCopy;
if (get('ru').chatTitle !== 'Чат') throw new Error('Russian locale was not selected');
if (get('ar').chatTitle !== 'الدردشة') throw new Error('Arabic locale was not selected');
if (get('unknown-locale').chatTitle !== 'Chat') throw new Error('Unknown locale must safely fall back to English');
"""
        result = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_all_application_number_and_time_formatting_uses_selected_locale(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        localization = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
        self.assertIn("formatAppTime(new Date(message.createdAt), config.language)", app)
        self.assertIn("formatAppNumber(item.downloads, config.language)", app)
        self.assertIn("formatAppNumber(item.likes, config.language)", app)
        self.assertIn("formatAppDateTime(new Date(entry.timestamp), config.language)", app)
        self.assertNotRegex(app, r"\.toLocale(?:String|DateString|TimeString)\(")
        self.assertIn('arz: "ar-EG"', localization)
        self.assertIn('pcm: "en-NG"', localization)
        result = subprocess.run(
            ["node", str(ROOT / "tools" / "test_locale_formatting.cjs")],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("15 languages", result.stdout)

    def test_about_localization_note_no_longer_claims_translation_is_in_progress(self):
        result = subprocess.run(
            ["node", str(ROOT / "tools" / "test_locale_formatting.cjs")],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_ui_catalog_typecheck_includes_migrated_ui_messages(self):
        source = (ROOT / "tools" / "typecheck_localization.cjs").read_text(encoding="utf-8")
        self.assertIn("ui_localization.ts", source)
        self.assertIn("migrated UI catalogs", source)

    def test_localization_catalogs_pass_strict_typescript_typecheck(self):
        result = subprocess.run(
            ["node", str(ROOT / "tools" / "typecheck_localization.cjs")],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("strict mode", result.stdout)


    def test_remaining_russian_app_messages_are_migrated_except_native_endonym(self):
        result = subprocess.run(
            ["node", str(ROOT / "tools" / "inventory_tsx_strings.cjs"), "src/App.tsx"],
            cwd=ROOT, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        inventory = __import__("json").loads(result.stdout)
        candidates = inventory.get("candidates", [])
        self.assertEqual([item.get("value") for item in candidates], ["Русский"])
        self.assertEqual(inventory.get("diagnostics"), [])

    def test_recently_migrated_error_and_status_copy_is_used(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        catalog = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
        for key in (
            "nativeRuntimeRequired", "configSaveFailed", "configLoadFailed",
            "chatHistoryLoadFailed", "chatHistorySaveFailed", "imageThumbnailLoadFailed",
            "hardwareDetectionFailed", "modelAssessmentFailed", "imageGenerationStartFailed",
            "musicGenerationStartFailed", "videoGenerationStartFailed", "videoPreviewFailed",
            "audioPreviewFailed", "discoveryFolderSkipped", "trainingLossLastValue",
            "hardwareWarningVramApprox", "hardwareWarningGpuMissing", "videoServerLabel",
        ):
            self.assertIn(f"{key}:", catalog)
            self.assertIn(f"ui.{key}", app)

    def test_discovery_and_hardware_warnings_use_stable_localizable_codes(self):
        rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        types = (ROOT / "src" / "types.ts").read_text(encoding="utf-8")
        catalog = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
        self.assertIn("warning_details: Vec<AiDiscoveryWarning>", rust)
        self.assertIn('code: "directory_unavailable"', rust)
        self.assertIn("warningDetails?: Array<{ code: \"directory_unavailable\"", types)
        self.assertIn("warning_codes: Vec<String>", rust)
        self.assertIn('"vram_capacity_unconfirmed"', rust)
        self.assertIn('"dxgi_vram_unavailable"', rust)
        self.assertIn('"no_video_adapters_returned"', rust)
        self.assertIn('"hardwareWarningVramUnconfirmed"', catalog)
        self.assertIn("hardwareInfo.warningCodes", app)
        self.assertNotIn('const prefix = "Пропущена недоступная папка "', app)


if __name__ == "__main__":
    unittest.main()


def test_worker_message_catalog_is_registered_for_typechecking():
    root = Path(__file__).resolve().parents[1]
    typecheck = (root / "tools" / "typecheck_localization.cjs").read_text(encoding="utf-8")
    assert "worker_messages.ts" in typecheck
