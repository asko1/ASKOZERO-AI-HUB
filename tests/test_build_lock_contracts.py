from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_lock_generator_covers_all_three_dependency_managers():
    generator = (ROOT / "tools" / "generate_build_locks.ps1").read_text(encoding="utf-8-sig")
    assert "package-lock.json" in generator and "npm.cmd" in generator
    assert "Cargo.lock" in generator and "cargo.exe" in generator and "generate-lockfile" in generator
    assert "requirements.lock" in generator and "piptools" in generator and "compile" in generator
    assert "--generate-hashes" in generator and "pip-tools==7.7.0" in generator


def test_lock_resolver_pins_current_compatible_pip_tools_pair():
    generator = (ROOT / "tools" / "generate_build_locks.ps1").read_text(encoding="utf-8-sig")
    assert "pip==26.3.1" in generator
    assert "pip-tools==7.7.0" in generator
    assert "Resolver compatibility verified: pip 26.3.1 / pip-tools 7.7.0" in generator
    assert "pip-tools==7.5.2" not in generator

def test_build_scripts_prefer_hash_locked_python_and_npm_installs():
    for name in ("build_test.ps1", "build_release.ps1"):
        script = (ROOT / "tools" / name).read_text(encoding="utf-8-sig")
        assert "requirements.lock" in script
        assert "--require-hashes" in script
        assert "npm ci" not in script or "@('ci', '--no-audit', '--no-fund')" in script
        assert "npm install" in script
        assert "package-lock.json" in script

def test_rust_tests_use_locked_resolution_after_lockfile_exists():
    for name in ("build_test.ps1", "build_release.ps1"):
        script = (ROOT / "tools" / name).read_text(encoding="utf-8-sig")
        assert "Cargo.lock" in script
        assert "@('--locked')" in script



def test_release_bootstraps_missing_or_invalid_lockfiles_before_building():
    release = (ROOT / "tools" / "build_release.ps1").read_text(encoding="utf-8-sig")
    assert "package-lock.json" in release
    assert "src-tauri\\Cargo.lock" in release
    assert "requirements.lock" in release
    assert "missingLocks.Count -gt 0 -or -not $requirementsLockHasHashes" in release
    assert "tools\\generate_build_locks.ps1" in release
    assert "--require-hashes" in release
    assert "--locked" in release


def test_power_shell_lock_generator_uses_utf8_bom_for_windows_powershell_51():
    data = (ROOT / "tools" / "generate_build_locks.ps1").read_bytes()
    assert data.startswith(b"\xef\xbb\xbf")


def test_python_lock_generator_does_not_require_training_env_and_uses_atomic_output():
    generator = (ROOT / "tools" / "generate_build_locks.ps1").read_text(encoding="utf-8-sig")
    assert "training_env\\Scripts\\python.exe" not in generator
    assert ".venv\\Scripts\\python.exe" in generator
    assert "-m', 'piptools', 'compile'" in generator
    assert ".requirements.lock.generated-" in generator
    assert "Move-Item -LiteralPath $generatedLock -Destination $requirementsLock -Force" in generator
    assert "--generate-hashes" in generator


def test_test_and_release_builds_bootstrap_missing_or_invalid_lockfiles():
    for name in ("build_test.ps1", "build_release.ps1"):
        script = (ROOT / "tools" / name).read_text(encoding="utf-8-sig")
        assert "tools\\generate_build_locks.ps1" in script
        assert "requirementsLockHasHashes" in script
        assert "requirementsLockHasPins" in script
        assert "powershell.exe" in script
