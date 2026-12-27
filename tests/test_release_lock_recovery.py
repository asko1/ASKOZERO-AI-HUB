from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseLockRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = (ROOT / "tools" / "build_release.ps1").read_text(encoding="utf-8-sig")

    def test_release_preflight_runs_before_expensive_build_steps(self):
        self.assertIn("function Assert-ReleaseOutputAccess", self.script)
        self.assertIn("Assert-ReleaseOutputAccess", self.script)
        preflight = self.script.index("Assert-ReleaseOutputAccess\n    Write-Host")
        tools_check = self.script.index("Write-Stage '[1/7] Проверка инструментов сборки'")
        self.assertLess(preflight, tools_check)

    def test_build_lock_is_claimed_only_after_exclusive_handle_is_opened(self):
        acquire = self.script.split("function Acquire-ReleaseBuildLock", 1)[1].split("function Release-ReleaseBuildLock", 1)[0]
        release = self.script.split("function Release-ReleaseBuildLock", 1)[1].split("function Test-ReleaseDirectoryWritable", 1)[0]
        self.assertLess(acquire.index("[System.IO.File]::Open"), acquire.index("$script:BuildLockStream = $stream"))
        self.assertIn("$script:BuildLockPath = $null", acquire)
        self.assertIn("[System.IO.FileShare]::None", acquire)
        self.assertNotIn("Remove-Item", release, "A released lock file must remain to avoid a file-handle race.")

    def test_existing_successful_setup_is_preserved_until_new_setup_passes_smoke_test(self):
        finalizer = (ROOT / "tools" / "finalize_release_output.ps1").read_text(encoding="utf-8-sig")
        smoke = self.script.index("verify_installed_setup.ps1")
        finalize = self.script.index("$finalizer = Join-Path $PSScriptRoot 'finalize_release_output.ps1'")
        self.assertLess(smoke, finalize)
        self.assertIn("Existing successful deliverables are preserved", self.script)
        self.assertIn("function Remove-LegacyReleaseArtifacts", self.script)
        self.assertIn("$pendingPath", finalizer)
        self.assertIn("[System.IO.File]::Replace($pendingPath, $canonicalPath, $backupPath, $true)", finalizer)
        self.assertIn("Get-FileHash", finalizer)
        self.assertIn("Remove-LegacyReleaseArtifacts", self.script[finalize:])

    def test_release_output_finalizer_publishes_one_canonical_setup_and_checksum(self):
        finalizer = (ROOT / "tools" / "finalize_release_output.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("$canonicalName = 'ASKOZEROAIHub_Setup.exe'", finalizer)
        self.assertIn("$publishedExecutables.Count -ne 1", finalizer)
        self.assertIn("SHA256SUMS.txt", finalizer)
        self.assertIn("$pendingPath", finalizer)
        self.assertIn("Get-FileHash", finalizer)
        self.assertNotIn("Compress-Archive", finalizer)

    def test_release_finalizer_preserves_unknown_files_and_normalizes_only_release_artifacts(self):
        finalizer = (ROOT / "tools" / "finalize_release_output.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("$releaseOutput", finalizer)
        self.assertIn("$canonicalPath", finalizer)
        self.assertIn("$checksumPath", finalizer)
        self.assertIn("@('.exe', '.msi', '.zip', '.sha256')", finalizer)
        self.assertNotIn("Remove-Item -LiteralPath $ProjectRoot", finalizer)
        self.assertNotIn("Remove-Item -LiteralPath (Join-Path $ProjectRoot 'src-tauri'", finalizer)

    def test_release_files_are_published_through_same_volume_atomic_replace(self):
        finalizer = (ROOT / "tools" / "finalize_release_output.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("$pendingPath", finalizer)
        self.assertIn("[System.IO.File]::Replace($pendingPath, $canonicalPath, $backupPath, $true)", finalizer)
        self.assertIn("[System.IO.File]::Move($pendingPath, $canonicalPath)", finalizer)
        self.assertIn("$pendingHash", finalizer)

    def test_only_one_canonical_setup_and_checksum_are_published(self):
        finalizer = (ROOT / "tools" / "finalize_release_output.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("$InstallerFileName", self.script)
        self.assertIn("$ReleaseOutputDirectory", self.script)
        self.assertIn("SHA256SUMS.txt", finalizer)
        self.assertIn("$publishedExecutables.Count -ne 1", finalizer)
        self.assertNotIn("$stagedAppExe", self.script)
        self.assertNotIn("$portableZipStaging", self.script)
        self.assertNotIn("Compress-Archive", self.script)
        self.assertNotIn("Publish-ReleaseDirectory", self.script)

    def test_generated_compiler_caches_are_cleaned_only_after_setup_worker_smoke_passes(self):
        smoke = self.script.index("verify_installed_setup.ps1")
        cargo_clean = self.script.index("cargo.exe' @('clean'")
        self.assertLess(smoke, cargo_clean)
        cleanup = self.script[cargo_clean:]
        self.assertIn("src-tauri\\target", cleanup)
        self.assertIn("python\\build-dist", cleanup)
        self.assertIn("python\\build-work", cleanup)
        self.assertIn("python\\runtime_bundle", cleanup)
        self.assertNotIn("training_env", cleanup)
        self.assertNotIn("ASKOZERO_DATA", cleanup)

    def test_release_output_finalizer_limits_cleanup_to_known_artifact_extensions(self):
        finalizer = (ROOT / "tools" / "finalize_release_output.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("$releaseOutput", finalizer)
        self.assertIn("$canonicalPath", finalizer)
        self.assertIn("$checksumPath", finalizer)
        self.assertIn("@('.exe', '.msi', '.zip', '.sha256')", finalizer)
        self.assertNotIn("Remove-Item -LiteralPath $ProjectRoot", finalizer)
        self.assertNotIn("Remove-Item -LiteralPath (Join-Path $ProjectRoot 'D:\\ASKOZERO_DATA')", finalizer)

    def test_release_preflight_checks_read_only_and_locked_output_files(self):
        self.assertIn("FileAttributes]::ReadOnly", self.script)
        self.assertIn("function Test-ReleaseDirectoryWritable", self.script)
        self.assertIn("Нет права создавать файлы в папке релиза", self.script)
        self.assertIn("Нельзя безопасно заменить", self.script)
        self.assertIn("Повторная проверка", self.script)


if __name__ == "__main__":
    unittest.main()
