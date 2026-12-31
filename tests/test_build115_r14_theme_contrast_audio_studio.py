from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]


def _contrast_ratio(hex_a: str, hex_b: str) -> float:
    def luminance(value: str) -> float:
        value = value.lstrip("#")
        channels = [int(value[index:index + 2], 16) / 255 for index in (0, 2, 4)]
        linear = [channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4 for channel in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    first, second = sorted((luminance(hex_a), luminance(hex_b)), reverse=True)
    return (first + 0.05) / (second + 0.05)


def _localization_row(key: str) -> list[str]:
    source = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    match = re.search(rf"^\s*{re.escape(key)}:\s*(\[.*\]),\s*$", source, flags=re.MULTILINE)
    assert match, f"Missing localization row: {key}"
    return json.loads(match.group(1))


def test_light_palette_has_wcag_readable_text_and_visible_component_edges():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R14 — finish high-contrast Light Blue surfaces") :]
    assert "--line-strong: #718ca8;" in block
    assert _contrast_ratio("#203449", "#ffffff") >= 7.0
    assert _contrast_ratio("#405971", "#f3f7fb") >= 4.5
    assert _contrast_ratio("#718ca8", "#ffffff") >= 3.0


def test_media_studio_tabs_stage_and_engine_disclosure_are_light_surfaces():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R14 — finish high-contrast Light Blue surfaces") :]
    for selector in (".studio-mode-tabs", ".studio-mode-tabs button", ".studio-stage-strip", ".studio-stage-copy strong", ".studio-engine-settings", ".studio-resource-panel"):
        assert f'.app-shell[data-theme="light-blue"] {selector}' in block
    assert "background: #e2eaf3;" in block
    assert "Настройте задачу и результат" not in styles  # text comes from localization; no hard-coded dark label


def test_chat_code_and_workflow_callouts_have_contrasting_light_surfaces():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R14 — finish high-contrast Light Blue surfaces") :]
    for selector in (".chat-code-window", ".chat-code-toolbar", ".chat-code-window pre", ".voice-page .inline-note", ".voice-page .workflow-guidance"):
        assert f'.app-shell[data-theme="light-blue"] {selector}' in block
    assert "background: #e3ebf4;" in block
    assert "background: #e8f0f8;" in block


def test_model_hub_faq_settings_and_about_have_explicit_light_boundaries():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R14 — finish high-contrast Light Blue surfaces") :]
    for selector in (
        ".provider-logo",
        ".model-catalog-panel",
        ".model-catalog-item",
        ".model-catalog-meta span",
        ".faq-item",
        ".settings-page .settings-panel",
        ".about-page .about-panel",
        ".storage-root-row",
        ".storage-refresh-meta",
    ):
        assert f'.app-shell[data-theme="light-blue"] {selector}' in block


def test_voice_studio_is_renamed_to_audio_studio_in_every_locale():
    title = _localization_row("voiceStudioTitle")
    action = _localization_row("voiceOpenVoiceStudio")
    faq_title = _localization_row("faqVoiceTitle")
    faq_answer = _localization_row("faqVoiceAnswer")
    assert all(len(values) == 15 for values in (title, action, faq_title, faq_answer))
    assert title[0] == "Audio Studio"
    assert title[10] == "Аудио-студия"
    assert action[10] == "Открыть аудио-студию"
    assert faq_title[10] == "Где находится аудио-студия?"
    assert "Аудио-студию" in faq_answer[10]
    assert "Студия голоса" not in title[10]


def test_sidebar_navigation_also_uses_audio_studio_in_all_15_locales():
    source = (ROOT / "src" / "localization.ts").read_text(encoding="utf-8")
    expected = {
        "en": "Audio Studio", "zh": "音频工作室", "hi": "ऑडियो स्टूडियो",
        "es": "Estudio de audio", "ar": "استوديو الصوت", "fr": "Studio audio",
        "bn": "অডিও স্টুডিও", "pt": "Estúdio de áudio", "id": "Studio Audio",
        "ur": "آڈیو اسٹوڈیو", "ru": "Аудио-студия", "de": "Audiostudio",
        "ja": "オーディオスタジオ", "pcm": "Audio work room", "arz": "استوديو الصوت",
    }
    for locale, label in expected.items():
        row = next(line for line in source.splitlines() if line.lstrip().startswith(f"{locale}: {{\"nav\":"))
        assert f'\"voice\":\"{label}\"' in row
