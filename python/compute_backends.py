"""Vendor-neutral compute backend registry and capability contracts.

This module describes backend technologies without assigning a global preference.
Availability is always scoped to a concrete runtime/engine; hardware vendor alone is
never treated as proof that a backend can execute a workload.
"""
from __future__ import annotations

import re
from typing import Any

BACKEND_CATALOG: tuple[dict[str, Any], ...] = (
    # This is an identity catalog, not a priority list. Entries become available
    # only when a concrete engine/runtime probe supplies evidence for them.
    {"id": "cpu", "label": "CPU", "kind": "host-runtime"},
    {"id": "cuda", "label": "CUDA", "kind": "vendor-runtime"},
    {"id": "rocm_hip", "label": "ROCm / HIP", "kind": "vendor-runtime"},
    {"id": "vulkan", "label": "Vulkan", "kind": "cross-vendor-api"},
    {"id": "directml", "label": "DirectML", "kind": "cross-vendor-api"},
    {"id": "opencl", "label": "OpenCL", "kind": "cross-vendor-api"},
    {"id": "openvino", "label": "OpenVINO", "kind": "inference-runtime"},
    {"id": "sycl", "label": "SYCL", "kind": "cross-vendor-runtime"},
    {"id": "xpu", "label": "PyTorch XPU", "kind": "runtime-api"},
    {"id": "metal", "label": "Metal", "kind": "platform-api"},
)
BACKEND_IDS = frozenset(item["id"] for item in BACKEND_CATALOG)

# Engine support is deliberately descriptive, not a promise that every listed
# backend exists in a user's binary. Concrete availability must be probed below.
ENGINE_BACKEND_POLICIES: dict[str, dict[str, Any]] = {
    "llama.cpp": {
        "selection": "engine_device_registry",
        "note": "The selected llama.cpp binary and its own device registry determine available devices.",
    },
    "stable-diffusion.cpp": {
        "selection": "engine_build_or_advertised_flag",
        "note": "The selected sd-cli binary determines compiled backends; explicit selection is allowed only when advertised or uniquely evidenced.",
    },
    "pytorch_native_trainer": {
        "selection": "pytorch_runtime_probe",
        "note": "Native LoRA Trainer probes the concrete PyTorch CUDA/ROCm or XPU device APIs; an API is selectable only when that runtime reports usable devices.",
    },
    "video_workflow_server": {
        "selection": "server_owned",
        "note": "The workflow server owns its model, device and backend selection; ASKOZERO must not infer the remote server's hardware.",
    },
    "speech_cli": {
        "selection": "engine_help_or_engine_owned",
        "note": "Speech CLI tools own compute selection unless a concrete adapter contract advertises device options.",
    },
    "external_engine": {
        "selection": "external_manifest_or_engine_owned",
        "note": "External engines own compute selection unless their ASKOZERO manifest declares a compatible adapter.",
    },
}

_ALIASES = {
    "": "auto", "default": "auto", "engine_default": "auto", "automatic": "auto",
    "hip": "rocm_hip", "rocm": "rocm_hip", "amd_hip": "rocm_hip", "rocm/hip": "rocm_hip",
    "direct_ml": "directml", "oneapi": "sycl",
}

# These markers are intentionally concrete runtime/build identifiers. Generic
# mentions of "GPU", "CUDA" or "Vulkan" in prose are not enough to prove a backend.
_BACKEND_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("cuda", ("ggml_cuda", "ggml-cuda", "cublas", "cuda backend initialized", "cuda device:")),
    ("rocm_hip", ("ggml_hip", "ggml-hip", "hipblas", "rocm/hip", "hip backend initialized")),
    ("vulkan", ("ggml_vulkan", "ggml-vulkan", "vulkan backend initialized", "vulkan device:")),
    ("directml", ("directml.dll", "directml backend", "dml device")),
    ("opencl", ("ggml_opencl", "opencl backend initialized")),
    ("openvino", ("ggml_openvino", "openvino backend initialized")),
    ("sycl", ("ggml_sycl", "oneapi sycl", "sycl backend initialized")),
    ("metal", ("ggml_metal", "metal backend initialized")),
)


def get_engine_backend_policy(engine_id: Any) -> dict[str, Any]:
    """Return a defensive copy of the documented policy for one engine family."""
    key = str(engine_id or "external_engine").strip().casefold()
    policy = ENGINE_BACKEND_POLICIES.get(key, ENGINE_BACKEND_POLICIES["external_engine"])
    return dict(policy)


