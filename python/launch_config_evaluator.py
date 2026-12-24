"""Fail-soft evaluator for the selected local model and launch configuration.

The evaluator reports measured facts, metadata-derived estimates, and unknown
values separately. It never treats a drive-backed mmap as additional RAM or
claims that a GPU is usable merely because Windows reports an adapter.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import struct
import sys
import stat
from pathlib import Path
from typing import Any

MODEL_EXTENSIONS = {".gguf", ".safetensors", ".bin", ".pt", ".pth", ".onnx"}
SKIP_DIRECTORIES = {".git", ".cache", "__pycache__", "node_modules", ".venv"}
GIB = 1024**3
MAX_MODEL_FILES = 1000
MAX_SCANNED_DIRECTORIES = 2000
MAX_SCAN_DEPTH = 4
MAX_SCANNED_ENTRIES = 30000
MAX_GGUF_METADATA_ENTRIES = 10000
MAX_GGUF_METADATA_READ_BYTES = 16 * 1024 * 1024
MAX_GGUF_STRING_BYTES = 1024 * 1024
MAX_MODEL_CONFIG_BYTES = 4 * 1024 * 1024
MAX_METADATA_INTEGER = 1_000_000
MAX_SAFE_RESOURCE_INTEGER = 1 << 80
MODEL_SHARD_PATTERN = re.compile(r"^(?P<base>.+?)[_-](?P<index>\d{5})-of-(?P<total>\d{5})$", re.I)
GGUF_SCALAR_FORMATS = {
    0: ("<B", 1),
    1: ("<b", 1),
    2: ("<H", 2),
    3: ("<h", 2),
    4: ("<I", 4),
    5: ("<i", 4),
    6: ("<f", 4),
    7: ("<?", 1),
    10: ("<Q", 8),
    11: ("<q", 8),
    12: ("<d", 8),  # GGUF FLOAT64 (not FLOAT32).
}


def _memory_bytes() -> tuple[int, int]:
    """Return available and total physical memory, or (0, 0) when unknown."""
    try:
        if sys.platform == "win32":
            import ctypes

            class MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatusEx()
            status.dwLength = ctypes.sizeof(MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullAvailPhys), int(status.ullTotalPhys)
        else:
            page_size = os.sysconf("SC_PAGE_SIZE")
            total_pages = os.sysconf("SC_PHYS_PAGES")
            available_pages = os.sysconf("SC_AVPHYS_PAGES")
            return int(available_pages * page_size), int(total_pages * page_size)
    except Exception:
        pass
    return 0, 0


def _regular_weight_files(folder: Path) -> list[tuple[Path, int]]:
    """List regular model-weight files directly inside *folder* without following links."""
    found: list[tuple[Path, int]] = []
    scanned_entries = 0
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                scanned_entries += 1
                if scanned_entries > MAX_SCANNED_ENTRIES:
                    raise ValueError(
                        "В выбранной папке слишком много файлов для безопасной проверки. Укажите папку конкретной модели."
                    )
                if Path(entry.name).suffix.lower() not in MODEL_EXTENSIONS:
                    continue
                try:
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    metadata = entry.stat(follow_symlinks=False)
                    found.append((Path(entry.path), int(metadata.st_size)))
                    if len(found) > MAX_MODEL_FILES:
                        raise ValueError(
                            "В выбранной папке слишком много файлов весов. Укажите папку конкретной модели."
                        )
                except OSError:
                    continue
    except OSError:
        return found
    found.sort(key=lambda item: item[0].name.casefold())
    return found



def _validate_model_file_set(files: list[Path]) -> None:
    """Reject alternate model variants and incomplete multi-file shard sets."""
    if not files:
        return

    shard_parts = []
    for item in files:
        match = MODEL_SHARD_PATTERN.match(item.stem)
        shard_parts.append((item, match))

    if any(match is not None for _item, match in shard_parts):
        if not all(match is not None for _item, match in shard_parts):
            raise ValueError(
                "В папке смешаны части модели и отдельные файлы. Укажите полный набор файлов одной модели."
            )
        identities = {
            (match.group("base").casefold(), item.suffix.casefold(), int(match.group("total")))
            for item, match in shard_parts if match is not None
        }
        indices = [int(match.group("index")) for _item, match in shard_parts if match is not None]
        if len(identities) != 1:
            raise ValueError(
                "В папке найдены части разных моделей или вариантов квантования. Выберите один полный набор."
            )
        total = next(iter(identities))[2]
        if total < 1 or len(indices) != total or sorted(indices) != list(range(1, total + 1)):
            raise ValueError(
                "Набор файлов модели неполный или содержит повторяющиеся части. Добавьте все части модели и повторите проверку."
            )
        return

    if len(files) <= 1:
        return

    suffixes = {item.suffix.casefold() for item in files}
    # ONNX models may store external tensor data in a sibling .bin file.
    if suffixes == {".onnx", ".bin"} and sum(item.suffix.casefold() == ".onnx" for item in files) == 1:
        return

    raise ValueError(
        "В выбранной папке найдено несколько отдельных файлов моделей или вариантов. "
        "Укажите конкретный файл либо папку одного полного набора весов."
    )

def _model_files(path: Path) -> tuple[list[Path], int]:
    """Find one coherent model file set, refusing ambiguous or unbounded folders.

    A selected directory's direct weight files take precedence. Recursive search
    is only a fallback for wrappers that contain one nested model directory;
    weights from separate child directories are never silently combined.
    """
    if path.is_file():
        if path.suffix.lower() not in MODEL_EXTENSIONS:
            return [], 0
        try:
            _validate_model_file_set([path])
            return [path], path.stat().st_size
        except OSError:
            return [], 0

    direct = _regular_weight_files(path)
    if direct:
        if len(direct) > MAX_MODEL_FILES:
            raise ValueError(
                "В выбранной папке слишком много файлов весов. Укажите папку конкретной модели."
            )
        direct_paths = [item[0] for item in direct]
        _validate_model_file_set(direct_paths)
        return direct_paths, sum(item[1] for item in direct)

    groups: dict[str, list[tuple[Path, int]]] = {}
    scanned_directories = 0
    scanned_entries = 0
    found_count = 0
    stack: list[tuple[Path, int]] = [(path, 0)]
    while stack:
        folder, depth = stack.pop()
        scanned_directories += 1
        if scanned_directories > MAX_SCANNED_DIRECTORIES:
            raise ValueError(
                "Папка слишком велика для безопасной проверки. Укажите папку конкретной модели."
            )

        child_directories: list[Path] = []
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    scanned_entries += 1
                    if scanned_entries > MAX_SCANNED_ENTRIES:
                        raise ValueError(
                            "В выбранной папке слишком много файлов для безопасной проверки. Укажите папку конкретной модели."
                        )
                    try:
                        # Symlink files and directories are never followed during a scan.
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            if depth < MAX_SCAN_DEPTH and entry.name.casefold() not in SKIP_DIRECTORIES:
                                child_directories.append(Path(entry.path))
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        candidate = Path(entry.path)
                        if candidate.suffix.lower() not in MODEL_EXTENSIONS:
                            continue
                        metadata = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue

                    found_count += 1
                    if found_count > MAX_MODEL_FILES:
                        raise ValueError(
                            "Найдено слишком много файлов весов. Укажите папку конкретной модели."
                        )
                    group_key = os.path.normcase(os.path.abspath(str(folder)))
                    groups.setdefault(group_key, []).append((candidate, int(metadata.st_size)))
        except OSError:
            continue

        # Reverse push keeps the traversal deterministic while using a stack.
        stack.extend((child, depth + 1) for child in reversed(sorted(child_directories, key=lambda item: item.name.casefold())))

    if len(groups) > 1:
        raise ValueError(
            "В выбранной папке найдены веса в нескольких отдельных каталогах. "
            "Укажите файл модели или папку одного набора весов."
        )
    if not groups:
        return [], 0

    selected = next(iter(groups.values()))
    selected.sort(key=lambda item: (item[0].suffix.lower() != ".gguf", item[0].name.casefold()))
    selected_paths = [item[0] for item in selected]
    _validate_model_file_set(selected_paths)
    return selected_paths, sum(item[1] for item in selected)


class _MetadataBudgetExceeded(Exception):
    """Raised when a GGUF header asks the evaluator to read too much metadata."""


def _read_exact(handle: Any, length: int, budget: list[int] | None = None) -> bytes:
    if length < 0:
        raise ValueError("Invalid GGUF metadata length")
    if budget is not None:
        if budget[0] + length > MAX_GGUF_METADATA_READ_BYTES:
            raise _MetadataBudgetExceeded
        budget[0] += length
    data = handle.read(length)
    if len(data) != length:
        raise EOFError("Unexpected end of GGUF metadata")
    return data


def _read_gguf_metadata(gguf_path: Path) -> dict[str, Any]:
    """Read bounded architecture and sizing metadata from a GGUF v2/v3 header."""
    raw: dict[str, Any] = {}
    budget = [0]
    try:
        with gguf_path.open("rb") as handle:
            if _read_exact(handle, 4, budget) != b"GGUF":
                return {}
            version = struct.unpack("<I", _read_exact(handle, 4, budget))[0]
            _tensor_count, metadata_count = struct.unpack("<QQ", _read_exact(handle, 16, budget))
            if version not in (2, 3) or metadata_count > MAX_GGUF_METADATA_ENTRIES:
                return {}

            array_sizes = {key: value[1] for key, value in GGUF_SCALAR_FORMATS.items()}
            array_sizes[8] = 0  # STRING arrays need per-element length prefixes.

            for _ in range(metadata_count):
                key_length = struct.unpack("<Q", _read_exact(handle, 8, budget))[0]
                if key_length > 4096:
                    return raw
                key = _read_exact(handle, key_length, budget).decode("utf-8", "replace")
                value_type = struct.unpack("<I", _read_exact(handle, 4, budget))[0]

                if value_type == 8:  # STRING
                    string_length = struct.unpack("<Q", _read_exact(handle, 8, budget))[0]
                    if string_length > MAX_GGUF_STRING_BYTES:
                        return raw
                    value: Any = _read_exact(handle, string_length, budget).decode("utf-8", "replace")
                elif value_type in GGUF_SCALAR_FORMATS:
                    fmt, _size = GGUF_SCALAR_FORMATS[value_type]
                    value = struct.unpack(fmt, _read_exact(handle, struct.calcsize(fmt), budget))[0]
                elif value_type == 9:  # ARRAY
                    array_type = struct.unpack("<I", _read_exact(handle, 4, budget))[0]
                    array_count = struct.unpack("<Q", _read_exact(handle, 8, budget))[0]
                    if array_count > 100000:
                        return raw
                    if array_type == 8:
                        for _item in range(array_count):
                            item_length = struct.unpack("<Q", _read_exact(handle, 8, budget))[0]
                            if item_length > MAX_GGUF_STRING_BYTES:
                                return raw
                            handle.seek(item_length, os.SEEK_CUR)
                    elif array_type in array_sizes and array_sizes[array_type] > 0:
                        handle.seek(array_sizes[array_type] * array_count, os.SEEK_CUR)
                    else:
                        return raw
                    value = None
                else:
                    # Unknown GGUF value types are not safe to skip without a size.
                    return raw

                if value is not None and isinstance(value, (str, int, float, bool)):
                    raw[key] = value

            result: dict[str, Any] = {"_gguf": True}
            for key in ("general.name", "general.architecture"):
                if key in raw:
                    result[key] = raw[key]
            if isinstance(raw.get("general.file_type"), int):
                result["_gguf_file_type"] = raw["general.file_type"]

            architecture = str(raw.get("general.architecture") or "")
            aliases = {
                "block_count": "num_hidden_layers",
                "attention.head_count": "num_attention_heads",
                "attention.head_count_kv": "num_key_value_heads",
                "attention.key_length": "head_dim",
                "embedding_length": "hidden_size",
                "expert_count": "num_local_experts",
                "context_length": "max_position_embeddings",
            }
            for suffix, target in aliases.items():
                source_key = f"{architecture}.{suffix}" if architecture else ""
                if source_key and source_key in raw:
                    result[target] = raw[source_key]
            return result
    except _MetadataBudgetExceeded:
        return raw
    except (OSError, EOFError, ValueError, struct.error):
        return {}


def _metadata(path: Path, files: list[Path]) -> dict[str, Any]:
    """Combine bounded local config.json data with GGUF metadata."""
    result: dict[str, Any] = {}
    config_path = (path if path.is_dir() else path.parent) / "config.json"
    try:
        config_stat = config_path.lstat()
        if stat.S_ISREG(config_stat.st_mode) and config_stat.st_size <= MAX_MODEL_CONFIG_BYTES:
            candidate = json.loads(config_path.read_text(encoding="utf-8-sig"))
            if isinstance(candidate, dict):
                result.update(candidate)
                result["_config_json"] = True
    except (OSError, json.JSONDecodeError, UnicodeError):
        pass

    gguf_path = next((item for item in files if item.suffix.lower() == ".gguf"), None)
    if gguf_path:
        gguf_data = _read_gguf_metadata(gguf_path)
        if gguf_data:
            for key, value in gguf_data.items():
                if key.startswith("_") or key not in result or result.get(key) in (None, "", 0):
                    result[key] = value
            result["_gguf"] = True
    return result


def _safe_nonnegative_int(value: Any) -> int | None:
    """Parse an integer telemetry/config value without accepting booleans or overflow."""
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and (not math.isfinite(value) or not value.is_integer()):
        return None
    try:
        result = int(value)
        return result if 0 <= result <= MAX_SAFE_RESOURCE_INTEGER else None
    except (TypeError, ValueError, OverflowError):
        return None


def _safe_integer_setting(value: Any) -> int | None:
    """Parse integer settings without bool coercion or truncating fractions."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if math.isfinite(value) and value.is_integer() else None
    if isinstance(value, str):
        text = value.strip()
        if not re.fullmatch(r"[+-]?\d{1,32}", text):
            return None
        try:
            return int(text)
        except (ValueError, OverflowError):
            return None
    return None


