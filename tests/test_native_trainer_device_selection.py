"""Tests for truthful, dynamically discovered Native Trainer device selection."""
from python.native_lora_trainer import resolve_training_device


def test_auto_uses_first_cuda_device_when_available():
    assert resolve_training_device("auto", False, True, 2) == "cuda:0"


def test_auto_uses_cpu_when_cuda_is_unavailable():
    assert resolve_training_device("auto", False, False, 0) == "cpu"


def test_cpu_selection_overrides_cuda_availability():
    assert resolve_training_device("cpu", False, True, 2) == "cpu"


def test_legacy_cpu_flag_overrides_device_selection():
    assert resolve_training_device("cuda:1", True, True, 2) == "cpu"


def test_cuda_selection_supports_any_detected_index_not_only_first_eight():
    assert resolve_training_device("cuda:8", False, True, 9) == "cuda:8"


def test_explicit_missing_cuda_device_fails_instead_of_silently_falling_back():
    try:
        resolve_training_device("cuda:8", False, True, 2)
    except RuntimeError as error:
        assert "not available" in str(error)
    else:
        raise AssertionError("An unavailable CUDA index must be rejected")


def test_native_trainer_compatibility_wrapper_accepts_detected_xpu_api():
    assert resolve_training_device("xpu:1", False, True, 2, torch_backend="xpu") == "xpu:1"
