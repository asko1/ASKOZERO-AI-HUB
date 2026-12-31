#!/usr/bin/env python3
"""Offline model-adapter export and safe CPU merge utilities for ASKOZERO."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

GIB = 1024 ** 3
WEIGHT_SUFFIXES = {".safetensors", ".bin", ".pt", ".pth"}
ADAPTER_WEIGHT_NAMES = ("adapter_model.safetensors", "adapter_model.bin")


def _emit(event: str, **payload: Any) -> None:
    print(json.dumps({"type": event, **payload}, ensure_ascii=False, separators=(",", ":")), flush=True)


def _resolve_dir(value: str, label: str) -> Path:
    if not str(value or "").strip():
        raise ValueError(f"Не указан путь: {label}.")
    path = Path(value).expanduser().resolve()
    if not path.is_dir():
        raise FileNotFoundError(f"Папка не найдена ({label}): {path}")
    return path


def _safe_stem(value: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip()).strip("._-")
    return (stem or "model_adapter")[:80]


def _adapter_inventory(adapter_dir: Path) -> dict[str, Any]:
    config_path = adapter_dir / "adapter_config.json"
    if not config_path.is_file():
        raise FileNotFoundError(f"Не найдена конфигурация адаптера: {config_path}")
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Не удалось прочитать конфигурацию адаптера: {exc}") from exc
    weights = next((adapter_dir / name for name in ADAPTER_WEIGHT_NAMES if (adapter_dir / name).is_file()), None)
    if weights is None:
        raise FileNotFoundError("Не найден файл весов адаптера поддерживаемого формата.")
    if str(config.get("peft_type", "LORA")).upper() not in {"LORA", "ADALORA", "DORA"}:
        raise ValueError(f"Тип адаптера не поддерживается для этого действия: {config.get('peft_type')}")
    if weights.suffix.lower() not in {".safetensors", ".bin"}:
        raise ValueError("Ожидается адаптер в формате SafeTensors/BIN. GGUF-адаптер используется непосредственно llama.cpp.")
    if weights.stat().st_size <= 0:
        raise ValueError("Файл весов адаптера пуст.")
    return {"config": config, "configPath": config_path, "weightsPath": weights}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def export_adapter(adapter_path: str, output_parent: str) -> dict[str, Any]:
    adapter_dir = _resolve_dir(adapter_path, "адаптер")
    parent = _resolve_dir(output_parent, "папка экспорта")
    inventory = _adapter_inventory(adapter_dir)
    base_name = _safe_stem(adapter_dir.name)
    output = parent / f"{base_name}.zip"
    index = 2
    while output.exists():
        output = parent / f"{base_name}_{index}.zip"
        index += 1
    temporary = parent / f".{output.stem}.{uuid.uuid4().hex}.tmp"
    include: list[Path] = [inventory["configPath"], inventory["weightsPath"]]
    for name in ("training_report.json", "training_state.json", "README.md", "tokenizer_config.json", "special_tokens_map.json", "tokenizer.json"):
        candidate = adapter_dir / name
        if candidate.is_file() and candidate not in include:
            include.append(candidate)
    manifest = {
        "format": "asko.lora.export.v1",
        "adapterName": adapter_dir.name,
        "baseModel": str(inventory["config"].get("base_model_name_or_path") or ""),
        "peftType": str(inventory["config"].get("peft_type") or "LORA"),
        "weightsFile": inventory["weightsPath"].name,
        "weightsSha256": _sha256(inventory["weightsPath"]),
        "createdAt": datetime.now().astimezone().isoformat(),
    }
    try:
        with zipfile.ZipFile(temporary, "w") as archive:
            for source in include:
                if source.is_symlink():
                    raise ValueError(f"Экспорт остановлен: символическая ссылка не допускается ({source.name}).")
                archive.write(source, arcname=f"{adapter_dir.name}/{source.name}", compress_type=zipfile.ZIP_STORED if source.suffix.lower() in WEIGHT_SUFFIXES else zipfile.ZIP_DEFLATED)
            archive.writestr(f"{adapter_dir.name}/asko_export_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        os.replace(temporary, output)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
    return {"success": True, "operation": "export", "outputPath": str(output), "files": [p.name for p in include], "manifest": manifest}


def _available_ram_bytes() -> int | None:
    try:
        import psutil
        return int(psutil.virtual_memory().available)
    except Exception:
        return None


def _model_weight_bytes(model_dir: Path) -> int:
    total = 0
    for path in model_dir.rglob("*"):
        if not path.is_file() or path.is_symlink():
            continue
        if path.suffix.lower() in WEIGHT_SUFFIXES and (path.name.startswith("model") or path.name.startswith("pytorch_model")):
            total += path.stat().st_size
    return total


def merge_adapter(adapter_path: str, base_model: str, output_parent: str) -> dict[str, Any]:
    adapter_dir = _resolve_dir(adapter_path, "PEFT-адаптер")
    model_dir = _resolve_dir(base_model, "базовая модель")
    parent = _resolve_dir(output_parent, "папка результата")
    inventory = _adapter_inventory(adapter_dir)
    if not any((model_dir / name).is_file() for name in ("config.json",)):
        raise FileNotFoundError("Базовая модель должна быть локальной папкой с поддерживаемым config.json. GGUF напрямую объединить этой операцией нельзя.")
    base_hint = str(inventory["config"].get("base_model_name_or_path") or "").strip()
    # PEFT records either a model directory name or an absolute Windows/POSIX path.
    # Split both separator styles so validation behaves consistently on every host.
    hint_name = re.split(r"[\\/]", base_hint.rstrip("\\/"))[-1].casefold() if base_hint else ""
    if hint_name and hint_name != model_dir.name.casefold():
        raise ValueError(
            "Выбранная базовая модель не совпадает с базой, записанной в adapter_config.json. "
            f"В адаптере указано: {hint_name}; выбрано: {model_dir.name}. "
            "Выберите исходную модель, на которой обучался этот адаптер."
        )

    weight_bytes = _model_weight_bytes(model_dir)
    if weight_bytes <= 0:
        raise FileNotFoundError("В папке базовой модели не найдены веса model*.safetensors или pytorch_model*.bin.")
    free_disk = shutil.disk_usage(parent).free
    required_disk = int(weight_bytes * 1.25)
    if free_disk < required_disk:
        raise RuntimeError(f"Недостаточно места для объединённой модели: доступно {free_disk / GIB:.1f} ГБ, требуется примерно {required_disk / GIB:.1f} ГБ.")
    free_ram = _available_ram_bytes()
    required_ram = max(int(weight_bytes * 1.35), 4 * GIB)
    if free_ram is None:
        raise RuntimeError("Не удалось измерить свободную RAM. Объединение остановлено, чтобы не рисковать исходной моделью.")
    if free_ram < required_ram:
        raise RuntimeError(f"Недостаточно свободной RAM для безопасного объединения на CPU: доступно {free_ram / GIB:.1f} ГБ, ориентировочно требуется {required_ram / GIB:.1f} ГБ. Закройте другие приложения или используйте меньшую модель.")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    final_dir = parent / f"{_safe_stem(model_dir.name)}_merged_{stamp}"
    suffix = 2
    while final_dir.exists():
        final_dir = parent / f"{_safe_stem(model_dir.name)}_merged_{stamp}_{suffix}"
        suffix += 1
    staging = parent / f".{final_dir.name}.staging_{uuid.uuid4().hex}"
    if model_dir == final_dir or model_dir in final_dir.parents or final_dir == model_dir.parent:
        raise ValueError("Результат объединения не может перезаписывать или содержать исходную модель.")
    staging.mkdir(parents=False, exist_ok=False)
    try:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["CUDA_VISIBLE_DEVICES"] = ""
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        torch.set_grad_enabled(False)
        logical = os.cpu_count() or 2
        torch.set_num_threads(max(1, min(32, logical)))
        _emit("stage", message="Загрузка локальной базовой модели на CPU...")
        base = AutoModelForCausalLM.from_pretrained(
            str(model_dir), local_files_only=True, trust_remote_code=False,
            low_cpu_mem_usage=True, torch_dtype="auto", device_map={"": "cpu"},
        )
        _emit("stage", message="Подключение и объединение адаптера модели...")
        adapted = PeftModel.from_pretrained(base, str(adapter_dir), local_files_only=True, is_trainable=False)
        merged = adapted.merge_and_unload(safe_merge=True)
        _emit("stage", message="Сохранение объединённой модели в новую папку...")
        merged.save_pretrained(str(staging), safe_serialization=True, max_shard_size="2GB")
        tokenizer = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True, trust_remote_code=False)
        tokenizer.save_pretrained(str(staging))
        report = {
            "format": "asko.lora.merge.v1", "baseModel": str(model_dir), "adapter": str(adapter_dir),
            "createdAt": datetime.now().astimezone().isoformat(), "outputFormat": "huggingface-safetensors",
            "sourceWeightsBytes": weight_bytes, "adapterWeightsSha256": _sha256(inventory["weightsPath"]),
            "mergeDevice": "cpu", "originalModelModified": False,
        }
        (staging / "asko_merge_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(staging, final_dir)
        return {"success": True, "operation": "merge", "outputPath": str(final_dir), "report": report}
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="ASKOZERO offline model-adapter utilities")
    sub = parser.add_subparsers(dest="operation", required=True)
    export_parser = sub.add_parser("export")
    export_parser.add_argument("--adapter-path", required=True)
    export_parser.add_argument("--output-parent", required=True)
    merge_parser = sub.add_parser("merge")
    merge_parser.add_argument("--adapter-path", required=True)
    merge_parser.add_argument("--base-model", required=True)
    merge_parser.add_argument("--output-parent", required=True)
    args = parser.parse_args()
    try:
        result = export_adapter(args.adapter_path, args.output_parent) if args.operation == "export" else merge_adapter(args.adapter_path, args.base_model, args.output_parent)
        _emit("result", **result)
        return 0
    except Exception as exc:
        _emit("error", errorCode="adapter_operation_failed", message=str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
