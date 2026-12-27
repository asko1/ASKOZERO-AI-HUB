from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_windows_ci_installs_test_dependencies_and_runs_complete_pytest_suites():
    workflow = (ROOT / ".github" / "workflows" / "build-windows-test.yml").read_text(encoding="utf-8")
    assert "requirements.lock" in workflow
    assert "--require-hashes -r requirements.lock" in workflow
    assert "npm ci --no-audit --no-fund" in workflow
    assert "package-lock.json" in workflow and "src-tauri/Cargo.lock" in workflow
    assert "tools/generate_build_locks.ps1" in workflow
    assert "Generate and verify dependency lockfiles" in workflow
    assert "python -m pytest -q -p no:cacheprovider tests" in workflow
    assert "python -m pytest -q -p no:cacheprovider compat/v0_4/tests" not in workflow
    assert "python tools/audit_localization.py --strict-ui" in workflow
    assert "node tools/audit_backend_localization.cjs" in workflow
    assert "node tools/run_node_contract_tests.cjs" in workflow
    assert "python tools/check_python_sources.py" in workflow
    assert "compat/v0_4" not in workflow
    assert "cargo test --locked --manifest-path src-tauri/Cargo.toml" in workflow
    assert "cargo check --locked --manifest-path src-tauri/Cargo.toml --target x86_64-pc-windows-msvc" in workflow


def test_windows_ci_does_not_create_release_installers():
    workflow = (ROOT / ".github" / "workflows" / "build-windows-test.yml").read_text(encoding="utf-8")
    assert "BUILD_RELEASE.bat" not in workflow
    assert "BUILD_INSTALLER.bat" not in workflow


def test_local_build_test_runs_the_same_rust_unit_tests_as_windows_ci():
    local = (ROOT / "tools" / "build_test.ps1").read_text(encoding="utf-8")
    workflow = (ROOT / ".github" / "workflows" / "build-windows-test.yml").read_text(encoding="utf-8")
    assert "(@('test') + $cargoLockArgs + @('--manifest-path', 'src-tauri\\Cargo.toml'))" in local
    assert "$cargoLockArgs = if (Test-Path -LiteralPath (Join-Path $Root 'src-tauri\\Cargo.lock')" in local
    assert "cargo test --locked --manifest-path src-tauri/Cargo.toml" in workflow
    assert local.index("npm.cmd' @('run', 'build')") < local.index("cargo.exe' (@('test')") < local.index("cargo.exe' (@('check')")


def test_release_bootstraps_missing_or_invalid_dependency_locks_before_packaging():
    release = (ROOT / "tools" / "build_release.ps1").read_text(encoding="utf-8-sig")
    for lock_name in ("package-lock.json", "src-tauri\\Cargo.lock", "requirements.lock"):
        assert lock_name in release
    assert "missingLocks.Count -gt 0 -or -not $requirementsLockHasHashes" in release
    assert "tools\\generate_build_locks.ps1" in release
    assert "Автоматическая генерация dependency lock-файлов не удалась" in release
    assert "--locked" in release
    assert "--hash=sha256:" in release



def test_python_syntax_check_excludes_bundled_runtime_and_build_scripts_use_it():
    checker = (ROOT / "tools" / "check_python_sources.py").read_text(encoding="utf-8")
    assert '"runtime_bundle"' in checker
    assert "iter_project_sources" in checker
    assert "tokenize.open" in checker
    assert "compile(source" in checker

    for relative in ("tools/build_test.ps1", "tools/build_release.ps1"):
        script = (ROOT / relative).read_text(encoding="utf-8-sig")
        assert "tools\\check_python_sources.py" in script
        assert "compileall" not in script
