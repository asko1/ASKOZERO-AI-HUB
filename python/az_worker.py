#!/usr/bin/env python
"""ASKOZERO headless worker for image, voice, media and training tasks.

Rust owns the desktop UI, model connections, task state and process journal.
Protocol: one JSON object per stdout line; human/engine output is wrapped as `log`.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import math
import mimetypes
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit
from typing import Any

# In a frozen release the worker and its compatibility backend are collected
# into PyInstaller's private runtime directory. In source mode they remain in
# the project tree and can use the developer's Python environment.
if getattr(sys, "frozen", False):
    _BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
else:
    _BUNDLE_ROOT = Path(__file__).resolve().parents[1]
# Keep the planner import independent of the process working directory. In a
# source run it lives beside this worker; in a frozen onedir build it may be
# present as a collected module or as an explicitly bundled Python source.
_PYTHON_DIR = Path(__file__).resolve().parent if not getattr(sys, "frozen", False) else _BUNDLE_ROOT / "python"
for _candidate in (_PYTHON_DIR, _BUNDLE_ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))



def classify_worker_error(message: Any) -> str:
    """Map worker failures to the stable, UI-localizable error contract.

    This is deliberately conservative: native details remain in the diagnostic
    message, while the UI receives only a stable category and never needs to
    parse localized prose to choose its wording.
    """
    value = str(message or "").casefold()
    if "asko protector" in value:
        return "unsafe_path"
    if any(token in value for token in ("http 429", "status 429", "rate limit", "quota exceeded", "превышена квота", "лимит запросов")):
        return "rate_limited"
    if any(token in value for token in ("http 401", "http 403", "status 401", "status 403", "unauthorized", "forbidden")):
        return "permission_denied"
    if any(token in value for token in ("http 404", "status 404", "file not found", "resource not found")):
        return "not_found"
    if any(token in value for token in ("http 408", "http 504", "status 408", "status 504", "gateway timeout")):
        return "timeout"
    if any(token in value for token in ("http 502", "http 503", "status 502", "status 503", "bad gateway", "service unavailable")):
        return "network_unavailable"
    if any(token in value for token in (
        "outofdevicememory", "out of device memory", "out of memory", "cuda out of memory",
        "out of video memory", "insufficient memory", "insufficient vram", "not enough vram",
        "недостаточно доступной видеопамяти", "недостаточно видеопамяти", "не хватает видеопамяти", "нехватка памяти",
        "мало видеопамяти", "превышает безопасный лимит", "exceeds safe limit", "resource exhausted",
        "not enough memory",
    )):
        return "resource_exhausted"
    if any(token in value for token in (
        "modulenotfounderror", "no module named", "importerror", "не установлена библиотека",
        "не найден пакет", "не найден необходимый компонент", "отсутствует необходимый компонент", "отсутствует пакет python", "не найден пакет python", "install requests-toolbelt", "missing dependency", "required package", "установите psutil", "install psutil", "psutil",
    )):
        return "dependency_missing"
    if any(token in value for token in (
        "permissionerror", "permission denied", "access is denied", "отказано в доступе",
        "нет разрешения", "доступ запрещён", "доступ запрещен",
    )):
        return "permission_denied"
    if any(token in value for token in (
        "filenotfounderror", "no such file", "file not found", "could not find", "could not be found",
        "unable to locate", "не удалось найти", "не удается найти", "не удаётся найти",
        "не удалось обнаружить", "не найден", "не существует", "не обнаружен", "не выбрана базовая модель",
    )):
        return "not_found"
    if any(token in value for token in (
        "connection refused", "failed to connect", "network is unreachable", "не удалось подключиться",
        "сетевая ошибка", "endpoint недоступ", "connectionerror",
    )):
        return "network_unavailable"
    if any(token in value for token in ("timeout", "timed out", "время ожидания", "превышено время")):
        return "timeout"
    if any(token in value for token in ("already running", "already in progress", "уже выполняется", "уже запущен")):
        return "already_running"
    if any(token in value for token in ("jsondecodeerror", "invalid json", "поврежд", "некорректный json", "не соответствует формату")):
        return "corrupt_data"
    if any(token in value for token in ("unsupported", "не поддерживается", "неподдерживаем", "неизвестный режим")):
        return "unsupported"
    if any(token in value for token in (
        "multiple model", "ambiguous model", "incomplete shard", "missing shard",
        "набор файлов модели неполный", "смешаны части модели", "части разных моделей",
        "несколько отдельных каталогах", "несколько отдельных файлов моделей",
        "слишком много файлов весов", "слишком много файлов для безопасной проверки",
        "папка слишком велика для безопасной проверки", "укажите файл модели или папку одного набора весов",
    )):
        return "invalid_input"
    if any(token in value for token in ("ошибка запуска", "ошибка генерации", "завершился с кодом", "process failed", "worker failed", "generation failed", "workflow с ошибкой", "не удалось получить системные показатели", "failed to get system metrics", "ошибка извлечения", "generation aborted")):
        return "process_failed"
    return "unknown"


WORKER_PROTOCOL_NAMESPACE = "askozero.worker"
WORKER_PROTOCOL_VERSION = 1
WORKER_ERROR_CODES = frozenset({
    "invalid_input", "not_found", "unsupported", "permission_denied", "read_failed",
    "write_failed", "corrupt_data", "network_unavailable", "timeout", "already_running",
    "resource_exhausted", "scan_limit_exceeded", "rate_limited", "dependency_missing", "process_failed", "unsafe_path", "unknown",
})
_WORKER_ID = uuid.uuid4().hex
_REQUEST_ID = os.environ.get("ASKOZERO_REQUEST_ID", "").strip() or uuid.uuid4().hex
_WORKER_MESSAGE_KEYS = frozenset({
    "preparingFrame", "generatingFrame", "uploadingImage", "uploadingVideo", "uploadingAudio",
    "submittingVideoWorkflow", "videoWorkflowRunning", "submittingAudioWorkflow",
    "trainingProgress", "trainingStep", "trainingEpoch", "trainingScriptStarted", "trainingNativeEngineLaunching",
    "taskStarted", "taskFinished", "taskCancelled", "taskFailed", "managedServerStopped", "managedServerOomUnloaded", "serverMonitorFailed", "workerOutputReadFailed",
    "voiceTaskStarted", "voiceTaskCompleted", "voiceTaskFailed", "serverStarted", "serverStopped", "serverCatalogAvailable", "serverCatalogEmpty",
    "serverCatalogCheckFailed", "serverOperationFailed", "serverSettingsPending", "runtimeGenerationVerified", "runtimeGenerationFailed",
    "frameCreated", "partialFrameBatch", "noFramesCreated", "videoTaskQueued", "audioTaskQueued", "diagnosticFileCleanupFailed",
    "imageVramFallback", "imageVramFallbackSuccess",
})


def emit(event_type: str, **payload: Any) -> None:
    # Every stdout record uses the same versioned envelope. stdout remains a
    # machine-only NDJSON channel; human diagnostics belong on stderr.
    record = {
        **payload,
        "protocolNamespace": WORKER_PROTOCOL_NAMESPACE,
        "protocolVersion": WORKER_PROTOCOL_VERSION,
        "requestId": _REQUEST_ID,
        "workerId": _WORKER_ID,
        "timestampMs": time.time_ns() // 1_000_000,
        "type": event_type,
    }
    message_key = record.get("messageKey")
    if isinstance(message_key, str) and message_key in _WORKER_MESSAGE_KEYS:
        record["messageNamespace"] = "askozero.worker-message"
        record["messageVersion"] = 1
        for field in ("messageValueA", "messageValueB"):
            value = record.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > 1_000_000:
                record.pop(field, None)
    else:
        record.pop("messageKey", None)
        record.pop("messageValueA", None)
        record.pop("messageValueB", None)
    is_failure = event_type in {"error", "frame_error"} or (event_type == "log" and record.get("level") == "error")
    if is_failure:
        supplied = record.get("errorCode")
        code = supplied if isinstance(supplied, str) and supplied in WORKER_ERROR_CODES else classify_worker_error(record.get("message", ""))
        record["errorNamespace"] = "askozero.worker-error"
        record["errorVersion"] = 1
        record["errorCode"] = code
    print(json.dumps(record, ensure_ascii=True, separators=(",", ":")), flush=True)


def project_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parents[1]


def declared_flags(source: str) -> set[str]:
    """Read only literal argparse option names, never comments or help strings."""
    tree = ast.parse(source)
    found: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Attribute) or node.func.attr != "add_argument":
            continue
        for arg in node.args:
            try:
                value = ast.literal_eval(arg)
            except (ValueError, TypeError, SyntaxError):
                continue
            if isinstance(value, str) and value.startswith("-"):
                found.add(value)
    return found


def flag_choices(source: str, flag: str) -> list[str]:
    """Return static argparse choices for a flag, without evaluating code."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, TypeError, ValueError):
        return []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute) or node.func.attr != "add_argument":
            continue
        names = set()
        for arg in node.args:
            try: value = ast.literal_eval(arg)
            except (ValueError, TypeError, SyntaxError): continue
            if isinstance(value, str): names.add(value)
        if flag not in names: continue
        for keyword in node.keywords:
            if keyword.arg == "choices":
                try:
                    value = ast.literal_eval(keyword.value)
                    if isinstance(value, (list, tuple, set)): return [str(item) for item in value]
                except (ValueError, TypeError, SyntaxError): return []
    return []


def flag_takes_value(source: str, flag: str) -> bool | None:
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Attribute) or node.func.attr != "add_argument":
            continue
        names = set()
        for arg in node.args:
            try:
                value = ast.literal_eval(arg)
            except (ValueError, TypeError, SyntaxError):
                continue
            if isinstance(value, str):
                names.add(value)
        if flag not in names:
            continue
        action = None
        nargs = None
        for kw in node.keywords:
            try:
                if kw.arg == "action":
                    action = ast.literal_eval(kw.value)
                elif kw.arg == "nargs":
                    nargs = ast.literal_eval(kw.value)
            except (ValueError, TypeError, SyntaxError):
                pass
        if action in {"store_true", "store_false", "count", "help", "version"} or nargs == 0:
            return False
        return True
    return None


def _parse_metric_number(value: Any) -> float | None:
    match = re.search(r"-?\d+(?:[.,]\d+)?", str(value))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", "."))
    except ValueError:
        return None


def _flatten_mapping(value: Any):
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key), item
            yield from _flatten_mapping(item)
    elif isinstance(value, list):
        for item in value:
            yield from _flatten_mapping(item)


def _windows_gpu_counter_script() -> str:
    """Return a defensive Windows GPU counter query.

    GPU Engine and Adapter Memory are independent WDDM counter providers. One
    missing/disabled provider must not abort the other query or emit a partial
    PowerShell error stream that the Python JSON parser mistakes for telemetry.
    """
    return r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
$counterWarnings = New-Object System.Collections.Generic.List[string]
$engineRows = @()
$memoryRows = @()

try {
  $engineRows = @(Get-CimInstance -Namespace root/cimv2 -ClassName Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine -ErrorAction Stop)
} catch {
  $counterWarnings.Add('GPU Engine counters are unavailable.')
}
try {
  $memoryRows = @(Get-CimInstance -Namespace root/cimv2 -ClassName Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory -ErrorAction Stop)
} catch {
  $counterWarnings.Add('GPU Adapter Memory counters are unavailable.')
}

