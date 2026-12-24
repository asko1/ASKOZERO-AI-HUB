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

    def test_locked_running_app_is_reported_without_killing_it(self):
        self.assertIn("function Get-ASKOZEROProcessDetails", self.script)
        self.assertIn("Get-CimInstance -ClassName Win32_Process", self.script)
        self.assertIn("Get-Process -Name 'ASKOZERO'", self.script)
        self.assertIn("путь процесса не удалось подтвердить", self.script)
        self.assertIn("$lastAccessError = $null", self.script)
        self.assertIn("Закройте приложение обычным способом", self.script)
        self.assertIn("Повторная проверка", self.script)
        self.assertNotIn("Stop-Process", self.script)
        self.assertNotIn("taskkill", self.script.lower())

    def test_output_files_are_not_deleted_at_start_of_build(self):
        forbidden = "foreach ($name in @('ASKOZERO.exe', 'ASKOZERO_Setup.exe', 'ASKOZERO_Portable.zip', 'SHA256SUMS.txt'))"
        self.assertNotIn(forbidden, self.script)
        self.assertIn("Existing successful deliverables are preserved", self.script)

    def test_release_files_are_published_through_same_volume_atomic_replace(self):
        self.assertIn("function Publish-ReleaseFile", self.script)
        self.assertIn("[System.IO.File]::Replace($temporary, $Destination, $backup, $true)", self.script)
        self.assertIn("[System.IO.File]::Move($temporary, $Destination)", self.script)
        self.assertIn("Предыдущий файл сохранён", self.script)

    def test_all_root_deliverables_use_staged_publish(self):
        self.assertIn("Publish-ReleaseFile -Source $stagedAppExe -Destination (Join-Path $Root 'ASKOZERO.exe')", self.script)
        self.assertIn("Publish-ReleaseFile -Source $stagedInstaller -Destination (Join-Path $Root 'ASKOZERO_Setup.exe')", self.script)
        self.assertIn("Publish-ReleaseFile -Source $portableZipStaging -Destination (Join-Path $Root 'ASKOZERO_Portable.zip')", self.script)
        self.assertIn("Publish-ReleaseFile -Source $hashStaging -Destination (Join-Path $Root 'SHA256SUMS.txt')", self.script)

    def test_second_preflight_prevents_overwrite_if_application_was_launched_mid_build(self):
        self.assertGreaterEqual(self.script.count("Assert-ReleaseOutputAccess"), 3)

    def test_read_only_file_and_project_folder_permissions_are_diagnosed(self):
        self.assertIn("FileAttributes]::ReadOnly", self.script)
        self.assertIn("function Test-ReleaseDirectoryWritable", self.script)
        self.assertIn("Нет права создавать файлы в папке проекта", self.script)

    def test_existing_resources_are_preserved_until_a_complete_replacement_is_ready(self):
        self.assertNotIn("Remove-Item -LiteralPath $resourcesPath -Recurse -Force", self.script)
        self.assertIn("function Publish-ReleaseDirectory", self.script)
        self.assertIn("function Restore-PreviousReleaseDirectory", self.script)
        self.assertIn("$resourcesBackup = Publish-ReleaseDirectory", self.script)
        self.assertIn("Restore-PreviousReleaseDirectory -BackupDirectory $resourcesBackup", self.script)

    def test_portable_archive_is_created_from_the_staged_exe_and_resources(self):
        self.assertIn("$resourcesStaging = Join-Path $releaseStagingRoot 'resources'", self.script)
        self.assertIn("$stagedAppExe = Join-Path $releaseStagingRoot 'ASKOZERO.exe'", self.script)
        self.assertIn("Compress-Archive -Path (Join-Path $releaseStagingRoot '*')", self.script)


if __name__ == "__main__":
    unittest.main()
