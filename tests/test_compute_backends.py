from types import SimpleNamespace
import unittest

from python.compute_backends import (
    BACKEND_CATALOG,
    BACKEND_IDS,
    build_engine_backend_report,
    detect_backend_evidence,
    get_engine_backend_policy,
    normalize_backend_id,
    parse_backend_option_choices,
    probe_torch_runtime,
    resolve_engine_backend_request,
    resolve_torch_training_device,
)


class FakeCudaApi:
    def __init__(self, available=True, devices=1):
        self.available = available
        self.devices = devices

    def is_available(self):
        return self.available

    def device_count(self):
        return self.devices

    def get_device_properties(self, index):
        return SimpleNamespace(name=f"Adapter {index}", total_memory=8 * 1024**3)


class FakeXpuApi:
    def __init__(self, available=True, devices=1):
        self.available = available
        self.devices = devices

    def is_available(self):
        return self.available

    def device_count(self):
        return self.devices

    def get_device_properties(self, index):
        return SimpleNamespace(name=f"XPU Adapter {index}", total_memory=16 * 1024**3)


class ComputeBackendRegistryTests(unittest.TestCase):
    def test_catalog_contains_identifiers_without_a_global_priority(self):
        self.assertEqual(BACKEND_IDS, {item["id"] for item in BACKEND_CATALOG})
        self.assertNotIn("priority", " ".join(str(item) for item in BACKEND_CATALOG).lower())
        self.assertEqual(normalize_backend_id("engine_default"), "auto")
        self.assertEqual(normalize_backend_id("hip"), "rocm_hip")

    def test_backend_detection_requires_specific_build_or_runtime_markers(self):
        self.assertEqual(detect_backend_evidence("GPU acceleration available; CUDA or Vulkan may be supported"), [])
        evidence = detect_backend_evidence("ggml_vulkan backend initialized; ggml_hip device")
        self.assertEqual({item["backendId"] for item in evidence}, {"vulkan", "rocm_hip"})
        self.assertTrue(all(item["certainty"] == "marker-observed-not-runtime-verified" for item in evidence))

    def test_engine_report_does_not_infer_backends_from_gpu_brand_or_catalog(self):
        report = build_engine_backend_report("stable-diffusion.cpp")
        self.assertEqual(report["automaticSelection"]["id"], "auto")
        self.assertFalse(report["vendorInferenceUsed"])
        self.assertFalse(any(row["available"] for row in report["backends"]))
        self.assertEqual(get_engine_backend_policy("video_workflow_server")["selection"], "server_owned")

    def test_engine_report_marks_only_advertised_or_observed_backend(self):
        report = build_engine_backend_report(
            "stable-diffusion.cpp",
            supported_backend_ids=["rocm", "cuda"],
            evidence=detect_backend_evidence("ggml_vulkan"),
        )
        confirmed = {row["id"] for row in report["backends"] if row["available"]}
        self.assertEqual(confirmed, {"cuda", "rocm_hip", "vulkan"})
        vulkan = next(row for row in report["backends"] if row["id"] == "vulkan")
        self.assertEqual(vulkan["evidence"], "build_marker")

    def test_multiple_build_markers_are_visible_but_not_individually_selectable(self):
        report = build_engine_backend_report(
            "stable-diffusion.cpp",
            evidence=detect_backend_evidence("ggml_cuda ggml_vulkan"),
        )
        rows = {row["id"]: row for row in report["backends"]}
        self.assertTrue(rows["cuda"]["available"])
        self.assertTrue(rows["vulkan"]["available"])
        self.assertFalse(rows["cuda"]["selectable"])
        self.assertFalse(rows["vulkan"]["selectable"])

    def test_parse_engine_advertised_choices(self):
        help_text = "  --backend {cpu,cuda,rocm_hip,vulkan}  Select backend\n"
        self.assertEqual(parse_backend_option_choices(help_text), ["cpu", "cuda", "rocm_hip", "vulkan"])
        self.assertEqual(parse_backend_option_choices("--backend <name>"), [])

    def test_auto_delegates_to_engine_and_never_injects_vendor_default(self):
        resolved = resolve_engine_backend_request("auto", binary_evidence=detect_backend_evidence("ggml_cuda"))
        self.assertEqual(resolved["selection"], "engine-managed")
        self.assertEqual(resolved["args"], [])
        self.assertFalse(resolved["confirmed"])

    def test_explicit_backend_is_forwarded_only_when_engine_advertises_exact_choice(self):
        resolved = resolve_engine_backend_request(
            "rocm_hip", advertised_options={"--backend"},
            advertised_choices=["cpu", "rocm_hip"],
        )
        self.assertEqual(resolved["args"], ["--backend", "rocm_hip"])
        self.assertTrue(resolved["confirmed"])

    def test_explicit_backend_is_rejected_when_not_verified(self):
        with self.assertRaisesRegex(RuntimeError, "has not confirmed backend"):
            resolve_engine_backend_request("vulkan", advertised_options={"--backend"}, advertised_choices=["cpu", "cuda"])

    def test_cuda_and_rocm_are_distinguished_using_pytorch_runtime_metadata(self):
        cuda = SimpleNamespace(cuda=FakeCudaApi(), version=SimpleNamespace(cuda="12.4", hip=None))
        hip = SimpleNamespace(cuda=FakeCudaApi(), version=SimpleNamespace(cuda=None, hip="6.2"))
        self.assertEqual(probe_torch_runtime(cuda)["torchBackend"], "cuda")
        hip_report = probe_torch_runtime(hip)
        self.assertEqual(hip_report["torchBackend"], "rocm_hip")
        self.assertEqual(hip_report["computeBackends"][1]["deviceApi"], "cuda")
        self.assertEqual(hip_report["cudaDevices"][0]["totalMemoryMb"], 8192)

    def test_unclassified_torch_accelerator_is_not_mislabeled_as_cuda(self):
        report = probe_torch_runtime(SimpleNamespace(
            cuda=FakeCudaApi(), version=SimpleNamespace(cuda=None, hip=None),
        ))
        self.assertEqual(report["torchBackend"], "unknown_accelerator")
        self.assertTrue(report["acceleratorAvailable"])
        self.assertEqual(report["computeBackends"][1]["evidence"], "unknown")
        device, backend = resolve_torch_training_device("cuda:0", False, report)
        self.assertEqual(device, "cuda:0")
        self.assertEqual(backend, "unknown_accelerator")

    def test_training_device_maps_rocm_to_torch_cuda_namespace_without_mislabeling(self):
        report = probe_torch_runtime(SimpleNamespace(
            cuda=FakeCudaApi(), version=SimpleNamespace(cuda=None, hip="6.2"),
        ))
        device, backend = resolve_torch_training_device("rocm_hip:0", False, report)
        self.assertEqual(device, "cuda:0")
        self.assertEqual(backend, "rocm_hip")

    def test_pytorch_xpu_is_detected_only_when_the_xpu_api_reports_devices(self):
        xpu = SimpleNamespace(
            cuda=FakeCudaApi(available=False),
            xpu=FakeXpuApi(available=True, devices=2),
            version=SimpleNamespace(cuda=None, hip=None, xpu="2.7"),
        )
        report = probe_torch_runtime(xpu)
        self.assertEqual(report["torchBackend"], "xpu")
        self.assertEqual(report["defaultDevice"], "xpu:0")
        self.assertEqual([item["deviceApi"] for item in report["acceleratorDevices"]], ["xpu", "xpu"])
        self.assertEqual(report["acceleratorDevices"][0]["totalMemoryMb"], 16384)
        self.assertFalse(report["cuda"])
        self.assertEqual(resolve_torch_training_device("xpu:1", False, report), ("xpu:1", "xpu"))

    def test_auto_selects_largest_reported_accelerator_without_summing_memory_pools(self):
        report = probe_torch_runtime(SimpleNamespace(
            cuda=FakeCudaApi(devices=1),
            xpu=FakeXpuApi(devices=1),
            version=SimpleNamespace(cuda="12.4", hip=None, xpu="2.7"),
        ))
        self.assertEqual(report["defaultDevice"], "xpu:0")
        self.assertEqual(resolve_torch_training_device("auto", False, report), ("xpu:0", "xpu"))
        self.assertEqual(report["acceleratorDevices"][0]["totalMemoryMb"], 16384)
        self.assertEqual(report["acceleratorDevices"][1]["totalMemoryMb"], 8192)

    def test_auto_prefers_discrete_device_only_when_runtime_reports_integrated_status(self):
        cuda = FakeCudaApi(devices=1)
        cuda.get_device_properties = lambda index: SimpleNamespace(
            name="Discrete adapter", total_memory=8 * 1024**3, integrated=False,
        )
        xpu = FakeXpuApi(devices=1)
        xpu.get_device_properties = lambda index: SimpleNamespace(
            name="Integrated adapter", total_memory=32 * 1024**3, integrated=True,
        )
        report = probe_torch_runtime(SimpleNamespace(
            cuda=cuda, xpu=xpu,
            version=SimpleNamespace(cuda="12.4", hip=None, xpu="2.7"),
        ))
        self.assertEqual(report["defaultDevice"], "cuda:0")
        self.assertEqual(report["acceleratorDevices"][0]["integrated"], False)
        self.assertEqual(report["acceleratorDevices"][1]["integrated"], True)

    def test_xpu_selection_is_rejected_when_only_cuda_api_is_available(self):
        report = probe_torch_runtime(SimpleNamespace(
            cuda=FakeCudaApi(),
            xpu=FakeXpuApi(available=False),
            version=SimpleNamespace(cuda="12.4", hip=None, xpu=None),
        ))
        with self.assertRaisesRegex(RuntimeError, "not available"):
            resolve_torch_training_device("xpu:0", False, report)

    def test_training_device_never_silently_falls_back_when_selected_accelerator_missing(self):
        report = probe_torch_runtime(SimpleNamespace(
            cuda=FakeCudaApi(available=False), version=SimpleNamespace(cuda=None, hip=None),
        ))
        self.assertEqual(resolve_torch_training_device("auto", False, report), ("cpu", "cpu"))
        with self.assertRaisesRegex(RuntimeError, "not available"):
            resolve_torch_training_device("cuda:0", False, report)


if __name__ == "__main__":
    unittest.main()
