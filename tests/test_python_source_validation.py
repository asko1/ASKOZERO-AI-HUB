import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CHECKER_PATH = ROOT / "tools" / "check_python_sources.py"
SPEC = importlib.util.spec_from_file_location("asko_python_source_checker", CHECKER_PATH)
CHECKER = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(CHECKER)


def test_source_discovery_excludes_bundled_cpython_standard_library(tmp_path):
    python_root = tmp_path / "python"
    owned = python_root / "native_module.py"
    bundled_stdlib = python_root / "runtime_bundle" / "training_runtime" / "python" / "Lib" / "typing.py"
    owned.parent.mkdir(parents=True)
    bundled_stdlib.parent.mkdir(parents=True)
    owned.write_text("VALUE = 1\n", encoding="utf-8")
    bundled_stdlib.write_text("type Callback = int\n", encoding="utf-8")

    discovered = list(CHECKER.iter_project_sources(python_root))

    assert discovered == [owned]
    assert bundled_stdlib not in discovered


def test_project_source_check_compiles_without_creating_bytecode(tmp_path):
    source = tmp_path / "module.py"
    source.write_text("def answer():\n    return 42\n", encoding="utf-8")

    CHECKER.check_source(source)

    assert not (tmp_path / "__pycache__").exists()


def test_project_source_check_reports_syntax_errors():
    source = ROOT / "python" / "az_worker.py"
    CHECKER.check_source(source)