def build_engine_backend_report(
    engine_id: Any,
    *,
    supported_backend_ids: list[str] | tuple[str, ...] | set[str] = (),
    evidence: list[dict[str, str]] | tuple[dict[str, str], ...] = (),
) -> dict[str, Any]:
    """Build a conservative engine-scoped capability report.

    Catalog membership alone never means that a backend is installed or usable.
    Only an explicitly supplied engine probe result marks a backend as available.
    """
    supported = {normalize_backend_id(item) for item in supported_backend_ids}
    supported.discard("auto")
    observed = {
        item.get("backendId") for item in evidence
        if isinstance(item, dict) and item.get("backendId") in BACKEND_IDS
    }
    rows = []
    for item in BACKEND_CATALOG:
        backend_id = item["id"]
        advertised = backend_id in supported
        marker_observed = backend_id in observed
        confirmed = advertised or marker_observed
        # A unique build marker can identify a single-backend binary, but when
        # multiple backends appear in help/build output we cannot infer which one
        # a particular workload will select. Keep them visible, not selectable.
        selectable = advertised or (marker_observed and observed == {backend_id})
        rows.append({
            **item,
            "available": confirmed,
            "selectable": selectable,
            "evidence": "advertised" if advertised else "build_marker" if marker_observed else "unknown",
        })
    return {
        "engineId": str(engine_id or "external_engine"),
        "policy": get_engine_backend_policy(engine_id),
        "automaticSelection": {"id": "auto", "available": True, "selectable": True, "selection": "engine-owned"},
        "backends": rows,
        "evidence": [dict(item) for item in evidence if isinstance(item, dict)],
        "vendorInferenceUsed": False,
    }


def normalize_backend_id(value: Any) -> str:
    """Normalize a persisted/user backend identifier; unknown values remain explicit."""
    raw = str(value or "").strip().casefold().replace("-", "_")
    normalized = _ALIASES.get(raw, raw)
    return normalized if normalized == "auto" or normalized in BACKEND_IDS else normalized


def detect_backend_evidence(text: Any, source: str = "runtime-output") -> list[dict[str, str]]:
    """Return concrete backend markers without claiming that they are selected/working."""
    value = str(text or "").casefold()
    evidence: list[dict[str, str]] = []
    for backend_id, markers in _BACKEND_MARKERS:
        matched = next((marker for marker in markers if marker in value), None)
        if matched:
            evidence.append({
                "backendId": backend_id,
                "marker": matched,
                "source": str(source)[:64],
                "certainty": "marker-observed-not-runtime-verified",
            })
    return evidence


def parse_backend_option_choices(help_text: Any, option: str = "--backend") -> list[str]:
    """Parse only explicit inline choices from an engine's own help output."""
    source = str(help_text or "")
    escaped = re.escape(option)
    pattern = re.compile(rf"(?im)^\s*{escaped}(?:\s+|=)(?:\{{([^}}]+)\}}|\[([^\]]+)\])")
    match = pattern.search(source)
    if not match:
        return []
    raw = match.group(1) or match.group(2) or ""
    values = []
    for item in re.split(r"[,|/]", raw):
        candidate = normalize_backend_id(item.strip())
        if candidate in BACKEND_IDS and candidate not in values:
            values.append(candidate)
    return values


def resolve_engine_backend_request(
    requested: Any,
    *,
    advertised_options: set[str] | frozenset[str] = frozenset(),
    advertised_choices: list[str] | tuple[str, ...] = (),
    binary_evidence: list[dict[str, str]] | tuple[dict[str, str], ...] = (),
) -> dict[str, Any]:
    """Resolve an engine request without guessing flags or imposing a backend order.

    Auto delegates to the selected engine. An explicit backend is accepted only when
    the engine advertises an exact selection choice or a single build marker identifies
    that exact backend. No backend is inferred from the GPU vendor.
    """
    backend_id = normalize_backend_id(requested)
    if backend_id == "auto":
        return {"requestedBackend": "auto", "selection": "engine-managed", "args": [], "confirmed": False, "reason": "The selected engine keeps its own backend policy."}
    if backend_id not in BACKEND_IDS:
        raise ValueError(f"Unknown compute backend '{backend_id}'. Select Auto or a registered backend.")

    choices = {normalize_backend_id(item) for item in advertised_choices}
    options = {str(item).strip() for item in advertised_options}
    evidence_ids = {item.get("backendId") for item in binary_evidence if isinstance(item, dict)}

    if "--backend" in options and backend_id in choices:
        return {"requestedBackend": backend_id, "selection": "engine-flag", "args": ["--backend", backend_id], "confirmed": True, "reason": "The selected engine explicitly advertises this backend choice."}
    if evidence_ids == {backend_id}:
        return {"requestedBackend": backend_id, "selection": "engine-build-marker", "args": [], "confirmed": True, "reason": "The binary exposes a unique marker for the requested backend; no unadvertised flag is injected."}

    available = ", ".join(sorted(evidence_ids | choices)) or "none confirmed"
    raise RuntimeError(
        f"The selected engine has not confirmed backend '{backend_id}'. "
        f"Advertised/observed backends: {available}. Use Auto or choose an engine build that explicitly supports this backend."
    )


