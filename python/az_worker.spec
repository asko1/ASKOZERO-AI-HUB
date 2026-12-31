# PyInstaller onedir spec for the ASKOZERO headless worker.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve().parent
WORKER = ROOT / "python" / "az_worker.py"

# Headless image and training modules are imported on demand by az_worker.
datas = []
# The worker imports evaluator/image/training modules from the PYZ archive via
# hiddenimports below. Only these two files must remain physical data files:
# native_lora_trainer.py is executed by the user's training Python, and it imports
# compute_backends.py from the adjacent directory.
for module_name in ("compute_backends.py", "native_lora_trainer.py"):
    source = ROOT / "python" / module_name
    if source.is_file():
        datas.append((str(source), "python"))

binaries = []
hiddenimports = [
    # These are imported lazily by explicit worker task handlers.
    "image_runtime",
    "compute_backends",
    "runtime_intelligence",
    "training_runtime",
    "training_environment",
    "requests.adapters",
    "requests_toolbelt",
    "pypdf",
    "docx",
    "docx.oxml",
    "psutil",
    # Imported lazily by the launch-config evaluator; bundle explicitly.
    "launch_config_evaluator",
]
for package in ("PIL", "requests", "requests_toolbelt", "pypdf", "docx", "psutil"):
    try:
        package_datas, package_binaries, package_hidden = collect_all(package)
        datas += package_datas
        binaries += package_binaries
        hiddenimports += package_hidden
    except Exception:
        # A missing optional utility must not make unrelated worker modes
        # unbuildable; the build verification step checks the required imports.
        pass

analysis = Analysis(
    [str(WORKER)],
    pathex=[str(ROOT), str(ROOT / "python")],
    binaries=binaries,
    datas=datas,
    hiddenimports=sorted(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "unittest", "IPython", "matplotlib", "scipy", "torch", "transformers", "tkinter", "test", "pydoc_data"],
    noarchive=False,
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="az_worker",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
)
collection = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="az_worker",
)
