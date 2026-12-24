from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def _section(source: str, start: str, end: str) -> str:
    begin = source.index(start)
    finish = source.index(end, begin)
    return source[begin:finish]


def test_first_run_image_engine_and_model_are_not_preselected():
    source = (ROOT / "src" / "types.ts").read_text(encoding="utf-8")
    assert 'image: { enginePath: "", modelPath: ""' in source
    assert "No server, model or GPU backend is silently selected on first launch." in source


def test_discovery_only_stages_an_unsaved_llm_profile_and_never_activates_media_assets():
    source = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    body = _section(
        source,
        "const applyDiscoveryToModelHub = useCallback(async () => {",
        "const removeModelScanPath = useCallback",
    )
    assert "setProfileDraft({" in body
    assert "setDiscoveryOpen(false)" in body
    assert "profileDraft" not in body or "setProfileDraft" in body
    assert "persistConfig(" not in body
    assert "enginePath:" not in body
    helper = (ROOT / "src" / "model_discovery.ts").read_text(encoding="utf-8")
    assert 'modelPath: ggufModel?.path ?? ""' in helper
    assert 'asset.format.toLowerCase() === "gguf"' in helper
    assert "!isImageModelCandidate(asset)" in helper
    assert "image:" not in body and "video:" not in body and "training:" not in body
    assert "getDiscoveredLlmProfileDraft(discoveryAssets, ui.discoveredLlmBuild)" in body
    assert "copy.discoveryNoLlmDraft" in body


def test_discovery_completion_copy_is_bound_to_the_correct_locale():
    source = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
    start = source.index("const COPY: Record<AppLocale, LocaleCopy> = {")
    end = source.index("\n};\n\nexport function getAppCopy", start)
    section = source[start:end]
    expected_prefixes = {
        "ru": "Результаты обнаружения готовы к проверке.",
        "en": "Discovery results are ready for review.",
        "zh": "检测结果已准备好供检查。",
        "hi": "खोज के परिणाम जाँच के लिए तैयार हैं।",
        "es": "Los resultados del análisis están listos para revisarse.",
        "ar": "نتائج الاكتشاف جاهزة للمراجعة.",
        "fr": "Les résultats de détection sont prêts à être examinés.",
        "bn": "শনাক্তকরণের ফলাফল পর্যালোচনার জন্য প্রস্তুত।",
        "pt": "Os resultados da descoberta estão prontos para revisão.",
        "id": "Hasil penemuan siap ditinjau.",
        "ur": "دریافت کے نتائج جائزے کے لیے تیار ہیں۔",
        "de": "Die Erkennungsergebnisse können jetzt geprüft werden.",
        "ja": "検出結果を確認できます。",
        "pcm": "Discovery result don ready make you review.",
        "arz": "نتايج الاكتشاف جاهزة للمراجعة.",
    }
    actual = {}
    locale = None
    for line in section.splitlines():
        locale_match = re.match(r"^  ([a-z]{2,3}): \{$", line)
        if locale_match:
            locale = locale_match.group(1)
        message_match = re.search(r'appliedToHub\s*:\s*"((?:\\.|[^"\\])*)"', line)
        if message_match and locale:
            actual[locale] = message_match.group(1)
    assert set(actual) == set(expected_prefixes)
    for locale, prefix in expected_prefixes.items():
        assert actual[locale].startswith(prefix), f"appliedToHub is not localized for {locale}: {actual[locale][:100]}"
        assert len(actual[locale]) >= 60
        assert "copied into settings" not in actual[locale]
        assert "перенесены в настройки" not in actual[locale]


def test_model_hub_cards_use_predictable_responsive_layout_rules():
    source = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert "Build 21 — stable Model Hub cards" in source
    assert ".models-page .add-profile-panel {" in source
    assert "grid-template-columns: minmax(0, 1fr);" in source
    assert ".models-page .add-profile-grid {" in source
    assert "grid-template-columns: repeat(2, minmax(0, 1fr));" in source
    assert ".models-page .add-profile-grid { grid-template-columns: minmax(0, 1fr); }" in source
    assert ".models-page .local-model-manager-heading" in source
    assert ".models-page .local-model-inventory-item" in source
    assert "@media (max-width: 760px)" in source


def test_reported_rust_compiler_warnings_are_removed():
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    chat = (ROOT / "src-tauri" / "src" / "chat.rs").read_text(encoding="utf-8")
    qa = (ROOT / "src-tauri" / "src" / "qa_core.rs").read_text(encoding="utf-8")
    assert "counter.try_update(" in tasks
    assert "counter.fetch_update(" not in tasks
    assert "if let Err(error) = crate::tasks::ensure_profile_server" not in chat
    assert "Err(error) => opinions.push(Opinion" not in chat
    assert "cursor = token_start;\n            break;" not in qa


def test_discovery_draft_helper_rejects_flux_and_image_only_assets():
    source = (ROOT / "src" / "model_discovery.ts").read_text(encoding="utf-8")
    assert 'asset.kind === "model" && asset.format.toLowerCase() === "gguf"' in source
    assert "!isImageModelCandidate(asset)" in source
    assert "return null;" in source
    for marker in ("flux", "stable", "sdxl", "diffusion", "kolors", "pixart", "qwen[._ -]?image"):
        assert marker in source
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "getDiscoveredLlmProfileDraft(discoveryAssets, ui.discoveredLlmBuild)" in app
    assert "disabled={!getDiscoveredLlmProfileDraft" in app
    assert "copy.discoveryNoLlmDraft" in app
    assert "copy.preparingDraft" in app


def test_discovery_controls_explain_unsaved_llm_draft_in_all_locales():
    source = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
    labels = re.findall(r'moveToHub\s*:\s*"((?:\\.|[^"\\])*)"', source)
    messages = re.findall(r'discoveryNoLlmDraft\s*:\s*"((?:\\.|[^"\\])*)"', source)
    loading = re.findall(r'preparingDraft\s*:\s*"((?:\\.|[^"\\])*)"', source)
    assert len(labels) == 15
    assert len(messages) == 15
    assert len(loading) == 15
    assert all(label.strip() for label in labels)
    assert all(len(message) >= 50 for message in messages)
    assert "Prepare LLM connection draft" in labels
    assert "Подготовить черновик подключения LLM" in labels
    assert "Set LLM connection make we check am" in labels


def test_discovery_draft_helper_runtime_scenarios():
    import subprocess
    node = __import__("shutil").which("node") or __import__("shutil").which("node.exe")
    assert node, "Node.js is required for model discovery helper tests"
    result = subprocess.run(
        [node, str(ROOT / "tools" / "test_model_discovery.cjs")],
        cwd=ROOT, capture_output=True, text=True, timeout=20,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "6 scenarios" in result.stdout


def test_model_intelligence_collapse_state_persists_and_search_action_is_labeled_correctly():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'const [modelCatalogExpanded, setModelCatalogExpanded] = useState(true);' in app
    details = _section(
        app,
        '<details\n              className="panel model-catalog-panel model-intelligence-details"',
        '</details>',
    )
    assert "open={modelCatalogExpanded}" in details
    assert "onToggle={(event) => setModelCatalogExpanded(event.currentTarget.open)}" in details
    assert 'aria-expanded={modelCatalogExpanded}' in details
    assert 'aria-controls="model-intelligence-content"' in details
    assert 'id="model-intelligence-content"' in details
    assert '{locale.actions.search}' in details
    assert '{ui.voiceSearching}' in details
    assert '{ui.modelHubTitle}' not in details
