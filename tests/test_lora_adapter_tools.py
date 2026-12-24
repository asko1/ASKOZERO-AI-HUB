import json
import zipfile
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import lora_adapter_tools as tools  # noqa: E402


def _adapter(root: Path, *, weights=b"fake-weights", base_name="qwen-test") -> Path:
    adapter = root / "adapter-one"
    adapter.mkdir()
    (adapter / "adapter_config.json").write_text(json.dumps({
        "peft_type": "LORA",
        "base_model_name_or_path": base_name,
        "r": 8,
        "lora_alpha": 16,
    }), encoding="utf-8")
    (adapter / "adapter_model.safetensors").write_bytes(weights)
    (adapter / "training_report.json").write_text('{"status":"completed"}', encoding="utf-8")
    return adapter


def test_export_creates_portable_zip_with_manifest_and_hash(tmp_path):
    adapter = _adapter(tmp_path)
    output = tmp_path / "exports"
    output.mkdir()
    result = tools.export_adapter(str(adapter), str(output))
    archive_path = Path(result["outputPath"])
    assert archive_path.is_file()
    with zipfile.ZipFile(archive_path) as archive:
        names = set(archive.namelist())
        manifest_name = "adapter-one/asko_export_manifest.json"
        assert manifest_name in names
        manifest = json.loads(archive.read(manifest_name))
        assert manifest["format"] == "asko.lora.export.v1"
        assert manifest["weightsSha256"] == tools._sha256(adapter / "adapter_model.safetensors")
        assert "adapter-one/training_report.json" in names


def test_export_never_overwrites_existing_archive(tmp_path):
    adapter = _adapter(tmp_path)
    output = tmp_path / "exports"
    output.mkdir()
    first = Path(tools.export_adapter(str(adapter), str(output))["outputPath"])
    second = Path(tools.export_adapter(str(adapter), str(output))["outputPath"])
    assert first != second
    assert first.is_file() and second.is_file()


def test_export_rejects_missing_peft_metadata(tmp_path):
    adapter = tmp_path / "bad"
    adapter.mkdir()
    (adapter / "adapter_model.safetensors").write_bytes(b"x")
    output = tmp_path / "exports"
    output.mkdir()
    with pytest.raises(FileNotFoundError, match="adapter_config"):
        tools.export_adapter(str(adapter), str(output))


def test_merge_rejects_non_huggingface_base_before_loading_libraries(tmp_path):
    adapter = _adapter(tmp_path)
    base = tmp_path / "gguf-only"
    base.mkdir()
    (base / "model.gguf").write_bytes(b"gguf")
    output = tmp_path / "out"
    output.mkdir()
    with pytest.raises(FileNotFoundError, match="config.json"):
        tools.merge_adapter(str(adapter), str(base), str(output))


def test_merge_checks_ram_before_importing_torch_or_peft(tmp_path, monkeypatch):
    adapter = _adapter(tmp_path, base_name="hf-base")
    base = tmp_path / "hf-base"
    base.mkdir()
    (base / "config.json").write_text('{"model_type":"qwen2"}', encoding="utf-8")
    (base / "model.safetensors").write_bytes(b"x" * 1024)
    output = tmp_path / "out"
    output.mkdir()
    monkeypatch.setattr(tools, "_available_ram_bytes", lambda: 1024)
    with pytest.raises(RuntimeError, match="Недостаточно свободной RAM"):
        tools.merge_adapter(str(adapter), str(base), str(output))
    assert not list(output.glob("*_merged_*"))


def test_merge_estimate_counts_huggingface_shards(tmp_path):
    model = tmp_path / "model"
    model.mkdir()
    (model / "config.json").write_text("{}", encoding="utf-8")
    (model / "model-00001-of-00002.safetensors").write_bytes(b"a" * 17)
    (model / "model-00002-of-00002.safetensors").write_bytes(b"b" * 23)
    (model / "not-a-weight.safetensors").write_bytes(b"ignore")
    assert tools._model_weight_bytes(model) == 40


def test_merge_refuses_to_guess_when_ram_telemetry_unavailable(tmp_path, monkeypatch):
    adapter = _adapter(tmp_path, base_name="hf-base")
    base = tmp_path / "hf-base"
    base.mkdir()
    (base / "config.json").write_text('{"model_type":"qwen2"}', encoding="utf-8")
    (base / "model.safetensors").write_bytes(b"weights")
    output = tmp_path / "out"
    output.mkdir()
    monkeypatch.setattr(tools, "_available_ram_bytes", lambda: None)
    with pytest.raises(RuntimeError, match="Не удалось измерить свободную RAM"):
        tools.merge_adapter(str(adapter), str(base), str(output))


def test_merge_rejects_adapter_from_a_different_base_model(tmp_path):
    adapter = _adapter(tmp_path)
    base = tmp_path / "different-base"
    base.mkdir()
    (base / "config.json").write_text('{"model_type":"qwen2"}', encoding="utf-8")
    (base / "model.safetensors").write_bytes(b"weights")
    output = tmp_path / "out"
    output.mkdir()
    with pytest.raises(ValueError, match="не совпадает с базой"):
        tools.merge_adapter(str(adapter), str(base), str(output))