def _probe_torch_device_api(api: Any, device_api: str, backend_id: str, label: str, runtime_version: str = "") -> list[dict[str, Any]]:
    """Enumerate devices only through a concrete, callable PyTorch device API."""
    if api is None:
        return []
    is_available = getattr(api, "is_available", None)
    device_count = getattr(api, "device_count", None)
    get_properties = getattr(api, "get_device_properties", None)
    if not callable(is_available) or not callable(device_count):
        return []
    try:
        if not bool(is_available()):
            return []
        count = max(0, min(int(device_count()), 64))
    except Exception:
        return []
    devices: list[dict[str, Any]] = []
    for index in range(count):
        try:
            props = get_properties(index) if callable(get_properties) else None
        except Exception:
            props = None
        name = str(getattr(props, "name", f"{label} {index}")) if props is not None else f"{label} {index}"
        memory_bytes = 0
        if props is not None:
            for attribute in ("total_memory", "total_mem", "global_mem_size"):
                try:
                    memory_bytes = int(getattr(props, attribute, 0) or 0)
                except (TypeError, ValueError, OverflowError):
                    memory_bytes = 0
                if memory_bytes > 0:
                    break
        row: dict[str, Any] = {
            "index": index,
            "name": name[:160],
            "backendId": backend_id,
            "deviceApi": device_api,
        }
        # Prefer a device that the runtime explicitly identifies as discrete,
        # but never guess from vendor/name. If the property is absent, leave the
        # distinction unknown and preserve runtime enumeration as the tie-breaker.
        for attribute in ("integrated", "is_integrated", "isIntegrated"):
            try:
                integrated_value = getattr(props, attribute, None) if props is not None else None
            except Exception:
                integrated_value = None
            if isinstance(integrated_value, bool):
                row["integrated"] = integrated_value
                break
        if memory_bytes > 0:
            row["totalMemoryMb"] = memory_bytes // (1024 * 1024)
        if runtime_version:
            row["runtimeVersion"] = runtime_version[:64]
        devices.append(row)
    return devices


def probe_torch_runtime(torch_module: Any) -> dict[str, Any]:
    """Probe concrete PyTorch device APIs without inferring support from GPU vendor.

    CUDA and ROCm share PyTorch's ``torch.cuda`` namespace; ROCm is distinguished by
    ``torch.version.hip``. Intel XPU is enumerated only through ``torch.xpu`` when the
    installed PyTorch build exposes and initializes that API. Unknown CUDA namespaces
    remain explicitly unclassified instead of being mislabeled as NVIDIA CUDA.
    """
    cpu = {"id": "cpu", "available": True, "selectable": True, "evidence": "runtime_verified", "deviceApi": "cpu", "devices": []}
    report: dict[str, Any] = {
        "torchBackend": "cpu", "acceleratorAvailable": False,
        "computeBackends": [cpu], "cuda": False, "cudaDevices": [],
        "acceleratorDevices": [], "defaultDevice": "cpu",
    }
    version = getattr(torch_module, "version", None)
    cuda_version = str(getattr(version, "cuda", "") or "").strip()
    hip_version = str(getattr(version, "hip", "") or "").strip()
    xpu_version = str(getattr(version, "xpu", "") or "").strip()

    api_rows: list[tuple[str, str, str, str, Any]] = [
        ("cuda" if cuda_version else "rocm_hip" if hip_version else "unknown_accelerator",
         "cuda", "ROCm / HIP" if hip_version else "CUDA" if cuda_version else "PyTorch CUDA API",
         hip_version or cuda_version, getattr(torch_module, "cuda", None)),
        ("xpu", "xpu", "Intel XPU", xpu_version, getattr(torch_module, "xpu", None)),
    ]
    all_devices: list[dict[str, Any]] = []
    compute_backends: list[dict[str, Any]] = [cpu]
    cuda_devices: list[dict[str, Any]] = []
    for backend_id, device_api, label, runtime_version, api in api_rows:
        devices = _probe_torch_device_api(api, device_api, backend_id, label, runtime_version)
        if not devices:
            continue
        all_devices.extend(devices)
        if device_api == "cuda":
            cuda_devices.extend(devices)
        compute_backends.append({
            "id": backend_id,
            "label": label,
            "available": True,
            "selectable": True,
            "evidence": "runtime_verified" if backend_id != "unknown_accelerator" else "unknown",
            "deviceApi": device_api,
            "devices": devices,
            "runtimeVersion": runtime_version,
        })

    # Auto prefers a discrete device only when the runtime explicitly exposes that
    # property. Reported capacity is then a fit-oriented tie-breaker, not a speed
    # benchmark. If integrated/discrete status is unknown, runtime enumeration is
    # retained for ties; no GPU pools are summed and no vendor is ranked.
    def _auto_device_rank(item: dict[str, Any]) -> tuple[int, int]:
        integrated = item.get("integrated")
        device_class = 1 if integrated is False else -1 if integrated is True else 0
        capacity = int(item.get("totalMemoryMb", 0) or 0)
        return device_class, capacity

    all_devices.sort(key=_auto_device_rank, reverse=True)
    if all_devices:
        best = all_devices[0]
        api_prefix = "cuda" if best["deviceApi"] == "cuda" else best["deviceApi"]
        report.update({
            "torchBackend": best["backendId"],
            "acceleratorAvailable": True,
            "cuda": bool(cuda_devices),  # legacy PyTorch CUDA namespace compatibility
            "cudaDevices": cuda_devices,
            "acceleratorDevices": all_devices,
            "defaultDevice": f"{api_prefix}:{best['index']}",
            "computeBackends": compute_backends,
        })
    return report

