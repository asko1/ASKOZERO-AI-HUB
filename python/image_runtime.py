"""Local image-generation runtime used by the ASKOZERO worker.

This module contains only the headless engine path; the former Tkinter
application shell is intentionally not imported by the worker.
"""
from __future__ import annotations

import os
import random
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:  # package import in tests/tools; direct import in the frozen Worker
    from .compute_backends import (
        detect_backend_evidence,
        normalize_backend_id,
        parse_backend_option_choices,
        resolve_engine_backend_request,
    )
except ImportError:
    from compute_backends import (
        detect_backend_evidence,
        normalize_backend_id,
        parse_backend_option_choices,
        resolve_engine_backend_request,
    )
try:  # capability planner is dependency-free and bundled with the Worker
    from .runtime_intelligence import inspect_engine_capabilities
except ImportError:
    from runtime_intelligence import inspect_engine_capabilities

DEFAULT_AZ_DIR = Path.home() / "ASKOZERO"
LEGACY_PGM_DIR = Path.home() / "ASKOZERO" / "PGM"
RESAMPLE_FILTER = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS


def _candidate_dirs(subpath: str = "") -> list[Path]:
    out: list[Path] = []
    seen: set[str] = set()
    for root in (DEFAULT_AZ_DIR, LEGACY_PGM_DIR):
        target = (root / subpath) if subpath else root
        key = str(target).lower()
        if key not in seen:
            seen.add(key)
            out.append(target)
    return out

def _is_missing_configured_path(raw_path: str) -> bool:
    """Return whether a configured path is blank or unavailable.

    Cloud-sync directory names and model filenames are not validity signals:
    a user-selected file is valid when the filesystem says it exists. The helper deliberately
    avoids filename/provider deny-lists.
    """
    cleaned = (raw_path or "").strip()
    if not cleaned:
        return True
    try:
        return not Path(cleaned).expanduser().exists()
    except (OSError, RuntimeError, ValueError):
        return True


def _supported_model_files(folder: Path) -> list[Path]:
    """List complete model files in one directory in deterministic order."""
    if not folder.is_dir():
        return []
    supported_extensions = {".safetensors", ".gguf", ".ckpt"}
    partial_suffixes = (".crdownload", ".part", ".tmp", ".download")
    try:
        entries = sorted(folder.iterdir(), key=lambda item: item.name.casefold())
    except OSError:
        return []
    return [
        item for item in entries
        if item.is_file()
        and item.suffix.casefold() in supported_extensions
        and not item.name.casefold().endswith(partial_suffixes)
    ]


def _engine_files_in(folder: Path) -> list[Path]:
    """Find supported sd-cli executable names in a selected engine folder."""
    names = ("sd-cli.exe", "sd.exe", "sd-cli", "sd")
    if not folder.is_dir():
        return []
    found = [folder / name for name in names]
    try:
        subfolders = sorted((item for item in folder.iterdir() if item.is_dir()), key=lambda item: item.name.casefold())
    except OSError:
        subfolders = []
    for subfolder in subfolders:
        if subfolder.name.casefold() == "llama":
            continue
        found.extend(subfolder / name for name in names[:2])
    return found

def _align_dimension(value: float) -> int:
    """Align a positive image dimension to the engine's 64-pixel grid."""
    return max(64, int(round(max(1.0, value) / 64.0) * 64))


def _oom_fallback_dimensions(width: int, height: int) -> list[tuple[int, int]]:
    """Return progressively smaller, aspect-preserving render sizes for GPU OOM recovery."""
    candidates: list[tuple[int, int]] = []
    seen = {(width, height)}
    for scale in (0.75, 0.5):
        candidate = (_align_dimension(width * scale), _align_dimension(height * scale))
        if candidate not in seen and candidate != (width, height) and candidate[0] <= width and candidate[1] <= height:
            candidates.append(candidate)
            seen.add(candidate)
    return candidates


def _is_gpu_memory_error(output: str) -> bool:
    """Identify explicit accelerator-memory allocation failures, not generic host OOMs."""
    low = (output or "").casefold()
    return (
        any(token in low for token in (
            "erroroutofdevicememory",
            "outofdevicememory",
            "out of device memory",
            "vk::device::allocatememory",
            "cuda out of memory",
            "hip out of memory",
            "hip error out of memory",
            "directml out of memory",
            "cl_out_of_resources",
            "out of video memory",
        ))
        or ("ggml_vulkan" in low and "failed to allocate" in low)
        or ("ggml_cuda" in low and "failed to allocate" in low)
        or ("ggml_hip" in low and "failed to allocate" in low)
        or ("ggml_sycl" in low and "failed to allocate" in low)
    )


def get_auto_cpu_threads() -> int:
    cores = os.cpu_count() or 4
    if cores <= 2:
        return 1
    if cores <= 4:
        return max(2, cores - 1)
    return max(4, cores - 2)

def load_cyrillic_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\tahomabd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\tahoma.ttf"]
    )
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()

