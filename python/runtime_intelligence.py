"""Dependency-free, evidence-based runtime capability and execution planner.

The planner never infers compute support from a GPU vendor or model name. Engine
help, runtime APIs and measured resource telemetry are the only capability evidence.
Unknown measurements stay unknown; separate GPU memory pools are never summed.
"""
from __future__ import annotations

import re
from typing import Any

try:
    from .compute_backends import build_engine_backend_report, detect_backend_evidence, parse_backend_option_choices
except ImportError:
    from compute_backends import build_engine_backend_report, detect_backend_evidence, parse_backend_option_choices


def inspect_engine_capabilities(engine_id: str, help_text: Any = "", runtime_output: Any = "") -> dict[str, Any]:
    help_value = str(help_text or "")
    output_value = str(runtime_output or "")
    options = sorted(set(re.findall(r"(?m)^\s*(--[A-Za-z0-9][A-Za-z0-9-]*)\b", help_value)))
    option_set = set(options)
    evidence = detect_backend_evidence(help_value, source="engine-help") + detect_backend_evidence(output_value, source="runtime-output")
    choices = parse_backend_option_choices(help_value)
    flags = {
        "backendSelection": "--backend" in option_set,
        "deviceSelection": bool(option_set & {"--device", "--main-gpu", "--gpu-device"}),
        "deviceEnumeration": bool(option_set & {"--list-devices", "--devices"}),
        "cpuOffload": "--offload-to-cpu" in option_set,
        "gpuMemoryBudget": "--max-vram" in option_set,
        "hostMemoryBudget": "--max-ram" in option_set,
        "parameterBackendSelection": "--params-backend" in option_set,
        "vaeTiling": "--vae-tiling" in option_set,
        "multiDeviceSplit": bool(option_set & {"--split-mode", "--tensor-split", "--device-split", "--rpc"}),
        "cpuExecution": "--cpu" in option_set or "cpu" in choices,
    }
    backends = build_engine_backend_report(
        engine_id,
        supported_backend_ids=choices,
        evidence=evidence,
    )
    return {
        "engineId": str(engine_id or "external_engine"),
        "helpAvailable": bool(help_value.strip()),
        "advertisedOptions": options,
        "advertisedBackendChoices": choices,
        "capabilities": flags,
        "backendReport": backends,
        "capabilityEvidence": "engine-help" if help_value.strip() else "unavailable",
        "vendorInferenceUsed": False,
    }


def plan_execution(
    task_kind: str,
    resources: dict[str, Any] | None,
    requirements: dict[str, Any] | None,
    engine_capabilities: dict[str, Any] | None,
) -> dict[str, Any]:
    """Return a conservative route hint; it never mutates settings or starts a process.

    Resource dictionaries may carry hostAvailableMb and gpuDevices[].freeMemoryMb.
    A free-memory value is trusted only when telemetry marks it measured. Requirements
    are considered only when the task adapter supplied positive numeric estimates.
    """
    resources = resources if isinstance(resources, dict) else {}
    requirements = requirements if isinstance(requirements, dict) else {}
    capabilities = engine_capabilities if isinstance(engine_capabilities, dict) else {}
    caps = capabilities.get("capabilities") if isinstance(capabilities.get("capabilities"), dict) else {}
    if bool(requirements.get("serverManaged")):
        return {"route": "server-managed", "status": "delegated", "confidence": "engine-owned", "reason": "The selected workflow server owns its model and device placement."}

    host_available = resources.get("hostAvailableMb")
    required_ram = requirements.get("requiredRamMb")
    host_known = isinstance(host_available, (int, float)) and host_available >= 0
    ram_required = isinstance(required_ram, (int, float)) and required_ram > 0
    if host_known and ram_required and host_available < required_ram:
        return {"route": "queue", "status": "not-enough-host-memory", "confidence": "measured", "reason": "Measured available host memory is below the adapter-provided task requirement."}

    gpu_devices = resources.get("gpuDevices") if isinstance(resources.get("gpuDevices"), list) else []
    required_vram = requirements.get("requiredVramMb")
    vram_required = isinstance(required_vram, (int, float)) and required_vram > 0
    measured_devices = [
        item for item in gpu_devices
        if isinstance(item, dict)
        and isinstance(item.get("freeMemoryMb"), (int, float))
        and item.get("memoryEvidence") == "measured"
    ]
    viable = [item for item in measured_devices if not vram_required or item["freeMemoryMb"] >= required_vram]
    # A host adapter ID is not interchangeable with an engine's device index/name.
    # Direct selection requires an explicit mapping supplied by the task adapter and
    # an engine option confirmed by the exact binary/runtime probe.
    mapped = [
        item for item in viable
        if str(item.get("engineDeviceId") or "").strip()
        and bool(caps.get("deviceSelection"))
    ]
    if mapped:
        chosen = max(mapped, key=lambda item: float(item["freeMemoryMb"]))
        return {"route": "gpu", "status": "ready", "confidence": "measured-and-mapped", "deviceId": chosen.get("engineDeviceId"), "hostAdapterId": chosen.get("id"), "reason": "Measured free memory meets the task estimate and the host adapter is explicitly mapped to an engine device."}
    if measured_devices and vram_required:
        if bool(caps.get("cpuOffload")) or bool(requirements.get("engineManagedPlacement")):
            return {"route": "hybrid", "status": "ready-with-offload", "confidence": "measured-engine-managed", "reason": "The measured GPU pools do not include a confirmed host-to-engine device mapping; the selected engine has an explicitly supported offload or managed-placement path."}
        if not viable:
            return {"route": "queue", "status": "not-enough-vram", "confidence": "measured", "reason": "No single measured GPU memory pool meets the adapter-provided task estimate, and this engine has no confirmed offload route."}
        return {"route": "engine-managed", "status": "unmapped-device", "confidence": "partial", "reason": "A measured GPU pool appears large enough, but no host-to-engine device mapping has been confirmed; preserve the engine's own selection policy."}
    if measured_devices and not vram_required:
        return {"route": "engine-managed", "status": "unmapped-device", "confidence": "partial", "reason": "An accelerator is measured, but the task adapter has not supplied an engine device mapping or a memory requirement. Preserve the engine's own placement policy."}

    if bool(requirements.get("cpuAllowed")) and bool(caps.get("cpuExecution") or requirements.get("cpuExecutionConfirmed")) and not gpu_devices:
        return {"route": "cpu", "status": "ready", "confidence": "capability-only", "reason": "No accelerator telemetry is available; the task adapter confirms a CPU execution path."}
    return {"route": "engine-managed", "status": "unknown-fit", "confidence": "unknown", "reason": "There is not enough measured resource and engine evidence to safely predict fit; preserve the engine's own placement policy."}