def _first_int(metadata: dict[str, Any], *names: str) -> int:
    for name in names:
        value = _safe_nonnegative_int(metadata.get(name))
        if value and value <= MAX_METADATA_INTEGER:
            return value
    return 0


def _model_dimensions(metadata: dict[str, Any]) -> tuple[int, int, int, int, int]:
    layers = _first_int(metadata, "num_hidden_layers", "n_layer")
    attention_heads = _first_int(metadata, "num_attention_heads", "n_head")
    kv_heads = _first_int(metadata, "num_key_value_heads", "n_head_kv") or attention_heads
    hidden_size = _first_int(metadata, "hidden_size", "n_embd")
    head_dim = _first_int(metadata, "head_dim", "attention.key_length")
    if not head_dim and hidden_size and attention_heads:
        # head_dim is based on query attention heads, not KV heads (GQA/MQA).
        head_dim = hidden_size // attention_heads
    return layers, attention_heads, kv_heads, hidden_size, head_dim


def _architecture(metadata: dict[str, Any]) -> tuple[str, str, int | None]:
    architectures = metadata.get("architectures")
    architecture = ""
    if isinstance(architectures, list) and architectures:
        architecture = str(architectures[0] or "").strip()
    if not architecture:
        architecture = str(metadata.get("model_type") or metadata.get("general.architecture") or "").strip()

    experts = _first_int(metadata, "num_local_experts", "num_experts", "expert_count", "n_expert")
    moe_hint = any(
        name in metadata
        for name in ("moe_intermediate_size", "num_experts_per_tok", "n_expert_used")
    )
    if experts > 1 or moe_hint or "moe" in architecture.lower():
        return architecture or "MoE", "MoE", experts or None
    if architecture:
        return architecture, "Dense (MoE не обнаружена в metadata)", None
    return "Не определена", "Не определена", experts or None