class LocalImageEngine:
    """Vendor-neutral adapter for the selected local image engine executable.

    The executable owns backend selection by default. ASKOZERO only sends an explicit
    backend argument when that exact binary advertises a matching choice.
    """

    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self._proc_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._active_proc: subprocess.Popen | None = None
        self._cancelled = False
        self._paused = False
        self._pause_event = threading.Event()
        self._pause_event.set()
        self.engine_path = ""
        self.model_path = ""
        self.clip_path = ""
        self.text_encoder_path = ""
        self.vae_path = ""
        self.compute_backend = "auto"
        self.steps = 4
        self.cfg_scale = 1.0
        self.negative_prompt = ""
        self.vae_tiling = True
        self.clip_on_cpu = True
        self.vae_on_cpu = True
        self.flash_attn = False
        self.cpu_threads = get_auto_cpu_threads()
        self.vram_budget_gib = 0.0
        self.vram_reserve_gib: float | None = None  # legacy worker compatibility only
        self.ram_limit_gib = 0.0
        self._engine_options_cache: frozenset[str] | None = None
        self._engine_options_cache_key: tuple[str, int, int] | None = None
        self._engine_help_text = ""

    def configure(
        self,
        engine_path: str = "",
        model_path: str = "",
        use_vulkan: bool | None = None,
        compute_backend: str = "auto",
        clip_path: str = "",
        text_encoder_path: str = "",
        vae_path: str = "",
        steps: int = 4,
        cfg_scale: float = 1.0,
        negative_prompt: str = "",
        vae_tiling: bool = True,
        clip_on_cpu: bool = True,
        vae_on_cpu: bool = True,
        flash_attn: bool = False,
        cpu_threads: int = 0,
        vram_budget_gib: float = 0.0,
        vram_reserve_gib: float | None = None,
        ram_limit_gib: float = 0.0,
    ):
        # Preserve explicitly configured engine/model paths even when they are
        # temporarily unavailable. Resolution reports the exact failed path and
        # never silently substitutes another engine/model behind the user's back.
        self.engine_path = (engine_path or "").strip()
        self.model_path = (model_path or "").strip()
        self.clip_path = "" if _is_missing_configured_path(clip_path) else clip_path.strip()
        self.text_encoder_path = "" if _is_missing_configured_path(text_encoder_path) else text_encoder_path.strip()
        self.vae_path = "" if _is_missing_configured_path(vae_path) else vae_path.strip()
        # `use_vulkan` remains as a deprecated argument for old worker callers.
        # New configurations are backend-neutral and default to engine-managed Auto.
        requested_backend = normalize_backend_id(compute_backend)
        if use_vulkan is True and requested_backend == "auto":
            requested_backend = "vulkan"
        self.compute_backend = requested_backend
        self.steps = max(1, int(steps))
        self.cfg_scale = max(0.0, float(cfg_scale))
        self.negative_prompt = negative_prompt.strip()
        self.vae_tiling = bool(vae_tiling)
        self.clip_on_cpu = bool(clip_on_cpu)
        self.vae_on_cpu = bool(vae_on_cpu)
        self.flash_attn = bool(flash_attn)
        self.cpu_threads = max(0, int(cpu_threads))
        self.vram_budget_gib = max(0.0, min(64.0, float(vram_budget_gib)))
        self.vram_reserve_gib = (
            max(0.0, min(8.0, float(vram_reserve_gib)))
            if vram_reserve_gib is not None else None
        )
        self.ram_limit_gib = max(0.0, min(256.0, float(ram_limit_gib)))

    @staticmethod
    def _terminate_process_tree(proc: subprocess.Popen) -> str | None:
        """Stop sd-cli and every child it may have created, not just its PID."""
        if proc.poll() is not None:
            return None
        if sys.platform == "win32":
            try:
                kwargs: dict = {
                    "stdin": subprocess.DEVNULL,
                    "stdout": subprocess.DEVNULL,
                    "stderr": subprocess.DEVNULL,
                    "timeout": 8,
                    "check": False,
                }
                if hasattr(subprocess, "CREATE_NO_WINDOW"):
                    kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
                taskkill = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe")
                if not os.path.isfile(taskkill):
                    taskkill = "taskkill"
                subprocess.run([taskkill, "/PID", str(proc.pid), "/T", "/F"], **kwargs)
            except (OSError, subprocess.SubprocessError) as exc:
                tree_error = f"taskkill /T /F could not complete: {type(exc).__name__}: {exc}"
            else:
                tree_error = None
            try:
                proc.wait(timeout=5)
                return tree_error
            except subprocess.TimeoutExpired:
                pass
        try:
            proc.terminate()
            proc.wait(timeout=3)
            return None
        except Exception as terminate_error:
            try:
                proc.kill()
                proc.wait(timeout=3)
                return f"Forced direct-process kill was required after {type(terminate_error).__name__}."
            except Exception as kill_error:
                return f"Unable to confirm sd-cli exit (terminate={type(terminate_error).__name__}, kill={type(kill_error).__name__})."

    def _terminate_active_proc_locked(self):
        with self._proc_lock:
            proc = self._active_proc
        if proc is not None:
            self._terminate_process_tree(proc)

    def pause_active(self):
        """Запрашивает кооперативную паузу между строками вывода движка."""
        with self._state_lock:
            if self._cancelled:
                return
            self._paused = True
            self._pause_event.clear()

    def resume_active(self):
        with self._state_lock:
            self._paused = False
            self._pause_event.set()

    def is_paused(self) -> bool:
        with self._state_lock:
            return self._paused and not self._cancelled

    def wait_if_paused(self) -> bool:
        while self.is_paused():
            if self.is_cancelled():
                return False
            self._pause_event.wait(timeout=0.15)
        return not self.is_cancelled()

    def cancel_active(self):
        with self._state_lock:
            self._cancelled = True
            self._paused = False
            self._pause_event.set()
        self._terminate_active_proc_locked()

    def reset_run_flags(self):
        with self._state_lock:
            self._cancelled = False
            self._paused = False
            self._pause_event.set()

    def is_cancelled(self) -> bool:
        with self._state_lock:
            return self._cancelled

    @staticmethod
    def is_flux_model(model: Path | None) -> bool:
        return bool(model and "flux" in model.name.lower())

    @staticmethod
    def is_qwen_image_model(model: Path | None) -> bool:
        if model is None:
            return False
        return bool(re.search(r"qwen[._ -]?image", model.name, flags=re.IGNORECASE))

    def _find_qwen_aux_files(self, model: Path) -> tuple[Path | None, Path | None]:
        """Resolve Qwen Image 2.1's Qwen3-VL text encoder and matching VAE."""
        def explicit_file(raw: str, label: str) -> Path | None:
            if not raw:
                return None
            candidate = Path(raw).expanduser()
            if not candidate.is_file():
                raise FileNotFoundError(f"Указанный файл {label} не найден: {candidate}")
            return candidate.resolve()

        llm = explicit_file(self.text_encoder_path, "Qwen3-VL Text Encoder (--llm)")
        vae = explicit_file(self.vae_path, "Qwen Image 2.1 VAE (--vae)")
        search_dirs = [model.parent, self.base_dir / "models", *_candidate_dirs("models"), Path.cwd() / "models"]
        seen: set[Path] = set()
        for folder in search_dirs:
            try:
                resolved = folder.resolve() if folder.exists() else folder
            except (OSError, RuntimeError):
                resolved = folder
            if resolved in seen or not folder.is_dir():
                continue
            seen.add(resolved)
            try:
                entries = sorted(folder.iterdir(), key=lambda item: item.name.casefold())
            except OSError:
                continue
            for item in entries:
                if not item.is_file() or item.name.lower().endswith((".crdownload", ".tmp", ".part")):
                    continue
                normalized = item.name.casefold().replace("-", "_").replace(".", "_")
                suffix = item.suffix.casefold()
                if llm is None and suffix in {".gguf", ".safetensors", ".bin"} and "qwen3" in normalized and "vl" in normalized:
                    llm = item.resolve()
                if vae is None and suffix == ".safetensors" and "qwen_image_2_1_vae" in normalized:
                    vae = item.resolve()
                if llm is not None and vae is not None:
                    return llm, vae
        return llm, vae

    def _find_flux_aux_files(self, model: Path) -> tuple[Path | None, Path | None, Path | None]:
        def explicit_file(raw: str, label: str) -> Path | None:
            if not raw:
                return None
            candidate = Path(raw).expanduser()
            if not candidate.is_file():
                raise FileNotFoundError(f"Указанный файл {label} не найден: {candidate}")
            return candidate.resolve()

        clip_l = explicit_file(self.clip_path, "CLIP-L")
        t5_selected = explicit_file(self.text_encoder_path, "Text Encoder / T5")
        vae = explicit_file(self.vae_path, "VAE")
        dirs = [model.parent, self.base_dir / "models", *_candidate_dirs("models"), Path.cwd() / "models"]
        seen: set[Path] = set()
        t5_gguf = t5_safe = None
        for folder in dirs:
            try:
                resolved = folder.resolve() if folder.exists() else folder
            except Exception:
                resolved = folder
            if resolved in seen or not folder.is_dir():
                continue
            seen.add(resolved)
            for item in sorted(folder.iterdir()):
                if not item.is_file() or item.name.lower().endswith((".crdownload", ".tmp", ".part")):
                    continue
                low = item.name.lower()
                if clip_l is None and "clip_l" in low and low.endswith(".safetensors"):
                    clip_l = item
                elif t5_selected is None and "t5" in low:
                    if low.endswith(".gguf") and t5_gguf is None:
                        t5_gguf = item
                    elif low.endswith(".safetensors") and t5_safe is None:
                        t5_safe = item
                elif vae is None and low.endswith(".safetensors") and "clip" not in low and (low in ("ae.safetensors", "flux_ae.safetensors") or "ae" in low):
                    vae = item
        return clip_l, (t5_selected or t5_gguf or t5_safe), vae

    def resolve_binary(self) -> Path | None:
        # An explicit file or folder is authoritative. If it is unavailable,
        # return None instead of silently running a different executable found
        # elsewhere on the machine.
        if self.engine_path:
            configured = Path(self.engine_path).expanduser()
            candidates = [configured] if configured.is_file() else _engine_files_in(configured)
            for candidate in candidates:
                try:
                    if candidate.is_file():
                        return candidate.resolve()
                except (OSError, RuntimeError):
                    continue
            return None

        candidates: list[Path] = []
        for folder in (self.base_dir / "engine", *_candidate_dirs("engine")):
            candidates.extend(_engine_files_in(folder))

        for name in ("sd-cli.exe", "sd.exe", "sd-cli", "sd"):
            found = shutil.which(name)
            if found:
                candidates.append(Path(found))

        seen: set[str] = set()
        for candidate in candidates:
            key = str(candidate).casefold()
            if key in seen:
                continue
            seen.add(key)
            try:
                if candidate.is_file():
                    return candidate.resolve()
            except (OSError, RuntimeError):
                continue
        return None

    def resolve_model(self) -> Path | None:
        # A configured model path is authoritative. Accepting a directory is
        # convenient for model folders, but never silently fall back to another
        # model when the selected file/folder is missing or invalid.
        if self.model_path:
            configured = Path(self.model_path).expanduser()
            if configured.is_file():
                if configured.suffix.casefold() in {".safetensors", ".gguf", ".ckpt"}:
                    return configured.resolve()
                return None
            if configured.is_dir():
                files = _supported_model_files(configured)
                if files:
                    return files[0].resolve()
            return None

        model_dirs = [self.base_dir / "models", *_candidate_dirs("models"), Path.cwd() / "models"]
        unique_dirs: list[Path] = []
        seen_dirs: set[str] = set()
        for folder in model_dirs:
            key = str(folder).casefold()
            if key not in seen_dirs:
                seen_dirs.add(key)
                unique_dirs.append(folder)

        # Keep the existing preferred FLUX fallback, but compare names
        # case-insensitively and only in directories that actually exist.
        for folder in unique_dirs:
            try:
                if folder.is_dir():
                    for item in folder.iterdir():
                        if item.is_file() and item.name.casefold() == "flux1-schnell-q4_k_s.gguf":
                            return item.resolve()
            except OSError:
                continue

        for folder in unique_dirs:
            files = _supported_model_files(folder)
            if files:
                return files[0].resolve()
        return None

    @staticmethod
    def _api_dimensions(target_w: int, target_h: int) -> tuple[int, int]:
        # No ASKOZERO resolution ceiling: keep the requested size aligned to the
        # engine's 64-pixel grid. The selected engine/model may reject unsupported
        # dimensions or run out of memory; that is an upstream/runtime constraint.
        aw = max(64, int(round(max(1, target_w) / 64.0) * 64))
        ah = max(64, int(round(max(1, target_h) / 64.0) * 64))
        return aw, ah

    @staticmethod
    def _fit_to_target(src_path: Path, target_w: int, target_h: int) -> Image.Image:
        with Image.open(src_path) as opened:
            rgb = opened.convert("RGB")
        if (rgb.width, rgb.height) == (target_w, target_h):
            return rgb
        scale = max(target_w / max(1, rgb.width), target_h / max(1, rgb.height))
        nw = max(1, int(round(rgb.width * scale)))
        nh = max(1, int(round(rgb.height * scale)))
        scaled = rgb.resize((nw, nh), RESAMPLE_FILTER)
        left = max(0, (nw - target_w) // 2)
        top = max(0, (nh - target_h) // 2)
        return scaled.crop((left, top, left + target_w, top + target_h))

    @staticmethod
    def _prepare_init_image(init_path: Path, out_init: Path, api_w: int, api_h: int) -> Path | None:
        try:
            fitted = LocalImageEngine._fit_to_target(init_path, api_w, api_h)
            out_init.parent.mkdir(parents=True, exist_ok=True)
            fitted.save(out_init, format="PNG")
            return out_init
        except Exception:
            return None

    def _render_status_card(self, width: int, height: int, title: str, details: list[str]) -> Image.Image:
        work_w = min(width, 1280)
        aspect = width / max(1, height)
        work_h = max(240, int(round(work_w / aspect))) if aspect >= 1.0 else min(height, 720)
        if aspect < 1.0:
            work_w = max(240, int(round(work_h * aspect)))

        img = Image.new("RGB", (work_w, work_h), (13, 18, 25))
        draw = ImageDraw.Draw(img)
        draw.rectangle([16, 16, work_w - 16, work_h - 16], outline=(46, 111, 98), width=2)

        title_font = load_cyrillic_font(20, bold=True)
        body_font = load_cyrillic_font(15, bold=False)
        y = 34
        draw.text((34, y), title, fill=(122, 196, 178), font=title_font)
        y += 32
        for line in details:
            draw.text((34, y), line[:115], fill=(216, 224, 234), font=body_font)
            y += 24
            if y > work_h - 36:
                break

        return img.resize((width, height), RESAMPLE_FILTER) if (work_w, work_h) != (width, height) else img

    def _supported_engine_options(self, binary: Path) -> frozenset[str]:
        """Read CLI help once per executable identity and expose only advertised options."""
        try:
            stat = binary.stat()
            cache_key = (str(binary.resolve()), stat.st_mtime_ns, stat.st_size)
        except OSError:
            cache_key = (str(binary), 0, 0)
        if self._engine_options_cache is not None and self._engine_options_cache_key == cache_key:
            return self._engine_options_cache

        options: set[str] = set()
        run_kwargs: dict = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
            "errors": "replace",
            "timeout": 8,
            "check": False,
        }
        if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            run_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        try:
            result = subprocess.run([str(binary), "--help"], **run_kwargs)
            help_text = result.stdout or ""
            self._engine_help_text = help_text
            options = set(re.findall(r"(?m)^\s*(--[A-Za-z0-9][A-Za-z0-9-]*)\b", help_text))
        except (OSError, subprocess.SubprocessError, ValueError):
            # Older/custom engines may not expose help non-interactively. In that case
            # retain the engine's own defaults rather than sending guessed flags.
            options = set()
            self._engine_help_text = ""
        self._engine_options_cache = frozenset(options)
        self._engine_options_cache_key = cache_key
        return self._engine_options_cache

    def _build_cmd(
        self,
        binary: Path,
        model: Path,
        prompt: str,
        api_w: int,
        api_h: int,
        seed: int,
        raw_out: Path,
        aux_files: tuple[Path | None, Path | None, Path | None],
        init_img: Path | None = None,
        strength: float = 0.65,
        opt_level: int = 1,
        max_vram_budget_gib: float | None = None,
        max_vram_reserve_gib: float | None = None,
        max_ram_gib: float | None = None,
        offload_to_cpu: bool = False,
        backend_args: tuple[str, ...] | list[str] = (),
    ) -> list[str]:
        clip_l, t5xxl, vae = aux_files
        is_flux = self.is_flux_model(model)
        is_qwen_image = self.is_qwen_image_model(model)
        uses_diffusion_model = is_flux or is_qwen_image
        cmd = [
            str(binary),
            *(["--diffusion-model", str(model)] if uses_diffusion_model else ["-m", str(model)]),
            "-p", prompt,
            "--steps", str(self.steps),
            "--cfg-scale", f"{self.cfg_scale:g}",
            "-W", str(api_w), "-H", str(api_h),
            "-s", str(seed), "-o", str(raw_out),
        ]
        if is_qwen_image:
            # Qwen Image 2.1 uses Qwen3-VL as its language conditioner, not CLIP/T5.
            if t5xxl:
                cmd.extend(["--llm", str(t5xxl)])
            if vae:
                cmd.extend(["--vae", str(vae)])
            if self.negative_prompt:
                cmd.extend(["-n", self.negative_prompt])
        elif is_flux:
            for flag, path_obj in (("--clip_l", clip_l), ("--t5xxl", t5xxl), ("--vae", vae)):
                if path_obj:
                    cmd.extend([flag, str(path_obj)])
        elif self.negative_prompt:
            cmd.extend(["-n", self.negative_prompt])

        if init_img is not None and init_img.is_file():
            cmd.extend(["--init-img", str(init_img), "--strength", f"{max(0.05, min(0.99, strength)):.2f}"])

        if self.cpu_threads > 0:
            cmd.extend(["-t", str(self.cpu_threads)])

        if max_vram_budget_gib is not None and max_vram_budget_gib > 0:
            # Positive stable-diffusion.cpp values set the managed per-device VRAM budget.
            cmd.extend(["--max-vram", f"{max_vram_budget_gib:g}"])
        elif max_vram_reserve_gib is not None and max_vram_reserve_gib > 0:
            # Legacy callers may still pass a negative-budget reserve. New ASKOZERO
            # builds use the positive budget path above instead.
            cmd.extend(["--max-vram", f"-{max_vram_reserve_gib:g}"])
        if max_ram_gib is not None and max_ram_gib > 0:
            cmd.extend(["--max-ram", f"{max_ram_gib:g}"])
        if offload_to_cpu:
            cmd.append("--offload-to-cpu")
        if backend_args:
            cmd.extend(str(item) for item in backend_args)

        if opt_level >= 1:
            for enabled, flag in ((self.clip_on_cpu, "--clip-on-cpu"), (self.vae_tiling, "--vae-tiling"), (self.vae_on_cpu, "--vae-on-cpu")):
                if enabled:
                    cmd.append(flag)
            if self.flash_attn:
                cmd.append("--flash-attn")
        return cmd

    @staticmethod
    def _parse_stage_and_progress(line: str, total_steps: int) -> tuple[float | None, str | None]:
        low = line.lower()

        if any(k in low for k in ("loading tensors", "loading model", "load weights")):
            return 10.0, "Загрузка весов модели"
        if any(k in low for k in ("get_learned_conditioning", "conditioning", "encode prompt", "t5xxl", "clip_l")):
            return 28.0, "Кодирование текста (CLIP / T5)"
        if any(k in low for k in ("sampling using", "generate_image", "img2img")):
            return 36.0, "Инициализация латентов"

        step_match = re.search(r"\bstep\s+(\d+)\s*/\s*(\d+)\b", line, flags=re.IGNORECASE)
        if step_match:
            cur, tot = int(step_match.group(1)), max(1, int(step_match.group(2)))
            pct = 38.0 + (cur / tot) * 46.0
            return min(84.0, pct), f"Диффузия: шаг {cur}/{tot}"

        if total_steps > 0:
            slash_match = re.search(r"\b(\d+)\s*/\s*(\d+)\b", line)
            if slash_match:
                cur, tot = int(slash_match.group(1)), int(slash_match.group(2))
                if tot == total_steps and 0 <= cur <= tot:
                    pct = 38.0 + (cur / max(1, tot)) * 46.0
                    return min(84.0, pct), f"Диффузия: шаг {cur}/{tot}"

        if any(k in low for k in ("decode_first_stage", "vae decode", "decoding latents")):
            return 88.0, "Декодирование VAE"
        if any(k in low for k in ("save image", "saving output")):
            return 94.0, "Сохранение результата"

        pct_match = re.search(r"(\d{1,3}(?:\.\d+)?)\s*%", line)
        if pct_match:
            val = float(pct_match.group(1))
            if 0.0 <= val <= 100.0:
                return min(95.0, val * 0.95), None

        return None, None

    def _run_streaming_proc(self, cmd: list[str], cwd: Path, log_cb=None, progress_cb=None) -> tuple[int, str, str]:
        run_kwargs: dict = {
            "cwd": str(cwd),
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
            "bufsize": 1,
            "errors": "replace",
        }
        if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            run_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

        # A stop can race with engine initialization. Never launch sd-cli if
        # cancellation was already requested before this boundary.
        if self.is_cancelled():
            return -1, "", "cancelled"

        proc = subprocess.Popen(cmd, **run_kwargs)
        with self._proc_lock:
            self._active_proc = proc
        tail_lines: list[str] = []
        stop_reason = "completed"

        # Close the remaining check/spawn/register race: if Stop arrived while
        # CreateProcess was running, terminate this process tree immediately.
        if self.is_cancelled():
            stop_reason = "cancelled"
            termination_detail = self._terminate_process_tree(proc)
            if termination_detail:
                tail_lines.append(f"[cancel] {termination_detail}")
        try:
            if proc.stdout is not None:
                for raw_line in proc.stdout:
                    if self.is_cancelled():
                        stop_reason = "cancelled"
                        break
                    if self.is_paused():
                        while self.is_paused() and not self.is_cancelled():
                            self._pause_event.wait(timeout=0.2)
                        if self.is_cancelled():
                            stop_reason = "cancelled"
                            break
                    clean = raw_line.strip()
                    if not clean:
                        continue
                    tail_lines.append(clean)
                    if len(tail_lines) > 25:
                        tail_lines.pop(0)

                    pct, stage_name = self._parse_stage_and_progress(clean, self.steps)
                    if (pct is not None or stage_name is not None) and progress_cb:
                        progress_cb(pct, stage_name)

                    low = clean.lower()
                    if log_cb and any(k in low for k in ("error", "failed", "invalid", "unknown argument", "out of memory", "step ")):
                        log_cb(f"[sd-cli] {clean[:180]}")

            if (stop_reason in ("cancelled", "paused") or self.is_cancelled()) and proc.poll() is None:
                stop_reason = "cancelled" if self.is_cancelled() else stop_reason
                termination_detail = self._terminate_process_tree(proc)
                if termination_detail:
                    tail_lines.append(f"[cancel] {termination_detail}")
            rc = proc.wait(timeout=10) if proc.poll() is None else proc.returncode
        finally:
            with self._proc_lock:
                if self._active_proc is proc:
                    self._active_proc = None

        return rc, "\n".join(tail_lines), stop_reason

    def generate(
        self,
        prompt: str,
        output_path: Path,
        style_ru: str = "Концепт-арт",
        width: int = 1280,
        height: int = 720,
        fixed_seed: int = 0,
        init_image_path: Path | None = None,
        strength: float = 0.65,
        is_edit_mode: bool = False,
        log_cb=None,
        progress_cb=None,
        event_cb=None,
    ) -> tuple[Path, str, bool, int, str]:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        seed = fixed_seed if fixed_seed > 0 else random.randint(100_000, 999_999_999)
        api_w, api_h = self._api_dimensions(width, height)

        binary = self.resolve_binary()
        model = self.resolve_model()

        missing_components: list[str] = []
        aux_files: tuple[Path | None, Path | None, Path | None] = (None, None, None)
        is_qwen_image = self.is_qwen_image_model(model)
        is_flux = self.is_flux_model(model)
        if model is not None and is_qwen_image:
            qwen_llm, qwen_vae = self._find_qwen_aux_files(model)
            # Preserve the existing triple contract: slot 2 is Qwen3-VL for Qwen,
            # T5 for FLUX. The command builder maps the slot by detected family.
            aux_files = (None, qwen_llm, qwen_vae)
            if not qwen_llm:
                missing_components.append("Qwen3VL-8B-Instruct GGUF/SafeTensors (--llm, поле «Текстовый энкодер»)")
            if not qwen_vae:
                missing_components.append("qwen_image_2.1_vae_bf16.safetensors (--vae)")
            if missing_components and log_cb:
                log_cb("[QWEN IMAGE ERR] Не найдены обязательные компоненты Qwen Image 2.1: " + ", ".join(missing_components))
        elif model is not None and is_flux:
            aux_files = self._find_flux_aux_files(model)
            clip_l, t5xxl, vae = aux_files
            if not clip_l:
                missing_components.append("clip_l.safetensors (--clip_l)")
            if not t5xxl:
                missing_components.append("t5xxl_*.gguf / .safetensors (--t5xxl)")
            if not vae:
                missing_components.append("ae.safetensors (--vae)")
            if missing_components and log_cb:
                log_cb("[FLUX ERR] Не найдены компоненты FLUX: " + ", ".join(missing_components))

        last_exit_code: int | None = None
        last_output_tail = ""
        last_failure = "Движок не вернул диагностические данные"
        last_failure_is_gpu_oom = False
        if binary is not None and model is not None and not missing_components:
            if progress_cb:
                progress_cb(4.0, "Подготовка входных параметров")
            raw_out = output_path.with_name(f"{output_path.stem}_raw.png")
            prep_init = (
                self._prepare_init_image(init_image_path, output_path.with_name(f"{output_path.stem}_init.png"), api_w, api_h)
                if init_image_path and init_image_path.is_file()
                else None
            )
            if init_image_path is not None and init_image_path.is_file() and prep_init is None:
                return output_path, "Не удалось подготовить исходное изображение; редактирование остановлено без перехода к генерации с нуля", False, seed, "init_image_prepare_failed"
            mode_lbl = "Auto" if self.compute_backend == "auto" else self.compute_backend
            arch_lbl = "Qwen Image 2.1" if is_qwen_image else ("FLUX" if is_flux else "SD")
            op_lbl = "EDIT" if is_edit_mode else ("IMG2IMG" if prep_init else "GEN")
            str_lbl = f" str={strength:.2f}" if prep_init else ""
            if log_cb:
                log_cb(
                    f"[RENDER] {binary.name} [{mode_lbl}/{arch_lbl}/{op_lbl}{str_lbl}] | {model.name} | "
                    f"{api_w}x{api_h} -> {width}x{height} | steps={self.steps} cfg={self.cfg_scale:g} t={self.cpu_threads} seed={seed}"
                )

            opt_levels = [1, 0] if (self.vae_tiling or self.clip_on_cpu or self.vae_on_cpu or self.flash_attn) else [0]
            try:
                supported_options = self._supported_engine_options(binary)
                capability_report = inspect_engine_capabilities("stable-diffusion.cpp", self._engine_help_text)
                if log_cb:
                    caps = capability_report.get("capabilities", {})
                    enabled_caps = ", ".join(key for key, enabled in caps.items() if enabled) or "engine-managed defaults"
                    log_cb(f"[RUNTIME] Engine capabilities verified from this sd-cli help: {enabled_caps}.")
                binary_backend_evidence = detect_backend_evidence(self._engine_help_text, source="engine-help")
                advertised_backend_choices = parse_backend_option_choices(self._engine_help_text)
                backend_resolution = resolve_engine_backend_request(
                    self.compute_backend,
                    advertised_options=supported_options,
                    advertised_choices=advertised_backend_choices,
                    binary_evidence=binary_backend_evidence,
                )
                backend_args = backend_resolution["args"]
                if log_cb:
                    detected = sorted({item["backendId"] for item in binary_backend_evidence})
                    detected_label = ", ".join(detected) if detected else "not reported by binary help"
                    log_cb(
                        f"[BACKEND] Policy: {backend_resolution['selection']}; "
                        f"requested: {backend_resolution['requestedBackend']}; "
                        f"build evidence: {detected_label}. {backend_resolution['reason']}"
                    )
                    if is_qwen_image:
                        qwen_llm = aux_files[1]
                        qwen_vae = aux_files[2]
                        log_cb(
                            "[COMPONENTS] Qwen Image 2.1 mapping: "
                            f"--diffusion-model={model.name}; "
                            f"--llm={qwen_llm.name if qwen_llm else 'missing'}; "
                            f"--vae={qwen_vae.name if qwen_vae else 'missing'}. CLIP is not used."
                        )
                    if is_qwen_image and "--offload-to-cpu" not in supported_options:
                        log_cb("[QWEN IMAGE WARN] Engine help does not advertise --offload-to-cpu; loading may exceed available VRAM.")
                # Apply only memory controls explicitly advertised by the selected engine.
                # A zero value means automatic engine budgeting; never invent unsupported flags.
                max_vram_budget = (
                    self.vram_budget_gib
                    if self.vram_budget_gib > 0 and "--max-vram" in supported_options
                    else None
                )
                # Preserve the old negative-reserve CLI contract only for older
                # app/worker combinations that still explicitly send that option.
                max_vram_reserve = (
                    self.vram_reserve_gib
                    if self.vram_budget_gib <= 0 and self.vram_reserve_gib is not None
                    and self.vram_reserve_gib > 0 and "--max-vram" in supported_options
                    else None
                )
                max_ram_budget = (
                    self.ram_limit_gib
                    if self.ram_limit_gib > 0 and "--max-ram" in supported_options
                    else None
                )
                if log_cb and max_vram_budget is not None:
                    log_cb(f"[RESOURCE] Requested managed GPU memory budget: {max_vram_budget:g} GiB (--max-vram {max_vram_budget:g}).")
                if log_cb and (self.vram_budget_gib > 0 or (self.vram_reserve_gib or 0) > 0) and "--max-vram" not in supported_options:
                    log_cb("[RESOURCE] Selected engine does not advertise --max-vram; GPU memory budgeting remains engine-managed.")
                if log_cb and self.ram_limit_gib > 0 and "--max-ram" not in supported_options:
                    log_cb("[RESOURCE] Selected engine does not advertise --max-ram; host RAM budgeting remains engine-managed.")
                render_sizes = [(api_w, api_h), *_oom_fallback_dimensions(api_w, api_h)]
                used_fallback_size: tuple[int, int] | None = None
                attempted_sizes: list[tuple[int, int]] = []
                fallback_init_paths: list[Path] = []

                for size_index, (render_w, render_h) in enumerate(render_sizes):
                    attempted_sizes.append((render_w, render_h))
                    if size_index > 0:
                        used_fallback_size = (render_w, render_h)
                        if event_cb:
                            event_cb("imageVramFallback", render_w, render_h)
                        elif log_cb:
                            log_cb(
                                f"[VRAM FALLBACK] GPU memory is insufficient at {attempted_sizes[-2][0]}x{attempted_sizes[-2][1]}; "
                                f"retrying at {render_w}x{render_h} and resizing the final file to {width}x{height}."
                            )

                    retry_at_smaller_size = False
                    attempt_init = prep_init
                    if prep_init is not None and (render_w, render_h) != (api_w, api_h):
                        attempt_init = output_path.with_name(f"{output_path.stem}_init_{render_w}x{render_h}.png")
                        attempt_init_path = attempt_init
                        attempt_init = self._prepare_init_image(init_image_path, attempt_init_path, render_w, render_h)
                        if attempt_init is not None:
                            fallback_init_paths.append(attempt_init)
                        if attempt_init is None:
                            return output_path, "Не удалось подготовить исходное изображение для уменьшенного разрешения; редактирование остановлено", False, seed, "init_image_prepare_failed"
                    for lvl in opt_levels:
                        retry_less_optimized = False
                        if not self.wait_if_paused():
                            return output_path, "Отменено пользователем", False, seed, "cancelled"
                        base_offload = (is_qwen_image and "--offload-to-cpu" in supported_options) or (size_index > 0 and "--offload-to-cpu" in supported_options)
                        can_retry_offload = "--offload-to-cpu" in supported_options and not base_offload
                        # CPU-only execution is a last-resort path for Auto mode,
                        # and only when this exact engine help advertises CPU as a
                        # valid backend choice. Explicit user backend preferences
                        # are never silently overridden.
                        can_retry_cpu_backend = (
                            self.compute_backend == "auto"
                            and "--backend" in supported_options
                            and "cpu" in advertised_backend_choices
                        )
                        offload_attempt = 0
                        cpu_backend_attempt = 0
                        while True:
                            raw_out.unlink(missing_ok=True)
                            use_cpu_offload = not bool(cpu_backend_attempt) and (base_offload or bool(offload_attempt))
                            active_backend_args = ["--backend", "cpu"] if cpu_backend_attempt else backend_args
                            cmd = self._build_cmd(
                                binary, model, prompt, render_w, render_h, seed, raw_out, aux_files,
                                init_img=attempt_init, strength=strength, opt_level=lvl,
                                max_vram_budget_gib=max_vram_budget,
                                max_vram_reserve_gib=max_vram_reserve,
                                max_ram_gib=max_ram_budget,
                                offload_to_cpu=use_cpu_offload,
                                backend_args=active_backend_args,
                            )
                            if log_cb and offload_attempt:
                                log_cb(f"[RUNTIME RETRY] GPU allocation failed at {render_w}x{render_h}; retrying the same resolution with the engine-advertised CPU offload option. Quality and requested dimensions are unchanged.")
                            if log_cb and cpu_backend_attempt:
                                log_cb(f"[RUNTIME RETRY] GPU and CPU-offload placement could not fit at {render_w}x{render_h}; retrying the same resolution on the engine-advertised CPU backend. This may be slower; quality and requested dimensions are unchanged.")
                            rc, out_tail, stop_reason = self._run_streaming_proc(cmd, binary.parent, log_cb=log_cb, progress_cb=progress_cb)
                            last_exit_code = rc
                            last_output_tail = out_tail[-1800:]
                            runtime_backend_evidence = detect_backend_evidence(out_tail, source="generation-output")
                            if log_cb and runtime_backend_evidence:
                                observed = ", ".join(sorted({item["backendId"] for item in runtime_backend_evidence}))
                                log_cb(f"[BACKEND] Runtime output contains backend marker(s): {observed}. This is observed evidence, not a standalone benchmark.")
                            last_failure = f"sd-cli завершился с кодом {rc}"
                            last_failure_is_gpu_oom = False
                            if stop_reason in ("cancelled", "paused"):
                                return output_path, ("На паузе" if stop_reason == "paused" else "Отменено"), False, seed, stop_reason

                            if rc == 0 and raw_out.is_file() and raw_out.stat().st_size > 2048:
                                if progress_cb:
                                    progress_cb(96.5, f"Масштабирование в {width}x{height}")
                                self._fit_to_target(raw_out, width, height).save(output_path, format="PNG")
                                if progress_cb:
                                    progress_cb(100.0, "Кадр готов")
                                observed_backends = sorted({item["backendId"] for item in runtime_backend_evidence})
                                src_label = f"{binary.name} / {observed_backends[0]}" if len(observed_backends) == 1 else f"{binary.name} / engine default"
                                if used_fallback_size is not None:
                                    if event_cb:
                                        event_cb("imageVramFallbackSuccess", render_w, render_h)
                                    elif log_cb:
                                        log_cb(
                                            f"[VRAM FALLBACK SUCCESS] Image generated at {render_w}x{render_h} "
                                            f"and resized to {width}x{height}."
                                        )
                                    src_label += f" / VRAM fallback {render_w}x{render_h} -> {width}x{height}"
                                elif offload_attempt and log_cb:
                                    log_cb("[RUNTIME RETRY SUCCESS] Original resolution succeeded using the engine's CPU offload path.")
                                if cpu_backend_attempt:
                                    if log_cb:
                                        log_cb("[RUNTIME RETRY SUCCESS] Original resolution succeeded using the engine's CPU backend.")
                                    src_label += " / CPU backend fallback"
                                return output_path, src_label, True, seed, "ok"

                            if _is_gpu_memory_error(out_tail):
                                last_failure_is_gpu_oom = True
                                tried = ", ".join(f"{w}x{h}" for w, h in attempted_sizes)
                                last_failure = (
                                    "Недостаточно видеопамяти для выбранного разрешения. "
                                    f"Проверены внутренние размеры: {tried}. "
                                    "Уменьшите разрешение или используйте более лёгкую/квантованную модель."
                                )
                                if can_retry_offload and offload_attempt == 0:
                                    offload_attempt = 1
                                    continue
                                if can_retry_cpu_backend and cpu_backend_attempt == 0:
                                    cpu_backend_attempt = 1
                                    continue
                                if size_index < len(render_sizes) - 1:
                                    retry_at_smaller_size = True
                                break

                            low_tail = out_tail.casefold()
                            if any(m in low_tail for m in ("unknown argument", "unrecognized option", "invalid option", "invalid parameter")):
                                if prep_init is not None and ("--init-img" in low_tail or "--strength" in low_tail):
                                    if log_cb:
                                        log_cb("[IMG2IMG ERR] Текущая сборка sd-cli не поддерживает необходимые параметры исходного изображения; запрос остановлен без text-to-image fallback.")
                                    return output_path, "Движок не поддерживает редактирование/референс с исходным изображением", False, seed, "unsupported_img2img"
                                if lvl > 0:
                                    retry_less_optimized = True
                                    break

                            if out_tail:
                                if not last_failure_is_gpu_oom:
                                    last_failure = f"{last_failure}. Вывод движка: {out_tail[-900:]}"
                                if log_cb:
                                    log_cb(f"[RENDER ERR] {out_tail[-900:]}")
                            break
                        if retry_at_smaller_size or not retry_less_optimized:
                            break
                        # Only an engine-rejected optional flag permits retrying with
                        # the less aggressive command profile. Other failures stop.
                    if retry_at_smaller_size:
                        continue
                    break
            except Exception as exc:
                last_failure = f"Не удалось выполнить sd-cli: {type(exc).__name__}: {exc}"
                if log_cb:
                    log_cb(f"[RENDER EXC] {last_failure}")
            finally:
                raw_out.unlink(missing_ok=True)
                if prep_init is not None:
                    prep_init.unlink(missing_ok=True)
                for fallback_init in locals().get("fallback_init_paths", []):
                    fallback_init.unlink(missing_ok=True)

        missing_parts = []
        if binary is None:
            if self.engine_path:
                missing_parts.append(f"не найден sd-cli.exe по указанному пути: {self.engine_path}")
            else:
                missing_parts.append(f"не найден sd-cli.exe (проверьте {self.base_dir / 'engine'})")
        if model is None:
            if self.model_path:
                missing_parts.append(f"не найден поддерживаемый файл модели по указанному пути: {self.model_path}")
            else:
                missing_parts.append(f"не найден файл модели (проверьте {self.base_dir / 'models'})")
        if missing_components:
            family = "Qwen Image 2.1" if is_qwen_image else "FLUX"
            missing_parts.append(f"не хватает обязательных компонентов {family}: " + ", ".join(missing_components))

        # Do not place a diagnostic placeholder in the output directory: it can be
        # mistaken for a generated image by users and downstream dataset tools.
        output_path.unlink(missing_ok=True)
        if missing_parts:
            detail = "Не найдены компоненты: " + "; ".join(missing_parts)
            if log_cb:
                log_cb(f"[RENDER NOT READY] {detail}")
            return output_path, detail, False, seed, "missing_components"
        detail = last_failure if binary is not None and model is not None else "Генератор не смог определить причину сбоя"
        if last_exit_code is not None:
            detail += f" (exit code: {last_exit_code})"
        if last_output_tail and not last_failure_is_gpu_oom:
            detail += f". Последний вывод: {last_output_tail[-900:]}"
        return output_path, detail, False, seed, "render_failed"

# Backward-compatible import name. New code should use LocalImageEngine; the old
# name is retained for existing tests, user scripts and release compatibility.
LocalVulkanEngine = LocalImageEngine
