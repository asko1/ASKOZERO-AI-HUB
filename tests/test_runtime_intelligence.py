from python.runtime_intelligence import inspect_engine_capabilities, plan_execution


def test_engine_capability_report_uses_only_advertised_options_and_observed_backends():
    report = inspect_engine_capabilities(
        "stable-diffusion.cpp",
        "CLI Options:\n  --offload-to-cpu enable CPU offload\n  --max-vram <n>\n  --backend {cpu,vulkan}\n  --list-devices\n",
        "ggml_vulkan backend initialized",
    )
    assert report["capabilities"]["cpuOffload"] is True
    assert report["capabilities"]["gpuMemoryBudget"] is True
    assert report["capabilities"]["deviceEnumeration"] is True
    assert report["capabilities"]["multiDeviceSplit"] is False
    assert report["backendReport"]["vendorInferenceUsed"] is False
    rows = {item["id"]: item for item in report["backendReport"]["backends"]}
    assert rows["vulkan"]["available"] is True
    assert rows["cuda"]["available"] is False


def test_runtime_plan_does_not_infer_free_vram_or_sum_separate_devices():
    caps = {"capabilities": {"cpuOffload": False}}
    resources = {"gpuDevices": [
        {"id": "gpu0", "freeMemoryMb": 3000, "memoryEvidence": "measured"},
        {"id": "gpu1", "freeMemoryMb": 3000, "memoryEvidence": "measured"},
    ]}
    result = plan_execution("image", resources, {"requiredVramMb": 5000}, caps)
    assert result["route"] == "queue"
    assert result["status"] == "not-enough-vram"


def test_runtime_plan_selects_one_measured_gpu_when_fit_is_confirmed():
    result = plan_execution(
        "image",
        {"gpuDevices": [{"id": "gpu1", "engineDeviceId": "Vulkan0", "freeMemoryMb": 9000, "memoryEvidence": "measured"}]},
        {"requiredVramMb": 7000},
        {"capabilities": {"deviceSelection": True}},
    )
    assert result["route"] == "gpu"
    assert result["deviceId"] == "Vulkan0"
    assert result["hostAdapterId"] == "gpu1"
    assert result["confidence"] == "measured-and-mapped"


def test_runtime_plan_does_not_queue_when_resources_are_unknown():
    result = plan_execution("image", {}, {"requiredVramMb": 6000}, {"capabilities": {}})
    assert result["route"] == "engine-managed"
    assert result["confidence"] == "unknown"


def test_runtime_plan_delegates_remote_video_workflow_to_server():
    result = plan_execution("video", {}, {"serverManaged": True}, {})
    assert result["route"] == "server-managed"
    assert result["confidence"] == "engine-owned"


def test_cpu_fallback_requires_confirmed_cpu_execution_capability():
    no_cpu = plan_execution("training", {}, {"cpuAllowed": True}, {"capabilities": {}})
    has_cpu = plan_execution("training", {}, {"cpuAllowed": True}, {"capabilities": {"cpuExecution": True}})
    assert no_cpu["route"] == "engine-managed"
    assert has_cpu["route"] == "cpu"


def test_runtime_planner_never_maps_host_gpu_to_engine_device_by_name_or_index_guess():
    result = plan_execution(
        "image",
        {"gpuDevices": [{"id": "host-adapter-0", "freeMemoryMb": 12000, "memoryEvidence": "measured"}]},
        {"requiredVramMb": 6000},
        {"capabilities": {"deviceSelection": True}},
    )
    assert result["route"] == "engine-managed"
    assert result["status"] == "unmapped-device"