$nameByLuid = @{}
try {
  if (Get-Command Get-PnpDevice -ErrorAction SilentlyContinue) {
    foreach ($device in (Get-PnpDevice -Class Display -PresentOnly -ErrorAction Stop)) {
      try {
        $prop = Get-PnpDeviceProperty -InstanceId $device.InstanceId -KeyName '{60B193CB-5276-4D0F-96FC-F173ABAD3EC6} 2' -ErrorAction Stop
        if ($prop -and $null -ne $prop.Data) {
          $raw = [uint64]$prop.Data
          $high = [uint32](($raw -shr 32) -band 4294967295)
          $low = [uint32]($raw -band 4294967295)
          $luid = ('0x{0:x8}_0x{1:x8}' -f $high, $low)
          $nameByLuid[$luid.ToLowerInvariant()] = [string]$device.FriendlyName
        }
      } catch {}
    }
  }
} catch {
  $counterWarnings.Add('GPU adapter names could not be correlated with PnP devices.')
}

$engineSums = @{}
$memoryByAdapter = @{}
$adapterPhysical = @{}
foreach ($row in $engineRows) {
  $instance = [string]$row.Name
  $match = [regex]::Match($instance, 'luid_(0x[0-9a-f]+_0x[0-9a-f]+)_phys_(\d+)_eng_(\d+)', 'IgnoreCase')
  if (!$match.Success) { continue }
  $luid = $match.Groups[1].Value.ToLowerInvariant()
  $phys = $match.Groups[2].Value
  $engine = $match.Groups[3].Value
  $adapterKey = "$luid|$phys"
  $engineKey = "$adapterKey|$engine"
  $rawUtilization = $row.PSObject.Properties['UtilizationPercentage']
  if (!$rawUtilization -or $null -eq $rawUtilization.Value) { continue }
  try { $value = [double]$rawUtilization.Value } catch { continue }
  if (!$engineSums.ContainsKey($engineKey)) { $engineSums[$engineKey] = 0.0 }
  $engineSums[$engineKey] += $value
  $adapterPhysical[$adapterKey] = @{ luid = $luid; phys = $phys }
}
foreach ($row in $memoryRows) {
  $instance = [string]$row.Name
  $match = [regex]::Match($instance, 'luid_(0x[0-9a-f]+_0x[0-9a-f]+)_phys_(\d+)', 'IgnoreCase')
  if (!$match.Success) { continue }
  $luid = $match.Groups[1].Value.ToLowerInvariant()
  $phys = $match.Groups[2].Value
  $adapterKey = "$luid|$phys"
  $usageProperty = $row.PSObject.Properties['DedicatedUsage']
  if (!$usageProperty -or $null -eq $usageProperty.Value) { continue }
  try { $bytes = [double]$usageProperty.Value } catch { continue }
  if (!$memoryByAdapter.ContainsKey($adapterKey)) { $memoryByAdapter[$adapterKey] = 0.0 }
  $memoryByAdapter[$adapterKey] += $bytes
  $adapterPhysical[$adapterKey] = @{ luid = $luid; phys = $phys }
}

$allKeys = @($adapterPhysical.Keys | Sort-Object -Unique)
$gpus = @()
foreach ($key in $allKeys) {
  $parts = $key.Split('|')
  $luid = $parts[0]
  $phys = $parts[1]
  $maxEngine = $null
  foreach ($engineKey in $engineSums.Keys) {
    if ($engineKey.StartsWith("$key|")) {
      if ($null -eq $maxEngine -or $engineSums[$engineKey] -gt $maxEngine) { $maxEngine = [double]$engineSums[$engineKey] }
    }
  }
  $used = $null
  if ($memoryByAdapter.ContainsKey($key)) { $used = [int64][math]::Round($memoryByAdapter[$key] / 1MB) }
  $name = $nameByLuid[$luid]
  if (!$name) { $name = "GPU adapter $phys" }
  $gpus += [pscustomobject]@{
    name = [string]$name
    gpuPercent = if ($null -ne $maxEngine) { [math]::Min(100, [math]::Max(0, $maxEngine)) } else { $null }
    vramUsedMb = $used
    vramTotalMb = $null
    source = 'Windows GPU Performance Counters'
    detail = 'GPU utilization is the busiest engine; total dedicated VRAM capacity is not exposed by this counter query.'
  }
}