def _estimate_llama_gpu_layer_split(
    weights_working_set_bytes: int,
    layer_count: int,
    vram_available_bytes: int | None,
    ram_available_bytes: int,
    kv_cache_bytes: int | None,
    kv_offload: bool,
    system_reserve_bytes: int = 2 * GIB,
) -> dict[str, Any] | None:
    """Estimate a conservative llama.cpp partial offload split from GGUF metadata.

    This is a planning estimate, not an engine measurement: it assumes 90% of
    the working set and the KV cache are distributed evenly across transformer
    blocks. With KV offload enabled, each layer's cache follows that layer's
    CPU/GPU placement; with it disabled, the entire cache stays in host RAM.
    The estimate reserves 15% weight headroom, 1 GiB of VRAM and a system RAM
    reserve. Unknown VRAM or layer count returns None.
    """
    if layer_count <= 0 or vram_available_bytes is None or ram_available_bytes <= 0:
        return None
    if weights_working_set_bytes <= 0 or vram_available_bytes < 0:
        return None

    distributed_weights = int(weights_working_set_bytes * 0.90)
    fixed_cpu_weights = max(0, weights_working_set_bytes - distributed_weights)
    per_layer = max(1, distributed_weights / layer_count)
    total_kv = max(0, kv_cache_bytes or 0)
    vram_reserve = 1 * GIB

    def placement(gpu_layer_count: int) -> dict[str, int]:
        cpu_layers = layer_count - gpu_layer_count
        cpu_weight_bytes = fixed_cpu_weights + int(per_layer * cpu_layers)
        gpu_weight_bytes = int(per_layer * gpu_layer_count)
        if kv_offload:
            # llama.cpp allocates each layer's KV tensors on the device assigned
            # to that layer. A partial -ngl split therefore has both host and
            # device KV residency; do not charge the entire cache to one side.
            kv_gpu = int(total_kv * gpu_layer_count / layer_count)
            kv_cpu = total_kv - kv_gpu
        else:
            kv_gpu = 0
            kv_cpu = total_kv
        cpu_required = int((cpu_weight_bytes + kv_cpu) * 1.15) + system_reserve_bytes
        vram_required = vram_reserve + int(gpu_weight_bytes * 1.15) + kv_gpu
        return {
            "cpuLayers": cpu_layers,
            "estimatedCpuWeightBytes": cpu_weight_bytes,
            "estimatedGpuWeightBytes": gpu_weight_bytes,
            "estimatedCpuRamBytes": cpu_required,
            "estimatedVramBytes": vram_required,
            "kvCacheCpuBytes": kv_cpu,
            "kvCacheGpuBytes": kv_gpu,
        }

    # Find the largest VRAM-fitting split. Binary search keeps the evaluator
    # bounded even if malformed model metadata reports an unusually high layer
    # count. RAM fit is checked after maximizing GPU placement.
    low, high = 0, layer_count
    gpu_layers = 0
    vram_fits = False
    while low <= high:
        middle = (low + high) // 2
        candidate = placement(middle)
        if candidate["estimatedVramBytes"] <= vram_available_bytes:
            gpu_layers = middle
            vram_fits = True
            low = middle + 1
        else:
            high = middle - 1

    estimated = placement(gpu_layers)
    ram_fits = ram_available_bytes >= estimated["estimatedCpuRamBytes"]
    return {
        "gpuLayers": gpu_layers,
        **estimated,
        "ramFits": ram_fits,
        "vramFits": vram_fits,
        "canFit": ram_fits and vram_fits,
        "source": "gguf_layer_average_estimate",
    }