def resolve_torch_training_device(
    requested_device: Any,
    force_cpu: bool,
    runtime_report: dict[str, Any],
) -> tuple[str, str]:
    """Return (PyTorch device string, canonical backend id) without silent fallback."""
    request = str(requested_device or "auto").strip().casefold()
    if force_cpu or request == "cpu":
        return "cpu", "cpu"

    legacy_devices = runtime_report.get("cudaDevices") if isinstance(runtime_report.get("cudaDevices"), list) else []
    devices = runtime_report.get("acceleratorDevices") if isinstance(runtime_report.get("acceleratorDevices"), list) else []
    if not devices and legacy_devices:
        legacy_backend = str(runtime_report.get("torchBackend") or "cuda")
        devices = [
            {**item, "backendId": legacy_backend, "deviceApi": "cuda"}
            for item in legacy_devices if isinstance(item, dict)
        ]
    backend_id = str(runtime_report.get("torchBackend") or "cpu")
    accelerator_available = bool(runtime_report.get("acceleratorAvailable") and devices)

    def to_torch_device(item: dict[str, Any]) -> tuple[str, str]:
        item_backend = str(item.get("backendId") or backend_id)
        item_api = str(item.get("deviceApi") or ("cuda" if item_backend in ("cuda", "rocm_hip", "unknown_accelerator") else item_backend))
        index = int(item.get("index", 0))
        return (f"cuda:{index}" if item_api == "cuda" else f"{item_api}:{index}"), item_backend

    if request in ("", "auto", "default", "engine_default"):
        if accelerator_available:
            default_device = str(runtime_report.get("defaultDevice") or "")
            if default_device:
                match = re.fullmatch(r"([a-z0-9_]+):(\d+)", default_device)
                if match:
                    candidate = next((item for item in devices if int(item.get("index", -1)) == int(match.group(2)) and str(item.get("deviceApi") or "cuda") == ("cuda" if match.group(1) == "cuda" else match.group(1))), None)
                    if candidate:
                        return to_torch_device(candidate)
            return to_torch_device(devices[0])
        return "cpu", "cpu"

    match = re.fullmatch(r"(cuda|rocm_hip|hip|rocm|xpu):(\d+)", request)
    if not match:
        raise ValueError(f"Unsupported Native Trainer device selection: {request}. This trainer supports Auto, CPU and detected PyTorch accelerator APIs.")
    requested_family = normalize_backend_id(match.group(1))
    index = int(match.group(2))
    if requested_family == "xpu":
        accepted = [item for item in devices if str(item.get("backendId")) == "xpu" and str(item.get("deviceApi")) == "xpu"]
    elif requested_family == "rocm_hip":
        accepted = [item for item in devices if str(item.get("backendId")) == "rocm_hip" and str(item.get("deviceApi")) == "cuda"]
    else:
        accepted = [item for item in devices if str(item.get("deviceApi") or "cuda") == "cuda" and str(item.get("backendId") or backend_id) in ("cuda", "rocm_hip", "unknown_accelerator")]
    selected = next((item for item in accepted if int(item.get("index", -1)) == index), None)
    if not accelerator_available or selected is None:
        raise RuntimeError(f"Selected accelerator device {request} is not available in the chosen Python environment.")
    return to_torch_device(selected)

