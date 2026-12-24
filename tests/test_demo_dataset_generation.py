from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_demo_dataset_bank_has_one_hundred_twenty_eight_unique_substantive_pairs():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    block = source.split("const TRAINING_DEMO_SAMPLES: [(&str, &str); 128] = [", 1)[1].split("\n];", 1)[0]
    pairs = re.findall(r'^\s*\("([^\"]+)",\s*"([^\"]+)"\),?$', block, flags=re.MULTILINE)
    assert len(pairs) == 128
    assert len({question for question, _ in pairs}) == 128
    assert len({answer for _, answer in pairs}) == 128
    assert all(len(question) >= 12 and len(answer) >= 60 for question, answer in pairs)


def test_demo_dataset_command_accepts_a_count_and_returns_actual_chatml_metadata():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    start = source.index("async fn create_training_demo_dataset(")
    end = source.index("fn training_picker_start_directory", start)
    body = source[start:end]
    assert "example_count: u32" in body
    assert "build_training_demo_dataset_rows(requested, start_index)" in body
    assert '"examples": rows.len()' in body
    assert '"format": "chatml"' in body
    assert '"invalid": 0' in body
    assert "create_new(true)" in body
    assert "sync_all()" in body


def test_demo_dataset_ui_defaults_to_twelve_and_exposes_a_bounded_count_selector():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "useState(12)" in app
    assert '"create_training_demo_dataset",\n        { exampleCount },' in app
    assert "min={1} max={128} step={1}" in app
    assert "trainingDemoDatasetInfo" in app
    assert "trainingDemoDatasetInfo.format.toLowerCase()" in app


def test_assess_local_model_uses_tauri_camel_case_for_moe_cache_parameter():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    start = app.index("const assessLocalModel = useCallback")
    end = app.index("const completeFirstRun = useCallback", start)
    body = app[start:end]
    assert "moeCacheMib: Math.max(0, Math.trunc(Number(selected.moeCacheMiB) || 0))" in body
    assert "moeCacheMiB: selected.moeCacheMiB" not in body
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    command_start = rust.index("async fn assess_local_model(")
    command = rust[command_start:rust.index(") -> Result<Value, String>", command_start)]
    assert "cpu_moe_layers: Option<u32>" in command
    assert "moe_cache_mib: Option<u32>" in command
    assert "normalize_optional_moe_value(moe_cache_mib)" in rust


def test_training_dataset_count_labels_are_localized_for_all_fifteen_languages():
    source = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    match = re.search(r'trainingDemoDatasetCount: \[(.*?)\],', source, flags=re.DOTALL)
    assert match
    values = re.findall(r'"((?:\\.|[^"\\])*)"', match.group(1))
    assert len(values) == 15
    assert all(values)