def evaluate_launch_config(
    model_path: str,
    config: dict[str, Any],
    telemetry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    warnings: list[str] = []
    telemetry = telemetry if isinstance(telemetry, dict) else {}
    model_root = Path(model_path).expanduser()
    if not model_root.exists():
        raise FileNotFoundError(f"Путь к модели не существует: {model_root}")

    files, model_size_bytes = _model_files(model_root)
    if not files or model_size_bytes <= 0:
        raise ValueError(
            "В выбранном пути не найдены поддерживаемые файлы весов "
            "(.gguf, .safetensors, .bin, .pt, .pth, .onnx)."
        )

    metadata = _metadata(model_root, files)
    file_format = files[0].suffix.lower()
    format_name = {
        ".gguf": "GGUF",
        ".safetensors": "SafeTensors",
        ".bin": "PyTorch/bin",
        ".pt": "PyTorch",
        ".pth": "PyTorch",
        ".onnx": "ONNX",
    }.get(file_format, file_format.upper())

    quantization = "Не определено"
    quant_pattern = re.compile(r"(Q[2-8](?:_K(?:_[MS])?)?|IQ[1-4]_[A-Z]{1,2}|F16|F32|BF16)", re.I)
    for item in files:
        match = quant_pattern.search(item.name)
        if match:
            quantization = match.group(1).upper()
            break

    raw_context = config.get("contextLength", 4096)
    parsed_context = _safe_integer_setting(raw_context)
    if parsed_context is None:
        parsed_context = 4096
        warnings.append("Длина контекста содержит некорректное значение; для оценки выбрано 4096.")
    context_length = max(256, min(262144, parsed_context if parsed_context > 0 else 4096))
    model_context_limit = _first_int(
        metadata, "max_position_embeddings", "n_ctx", "seq_length", "max_seq_len", "context_length"
    ) or None
    layers, attention_heads, kv_heads, hidden_size, head_dim = _model_dimensions(metadata)
    architecture, architecture_type, expert_count = _architecture(metadata)
    is_moe = architecture_type == "MoE"
    head_dim_v = _first_int(metadata, "value_head_dim", "attention.value_length") or head_dim
    supported_kv_types = {"f16", "bf16", "q8_0", "q5_0", "q4_0", "q4_1"}
    raw_cache_type_k = str(config.get("kvCacheTypeK", "f16")).lower()
    raw_cache_type_v = str(config.get("kvCacheTypeV", "f16")).lower()
    cache_type_k = raw_cache_type_k if raw_cache_type_k in supported_kv_types else "f16"
    cache_type_v = raw_cache_type_v if raw_cache_type_v in supported_kv_types else "f16"
    if cache_type_k != raw_cache_type_k:
        warnings.append("KV-cache K содержит неподдерживаемый тип; для оценки выбран f16.")
    if cache_type_v != raw_cache_type_v:
        warnings.append("KV-cache V содержит неподдерживаемый тип; для оценки выбран f16.")
    bytes_per_element = {
        "f16": 2.0,
        "bf16": 2.0,
        "q8_0": 1.0625,
        "q5_0": 0.6875,
        "q4_0": 0.5625,
        "q4_1": 0.625,
    }
    kv_cache_bytes: int | None = None
    if layers and kv_heads and head_dim and head_dim_v:
        kv_cache_bytes = int(
            layers
            * kv_heads
            * context_length
            * (
                head_dim * bytes_per_element.get(cache_type_k, 2.0)
                + head_dim_v * bytes_per_element.get(cache_type_v, 2.0)
            )
        )

    available_ram = _safe_nonnegative_int(telemetry.get("ramAvailableBytes")) or 0
    total_ram = _safe_nonnegative_int(telemetry.get("ramTotalBytes")) or 0
    if not available_ram:
        detected_available, detected_total = _memory_bytes()
        available_ram = detected_available
        total_ram = total_ram or detected_total

    try:
        disk_free = shutil.disk_usage(model_root if model_root.is_dir() else model_root.parent).free
    except OSError:
        disk_free = 0

    vram_available = _safe_nonnegative_int(telemetry.get("vramAvailableBytes"))
    vram_total = _safe_nonnegative_int(telemetry.get("vramTotalBytes"))
    vram_used = _safe_nonnegative_int(telemetry.get("vramUsedBytes"))
    if vram_available is None and vram_total is not None and vram_used is not None:
        vram_available = max(0, vram_total - vram_used)

    reported_vram_total = _safe_nonnegative_int(telemetry.get("reportedVramTotalBytes"))
    reported_vram_may_be_truncated = bool(telemetry.get("reportedVramMayBeTruncated"))
    gpu_name = str(telemetry.get("gpuName") or "").strip() or None
    gpu_memory_note = str(telemetry.get("gpuMemoryNote") or "").strip() or None
    raw_gpu_devices = telemetry.get("gpuDevices")
    gpu_devices = raw_gpu_devices if isinstance(raw_gpu_devices, list) else []

    logical_cores = _first_int(telemetry, "cpuLogicalCores") or os.cpu_count() or 0
    physical_cores = _first_int(telemetry, "cpuPhysicalCores") or None
    cpu_load = telemetry.get("cpuLoadPercent")
    try:
        parsed_cpu_load = float(cpu_load) if cpu_load is not None else None
        cpu_load = max(0.0, min(100.0, parsed_cpu_load)) if parsed_cpu_load is not None and math.isfinite(parsed_cpu_load) else None
    except (TypeError, ValueError, OverflowError):
        cpu_load = None
    cpu_frequency = telemetry.get("cpuFrequencyGhz")
    try:
        parsed_cpu_frequency = float(cpu_frequency) if cpu_frequency is not None else None
        cpu_frequency = parsed_cpu_frequency if parsed_cpu_frequency is not None and math.isfinite(parsed_cpu_frequency) and 0 < parsed_cpu_frequency <= 1000 else None
    except (TypeError, ValueError, OverflowError):
        cpu_frequency = None

    # A conservative CPU estimate. mmap does not reduce the resident working set
    # requirement and the 2 GiB reserve is not counted as model weights.
    weights_working_set = int(model_size_bytes * 1.20)
    kv_bytes = kv_cache_bytes or 0
    working_set = weights_working_set + kv_bytes
    system_reserve = 2 * GIB
    estimated_cpu_ram_base = weights_working_set + system_reserve
    estimated_gpu_vram_base = weights_working_set + int(1.0 * GIB)
    raw_gpu_layers = config.get("gpuLayers", 0)
    gpu_layers = _safe_integer_setting(raw_gpu_layers)
    if gpu_layers is None:
        gpu_layers = 0
        warnings.append("GPU Layers содержит некорректное значение; для оценки выбран безопасный режим CPU-only.")
    if gpu_layers < -1 or gpu_layers > 512:
        warnings.append("GPU Layers вне допустимого диапазона -1…512; для оценки выбран безопасный режим CPU-only.")
        gpu_layers = 0
    compute_device = str(config.get("computeDevice") or "").strip()
    compute_device_explicit = bool(compute_device and compute_device.casefold() not in ("auto", "default"))
    raw_kv_offload = config.get("kvOffload", True)
    if isinstance(raw_kv_offload, bool):
        kv_offload = raw_kv_offload
    else:
        kv_offload = True
        warnings.append("KV-cache offload содержит некорректное значение; для оценки восстановлен режим по умолчанию.")
    kv_offload_effective = bool(kv_offload and gpu_layers != 0)
    raw_cpu_moe = config.get("cpuMoe", False)
    if isinstance(raw_cpu_moe, bool):
        cpu_moe = raw_cpu_moe
    else:
        cpu_moe = False
        warnings.append("Режим CPU MoE содержит некорректное значение; для оценки он выключен.")
    cpu_moe_layers = _safe_nonnegative_int(config.get("cpuMoeLayers", 0)) or 0
    if cpu_moe_layers > 512:
        warnings.append("CPU MoE Layers превышает безопасный предел 512; оценка ограничена 512.")
        cpu_moe_layers = 512
    moe_cache_mib = _safe_nonnegative_int(config.get("moeCacheMiB", 0)) or 0
    if moe_cache_mib > 131072:
        warnings.append("Размер MoE cache превышает безопасный предел 131072 МиБ; оценка ограничена этим значением.")
        moe_cache_mib = 131072
    # This setting explicitly describes a GPU-resident expert cache. Include it
    # in VRAM only if the model metadata confirms MoE and GPU offload is requested.
    moe_gpu_cache_bytes = moe_cache_mib * 1024**2 if is_moe and gpu_layers != 0 else 0
    # A configured GPU-resident MoE cache is a known memory cost even when the
    # KV-cache dimensions are incomplete, so keep it in the displayed base VRAM.
    estimated_gpu_vram_base += moe_gpu_cache_bytes

    # These are full-placement estimates, not a byte-accurate prediction for a
    # partial GPU-layer split. KV cache is counted on the selected side.
    estimated_cpu_ram = estimated_cpu_ram_base + (kv_cache_bytes if kv_cache_bytes is not None and not kv_offload_effective else 0) if kv_cache_bytes is not None else None
    estimated_gpu_vram = estimated_gpu_vram_base + (kv_cache_bytes if kv_cache_bytes is not None and kv_offload_effective else 0) if kv_cache_bytes is not None else None

    fit_mode_raw = str(config.get("fitMode", "auto"))
    load_mode_raw = str(config.get("loadMode", "auto"))
    flash_attention_raw = str(config.get("flashAttention", "auto"))
    fit_mode = fit_mode_raw if fit_mode_raw in {"auto", "on", "off"} else "auto"
    load_mode = load_mode_raw if load_mode_raw in {"auto", "mmap", "none", "mlock", "mmap+mlock", "dio"} else "auto"
    flash_attention = flash_attention_raw if flash_attention_raw in {"auto", "on", "off"} else "auto"
    if fit_mode != fit_mode_raw:
        warnings.append("Режим подгонки содержит неизвестное значение; для оценки выбран автоматический режим.")
    if load_mode != load_mode_raw:
        warnings.append("Режим загрузки содержит неизвестное значение; для оценки выбран автоматический режим.")
    if flash_attention != flash_attention_raw:
        warnings.append("Flash Attention содержит неизвестное значение; для оценки выбран автоматический режим.")
    engine = str(config.get("engine", "unknown"))[:128]

    ram_ok = bool(available_ram and estimated_cpu_ram is not None and available_ram >= estimated_cpu_ram * 1.15)
    vram_ok = bool(vram_available is not None and estimated_gpu_vram is not None and vram_available >= estimated_gpu_vram * 1.15)
    ram_base_ok = bool(available_ram and available_ram >= estimated_cpu_ram_base * 1.15)
    vram_base_ok = bool(vram_available is not None and vram_available >= estimated_gpu_vram_base * 1.15)
    if not available_ram and vram_available is None:
        route, status, label = "Ресурсы не определены", "slow", "Недостаточно данных для достоверной оценки"
    elif gpu_layers == 0:
        if kv_cache_bytes is None and ram_base_ok:
            route, status, label = "CPU — предварительно", "slow", "В профиле GPU Layers = 0 (CPU-only). Запас по RAM относительно весов есть, но KV-cache не рассчитан"
        elif ram_ok:
            route, status, label = "CPU", "acceptable", "В профиле GPU Layers = 0 (CPU-only); расчётная потребность RAM помещается с запасом. Пробный запуск не выполнялся"
        elif available_ram and disk_free >= model_size_bytes:
            route, status, label = "CPU — запуск не подтверждён", "slow", "Выбран CPU-only, но свободной RAM недостаточно для расчётной потребности; mmap не заменяет RAM"
        else:
            route, status, label = "CPU — запуск не подтверждён", "not_fit", "Данных недостаточно или доступной RAM не хватает для выбранного CPU-only режима"
    elif kv_cache_bytes is None and vram_base_ok:
        route, status, label = "GPU offload — предварительно", "slow", "GPU Layers запрошен; базовый запас VRAM есть, но KV-cache, фактическое число выгружаемых слоёв и backend не подтверждены"
    elif vram_ok:
        route, status, label = "GPU — требуется проверка backend", "slow", "Полная выгрузка модели по оценке памяти может поместиться; совместимость backend и фактическое распределение слоёв не проверены"
    elif vram_available is None:
        route, status, label = "GPU offload — VRAM неизвестна", "slow", "Профиль запрашивает GPU Layers, но доступная VRAM не определена; запуск и размещение слоёв не подтверждены"
    elif kv_cache_bytes is not None and available_ram and vram_available + available_ram >= working_set * 1.25 + system_reserve:
        route, status, label = "GPU + CPU offload — предварительно", "slow", "Суммарного объёма RAM и VRAM может хватить для частичного offload; точное число слоёв и поддержка движком не подтверждены"
    else:
        route, status, label = "GPU offload — не подтверждён", "slow", "Профиль запрашивает GPU Layers, но доступные данные не подтверждают размещение модели. Проверьте драйвер, backend и параметры llama.cpp"

    if kv_cache_bytes is None:
        warnings.append(
            "KV-cache не рассчитан: в config.json/GGUF не найдены все необходимые размеры слоёв, "
            "KV-heads и размер одной head."
        )
    if gpu_layers == 0 and kv_offload:
        warnings.append("GPU Layers = 0: профиль задаёт CPU-only, поэтому KV-cache в оценке остаётся в RAM; настройка KV offload не применяется.")
    elif gpu_layers != 0 and not kv_offload:
        warnings.append("KV-cache offload отключён: при GPU-выгрузке кэш учитывается в RAM, а не в VRAM.")
    if compute_device_explicit:
        warnings.append(f"Запрошено устройство GPU: {compute_device}. Его наличие и совместимость с backend не проверялись.")
    if cpu_moe and cpu_moe_layers:
        warnings.append("Профиль одновременно включает все MoE-эксперты на CPU и задаёт число CPU MoE Layers; эти режимы взаимоисключающие, реальный запуск должен быть отклонён.")
    if (cpu_moe or cpu_moe_layers or moe_cache_mib) and not is_moe:
        warnings.append("Профиль содержит параметры CPU/MoE, но по metadata модель не распознана как MoE; эти параметры не включены в расчёт памяти.")
    elif is_moe and (cpu_moe or cpu_moe_layers):
        warnings.append("Настройки размещения MoE-экспертов переданы, но точное перераспределение весов между CPU и GPU зависит от backend и не моделируется побайтно.")
    if moe_cache_mib and is_moe and gpu_layers == 0:
        warnings.append("MoE cache задан для GPU, но GPU Layers = 0; этот кэш не включён в оценку VRAM, так как профиль CPU-only.")
    if vram_available is None:
        warnings.append(
            "Свободная VRAM не определена. Объём памяти, сообщённый Windows, не считается свободной VRAM."
        )
    if reported_vram_total is not None and not gpu_memory_note:
        warnings.append("Объём VRAM получен из системного отчёта; свободная память и совместимость GPU-backend не подтверждены.")
    if not available_ram:
        warnings.append("Свободная RAM не определена; оценка доступной памяти ограничена.")
    if kv_cache_bytes is None:
        warnings.append("Итоговые оценки RAM и VRAM неполные: базовая оценка не включает KV-cache.")
    if model_context_limit and context_length > model_context_limit:
        warnings.append(f"Выбранный контекст ({context_length:,}) выше заявленного моделью ({model_context_limit:,}). Проверьте RoPE/scaling и поддержку движком.")
    if len(files) > 1:
        warnings.append(f"Найдено файлов весов: {len(files)}; учитывается их суммарный размер.")
    if format_name != "GGUF" and "llama.cpp" in engine.lower():
        warnings.append("Выбран llama.cpp, но формат файла не GGUF: совместимость формата не подтверждена.")
    if format_name == "GGUF" and engine not in ("unknown", "") and "llama.cpp" not in engine.lower() and "llama_cpp" not in engine.lower():
        warnings.append("GGUF выбран с движком, отличным от llama.cpp; совместимость необходимо проверить.")
    if fit_mode == "on" and "llama.cpp" not in engine.lower() and "llama_cpp" not in engine.lower():
        warnings.append("--fit включён в профиле, но поддержка этого параметра выбранным движком не подтверждена.")
    if load_mode == "dio":
        warnings.append("Direct I/O зависит от ОС и сборки движка; доступность не проверялась.")
    if load_mode in ("mlock", "mmap+mlock"):
        warnings.append("mlock может быть ограничен правами ОС и лимитами блокировки памяти.")
    if flash_attention == "on":
        warnings.append("Flash Attention принудительно включён в профиле; поддержку конкретной сборкой движка нужно проверить.")
    gguf_file_type = metadata.get("_gguf_file_type")
    gguf_quantization_names = {
        0: "F32", 1: "F16", 2: "Q4_0", 3: "Q4_1", 6: "Q5_0", 7: "Q5_1",
        8: "Q8_0", 10: "Q2_K", 11: "Q3_K_S", 12: "Q3_K_M", 13: "Q3_K_L",
        14: "Q4_K_S", 15: "Q4_K_M", 16: "Q5_K_S", 17: "Q5_K_M", 18: "Q6_K",
        19: "IQ2_XXS", 20: "IQ2_XS", 21: "IQ3_XXS", 22: "IQ1_S", 23: "IQ4_NL",
        24: "IQ3_S", 25: "IQ2_S", 26: "IQ4_XS", 27: "IQ1_M", 28: "BF16",
    }
    if isinstance(gguf_file_type, int) and gguf_file_type in gguf_quantization_names:
        # Header metadata is more authoritative than a potentially stale/misleading filename.
        quantization = gguf_quantization_names[gguf_file_type]
    elif quantization == "Не определено" and isinstance(gguf_file_type, int):
        quantization = f"GGUF file_type={gguf_file_type}"
    if quantization == "Не определено":
        warnings.append("Квантование не распознано по имени файла; оценка основана на фактическом размере весов.")

    # Stable, language-neutral UI codes accompany the legacy diagnostic text.
    # The UI must never infer state from translated prose.
    if not available_ram and vram_available is None:
        route_code = "unknown"
    elif gpu_layers == 0:
        route_code = "cpu"
    elif vram_available is not None and available_ram and vram_available + available_ram >= working_set * 1.25 + system_reserve:
        route_code = "hybrid"
    else:
        route_code = "gpu"

    # Build a conservative starting preset from detected hardware and model metadata.
    # This is deliberately separate from the user's current settings: assessment never
    # mutates a profile, launches a model, or claims benchmarked optimal performance.
    physical_for_preset = max(1, physical_cores or logical_cores or 1)
    logical_for_preset = max(physical_for_preset, logical_cores or physical_for_preset)
    # Keep one physical core for the OS and foreground applications; on larger
    # CPUs reserve two. Under a measured heavy CPU load, reserve one more.
    reserved_cores = 2 if physical_for_preset >= 8 else 1 if physical_for_preset >= 3 else 0
    if cpu_load is not None and cpu_load >= 85.0 and physical_for_preset >= 4:
        reserved_cores = min(physical_for_preset - 1, reserved_cores + 1)
    preset_threads = max(1, min(32, physical_for_preset - reserved_cores))
    # Prompt/batch evaluation can use SMT threads more effectively than token
    # generation. Keep it bounded and reduce the recommendation under high load.
    preset_threads_batch = max(preset_threads, min(32, logical_for_preset))
    if cpu_load is not None and cpu_load >= 85.0 and preset_threads_batch > preset_threads:
        preset_threads_batch = max(preset_threads, preset_threads_batch - 1)
    preset_context = min(context_length, model_context_limit) if model_context_limit else context_length
    preset_context = max(256, min(262144, preset_context))
    if available_ram >= 16 * GIB:
        base_batch = 512
    elif available_ram >= 8 * GIB:
        base_batch = 256
    else:
        base_batch = 128
    # Larger contexts increase attention/KV memory pressure. Scale batch down
    # conservatively rather than assuming all installed RAM is available to it.
    context_factor = max(1, math.ceil(preset_context / 8192))
    preset_batch = max(64, (base_batch // context_factor // 32) * 32)
    preset_ubatch = min(128, max(32, (preset_batch // 4 // 32) * 32))
    engine_is_llama_cpp = engine.casefold() in {"llama_cpp", "llama.cpp", "llama-server"}
    # When GGUF metadata and measured free VRAM/RAM are available, calculate a
    # conservative partial offload recommendation. Otherwise retain llama.cpp's
    # engine-managed auto mode only when a GPU is detected but exact telemetry is
    # unavailable; never invent a numeric layer count from adapter presence alone.
    layer_split = None
    if engine_is_llama_cpp and format_name == "GGUF" and gpu_name and layers > 0 and vram_available is not None and available_ram:
        layer_split = _estimate_llama_gpu_layer_split(
            weights_working_set, layers, vram_available, available_ram,
            kv_cache_bytes, kv_offload,
        )
    if layer_split is not None:
        if layer_split["canFit"]:
            if layer_split["gpuLayers"] >= layers:
                preset_gpu_layers = -1
                preset_route = "gpu"
            elif layer_split["gpuLayers"] > 0:
                preset_gpu_layers = int(layer_split["gpuLayers"])
                preset_route = "hybrid"
            else:
                preset_gpu_layers = 0
                preset_route = "cpu"
        else:
            # Keep the best VRAM-fitting split for inspection, but do not label
            # it as runnable or allow the UI to apply it automatically.
            preset_gpu_layers = int(layer_split["gpuLayers"])
            preset_route = "not_fit"
            route = "GPU + CPU offload — расчётно не помещается"
            label = "Даже при максимально возможной выгрузке слоёв в GPU остаток или буферы не помещаются в доступные RAM/VRAM."
            status = "not_fit"
            route_code = "not_fit"
    elif engine_is_llama_cpp and format_name == "GGUF" and gpu_name and vram_available is None:
        preset_gpu_layers = -1
        preset_route = "gpu_auto_unknown_memory"
    elif compute_device_explicit and gpu_layers != 0:
        # An explicitly selected backend/device is a user decision. When the
        # hardware telemetry is insufficient for a safe numeric estimate, do
        # not silently replace the requested GPU mode with CPU-only. Keep the
        # existing layer request and mark the recommendation as unverified.
        preset_gpu_layers = gpu_layers
        preset_route = "gpu_explicit_unverified"
    else:
        preset_gpu_layers = 0
        preset_route = "cpu"
    preset_kv_offload = bool(preset_gpu_layers != 0 and (gpu_name or vram_available is not None or kv_offload_effective))
    if preset_gpu_layers != 0 and layer_split is None and vram_available is None:
        preset_route = "gpu_auto_unknown_memory"
    if layer_split is not None and not layer_split["canFit"]:
        warnings.append("Даже после частичной выгрузки расчётный остаток модели не помещается в доступную RAM/VRAM с резервом; уменьшите контекст/квантование или освободите память.")
    # Preserve valid explicit KV-cache choices; these are expert preferences, not
    # values the estimator may silently replace. Invalid choices were normalized above.
    preset_cache_k = cache_type_k
    preset_cache_v = cache_type_v
    preset_config = {
        "contextLength": preset_context,
        "threads": preset_threads,
        "threadsBatch": preset_threads_batch,
        "batchSize": preset_batch,
        "ubatchSize": preset_ubatch,
        "gpuLayers": preset_gpu_layers,
        "computeDevice": "",
        "flashAttention": flash_attention,
        "fitMode": fit_mode,
        "loadMode": load_mode,
        "kvCacheTypeK": preset_cache_k,
        "kvCacheTypeV": preset_cache_v,
        "kvOffload": preset_kv_offload,
        "cpuMoe": False,
        "cpuMoeLayers": 0,
        "moeCacheMiB": 0,
        "recommendedRoute": preset_route,
        "benchmarked": False,
    }

    warning_prefixes = (
        ("Длина контекста содержит", "settings"),
        ("GPU Layers содержит", "settings"),
        ("KV-cache offload содержит", "settings"),
        ("Режим CPU MoE содержит", "settings"),
        ("GPU Layers вне", "settings"),
        ("KV-cache K содержит", "settings"),
        ("KV-cache V содержит", "settings"),
        ("Режим подгонки содержит", "settings"),
        ("Режим загрузки содержит", "settings"),
        ("Flash Attention содержит", "settings"),
        ("CPU MoE Layers", "settings"),
        ("Размер MoE cache", "settings"),
        ("KV-cache не рассчитан", "memory"),
        ("GPU Layers = 0", "memory"),
        ("KV-cache offload", "memory"),
        ("Запрошено устройство GPU", "backend"),
        ("Профиль одновременно", "moe"),
        ("Профиль содержит параметры CPU/MoE", "moe"),
        ("Настройки размещения MoE", "moe"),
        ("MoE cache задан", "moe"),
        ("Свободная VRAM", "memory"),
        ("Объём VRAM получен", "memory"),
        ("Свободная RAM", "memory"),
        ("Итоговые оценки RAM", "memory"),
        ("Выбранный контекст", "context"),
        ("Найдено файлов весов", "metadata"),
        ("Выбран llama.cpp", "format"),
        ("GGUF выбран", "format"),
        ("--fit включён", "backend"),
        ("Direct I/O", "backend"),
        ("mlock", "backend"),
        ("Flash Attention принудительно", "backend"),
        ("Квантование", "metadata"),
    )
    warning_codes = []
    for warning in warnings:
        for prefix, code in warning_prefixes:
            if warning.startswith(prefix):
                warning_codes.append(code)
                break

    metadata_source = "GGUF metadata" if metadata.get("_gguf") else "config.json" if metadata.get("_config_json") else "Размер файлов"
    metadata_source_code = "gguf" if metadata.get("_gguf") else "config_json" if metadata.get("_config_json") else "file_size"
    architecture_type_code = "moe" if architecture_type == "MoE" else "dense" if architecture and architecture_type.startswith("Dense") else "unknown"
    explanation = (
        f"Проверена конфигурация: контекст {context_length:,}; Flash Attention — {flash_attention}; "
        f"GPU Layers — {'авто' if gpu_layers == -1 else gpu_layers}; устройство — {compute_device or 'по умолчанию'}; "
        f"KV-cache offload — {'включён' if kv_offload_effective else 'выключен'}; --fit — {fit_mode}; "
        f"загрузка — {load_mode}; KV-cache K/V — {cache_type_k}/{cache_type_v}. "
        "Оценки RAM и VRAM показывают полное размещение весов на соответствующем устройстве; "
        "KV-cache рассчитан для одной последовательности; параллельные запросы увеличивают его потребление. "
        "Предлагаемый профиль рассчитан по метаданным и ресурсам как безопасная отправная точка; фактическая скорость не измерялась. "
        "Частичный GPU offload оценивается по среднему размеру слоя GGUF и резервам памяти; реальные размеры слоёв отличаются, поэтому это предварительная рекомендация, а не гарантия запуска. "
        "Это расчёт ресурсов, не пробный запуск и не тест скорости."
    )

    return {
        "status": status,
        "statusLabel": label,
        "statusCode": status,
        "recommendedRoute": route,
        "routeCode": route_code,
        "explanationCode": "resource_estimate_v1",
        "metadataSourceCode": metadata_source_code,
        "warningCodes": warning_codes,
        "explanation": explanation,
        "modelPath": str(model_root.resolve()),
        "modelName": metadata.get("general.name") or metadata.get("_name_or_path"),
        "metadataSource": metadata_source,
        "format": format_name,
        "quantization": quantization,
        "modelSizeGb": round(model_size_bytes / GIB, 2),
        "estimatedRamGb": round(estimated_cpu_ram / GIB, 2) if estimated_cpu_ram is not None else None,
        "estimatedRamBaseGb": round(estimated_cpu_ram_base / GIB, 2),
        "estimatedVramGb": round(estimated_gpu_vram / GIB, 2) if estimated_gpu_vram is not None else None,
        "estimatedVramBaseGb": round(estimated_gpu_vram_base / GIB, 2),
        "estimatedKvCacheGb": round(kv_cache_bytes / GIB, 3) if kv_cache_bytes is not None else None,
        "availableRamGb": round(available_ram / GIB, 2) if available_ram else None,
        "totalRamGb": round(total_ram / GIB, 2) if total_ram else None,
        "availableVramGb": round(vram_available / GIB, 2) if vram_available is not None else None,
        "vramUsedGb": round(vram_used / GIB, 2) if vram_used is not None else None,
        "reportedVramTotalGb": round(reported_vram_total / GIB, 2) if reported_vram_total is not None else None,
        "reportedVramMayBeTruncated": reported_vram_may_be_truncated,
        "gpuName": gpu_name,
        "gpuMemoryNote": gpu_memory_note,
        "gpuDevices": gpu_devices,
        "diskFreeGb": round(disk_free / GIB, 2),
        "cpuName": telemetry.get("cpuName"),
        "cpuArchitecture": telemetry.get("cpuArchitecture"),
        "cpuLogicalCores": logical_cores,
        "cpuPhysicalCores": physical_cores,
        "cpuLoadPercent": round(cpu_load, 1) if cpu_load is not None else None,
        "cpuFrequencyGhz": round(cpu_frequency, 2) if cpu_frequency is not None else None,
        "architecture": architecture if architecture_type_code != "unknown" else "",
        "architectureType": architecture_type,
        "architectureTypeCode": architecture_type_code,
        "architectureKnown": architecture_type_code != "unknown",
        "expertCount": expert_count,
        "quantizationDetected": quantization != "Не определено",
        "contextLength": context_length,
        "modelContextLimit": model_context_limit,
        "recommendedConfig": preset_config,
        "memorySplitEstimate": ({
            "gpuLayers": layer_split["gpuLayers"], "cpuLayers": layer_split["cpuLayers"],
            "estimatedCpuWeightGb": round(layer_split["estimatedCpuWeightBytes"] / GIB, 2),
            "estimatedGpuWeightGb": round(layer_split["estimatedGpuWeightBytes"] / GIB, 2),
            "estimatedCpuRamGb": round(layer_split["estimatedCpuRamBytes"] / GIB, 2),
            "estimatedVramGb": round(layer_split["estimatedVramBytes"] / GIB, 2),
            "kvCacheCpuMb": round(layer_split["kvCacheCpuBytes"] / (1024**2), 1),
            "kvCacheGpuMb": round(layer_split["kvCacheGpuBytes"] / (1024**2), 1),
            "ramFits": layer_split["ramFits"], "vramFits": layer_split["vramFits"],
            "canFit": layer_split["canFit"], "source": layer_split["source"],
        } if layer_split is not None else None),
        "mmap": "mmap может сократить копирование файла и сгладить загрузку страниц, но не создаёт дополнительную RAM.",
        "flashAttention": f"Flash Attention: {flash_attention} (фактическая поддержка определяется выбранным движком).",
        "speculativeDecoding": "Speculative decoding не включается этой оценкой; его поддержку определяет движок и выбранная пара моделей.",
        "warnings": warnings,
        "benchmarked": False,
        "evaluationEngine": "ASKOZERO Launch Config Evaluator",
    }
