"""ASKOZERO-managed ML package runtime for the built-in Native LoRA Trainer.

The CPython interpreter is bundled below the application's resource directory.
Only the large, version-pinned ML packages are installed on first use, into the
user-selected ASKOZERO workspace. No sibling training_env, system PATH edit,
registry lookup, or global Python installation is required at runtime.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

TRAINING_PYTHON_VERSION = "3.13.17"
TRAINING_TORCH_VERSION = "2.14.1"
TRAINING_PACKAGES = (
    "transformers==4.57.3",
    "peft==0.18.0",
    "safetensors==0.7.0",
    "accelerate==1.12.0",
)


def training_runtime_root(workspace: str | Path) -> Path:
    root = Path(workspace).expanduser().resolve()
    return root / "Training" / "Runtime"


def training_site_packages(workspace: str | Path) -> Path:
    return training_runtime_root(workspace) / "site-packages"


def _bundled_python_candidates() -> list[Path]:
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        executable = Path(sys.executable).resolve()
        # Release layout: <install-dir>/python-runtime/az_worker/az_worker.exe
        # sibling runtime: <install-dir>/training-runtime/python/python.exe
        if len(executable.parents) >= 3:
            candidates.append(executable.parents[2] / "training-runtime" / "python" / "python.exe")
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            frozen_root = Path(meipass).resolve()
            candidates.append(frozen_root.parent.parent / "training-runtime" / "python" / "python.exe")
    else:
        source_python = Path(__file__).resolve().parent
        candidates.extend((
            source_python / "runtime_bundle" / "training_runtime" / "python" / "python.exe",
            source_python.parent / "src-tauri" / "resources" / "training-runtime" / "python" / "python.exe",
        ))
    # Preserve order while removing equivalent Windows paths.
    unique: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = os.path.normcase(os.path.abspath(str(candidate)))
        if key not in seen:
            seen.add(key)
            unique.append(candidate)
    return unique


def resolve_bundled_training_python() -> str:
    for candidate in _bundled_python_candidates():
        if candidate.is_file():
            return str(candidate.resolve())
    return ""


def training_python_environment(workspace: str | Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    site_packages = str(training_site_packages(workspace))
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = site_packages + (os.pathsep + existing if existing else "")
    # The embedded CPython runtime is isolated and intentionally ignores
    # PYTHONPATH. Its app-local sitecustomize reads this explicit child-process
    # variable to expose ML packages stored under the selected data workspace.
    existing_managed = env.get("ASKOZERO_TRAINING_SITE_PACKAGES", "")
    env["ASKOZERO_TRAINING_SITE_PACKAGES"] = site_packages + (
        os.pathsep + existing_managed if existing_managed else ""
    )
    runtime_root = training_runtime_root(workspace)
    cache_root = runtime_root / "cache"
    hf_root = Path(workspace).expanduser().resolve() / "Training" / "ModelCache"
    env["PIP_CACHE_DIR"] = str(cache_root / "pip")
    env["HF_HOME"] = str(hf_root)
    env["HF_HUB_CACHE"] = str(hf_root / "hub")
    if extra:
        env.update(extra)
    return env


def _emit(message: str, callback: Callable[[str], None] | None = None) -> None:
    if callback:
        callback(message)
    else:
        print(message, flush=True)


def _probe_packages(python_executable: str, site_packages: Path, timeout: int = 45) -> tuple[bool, str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(site_packages) + (os.pathsep + existing if existing else "")
    existing_managed = env.get("ASKOZERO_TRAINING_SITE_PACKAGES", "")
    env["ASKOZERO_TRAINING_SITE_PACKAGES"] = str(site_packages) + (
        os.pathsep + existing_managed if existing_managed else ""
    )
    script = (
        "import json,sys; "
        "import torch,transformers,peft,safetensors,accelerate; "
        "print(json.dumps({'python':sys.version.split()[0], 'torch':torch.__version__, "
        "'transformers':transformers.__version__, 'peft':peft.__version__, "
        "'safetensors':safetensors.__version__, 'accelerate':accelerate.__version__}))"
    )
    try:
        result = subprocess.run(
            [python_executable, "-c", script], capture_output=True, text=True,
            errors="replace", timeout=timeout, env=env, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "ML import probe failed").strip()
        return False, detail[-4000:]
    try:
        info = json.loads(result.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        return False, "ML import probe returned invalid metadata."
    if info.get("python") != TRAINING_PYTHON_VERSION:
        return False, f"Bundled training Python must be {TRAINING_PYTHON_VERSION}; found {info.get('python')}."
    return True, json.dumps(info, ensure_ascii=False)


def _detect_torch_index() -> tuple[str, str]:
    """Use CUDA wheels only for an NVIDIA device; AMD/unknown devices use CPU safely."""
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            result = subprocess.run(
                [nvidia_smi, "-L"], capture_output=True, text=True,
                errors="replace", timeout=8, check=False,
            )
            if result.returncode == 0 and "GPU" in (result.stdout or ""):
                return "https://download.pytorch.org/whl/cu126", f"torch=={TRAINING_TORCH_VERSION}+cu126"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "https://download.pytorch.org/whl/cpu", f"torch=={TRAINING_TORCH_VERSION}+cpu"


def _run_pip_install(
    python_executable: str,
    target: Path,
    temp_root: Path,
    log_path: Path,
    callback: Callable[[str], None] | None = None,
    timeout: int = 60 * 60,
) -> None:
    index_url, torch_requirement = _detect_torch_index()
    command = [
        python_executable, "-m", "pip", "install",
        "--disable-pip-version-check", "--no-warn-script-location", "--no-cache-dir",
        "--target", str(target),
        "--index-url", index_url,
        "--extra-index-url", "https://pypi.org/simple",
        torch_requirement,
        *TRAINING_PACKAGES,
    ]
    env = os.environ.copy()
    # Do not let a previously configured workspace leak into the isolated pip
    # process; pip installs only into the explicit staging target below.
    env.pop("ASKOZERO_TRAINING_SITE_PACKAGES", None)
    env.update({
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
        "PIP_NO_CACHE_DIR": "1",
        "PIP_CACHE_DIR": str(temp_root / "pip-cache"),
        "TEMP": str(temp_root),
        "TMP": str(temp_root),
        "PYTHONNOUSERSITE": "1",
    })
    started = time.monotonic()
    result = subprocess.run(
        command, capture_output=True, text=True, errors="replace", timeout=timeout,
        env=env, check=False,
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        (result.stdout or "") + ("\n--- STDERR ---\n" + result.stderr if result.stderr else ""),
        encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "pip returned a non-zero exit code").strip()
        raise RuntimeError(
            "AZI-TRAIN-1002 — ASKOZERO could not prepare the built-in ML runtime. "
            "Check internet access and free disk space, then retry. Details: " + detail[-5000:]
        )
    _emit(f"[ASKOZERO TRAINING] Runtime packages installed in {time.monotonic() - started:.0f} seconds.", callback)


def ensure_managed_training_runtime(
    workspace: str | Path,
    python_executable: str | None = None,
    callback: Callable[[str], None] | None = None,
) -> str:
    """Prepare pinned CPU or NVIDIA-CUDA ML dependencies in the selected workspace.

    The Python interpreter itself is shipped with the application. Only the ML
    packages are installed lazily in an ASKOZERO-owned subdirectory of workspace.
    Existing models, datasets, checkpoints, and all other workspace files remain untouched.
    """
    workspace_path = Path(workspace).expanduser().resolve()
    if not workspace_path.exists() or not workspace_path.is_dir():
        raise FileNotFoundError("AZI-TRAIN-1001 — The selected ASKOZERO data workspace does not exist.")
    runtime_root = training_runtime_root(workspace_path)
    runtime_root.mkdir(parents=True, exist_ok=True)
    python_path = python_executable or resolve_bundled_training_python()
    if not python_path or not Path(python_path).is_file():
        raise FileNotFoundError(
            "AZI-TRAIN-1001 — The ASKOZERO-bundled training Python runtime is missing. "
            "Repair or reinstall the complete ASKOZERO application; do not install a separate training_env."
        )
    site_packages = training_site_packages(workspace_path)
    is_ready, details = _probe_packages(python_path, site_packages)
    if is_ready:
        _emit("[ASKOZERO TRAINING] Managed Python and ML packages are ready.", callback)
        return python_path

    free_bytes = shutil.disk_usage(workspace_path).free
    minimum_free = 4 * (1024 ** 3)
    if free_bytes < minimum_free:
        raise OSError(
            "AZI-TRAIN-1003 — The built-in training runtime needs at least 4 GB of free space "
            f"in the selected data workspace; available: {free_bytes / (1024 ** 3):.1f} GB."
        )

    staging = runtime_root / "site-packages.staging"
    backup = runtime_root / "site-packages.previous"
    temp_root = runtime_root / "install-temp"
    log_path = runtime_root / "training-runtime-install.log"
    for owned_path in (staging, backup, temp_root):
        if owned_path.exists():
            shutil.rmtree(owned_path)
    staging.mkdir(parents=True, exist_ok=False)
    temp_root.mkdir(parents=True, exist_ok=True)
    _emit(
        "[ASKOZERO TRAINING] Preparing the built-in training runtime. "
        "The first setup downloads the pinned ML packages; keep internet access enabled.",
        callback,
    )
    try:
        _run_pip_install(python_path, staging, temp_root, log_path, callback=callback)
        is_ready, details = _probe_packages(python_path, staging, timeout=90)
        if not is_ready:
            raise RuntimeError("AZI-TRAIN-1004 — Downloaded training packages failed the import check: " + details[-4000:])
        if site_packages.exists():
            site_packages.replace(backup)
        try:
            staging.replace(site_packages)
        except Exception:
            if backup.exists() and not site_packages.exists():
                backup.replace(site_packages)
            raise
        if backup.exists():
            shutil.rmtree(backup)
        marker = {
            "runtime": "asko-native-lora-v1",
            "python": TRAINING_PYTHON_VERSION,
            "torch": TRAINING_TORCH_VERSION,
            "packages": ["torch", *TRAINING_PACKAGES],
            "probe": json.loads(details),
        }
        (runtime_root / "managed-runtime.json").write_text(
            json.dumps(marker, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )
        _emit("[ASKOZERO TRAINING] Managed Native LoRA runtime is ready.", callback)
        return python_path
    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        if backup.exists() and not site_packages.exists():
            try:
                backup.replace(site_packages)
            except OSError:
                pass
        raise
    finally:
        if temp_root.exists():
            shutil.rmtree(temp_root, ignore_errors=True)