[pscustomobject]@{
  gpus = @($gpus)
  warnings = @($counterWarnings.ToArray())
} | ConvertTo-Json -Compress -Depth 5
"""


def _normalize_windows_gpu_payload(payload: Any) -> dict[str, Any] | None:
    """Normalize a Windows counter payload without inventing missing metrics."""
    rows = payload.get("gpus", []) if isinstance(payload, dict) else []
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list) or not rows:
        return None
    devices: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "GPU adapter")
        util = _parse_metric_number(row.get("gpuPercent"))
        used = _parse_metric_number(row.get("vramUsedMb"))
        total = _parse_metric_number(row.get("vramTotalMb"))
        devices.append({
            "name": name,
            "gpuPercent": max(0.0, min(100.0, util)) if util is not None else None,
            "vramUsedMb": used,
            "vramTotalMb": total,
            "gpuTemperatureC": _parse_metric_number(row.get("gpuTemperatureC")),
            "source": str(row.get("source") or "Windows GPU Performance Counters"),
            "detail": str(row.get("detail") or ""),
        })
    if not devices:
        return None
    selected = max(devices, key=lambda item: item["gpuPercent"] if item["gpuPercent"] is not None else -1)
    has_util = any(item["gpuPercent"] is not None for item in devices)
    return {
        "gpuAvailable": has_util,
        "gpuName": selected["name"],
        "gpuPercent": selected["gpuPercent"],
        "vramUsedMb": selected["vramUsedMb"],
        "vramTotalMb": selected["vramTotalMb"],
        "gpuTemperatureC": selected.get("gpuTemperatureC"),
        "gpuSource": selected["source"],
        "gpuMessage": selected["detail"] or "Показатели получены из счётчиков Windows GPU.",
        "gpuMessageCode": "windows_counters",
        "gpuDevices": devices,
    }


def _read_windows_gpu_metrics() -> dict[str, Any] | None:
    """Read Windows GPU Engine and Adapter Memory counters, if available."""
    if os.name != "nt":
        return None
    kwargs: dict[str, Any] = {
        "capture_output": True,
        "stdin": subprocess.DEVNULL,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        # CIM performance providers can be slow on the first read or while
        # Windows is refreshing display-device inventory. Keep the probe
        # bounded, but do not turn a short WMI contention window into a false
        # permanent loss of telemetry.
        "timeout": 8.0,
        "check": False,
    }
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _windows_gpu_counter_script()],
            **kwargs,
        )
        output = result.stdout.lstrip("\ufeff").strip()
        if not output:
            return None
        try:
            payload = json.loads(output)
        except json.JSONDecodeError:
            # PowerShell hosts or CIM providers can emit a harmless diagnostic
            # line before the final compressed JSON object. Accept only a
            # complete JSON line/object, never scrape numeric values from text.
            payload = None
            for line in reversed(output.splitlines()):
                candidate = line.strip()
                if not candidate.startswith("{"):
                    continue
                try:
                    decoded = json.loads(candidate)
                except json.JSONDecodeError:
                    continue
                if isinstance(decoded, dict) and "gpus" in decoded:
                    payload = decoded
                    break
        if not isinstance(payload, dict):
            return None
        return _normalize_windows_gpu_payload(payload)
    except (OSError, subprocess.TimeoutExpired, TypeError, ValueError):
        return None


def _read_gpu_metrics() -> dict[str, Any]:
    """Return real GPU metrics from vendor interfaces or Windows counters.

    A missing metric remains null. ASKOZERO does not infer or fabricate GPU
    utilization, VRAM capacity, or usage when the driver does not expose it.
    """
    nvidia = shutil.which("nvidia-smi")
    if nvidia:
        try:
            result = subprocess.run(
                [nvidia, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, errors="replace", timeout=2.0, check=False,
            )
            if result.returncode == 0 and result.stdout.strip():
                devices = []
                for line in result.stdout.splitlines():
                    fields = [part.strip() for part in line.split(",")]
                    if len(fields) < 4:
                        continue
                    util, used, total = (_parse_metric_number(v) for v in fields[1:4])
                    temperature = _parse_metric_number(fields[4]) if len(fields) > 4 else None
                    devices.append({"name": fields[0], "gpuPercent": util, "vramUsedMb": used,
                                    "vramTotalMb": total, "gpuTemperatureC": temperature,
                                    "source": "nvidia-smi", "detail": ""})
                if devices:
                    first = devices[0]
                    return {"gpuAvailable": first["gpuPercent"] is not None, "gpuName": first["name"],
                            "gpuPercent": first["gpuPercent"], "vramUsedMb": first["vramUsedMb"],
                            "vramTotalMb": first["vramTotalMb"], "gpuTemperatureC": first.get("gpuTemperatureC"), "gpuSource": "nvidia-smi",
                            "gpuMessage": "Показатели получены от NVIDIA Management Interface.", "gpuMessageCode": "nvidia_smi",
                            "gpuDevices": devices}
        except (OSError, subprocess.TimeoutExpired):
            pass

    rocm = shutil.which("rocm-smi")
    if rocm:
        try:
            result = subprocess.run(
                [rocm, "--showuse", "--showmeminfo", "vram", "--json"],
                capture_output=True, text=True, errors="replace", timeout=2.5, check=False,
            )
            if result.returncode == 0 and result.stdout.strip():
                payload = json.loads(result.stdout)
                values: dict[str, float] = {}
                for key, raw in _flatten_mapping(payload):
                    normalized = re.sub(r"[^a-z]", "", key.lower())
                    number = _parse_metric_number(raw)
                    if number is None:
                        continue
                    if "gpuuse" in normalized or "gpuutilization" in normalized:
                        values.setdefault("gpu", number)
                    elif "vramusedmemory" in normalized or normalized.endswith("vramused"):
                        values.setdefault("used", number)
                    elif "vramtotalmemory" in normalized or normalized.endswith("vramtotal"):
                        values.setdefault("total", number)
                if all(key in values for key in ("gpu", "used", "total")):
                    used_mb = values["used"] / (1024 * 1024)
                    total_mb = values["total"] / (1024 * 1024)
                    device = {"name": "AMD GPU", "gpuPercent": values["gpu"], "vramUsedMb": used_mb,
                              "vramTotalMb": total_mb, "source": "rocm-smi", "detail": ""}
                    return {"gpuAvailable": True, "gpuName": "AMD GPU", "gpuPercent": values["gpu"],
                            "vramUsedMb": used_mb, "vramTotalMb": total_mb, "gpuSource": "rocm-smi",
                            "gpuMessage": "Показатели получены от ROCm SMI.", "gpuMessageCode": "rocm_smi", "gpuDevices": [device]}
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
            pass

    windows = _read_windows_gpu_metrics()
    if windows is not None:
        return windows

    return {"gpuAvailable": False, "gpuName": None, "gpuPercent": None,
            "vramUsedMb": None, "vramTotalMb": None, "gpuSource": None,
            "gpuMessage": "GPU/VRAM не удалось прочитать: драйвер или система не предоставляют совместимые метрики.",
            "gpuMessageCode": "unavailable",
            "gpuDevices": []}



def _load_launch_config_evaluator():
    """Resolve the evaluator from source, Tauri resources, or PyInstaller bundle."""
    try:
        module = importlib.import_module("launch_config_evaluator")
        return module.evaluate_launch_config
    except ModuleNotFoundError as exc:
        if exc.name != "launch_config_evaluator":
            raise

    candidates = [
        Path(__file__).resolve().parent / "launch_config_evaluator.py",
        Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)) / "launch_config_evaluator.py",
        Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)) / "python" / "launch_config_evaluator.py",
    ]
    for candidate in candidates:
        if not candidate.is_file():
            continue
        spec = importlib.util.spec_from_file_location("launch_config_evaluator", candidate)
        if spec is None or spec.loader is None:
            continue
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module.evaluate_launch_config
    raise ModuleNotFoundError(
        "Не найден launch_config_evaluator.py ни рядом с worker, ни в ресурсах приложения. "
        "Переустановите ASKOZERO из полного release-пакета."
    )


def _build_launch_telemetry(hardware: dict[str, Any] | None = None) -> dict[str, Any]:
    """Combine measured telemetry with explicitly labelled Windows inventory data."""
    telemetry: dict[str, Any] = {}
    hardware = hardware if isinstance(hardware, dict) else {}

    def positive_int(value: Any) -> int | None:
        try:
            parsed = int(value)
            return parsed if parsed > 0 else None
        except (TypeError, ValueError, OverflowError):
            return None

    ram_available_mb = positive_int(hardware.get("ramAvailableMb"))
    ram_total_mb = positive_int(hardware.get("ramTotalMb"))
    if ram_available_mb:
        telemetry["ramAvailableBytes"] = ram_available_mb * 1024**2
    if ram_total_mb:
        telemetry["ramTotalBytes"] = ram_total_mb * 1024**2

    cpu_name = str(hardware.get("cpuName") or "").strip()
    cpu_architecture = str(hardware.get("cpuArchitecture") or "").strip()
    if cpu_name:
        telemetry["cpuName"] = cpu_name
    if cpu_architecture:
        telemetry["cpuArchitecture"] = cpu_architecture

    physical_cores = positive_int(hardware.get("physicalCores"))
    logical_cores = positive_int(hardware.get("logicalCores"))
    if physical_cores:
        telemetry["cpuPhysicalCores"] = physical_cores
    if logical_cores:
        telemetry["cpuLogicalCores"] = logical_cores

    raw_gpus = hardware.get("gpus", [])
    if isinstance(raw_gpus, dict):
        raw_gpus = [raw_gpus]
    gpu_devices: list[dict[str, Any]] = []
    if isinstance(raw_gpus, list):
        for gpu in raw_gpus:
            if not isinstance(gpu, dict):
                continue
            name = str(gpu.get("name") or "").strip()
            if not name:
                continue
            reported_mb = positive_int(gpu.get("reportedAdapterRamMb"))
            # Win32_VideoController.AdapterRAM is a 32-bit property on many
            # Windows versions. Values at its ~4 GiB ceiling are not a safe
            # capacity for modern 8/12/16 GiB adapters.
            truncated = bool(reported_mb is not None and reported_mb >= 4095)
            gpu_devices.append({
                "name": name,
                "driverVersion": str(gpu.get("driverVersion") or "") or None,
                "reportedVramTotalMb": reported_mb,
                "reportedVramMayBeTruncated": truncated,
                "memorySource": "Windows CIM / Win32_VideoController.AdapterRAM",
            })

    if gpu_devices:
        telemetry["gpuDevices"] = gpu_devices
        telemetry["gpuName"] = gpu_devices[0]["name"] if len(gpu_devices) == 1 else ", ".join(item["name"] for item in gpu_devices)
        reported_values = [item["reportedVramTotalMb"] for item in gpu_devices if item["reportedVramTotalMb"]]
        if len(gpu_devices) == 1 and reported_values:
            reported_mb = reported_values[0]
            telemetry["reportedVramTotalBytes"] = reported_mb * 1024**2
            telemetry["reportedVramMayBeTruncated"] = gpu_devices[0]["reportedVramMayBeTruncated"]
            if gpu_devices[0]["reportedVramMayBeTruncated"]:
                telemetry["gpuMemoryNote"] = (
                    "Windows CIM сообщил около 4 ГБ — это может быть предел 32-битного поля AdapterRAM, "
                    "а не реальный объём видеопамяти. ASKOZERO не использует это значение для выбора GPU."
                )
            else:
                telemetry["gpuMemoryNote"] = (
                    "Объём памяти получен из Windows CIM. Это справочное значение; свободная VRAM "
                    "и совместимость вычислительного backend проверяются отдельно."
                )
        elif len(gpu_devices) > 1:
            telemetry["gpuMemoryNote"] = (
                "Обнаружено несколько GPU. Их видеопамять не суммируется: доступная память зависит "
                "от того, какой адаптер поддерживает выбранный движок."
            )
        elif not reported_values:
            telemetry["gpuMemoryNote"] = "Windows обнаружила GPU, но не сообщила достоверный объём его памяти."

    return telemetry


def handle_evaluate_launch_config(args: argparse.Namespace) -> int:
    """Independent evaluator using local model metadata and best-effort telemetry."""
    try:
        evaluate_launch_config = _load_launch_config_evaluator()
        config = {
            "contextLength": args.context_length, "threads": args.threads,
            "threadsBatch": args.threads_batch, "batchSize": args.batch_size,
            "ubatchSize": args.ubatch_size, "engine": args.engine,
            "flashAttention": args.flash_attention, "fitMode": args.fit_mode,
            "loadMode": args.load_mode, "kvCacheTypeK": args.kv_cache_type_k,
            "kvCacheTypeV": args.kv_cache_type_v, "gpuLayers": args.gpu_layers,
            "computeDevice": args.compute_device, "kvOffload": args.kv_offload,
            "cpuMoe": args.cpu_moe, "cpuMoeLayers": args.cpu_moe_layers,
            "moeCacheMiB": args.moe_cache_mib,
        }
        try:
            hardware = json.loads(args.hardware_json) if args.hardware_json else {}
        except (json.JSONDecodeError, TypeError):
            hardware = {}
        telemetry = _build_launch_telemetry(hardware)

        try:
            gpu = _read_gpu_metrics()
            gpu_devices = gpu.get("gpuDevices") if isinstance(gpu, dict) else None
            if isinstance(gpu_devices, list) and gpu_devices:
                telemetry["gpuMetricsDevices"] = gpu_devices
                if not telemetry.get("gpuName") and gpu.get("gpuName"):
                    telemetry["gpuName"] = gpu["gpuName"]
            total_mb = gpu.get("vramTotalMb") if isinstance(gpu, dict) else None
            used_mb = gpu.get("vramUsedMb") if isinstance(gpu, dict) else None
            if total_mb is not None:
                telemetry["vramTotalBytes"] = int(float(total_mb) * 1024**2)
            elif telemetry.get("reportedVramTotalBytes") and not telemetry.get("reportedVramMayBeTruncated") and len(telemetry.get("gpuDevices", [])) == 1:
                # Use the Windows inventory total only for one adapter and only
                # below the known 32-bit AdapterRAM ceiling; never assume zero use.
                telemetry["vramTotalBytes"] = int(telemetry["reportedVramTotalBytes"])
            if used_mb is not None:
                telemetry["vramUsedBytes"] = int(float(used_mb) * 1024**2)
            if telemetry.get("vramTotalBytes") is not None and telemetry.get("vramUsedBytes") is not None:
                telemetry["vramAvailableBytes"] = max(0, int(telemetry["vramTotalBytes"] - telemetry["vramUsedBytes"]))
            if gpu.get("gpuMessage") and not telemetry.get("gpuMemoryNote"):
                telemetry["gpuMemoryNote"] = str(gpu["gpuMessage"])
        except Exception:
            pass

        try:
            import psutil
            memory = psutil.virtual_memory()
            telemetry["ramAvailableBytes"] = int(memory.available)
            telemetry["ramTotalBytes"] = int(memory.total)
            telemetry["cpuLoadPercent"] = float(psutil.cpu_percent(interval=0.15))
            telemetry["cpuLogicalCores"] = int(psutil.cpu_count(logical=True) or telemetry.get("cpuLogicalCores") or os.cpu_count() or 0)
            physical = psutil.cpu_count(logical=False)
            if physical:
                telemetry["cpuPhysicalCores"] = int(physical)
            try:
                frequency = psutil.cpu_freq()
                if frequency and frequency.current:
                    telemetry["cpuFrequencyGhz"] = float(frequency.current) / 1000.0
            except Exception:
                pass
        except Exception:
            pass

        result = evaluate_launch_config(args.model_path, config, telemetry)
        emit("launch_config_evaluation", **result)
        return 0
    except Exception as exc:
        emit("error", message=f"Не удалось оценить конфигурацию запуска: {exc}", evaluator="ASKOZERO Launch Config Evaluator")
        return 2

MAX_TRAINING_PIPELINE_SOURCE_BYTES = 16 * 1024 * 1024


def read_training_pipeline_source(path: Path) -> str:
    """Read a user-selected training script without an unbounded allocation."""
    with path.open("rb") as source_file:
        payload = source_file.read(MAX_TRAINING_PIPELINE_SOURCE_BYTES + 1)
    if len(payload) > MAX_TRAINING_PIPELINE_SOURCE_BYTES:
        raise ValueError("Размер скрипта обучения превышает безопасный лимит 16 МиБ.")
    return payload.decode("utf-8", errors="replace")


def handle_inspect(args: argparse.Namespace) -> int:
    pipeline_value = str(getattr(args, "pipeline", "") or "").strip()
    if pipeline_value:
        pipeline_path = Path(pipeline_value).expanduser()
        if pipeline_path.suffix.lower() not in {".py", ".pyw"}:
            emit("error", message="Укажите скрипт обучения с расширением .py или .pyw.", errorCode="invalid_input")
            return 2
        if not pipeline_path.is_file():
            emit("error", message=f"Файл скрипта обучения не найден: {pipeline_path}", errorCode="not_found")
            return 2
        try:
            read_training_pipeline_source(pipeline_path)
        except ValueError as exc:
            emit("error", message=str(exc), errorCode="resource_exhausted")
            return 2
        except OSError as exc:
            emit("error", message=f"Не удалось прочитать скрипт обучения: {exc}", errorCode="read_failed")
            return 2
    try:
        from training_runtime import TrainingEngineRegistry
        capabilities = TrainingEngineRegistry.inspect_selected(
            pipeline_value, str(getattr(args, "training_python", "") or ""),
            str(getattr(args, "base_model", "") or ""),
            str(getattr(args, "dataset_path", "") or ""),
            str(getattr(args, "workspace", "") or "") or None,
        )
        emit("capabilities", **capabilities)
        return 0
    except FileNotFoundError as exc:
        emit("error", message=f"Файл скрипта обучения не найден: {exc}", errorCode="not_found", traceback=traceback.format_exc(limit=4))
        return 2
    except ValueError as exc:
        message = str(exc)
        code = "resource_exhausted" if "лимит" in message.casefold() or "limit" in message.casefold() else "invalid_input"
        emit("error", message=f"Ошибка проверки тренировочного движка: {message}", errorCode=code, traceback=traceback.format_exc(limit=4))
        return 2
    except OSError as exc:
        emit("error", message=f"Не удалось прочитать данные тренировочного движка: {exc}", errorCode="read_failed", traceback=traceback.format_exc(limit=4))
        return 2
    except Exception as exc:
        emit("error", message=f"Ошибка проверки тренировочного движка: {exc}", traceback=traceback.format_exc(limit=4))
        return 2


def handle_extract(args: argparse.Namespace) -> int:
    path = Path(args.path).expanduser().resolve()
    if not path.is_file():
        emit("error", message=f"Файл не найден: {path}")
        return 2
    max_source_bytes = 32 * 1024 * 1024
    max_output_bytes = 8 * 1024 * 1024
    try:
        source_size = path.stat().st_size
    except OSError as exc:
        emit("error", message=f"Не удалось проверить размер документа: {exc}")
        return 2
    if source_size > max_source_bytes:
        emit("error", message="Размер документа превышает безопасный лимит 32 МиБ.")
        return 2
    suffix = path.suffix.lower()
    try:
        if suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            if len(reader.pages) > 1000:
                emit("error", message="В документе более 1000 страниц; извлечение остановлено для защиты памяти.")
                return 2
            parts = []
            total_bytes = 0
            for page in reader.pages:
                part = page.extract_text() or ""
                total_bytes += len(part.encode("utf-8", errors="replace"))
                if total_bytes > max_output_bytes:
                    emit("error", message="Извлечённый текст PDF превышает безопасный лимит 8 МиБ.")
                    return 2
                parts.append(part)
            content = "\n".join(parts)
        elif suffix == ".docx":
            # DOCX is a ZIP container. Reject abnormal expansion before python-docx
            # opens it so a tiny zip bomb cannot inflate into unbounded memory.
            import zipfile
            with zipfile.ZipFile(path) as archive:
                infos = archive.infolist()
                if len(infos) > 5000 or sum(info.file_size for info in infos) > 128 * 1024 * 1024:
                    emit("error", message="Структура DOCX превышает безопасные ограничения архива.")
                    return 2
            from docx import Document
            doc = Document(str(path))
            parts = []
            total_bytes = 0
            def append_part(value: str) -> bool:
                nonlocal total_bytes
                total_bytes += len(value.encode("utf-8", errors="replace"))
                if total_bytes > max_output_bytes:
                    return False
                parts.append(value)
                return True
            for paragraph in doc.paragraphs:
                if not append_part(paragraph.text or ""):
                    emit("error", message="Извлечённый текст DOCX превышает безопасный лимит 8 МиБ.")
                    return 2
            for table in doc.tables:
                for row in table.rows:
                    if not append_part(" | ".join((cell.text or "").strip() for cell in row.cells)):
                        emit("error", message="Извлечённый текст DOCX превышает безопасный лимит 8 МиБ.")
                        return 2
            content = "\n".join(parts)
        else:
            # Read at most one byte beyond the cap; do not allocate an unbounded
            # string if a file changes after the initial metadata check.
            with path.open("rb") as source:
                raw = source.read(max_output_bytes + 1)
            if len(raw) > max_output_bytes:
                emit("error", message="Текстовый документ превышает безопасный лимит 8 МиБ.")
                return 2
            content = raw.decode("utf-8", errors="replace")
        emit("text", path=str(path), content=content, truncated=False)
        return 0
    except ImportError as exc:
        emit("error", message=f"Не установлена библиотека для извлечения текста: {exc}")
        return 3
    except Exception as exc:
        emit("error", message=f"Не удалось извлечь текст из {path.name}: {exc}")
        return 2


def _generation_failure_detail(message: Any, state: Any) -> str:
    def clean(value: Any) -> str:
        if value is None or value == () or value == []:
            return ""
        return str(value).strip()
    message_text = clean(message)
    state_text = clean(state)
    combined = f"{message_text}\n{state_text}".lower()
    is_gpu_oom = (
        any(token in combined for token in (
            "erroroutofdevicememory", "outofdevicememory", "out of device memory",
            "cuda out of memory", "hip out of memory", "out of video memory",
            "directml out of memory", "cl_out_of_resources",
        ))
        or any(marker in combined for marker in ("ggml_vulkan", "ggml_cuda", "ggml_hip", "ggml_sycl")) and "failed to allocate" in combined
    )
    if is_gpu_oom:
        match = re.search(r"allocation of size\s+(\d+)", combined)
        allocation_note = f" Не удалось выделить около {int(match.group(1)) / (1024 * 1024):.1f} МиБ." if match else ""
        return ("Недостаточно доступной видеопамяти даже после автоматической попытки уменьшить внутреннее разрешение и включить поддерживаемый CPU-offload."
                + allocation_note + " Выбери меньшее выходное разрешение, более лёгкую/квантованную модель или освободи видеопамять. "
                "Подробный вывод движка сохранён в журнале.")
    waiting = ("ожидание", "waiting", "pending", "queued")
    if message_text and not message_text.lower().startswith(waiting):
        return message_text
    if state_text and not state_text.lower().startswith(waiting):
        return state_text
    state_label = state_text or message_text or "неизвестно"
    return (f"Движок не создал изображение и не вернул причину ошибки (состояние: {state_label}). "
            "Проверьте журнал stderr движка, путь к модели, выбранный backend и параметры запуска.")


def _image_batch_progress(completed_before_current: int, current_image_percent: Any, requested_total: int) -> float:
    """Return a bounded overall percentage for a sequential image batch."""
    total = max(1, int(requested_total))
    completed = max(0, min(total, int(completed_before_current)))
    try:
        raw_fraction = float(current_image_percent or 0.0) / 100.0
        frame_fraction = max(0.0, min(1.0, raw_fraction)) if math.isfinite(raw_fraction) else 0.0
    except (TypeError, ValueError, OverflowError):
        frame_fraction = 0.0
    overall = ((completed + frame_fraction) / total) * 100.0
    return max(0.0, min(100.0, overall))


def handle_generate(args: argparse.Namespace) -> int:
    try:
        from image_runtime import LocalImageEngine
        from compute_backends import normalize_backend_id

        base_dir = Path(args.workspace).expanduser().resolve()
        output_dir = Path(args.output_dir).expanduser().resolve() if args.output_dir else base_dir / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        engine = LocalImageEngine(base_dir)
        engine.configure(
            engine_path=args.engine_path,
            model_path=args.model_path,
            clip_path=args.clip_path,
            text_encoder_path=args.text_encoder_path,
            vae_path=args.vae_path,
            # Auto delegates to the selected engine. Explicit choices are only
            # passed when that exact binary advertises or uniquely identifies them.
            compute_backend=normalize_backend_id(args.compute_backend),
            steps=args.steps,
            cfg_scale=args.cfg_scale,
            negative_prompt=args.negative_prompt,
            vae_tiling=not args.no_vae_tiling,
            clip_on_cpu=not args.no_clip_cpu,
            vae_on_cpu=not args.no_vae_cpu,
            flash_attn=args.flash_attn,
            cpu_threads=args.cpu_threads,
            vram_budget_gib=args.vram_budget_gb,
            vram_reserve_gib=args.vram_reserve_gb,
            ram_limit_gib=args.ram_limit_gb,
        )
        mode = args.mode.lower()
        if mode not in {"generate", "edit", "reference"}:
            raise ValueError("Неизвестный режим генерации")
        source = Path(args.source_image).expanduser().resolve() if args.source_image else None
        if mode in {"edit", "reference"} and (source is None or not source.is_file()):
            raise ValueError("Для выбранного режима нужно существующее исходное изображение")
        if mode == "generate":
            source = None
        count = max(1, int(args.count))
        width = max(1, int(args.width))
        height = max(1, int(args.height))
        strength = max(0.05, min(0.99, float(args.strength)))
        success_count = 0
        for index in range(count):
            out = output_dir / f"az_{args.task_id}_{index + 1:02d}.png"
            seed = args.seed if args.seed > 0 else random.randint(100_000, 999_999_999)
            emit("progress", progress=_image_batch_progress(index, 0.0, count), completed=index, created=success_count, total=count, messageKey="preparingFrame", messageValueA=index + 1, messageValueB=count)
            try:
                path, message, is_ai, used_seed, state = engine.generate(
                    prompt=args.prompt,
                    output_path=out,
                    style_ru=args.style,
                    width=width,
                    height=height,
                    fixed_seed=seed,
                    init_image_path=source,
                    strength=strength,
                    is_edit_mode=(mode == "edit"),
                    log_cb=lambda line: emit("log", level="info", message=str(line)),
                    progress_cb=lambda pct, stage: emit("progress", progress=_image_batch_progress(index, pct, count), completed=index, created=success_count, total=count, messageKey="generatingFrame", messageValueA=index + 1, messageValueB=count),
                    event_cb=lambda key, value_a, value_b: emit(
                        "log", level=("warning" if key == "imageVramFallback" else "info"),
                        messageKey=key, messageValueA=int(value_a), messageValueB=int(value_b),
                    ),
                )
                if is_ai and Path(path).is_file() and Path(path).stat().st_size > 2048:
                    success_count += 1
                    emit("image", path=str(Path(path).resolve()), frame=index + 1, total=count, seed=used_seed, mode=mode)
                else:
                    # Remove a placeholder/partial output left by a legacy adapter.
                    # Only this task's expected output filename is touched.
                    try:
                        if out.is_file():
                            out.unlink()
                    except OSError as cleanup_error:
                        emit("log", level="warning", messageKey="diagnosticFileCleanupFailed", diagnostic=f"{out.name}: {cleanup_error}")
                    detail = _generation_failure_detail(message, state)
                    emit("frame_error", frame=index + 1, total=count, message=detail, diagnostic=str(state or "unknown"))
                if is_ai:
                    emit("log", level="info", messageKey="frameCreated", messageValueA=index + 1, messageValueB=count)
                else:
                    emit("log", level="error", message=detail, diagnostic=f"frame {index + 1}/{count}")
            except Exception as exc:
                emit("frame_error", frame=index + 1, total=count, message=str(exc))
            # A frame attempt is complete whether it succeeded or failed.
            # This event is monotonic and bounded; the UI's image count tracks
            # successful outputs separately from attempted-work percentage.
            emit("progress", progress=_image_batch_progress(index + 1, 0.0, count), completed=index + 1, created=success_count, total=count,
                 messageKey="generatingFrame", messageValueA=index + 1, messageValueB=count)
        if 0 < success_count < count:
            emit("log", level="warning", messageKey="partialFrameBatch", messageValueA=success_count, messageValueB=count)
        elif success_count == 0:
            emit("log", level="warning", messageKey="noFramesCreated", messageValueA=count)
        emit("result", success=(success_count == count), created=success_count, requested=count,
             exit_code=(0 if success_count == count else 4), output_dir=str(output_dir))
        return 0 if success_count == count else 4
    except Exception as exc:
        emit("error", message=f"Ошибка генерации: {exc}", traceback=traceback.format_exc(limit=4))
        return 2



VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".mkv", ".gif"}


def _replace_workflow_tokens(node: Any, values: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        return {key: _replace_workflow_tokens(value, values) for key, value in node.items()}
    if isinstance(node, list):
        return [_replace_workflow_tokens(value, values) for value in node]
    if isinstance(node, str):
        if node in values:
            return values[node]
        result = node
        for token, value in values.items():
            result = result.replace(token, str(value))
        return result
    return node


def _comfy_headers(api_key_env: str) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    env_name = (api_key_env or "").strip()
    if env_name:
        secret = os.environ.get(env_name, "").strip()
        if not secret:
            raise RuntimeError(f"Не задана переменная среды с API-ключом workflow server: {env_name}")
        headers["Authorization"] = f"Bearer {secret}"
    return headers


def _collect_video_outputs(value: Any) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    if isinstance(value, dict):
        filename = value.get("filename")
        if isinstance(filename, str) and Path(filename).suffix.lower() in VIDEO_EXTENSIONS:
            found.append({
                "filename": filename,
                "subfolder": str(value.get("subfolder") or ""),
                "type": str(value.get("type") or "output"),
            })
        for child in value.values():
            found.extend(_collect_video_outputs(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(_collect_video_outputs(child))
    # workflow server can expose the same file through more than one output node.
    unique: dict[tuple[str, str, str], dict[str, str]] = {}
    for item in found:
        unique[(item["filename"], item["subfolder"], item["type"])] = item
    return list(unique.values())


def handle_video(args: argparse.Namespace) -> int:
    try:
        import requests

        mode = args.mode.lower()
        if mode not in {"generate", "edit", "reference"}:
            raise ValueError("Неизвестный режим генерации видео")
        workflow_path = Path(args.workflow).expanduser().resolve()
        if not workflow_path.is_file():
            raise FileNotFoundError(f"Не найден workflow server API workflow: {workflow_path}")
        source = Path(args.source_image).expanduser().resolve() if args.source_image else None
        source_video = Path(args.source_video).expanduser().resolve() if args.source_video else None
        if mode in {"edit", "reference"} and source is None and source_video is None:
            raise ValueError("Для редактирования и референса нужен исходный файл изображения или видео")
        if source is not None and not source.is_file():
            raise FileNotFoundError(f"Не найдено исходное изображение: {source}")
        if source_video is not None:
            if not source_video.is_file():
                raise FileNotFoundError(f"Не найден исходный видеофайл: {source_video}")
            if source is not None:
                raise ValueError("Выберите только один исходник: изображение или видео")

        base_url = args.base_url.strip().rstrip("/")
        if not base_url.startswith(("http://", "https://")):
            raise ValueError("URL workflow server должен начинаться с http:// или https://")
        headers = _comfy_headers(args.api_key_env)
        output_dir = Path(args.output_dir).expanduser().resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        if not isinstance(workflow, dict):
            raise ValueError("Workflow должен быть JSON-объектом workflow server API Format")

        source_filename = ""
        source_video_filename = ""
        upload_source = source or source_video
        if upload_source is not None:
            is_video_source = source_video is not None
            media_label = "видеофайла" if is_video_source else "изображения"
            emit("stage", messageKey="uploadingVideo" if is_video_source else "uploadingImage")
            try:
                from requests_toolbelt.multipart.encoder import MultipartEncoder
            except ImportError as exc:
                raise RuntimeError("Для потоковой загрузки больших исходников установите requests-toolbelt: pip install requests-toolbelt") from exc
            # workflow server/custom video nodes differ in the input field they expect.
            # The upload endpoint is intentionally tried once; the workflow must
            # reference the returned filename via its matching ASKOZERO token.
            mime = "video/mp4" if is_video_source and upload_source.suffix.lower() == ".mp4" else "application/octet-stream"
            with upload_source.open("rb") as stream:
                multipart = MultipartEncoder(fields=[
                    ("type", "input"),
                    ("overwrite", "true"),
                    ("image", (upload_source.name, stream, mime)),
                ])
                upload = requests.post(
                    f"{base_url}/upload/image",
                    headers={**headers, "Content-Type": multipart.content_type},
                    data=multipart,
                    timeout=(10, 1800),
                )
            upload.raise_for_status()
            uploaded = upload.json()
            uploaded_filename = str(uploaded.get("name") or upload_source.name)
            subfolder = str(uploaded.get("subfolder") or "")
            if subfolder:
                uploaded_filename = f"{subfolder}/{uploaded_filename}"
            if is_video_source:
                source_video_filename = uploaded_filename
            else:
                source_filename = uploaded_filename

        task_seed = args.seed if args.seed > 0 else random.randint(1, 2_147_483_647)
        values: dict[str, Any] = {
            "{{ASKOZERO_PROMPT}}": args.prompt,
            "{{ASKOZERO_NEGATIVE_PROMPT}}": args.negative_prompt,
            "{{ASKOZERO_WIDTH}}": max(1, int(args.width)),
            "{{ASKOZERO_HEIGHT}}": max(1, int(args.height)),
            "{{ASKOZERO_FRAMES}}": max(1, int(args.frames)),
            "{{ASKOZERO_FPS}}": max(1, int(args.fps)),
            "{{ASKOZERO_STEPS}}": max(1, int(args.steps)),
            "{{ASKOZERO_SEED}}": int(task_seed),
            "{{ASKOZERO_IMAGE_FILENAME}}": source_filename,
            "{{ASKOZERO_VIDEO_FILENAME}}": source_video_filename,
            "{{ASKOZERO_MODE}}": mode,
        }
        workflow = _replace_workflow_tokens(workflow, values)
        emit("stage", messageKey="submittingVideoWorkflow")
        response = requests.post(
            f"{base_url}/prompt",
            headers={**headers, "Content-Type": "application/json"},
            json={"prompt": workflow, "client_id": args.task_id},
            timeout=(10, 120),
        )
        response.raise_for_status()
        prompt_id = str(response.json().get("prompt_id") or "")
        if not prompt_id:
            raise RuntimeError(f"workflow server не вернул prompt_id: {response.text[:1000]}")
        emit("stage", messageKey="videoWorkflowRunning")
        emit("log", level="info", messageKey="videoTaskQueued")

        session = requests.Session()
        session.headers.update(headers)
        downloaded: list[Path] = []
        while True:
            history_response = session.get(f"{base_url}/history/{prompt_id}", timeout=(10, 60))
            history_response.raise_for_status()
            history_payload = history_response.json()
            job = history_payload.get(prompt_id) if isinstance(history_payload, dict) else None
            if job:
                status_info = job.get("status") or {}
                status_text = str(status_info.get("status_str") or "").lower()
                if status_text == "error":
                    raise RuntimeError(f"workflow server завершил workflow с ошибкой: {json.dumps(status_info, ensure_ascii=False)[:4000]}")
                outputs = job.get("outputs") or {}
                media = _collect_video_outputs(outputs)
                for item in media:
                    file_response = session.get(
                        f"{base_url}/view",
                        params={"filename": item["filename"], "subfolder": item["subfolder"], "type": item["type"]},
                        timeout=(10, 300),
                    )
                    file_response.raise_for_status()
                    safe_name = Path(item["filename"]).name
                    target = output_dir / f"az_video_{args.task_id[:8]}_{safe_name}"
                    # Avoid overwriting results if a server reuses the same filename.
                    suffix = target.suffix
                    stem = target.stem
                    counter = 1
                    while target.exists():
                        target = output_dir / f"{stem}_{counter}{suffix}"
                        counter += 1
                    with target.open("wb") as out_stream:
                        for chunk in file_response.iter_content(chunk_size=1024 * 1024):
                            if chunk:
                                out_stream.write(chunk)
                    downloaded.append(target)
                    emit("video", path=str(target), mode=mode, promptId=prompt_id)
                if downloaded:
                    break
                if status_info.get("completed") is True:
                    raise RuntimeError("workflow server завершил workflow, но не вернул видеофайл (.mp4/.webm/.mov/.mkv/.gif). Проверьте Video Combine/Save node и API workflow.")
            time.sleep(max(0.5, args.poll_interval))

        emit("result", success=True, created=len(downloaded), requested=1,
             output_dir=str(output_dir), paths=[str(path) for path in downloaded])
        return 0
    except Exception as exc:
        emit("error", message=f"Ошибка генерации видео: {exc}", traceback=traceback.format_exc(limit=5))
        return 2


AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a", ".aac"}


def _collect_audio_outputs(value: Any) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    if isinstance(value, dict):
        filename = value.get("filename")
        if isinstance(filename, str) and Path(filename).suffix.lower() in AUDIO_EXTENSIONS:
            found.append({"filename": filename, "subfolder": str(value.get("subfolder") or ""), "type": str(value.get("type") or "output")})
        for child in value.values():
            found.extend(_collect_audio_outputs(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(_collect_audio_outputs(child))
    unique = {(item["filename"], item["subfolder"], item["type"]): item for item in found}
    return list(unique.values())


def _build_ace_step_audio_form(args: argparse.Namespace) -> dict[str, str]:
    """Build the documented ACE-Step 1.5 /release_task form without network access."""
    task_type = str(getattr(args, "task_type", "text2music") or "text2music").strip().lower()
    allowed_tasks = {"text2music", "cover", "repaint", "lego", "extract", "complete"}
    if task_type not in allowed_tasks:
        raise ValueError(f"Неподдерживаемый тип аудиозадачи ACE-Step: {task_type}")
    audio_format = str(getattr(args, "audio_format", "wav") or "wav").strip().lower()
    if audio_format not in {"wav", "wav32", "mp3", "flac", "opus", "aac"}:
        raise ValueError(f"Неподдерживаемый формат аудио: {audio_format}")
    duration = max(10, min(600, int(getattr(args, "duration", 30))))
    steps = max(1, min(200, int(getattr(args, "inference_steps", 8))))
    form = {
        "prompt": str(getattr(args, "prompt", "") or "").strip(),
        "lyrics": str(getattr(args, "lyrics", "") or ""),
        "task_type": task_type,
        "audio_duration": str(duration),
        "audio_format": audio_format,
        "inference_steps": str(steps),
        "thinking": "true" if bool(getattr(args, "thinking", False)) else "false",
        "use_random_seed": "true",
    }
    model = str(getattr(args, "model", "") or "").strip()
    if model:
        form["model"] = model
    bpm = int(getattr(args, "bpm", 0) or 0)
    if bpm:
        if bpm < 30 or bpm > 300:
            raise ValueError("Темп BPM должен находиться в диапазоне 30–300")
        form["bpm"] = str(bpm)
    if task_type == "repaint":
        start = max(0.0, float(getattr(args, "repainting_start", 0.0) or 0.0))
        end = float(getattr(args, "repainting_end", -1.0))
        if end != -1 and end <= start:
            raise ValueError("Конец области редактирования должен быть позже начала")
        form["repainting_start"] = str(start)
        form["repainting_end"] = str(end)
        form["chunk_mask_mode"] = "explicit"
    if task_type == "cover":
        strength = max(0.0, min(1.0, float(getattr(args, "cover_strength", 1.0))))
        form["audio_cover_strength"] = str(strength)
    track_name = str(getattr(args, "track_name", "") or "").strip()
    if task_type in {"extract", "lego"}:
        if not track_name:
            raise ValueError(f"Для задачи {task_type} необходимо указать дорожку или инструмент")
        form["track_name"] = track_name
    if task_type == "complete":
        classes_raw = str(getattr(args, "track_classes", "") or "")
        track_classes = [item.strip() for item in classes_raw.split(",") if item.strip()]
        if not track_classes:
            raise ValueError("Для задачи complete необходимо указать хотя бы одну дорожку или инструмент")
        form["track_classes"] = ", ".join(track_classes)
    return form


def _ace_step_unwrap_response(payload: Any, context: str) -> Any:
    if not isinstance(payload, dict):
        raise RuntimeError(f"ACE-Step {context}: сервер вернул неожиданный формат ответа")
    error = payload.get("error")
    if error:
        raise RuntimeError(f"ACE-Step {context}: {str(error)[:2000]}")
    code = payload.get("code")
    if code not in (None, 200, "200"):
        raise RuntimeError(f"ACE-Step {context}: код API {code}: {str(payload.get('message') or '')[:1000]}")
    return payload.get("data", payload)


def _ace_step_result_files(result: Any) -> list[str]:
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except json.JSONDecodeError as exc:
            raise RuntimeError("ACE-Step вернул некорректный JSON результата") from exc
    if isinstance(result, dict):
        result = [result]
    if not isinstance(result, list):
        return []
    files: list[str] = []
    for item in result:
        if isinstance(item, dict):
            value = item.get("file")
            if isinstance(value, str) and value.strip():
                files.append(value.strip())
    return files


def _download_ace_step_audio(session: Any, base_url: str, file_value: str, output_dir: Path, task_id: str, index: int, audio_format: str) -> Path:
    """Download a result only from the configured API origin.

    API keys are attached to the session, so accepting an arbitrary absolute
    result URL could disclose credentials to a different host. Redirects are
    disabled for the same reason; ACE-Step's documented local result is a
    relative ``/v1/audio`` URL.
    """
    api_origin = urlsplit(base_url.rstrip("/"))
    file_url = file_value if file_value.startswith(("http://", "https://")) else urljoin(base_url.rstrip("/") + "/", file_value)
    result_origin = urlsplit(file_url)
    if (result_origin.scheme.lower(), result_origin.netloc.casefold()) != (api_origin.scheme.lower(), api_origin.netloc.casefold()):
        raise RuntimeError("ACE-Step вернул ссылку на аудио вне исходного API-сервера; загрузка остановлена, чтобы не передавать ключ API другому адресу")
    if result_origin.username or result_origin.password:
        raise RuntimeError("ACE-Step вернул URL аудио со встроенными учетными данными; загрузка остановлена")
    response = session.get(file_url, stream=True, timeout=(10, 300), allow_redirects=False)
    if 300 <= getattr(response, "status_code", 0) < 400:
        raise RuntimeError("ACE-Step попытался перенаправить загрузку аудио на другой адрес; автоматический переход запрещён")
    response.raise_for_status()
    parsed = urlsplit(file_url)
    query_path = parse_qs(parsed.query).get("path", [""])[0]
    suffix_source = unquote(query_path) if query_path else unquote(parsed.path)
    suffix = Path(suffix_source).suffix.lower()
    if suffix not in AUDIO_EXTENSIONS:
        suffix = ".wav" if audio_format in {"wav", "wav32"} else f".{audio_format}"
    stem = f"az_audio_{task_id[:8]}_{index}"
    target = output_dir / f"{stem}{suffix}"
    collision = 1
    while target.exists():
        target = output_dir / f"{stem}_{collision}{suffix}"
        collision += 1
        if collision > 10_000:
            raise RuntimeError("Не удалось подобрать свободное имя для аудиорезультата")
    written = 0
    max_bytes = 2 * 1024 * 1024 * 1024
    try:
        with target.open("wb") as stream:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                written += len(chunk)
                if written > max_bytes:
                    raise RuntimeError("Аудиорезультат превышает безопасный предел 2 ГБ")
                stream.write(chunk)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    if written <= 128:
        target.unlink(missing_ok=True)
        raise RuntimeError("ACE-Step вернул пустой или слишком маленький аудиофайл")
    return target


def _handle_ace_step_audio(args: argparse.Namespace) -> int:
    """Generate or edit audio through a local/remote ACE-Step 1.5 API server."""
    import requests

    base_url = str(args.base_url or "").strip().rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        raise ValueError("URL ACE-Step должен начинаться с http:// или https://")
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    headers = _comfy_headers(args.api_key_env)
    session = requests.Session()
    session.headers.update(headers)
    form = _build_ace_step_audio_form(args)
    source_audio = str(getattr(args, "source_audio", "") or "").strip()
    reference_audio = str(getattr(args, "reference_audio", "") or "").strip()
    task_type = form["task_type"]
    if task_type != "text2music" and not source_audio:
        raise ValueError(f"Для задачи {task_type} необходимо выбрать исходный аудиофайл")
    if task_type == "text2music" and source_audio:
        emit("log", level="info", message="ACE-Step: исходный файл выбран, но режим text2music его не использует")

    files: dict[str, tuple[str, Any, str]] = {}
    with ExitStack() as stack:
        for field_name, audio_path in (("src_audio", source_audio), ("reference_audio", reference_audio)):
            if not audio_path:
                continue
            path = Path(audio_path).expanduser().resolve()
            if not path.is_file():
                raise FileNotFoundError(f"Не найден аудиофайл {field_name}: {path}")
            handle = stack.enter_context(path.open("rb"))
            content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            files[field_name] = (path.name, handle, content_type)
        emit("stage", messageKey="submittingAudioWorkflow")
        response = session.post(
            f"{base_url}/release_task",
            data=form,
            files=files or None,
            timeout=(10, 180),
        )
        response.raise_for_status()
    submitted = _ace_step_unwrap_response(response.json(), "создание задачи")
    remote_task_id = str(submitted.get("task_id") or "") if isinstance(submitted, dict) else ""
    if not remote_task_id:
        raise RuntimeError(f"ACE-Step не вернул task_id: {response.text[:1200]}")
    emit("log", level="info", messageKey="audioTaskQueued")

    deadline = time.monotonic() + max(60, int(args.timeout))
    downloaded: list[Path] = []
    polls = 0
    while time.monotonic() < deadline:
        poll = session.post(
            f"{base_url}/query_result",
            json={"task_id_list": [remote_task_id]},
            timeout=(10, 60),
        )
        poll.raise_for_status()
        poll_data = _ace_step_unwrap_response(poll.json(), "проверка результата")
        if isinstance(poll_data, dict):
            rows = poll_data.get("data") if isinstance(poll_data.get("data"), list) else [poll_data]
        else:
            rows = poll_data if isinstance(poll_data, list) else []
        job = next((row for row in rows if isinstance(row, dict) and str(row.get("task_id") or remote_task_id) == remote_task_id), None)
        if job:
            try:
                status = int(job.get("status", 0))
            except (TypeError, ValueError):
                status = 0
            if status == 2:
                details = job.get("error") or job.get("message") or job.get("result") or "без подробностей"
                raise RuntimeError(f"ACE-Step завершил задачу с ошибкой: {str(details)[:2500]}")
            if status == 1:
                result_files = _ace_step_result_files(job.get("result"))
                if not result_files:
                    raise RuntimeError("ACE-Step завершил задачу, но не вернул путь к аудиофайлу")
                for index, file_value in enumerate(result_files, start=1):
                    target = _download_ace_step_audio(session, base_url, file_value, output_dir, str(args.task_id), index, form["audio_format"])
                    downloaded.append(target)
                    emit("audio", path=str(target), promptId=remote_task_id)
                break
        polls += 1
        if polls % 5 == 0:
            emit("log", level="info", message=f"ACE-Step: задача выполняется, проверка {polls}")
        time.sleep(max(0.5, float(args.poll_interval)))
    if not downloaded:
        raise TimeoutError("Истекло время ожидания результата ACE-Step. Проверьте очередь и состояние локального сервера.")
    emit("result", success=True, created=len(downloaded), requested=1, output_dir=str(output_dir), paths=[str(path) for path in downloaded])
    return 0


def handle_audio(args: argparse.Namespace) -> int:
    """Run either ACE-Step 1.5 or a user-supplied workflow server API workflow."""
    try:
        if getattr(args, "provider", "workflow_api") == "ace_step_api":
            return _handle_ace_step_audio(args)
        import requests
        workflow_value = str(getattr(args, "workflow", "") or "").strip()
        if not workflow_value:
            raise ValueError("Выберите API workflow для workflow server")
        workflow_path = Path(workflow_value).expanduser().resolve()
        if not workflow_path.is_file():
            raise FileNotFoundError(f"Не найден аудио workflow: {workflow_path}")
        base_url = args.base_url.strip().rstrip("/")
        if not base_url.startswith(("http://", "https://")):
            raise ValueError("URL аудио-сервера должен начинаться с http:// или https://")
        headers = _comfy_headers(args.api_key_env)
        output_dir = Path(args.output_dir).expanduser().resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        if not isinstance(workflow, dict):
            raise ValueError("Аудио workflow должен быть JSON-объектом workflow server API Format")
        seed = args.seed if args.seed > 0 else random.randint(1, 2_147_483_647)
        workflow = _replace_workflow_tokens(workflow, {
            "{{ASKOZERO_PROMPT}}": args.prompt,
            "{{ASKOZERO_NEGATIVE_PROMPT}}": args.negative_prompt,
            "{{ASKOZERO_SEED}}": int(seed),
            "{{ASKOZERO_DURATION}}": max(1, int(args.duration)),
        })
        emit("stage", messageKey="submittingAudioWorkflow")
        response = requests.post(f"{base_url}/prompt", headers={**headers, "Content-Type": "application/json"}, json={"prompt": workflow, "client_id": args.task_id}, timeout=(10, 120))
        response.raise_for_status()
        prompt_id = str(response.json().get("prompt_id") or "")
        if not prompt_id:
            raise RuntimeError(f"workflow server не вернул prompt_id: {response.text[:1000]}")
        emit("log", level="info", messageKey="audioTaskQueued")
        session = requests.Session(); session.headers.update(headers)
        deadline = time.monotonic() + max(60, int(args.timeout))
        downloaded: list[Path] = []
        while time.monotonic() < deadline:
            history = session.get(f"{base_url}/history/{prompt_id}", timeout=(10, 60)); history.raise_for_status()
            payload = history.json(); job = payload.get(prompt_id) if isinstance(payload, dict) else None
            if job:
                status_info = job.get("status") or {}
                if str(status_info.get("status_str") or "").lower() == "error":
                    raise RuntimeError(f"workflow server завершил аудио workflow с ошибкой: {json.dumps(status_info, ensure_ascii=False)[:4000]}")
                outputs = _collect_audio_outputs(job.get("outputs") or {})
                for item in outputs:
                    file_response = session.get(f"{base_url}/view", params={"filename": item["filename"], "subfolder": item["subfolder"], "type": item["type"]}, timeout=(10, 300))
                    file_response.raise_for_status()
                    safe_name = Path(item["filename"]).name
                    target = output_dir / f"az_audio_{args.task_id[:8]}_{safe_name}"
                    stem, suffix, counter = target.stem, target.suffix, 1
                    while target.exists():
                        target = output_dir / f"{stem}_{counter}{suffix}"; counter += 1
                    with target.open("wb") as stream:
                        for chunk in file_response.iter_content(chunk_size=1024 * 1024):
                            if chunk: stream.write(chunk)
                    if target.stat().st_size > 128:
                        downloaded.append(target)
                        emit("audio", path=str(target), promptId=prompt_id)
                if downloaded: break
                if status_info.get("completed") is True:
                    raise RuntimeError("workflow server завершил workflow, но не вернул аудиофайл. Проверьте Save Audio/Audio Output node и расширение результата.")
            time.sleep(max(0.5, args.poll_interval))
        if not downloaded:
            raise TimeoutError("Истекло время ожидания аудиорезультата workflow server")
        emit("result", success=True, created=len(downloaded), requested=1, output_dir=str(output_dir), paths=[str(path) for path in downloaded])
        return 0
    except Exception as exc:
        emit("error", message=f"Ошибка генерации аудио: {exc}", traceback=traceback.format_exc(limit=5))
        return 2


def handle_train(args: argparse.Namespace) -> int:
    try:
        if not str(args.base_model).strip():
            raise ValueError("Не выбрана базовая модель для обучения. Укажите модель в ASKOZERO.")
        from training_runtime import DatasetLogger, ModelTrainingLauncher, SynthesisDatasetManager

        base_dir = Path(args.workspace).expanduser().resolve()
        memory_dir = base_dir / "memory"
        memory_dir.mkdir(parents=True, exist_ok=True)
        dataset = DatasetLogger(memory_dir / "az_training_dataset.jsonl")
        synthesis = SynthesisDatasetManager(memory_dir / "az_synthesis_dataset.jsonl")
        launcher = ModelTrainingLauncher(base_dir, dataset, synthesis_manager=synthesis)
        if args.pipeline:
            explicit_pipeline = Path(args.pipeline).expanduser().resolve()
            if not explicit_pipeline.is_file():
                raise FileNotFoundError(f"Не найден выбранный скрипт обучения: {explicit_pipeline}")
        settings = {
            "base_model": args.base_model,
            "method": args.method,
            "optimizer": args.optimizer,
            "epochs": args.epochs,
            "max_seq_len": args.max_seq_len,
            "batch_size": args.batch_size,
            "grad_accum": args.grad_accum,
            "lr": args.learning_rate,
            "min_samples": args.min_samples,
            "val_ratio": args.val_ratio,
            "seed": args.seed,
            "resume_checkpoint": args.resume_checkpoint,
            "cpu": args.cpu,
            "device": args.device,
            "cpu_threads": args.cpu_threads,
            "gpu_memory_fraction": args.gpu_memory_fraction,
            "gradient_checkpointing": args.gradient_checkpointing,
            "python_executable": args.training_python,
            "training_python": args.training_python,
            "dataset_path": args.dataset_path,
            "pipeline_path": args.pipeline,
            "display_name": args.display_name,
        }
        done = threading.Event()
        result: dict[str, Any] = {"code": None}
        validation_loss_pattern = re.compile(r"\bvalidation\s+loss\s*[:=]\s*([0-9]+(?:\.[0-9]+)?(?:e[+-]?\d+)?)", re.IGNORECASE)
        loss_pattern = re.compile(r"\bloss\s*[:=]\s*([0-9]+(?:\.[0-9]+)?(?:e[+-]?\d+)?)", re.IGNORECASE)
        progress_pattern = re.compile(r"\bprogress\s*[:=]\s*(\d{1,3}(?:\.\d+)?)\s*%", re.IGNORECASE)
        step_pattern = re.compile(r"\b(?:step|steps|iter|iteration)\s*[:#]?\s*(\d+)\s*/\s*(\d+)\b", re.IGNORECASE)
        epoch_pattern = re.compile(r"\bepoch\s*[:#]?\s*(\d+)\s*/\s*(\d+)\b", re.IGNORECASE)
        def log(message: str) -> None:
            clean = str(message)
            prefix = "[TRAIN-LLM-LOG] "
            protocol_line = clean[len(prefix):] if clean.startswith(prefix) else clean
            if protocol_line.startswith("{") and len(protocol_line) <= 8192:
                try:
                    event = json.loads(protocol_line)
                    if isinstance(event, dict) and event.get("protocol") in (None, "asko.training.v1"):
                        event_type = str(event.get("type") or "").lower()
                        if event_type == "progress":
                            value = float(event.get("progress", -1))
                            if math.isfinite(value) and 0 <= value <= 100:
                                emit("progress", progress=value, message=str(event.get("message") or "Training progress")[:500])
                                return
                        elif event_type == "metric":
                            name = str(event.get("name") or "")
                            value = float(event.get("value"))
                            if name in {"loss", "eval_loss", "learning_rate", "grad_norm"} and math.isfinite(value):
                                emit("metric", name=name, value=value)
                                return
                        elif event_type == "checkpoint":
                            path = str(event.get("path") or "")
                            emit("log", level="info", message=f"Checkpoint: {path[:1000]}")
                            return
                        elif event_type in {"log", "warning", "error"}:
                            level = "error" if event_type == "error" else "warning" if event_type == "warning" else "info"
                            message_key = event.get("messageKey")
                            if isinstance(message_key, str) and message_key in _WORKER_MESSAGE_KEYS:
                                emit("log", level=level, messageKey=message_key)
                                return
                            text_value = str(event.get("message") or event.get("text") or "")[:4000]
                            if text_value:
                                emit("log", level=level, message=text_value)
                                return
                except (ValueError, TypeError, json.JSONDecodeError):
                    pass
            emit("log", level="info", message=clean[:8192])
            validation_match = validation_loss_pattern.search(clean)
            loss_match = loss_pattern.search(clean)
            metric_match = validation_match or loss_match
            if metric_match:
                try:
                    value = float(metric_match.group(1))
                    if value == value and abs(value) != float("inf"):
                        emit("metric", name="eval_loss" if validation_match else "loss", value=value)
                except ValueError:
                    pass
            progress_match = progress_pattern.search(clean)
            if progress_match:
                try:
                    value = max(0.0, min(100.0, float(progress_match.group(1))))
                    emit("progress", progress=value, messageKey="trainingProgress")
                except ValueError:
                    pass
            else:
                step_match = step_pattern.search(clean)
                if step_match:
                    current, total = int(step_match.group(1)), int(step_match.group(2))
                    if total > 0 and current <= total:
                        emit("progress", progress=round(100.0 * current / total, 2), messageKey="trainingStep", messageValueA=current, messageValueB=total)
                else:
                    epoch_match = epoch_pattern.search(clean)
                    if epoch_match:
                        current, total = int(epoch_match.group(1)), int(epoch_match.group(2))
                        if total > 0 and current <= total:
                            emit("progress", progress=round(100.0 * current / total, 2), messageKey="trainingEpoch", messageValueA=current, messageValueB=total)
        def complete(code: int | None) -> None:
            result["code"] = code
            done.set()
        started = launcher.launch_async(settings=settings, log_cb=log, done_cb=complete)
        if not started:
            emit("error", message="Не удалось запустить обучение: задача уже выполняется")
            return 5
        emit("stage", messageKey="trainingScriptStarted")
        while not done.wait(0.25):
            pass
        code = result.get("code")
        emit("result", success=(code == 0), exit_code=code)
        return int(code) if isinstance(code, int) else 6
    except Exception as exc:
        emit("error", message=f"Ошибка запуска обучения: {exc}", traceback=traceback.format_exc(limit=5))
        return 2



def _monitor_cpu_temperature() -> float | None:
    """Return a real CPU temperature when the current OS/backend exposes one."""
    try:
        import psutil
        getter = getattr(psutil, "sensors_temperatures", None)
        if getter is None:
            return None
        sensors = getter(fahrenheit=False) or {}
        readings: list[float] = []
        for entries in sensors.values():
            for entry in entries:
                current = _parse_metric_number(getattr(entry, "current", None))
                if current is not None and -20.0 <= current <= 150.0:
                    readings.append(current)
        return max(readings) if readings else None
    except Exception:
        return None


def _monitor_process_snapshot(
    limit: int = 12,
    cpu_counters: dict[int, tuple[float | None, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Return bounded process metrics without command lines, paths or user data.

    psutil computes per-process CPU usage from two samples of the *same* Process
    object. Keep a small PID/create-time cache across monitor ticks; a new PID or
    a reused PID is primed and reports 0 until the next sample instead of a fake
    instantaneous value.
    """
    try:
        import psutil
        tracked_tokens = ("llama-server", "llama_server", "python", "ffmpeg", "comfy", "askozero", "stable-diffusion", "whisper", "ollama")
        rows: list[dict[str, Any]] = []
        cache = cpu_counters if cpu_counters is not None else {}
        seen: set[int] = set()
        logical_cores = max(1, int(psutil.cpu_count(logical=True) or 1))
        for process in psutil.process_iter(attrs=["pid", "name", "memory_info", "status", "create_time"]):
            try:
                info = process.info
                pid = int(info.get("pid") or process.pid)
                name = str(info.get("name") or "").strip()[:96]
                if not name or not any(token in name.casefold() for token in tracked_tokens):
                    continue
                seen.add(pid)
                created = info.get("create_time")
                cached = cache.get(pid)
                if cached is None or cached[0] != created:
                    counter_process = psutil.Process(pid)
                    counter_process.cpu_percent(interval=None)  # prime this PID for the next tick
                    cache[pid] = (created, counter_process)
                    cpu = 0.0
                else:
                    counter_process = cached[1]
                    cpu = float(counter_process.cpu_percent(interval=None))
                if not math.isfinite(cpu):
                    cpu = 0.0
                memory = info.get("memory_info")
                rss = int(getattr(memory, "rss", 0) or 0)
                # psutil's process percentage is intentionally normalized to one
                # logical CPU, so a process using 5.5 cores reports about 550%.
                # Keep that raw value for diagnostics, but also publish its share
                # of the whole machine so the UI can show an intuitive 0..100%.
                raw_cpu_percent = max(0.0, min(float(logical_cores * 100), cpu))
                rows.append({
                    "pid": pid,
                    "name": name,
                    "cpuPercent": raw_cpu_percent,
                    "cpuSharePercent": max(0.0, min(100.0, raw_cpu_percent / logical_cores)),
                    "cpuCoresEquivalent": max(0.0, min(float(logical_cores), raw_cpu_percent / 100.0)),
                    "memoryBytes": max(0, rss),
                    "status": str(info.get("status") or "unknown")[:32],
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError, ValueError):
                continue
        for stale_pid in set(cache) - seen:
            cache.pop(stale_pid, None)
        rows.sort(key=lambda row: (row["cpuPercent"], row["memoryBytes"]), reverse=True)
        return rows[:max(1, min(20, limit))]
    except Exception:
        return []


def handle_monitor(args: argparse.Namespace) -> int:
    """Stream opt-in system telemetry as bounded protocol events until stopped."""
    try:
        import psutil
    except ImportError as exc:
        emit("error", errorCode="dependency_missing", message=f"System monitoring requires psutil: {exc}")
        return 2

    interval = max(0.5, min(5.0, float(getattr(args, "interval", 1.0) or 1.0)))
    gpu_interval = max(3.0, min(30.0, float(getattr(args, "gpu_interval", 5.0) or 5.0)))
    gpu_lock = threading.Lock()
    gpu_snapshot: dict[str, Any] = {"gpuAvailable": False, "gpuDevices": [], "gpuMessageCode": "pending"}
    gpu_stop = threading.Event()

    def sample_gpu() -> None:
        while not gpu_stop.is_set():
            try:
                snapshot = _read_gpu_metrics()
                if isinstance(snapshot, dict):
                    with gpu_lock:
                        gpu_snapshot.clear()
                        gpu_snapshot.update(snapshot)
            except Exception:
                pass
            gpu_stop.wait(gpu_interval)

    gpu_thread = threading.Thread(target=sample_gpu, name="asko-gpu-monitor", daemon=True)
    gpu_thread.start()
    try:
        psutil.cpu_percent(interval=None)  # prime the CPU delta sampler
        sequence = 0
        last_gpu_copy: dict[str, Any] = {}
        process_cpu_counters: dict[int, tuple[float | None, Any]] = {}
        disk_cache: list[dict[str, Any]] = []
        last_disk_sample = 0.0
        while True:
            started = time.monotonic()
            memory = psutil.virtual_memory()
            swap = psutil.swap_memory()
            cpu_percent = float(psutil.cpu_percent(interval=None))
            if not math.isfinite(cpu_percent):
                cpu_percent = 0.0
            try:
                frequency = psutil.cpu_freq()
                cpu_frequency_mhz = float(frequency.current) if frequency and frequency.current else None
                if cpu_frequency_mhz is not None and (not math.isfinite(cpu_frequency_mhz) or cpu_frequency_mhz <= 0):
                    cpu_frequency_mhz = None
            except Exception:
                cpu_frequency_mhz = None
            try:
                with gpu_lock:
                    last_gpu_copy = dict(gpu_snapshot)
            except Exception:
                pass
            now_mono = time.monotonic()
            if not disk_cache or now_mono - last_disk_sample >= 15.0:
                refreshed_disks: list[dict[str, Any]] = []
                try:
                    for partition in psutil.disk_partitions(all=False):
                        mount = str(partition.mountpoint or "")
                        if not mount or len(refreshed_disks) >= 8:
                            continue
                        try:
                            usage = psutil.disk_usage(mount)
                            refreshed_disks.append({"mount": mount[:32], "totalBytes": int(usage.total), "usedBytes": int(usage.used), "freeBytes": int(usage.free)})
                        except (OSError, PermissionError):
                            continue
                except Exception:
                    pass
                disk_cache = refreshed_disks
                last_disk_sample = now_mono
            disks = list(disk_cache)
            sequence += 1
            emit(
                "system_metrics", sequence=sequence,
                cpuPercent=max(0.0, min(100.0, cpu_percent)),
                cpuLogicalCores=int(psutil.cpu_count(logical=True) or 0),
                cpuPhysicalCores=int(psutil.cpu_count(logical=False) or 0),
                cpuFrequencyMhz=cpu_frequency_mhz,
                cpuTemperatureC=_monitor_cpu_temperature(),
                ramTotalBytes=int(memory.total), ramUsedBytes=int(memory.used), ramAvailableBytes=int(memory.available),
                ramPercent=max(0.0, min(100.0, float(memory.percent))),
                swapTotalBytes=int(swap.total), swapUsedBytes=int(swap.used), swapPercent=max(0.0, min(100.0, float(swap.percent))),
                gpuAvailable=bool(last_gpu_copy.get("gpuAvailable", False)),
                gpuName=last_gpu_copy.get("gpuName"), gpuPercent=last_gpu_copy.get("gpuPercent"),
                gpuTemperatureC=last_gpu_copy.get("gpuTemperatureC"),
                vramUsedMb=last_gpu_copy.get("vramUsedMb"), vramTotalMb=last_gpu_copy.get("vramTotalMb"),
                gpuDevices=last_gpu_copy.get("gpuDevices", []), gpuSource=last_gpu_copy.get("gpuSource"),
                gpuMessageCode=last_gpu_copy.get("gpuMessageCode", "unavailable"),
                processes=_monitor_process_snapshot(cpu_counters=process_cpu_counters), disks=disks,
            )
            elapsed = time.monotonic() - started
            time.sleep(max(0.0, interval - elapsed))
    except KeyboardInterrupt:
        return 0
    finally:
        gpu_stop.set()


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ASKOZERO worker")
    sub = parser.add_subparsers(dest="action", required=True)
    monitor = sub.add_parser("monitor", help="Stream opt-in local system telemetry")
    monitor.add_argument("--interval", type=float, default=1.0)
    monitor.add_argument("--gpu-interval", type=float, default=5.0)
    monitor.set_defaults(func=handle_monitor)
    inspect = sub.add_parser("inspect-pipeline")
    inspect.add_argument("--pipeline", default="")
    inspect.add_argument("--training-python", default="")
    inspect.add_argument("--base-model", default="")
    inspect.add_argument("--dataset-path", default="")
    inspect.add_argument("--workspace", default="")
    inspect.set_defaults(func=handle_inspect)
    launch_eval = sub.add_parser("evaluate-launch-config")
    launch_eval.add_argument("--model-path", required=True)
    launch_eval.add_argument("--hardware-json", default="{}", help=argparse.SUPPRESS)
    launch_eval.add_argument("--context-length", type=int, default=4096)
    launch_eval.add_argument("--threads", type=int, default=0)
    launch_eval.add_argument("--threads-batch", type=int, default=0)
    launch_eval.add_argument("--batch-size", type=int, default=0)
    launch_eval.add_argument("--ubatch-size", type=int, default=0)
    launch_eval.add_argument("--engine", default="unknown")
    launch_eval.add_argument("--flash-attention", choices=("auto", "on", "off"), default="auto")
    launch_eval.add_argument("--fit-mode", choices=("auto", "on", "off"), default="auto")
    launch_eval.add_argument("--load-mode", choices=("auto", "mmap", "none", "mlock", "mmap+mlock", "dio"), default="auto")
    launch_eval.add_argument("--kv-cache-type-k", choices=("f16", "bf16", "q8_0", "q5_0", "q4_0", "q4_1"), default="f16")
    launch_eval.add_argument("--kv-cache-type-v", choices=("f16", "bf16", "q8_0", "q5_0", "q4_0", "q4_1"), default="f16")
    launch_eval.add_argument("--gpu-layers", type=int, default=0)
    launch_eval.add_argument("--compute-device", default="")
    launch_eval.add_argument("--kv-offload", action=argparse.BooleanOptionalAction, default=True)
    launch_eval.add_argument("--cpu-moe", action=argparse.BooleanOptionalAction, default=False)
    launch_eval.add_argument("--cpu-moe-layers", type=int, default=0)
    launch_eval.add_argument("--moe-cache-mib", type=int, default=0)
    launch_eval.set_defaults(func=handle_evaluate_launch_config)
    extract = sub.add_parser("extract")
    extract.add_argument("--path", required=True)
    extract.set_defaults(func=handle_extract)
    gen = sub.add_parser("generate")
    gen.add_argument("--task-id", required=True)
    gen.add_argument("--workspace", required=True)
    gen.add_argument("--output-dir", default="")
    gen.add_argument("--prompt", required=True)
    gen.add_argument("--mode", choices=("generate", "edit", "reference"), default="generate")
    gen.add_argument("--source-image", default="")
    gen.add_argument("--width", type=int, default=1024)
    gen.add_argument("--height", type=int, default=1024)
    gen.add_argument("--count", type=int, default=1)
    gen.add_argument("--steps", type=int, default=4)
    gen.add_argument("--cfg-scale", type=float, default=1.0)
    gen.add_argument("--strength", type=float, default=0.78)
    gen.add_argument("--seed", type=int, default=0)
    gen.add_argument("--style", default="Концепт-арт")
    gen.add_argument("--engine-path", default="")
    gen.add_argument("--model-path", default="")
    gen.add_argument("--clip-path", default="")
    gen.add_argument("--text-encoder-path", default="")
    gen.add_argument("--vae-path", default="")
    gen.add_argument("--negative-prompt", default="")
    gen.add_argument("--cpu-threads", type=int, default=0)
    gen.add_argument("--vram-budget-gb", type=float, default=0.0)
    gen.add_argument("--vram-reserve-gb", type=float, default=None, help=argparse.SUPPRESS)  # legacy callers only
    gen.add_argument("--ram-limit-gb", type=float, default=0.0)
    gen.add_argument(
        "--compute-backend",
        choices=("auto", "engine_default", "cpu", "cuda", "rocm_hip", "vulkan", "directml", "opencl", "openvino", "sycl", "metal"),
        default="auto",
    )
    gen.add_argument("--no-vae-tiling", action="store_true")
    gen.add_argument("--no-clip-cpu", action="store_true")
    gen.add_argument("--no-vae-cpu", action="store_true")
    gen.add_argument("--flash-attn", action="store_true")
    gen.set_defaults(func=handle_generate)
    video = sub.add_parser("video")
    video.add_argument("--task-id", required=True)
    video.add_argument("--base-url", required=True)
    video.add_argument("--api-key-env", default="")
    video.add_argument("--workflow", required=True)
    video.add_argument("--output-dir", required=True)
    video.add_argument("--prompt", required=True)
    video.add_argument("--mode", choices=("generate", "edit", "reference"), default="generate")
    video.add_argument("--source-image", default="")
    video.add_argument("--source-video", default="")
    video.add_argument("--width", type=int, default=832)
    video.add_argument("--height", type=int, default=480)
    video.add_argument("--frames", type=int, default=97)
    video.add_argument("--fps", type=int, default=24)
    video.add_argument("--steps", type=int, default=20)
    video.add_argument("--seed", type=int, default=0)
    video.add_argument("--negative-prompt", default="")
    video.add_argument("--poll-interval", type=float, default=2.0)
    video.set_defaults(func=handle_video)
    audio = sub.add_parser("audio")
    audio.add_argument("--task-id", required=True)
    audio.add_argument("--base-url", required=True)
    audio.add_argument("--api-key-env", default="")
    audio.add_argument("--provider", choices=("workflow_api", "ace_step_api"), default="workflow_api")
    audio.add_argument("--workflow", default="")
    audio.add_argument("--output-dir", required=True)
    audio.add_argument("--prompt", required=True)
    audio.add_argument("--task-type", choices=("text2music", "cover", "repaint", "lego", "extract", "complete"), default="text2music")
    audio.add_argument("--source-audio", default="")
    audio.add_argument("--reference-audio", default="")
    audio.add_argument("--lyrics", default="")
    audio.add_argument("--model", default="")
    audio.add_argument("--thinking", action="store_true", default=False)
    audio.add_argument("--track-name", default="")
    audio.add_argument("--track-classes", default="")
    audio.add_argument("--bpm", type=int, default=0)
    audio.add_argument("--inference-steps", type=int, default=8)
    audio.add_argument("--repainting-start", type=float, default=0.0)
    audio.add_argument("--repainting-end", type=float, default=-1.0)
    audio.add_argument("--cover-strength", type=float, default=1.0)
    audio.add_argument("--audio-format", choices=("wav", "wav32", "mp3", "flac", "opus", "aac"), default="wav")
    audio.add_argument("--negative-prompt", default="")
    audio.add_argument("--duration", type=int, default=30)
    audio.add_argument("--seed", type=int, default=0)
    audio.add_argument("--poll-interval", type=float, default=2.0)
    audio.add_argument("--timeout", type=int, default=1800)
    audio.set_defaults(func=handle_audio)
    train = sub.add_parser("train")
    train.add_argument("--workspace", required=True)
    train.add_argument("--base-model", default="")
    train.add_argument("--method", default="LoRA")
    train.add_argument("--optimizer", default="auto")
    train.add_argument("--epochs", type=int, default=2)
    train.add_argument("--max-seq-len", type=int, default=2048)
    train.add_argument("--batch-size", type=int, default=1)
    train.add_argument("--grad-accum", type=int, default=4)
    train.add_argument("--learning-rate", type=float, default=0.0002)
    train.add_argument("--min-samples", type=int, default=50)
    train.add_argument("--val-ratio", type=float, default=0.1)
    train.add_argument("--seed", type=int, default=42)
    train.add_argument("--resume-checkpoint", default="")
    train.add_argument("--pipeline", default="")
    train.add_argument("--training-python", default="")
    train.add_argument("--dataset-path", default="")
    train.add_argument("--display-name", default="")
    train.add_argument("--device", default="")
    train.add_argument("--cpu-threads", type=int, default=0)
    train.add_argument("--gpu-memory-fraction", type=float, default=0.8)
    train.add_argument("--cpu", action="store_true", help="Legacy flag; forces CPU")
    train.add_argument("--no-gradient-checkpointing", action="store_true")
    train.set_defaults(func=handle_train)
    return parser


def main() -> int:
    parser = make_parser()
    args = parser.parse_args()
    if getattr(args, "no_gradient_checkpointing", False):
        args.gradient_checkpointing = False
    elif getattr(args, "action", "") == "train":
        args.gradient_checkpointing = True

    operation = str(getattr(args, "action", "unknown"))
    # Rust sets this gate for managed tasks and releases it only after the
    # Worker has been assigned to its Windows Job Object. Standalone CLI use
    # remains unchanged when the environment variable is absent.
    if os.environ.get("ASKOZERO_WORKER_START_GATE") == "1":
        startup_token = sys.stdin.readline().strip()
        if startup_token != "ASKOZERO_START":
            emit("error", message="Worker startup gate was not released by ASKOZERO.", errorCode="process_failed")
            return 70
    emit("worker_status", status="ready", operation=operation)
    emit("worker_status", status="busy", operation=operation)
    try:
        exit_code = int(args.func(args))
    except Exception as exc:
        message = f"Worker operation '{operation}' failed unexpectedly: {exc}"
        emit("error", message=message, errorCode=classify_worker_error(message))
        traceback.print_exc(file=sys.stderr)
        exit_code = 2
    emit("worker_status", status="stopped" if exit_code == 0 else "error", operation=operation, exitCode=exit_code)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
