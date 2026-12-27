[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Installer,
    [Parameter(Mandatory = $true)][string]$PythonPath,
    [Parameter(Mandatory = $true)][string]$WorkerVerifier,
    [Parameter(Mandatory = $true)][string]$InstallRoot
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

function Get-NsisInstallDirectoryArgument([string]$Path) {
    # NSIS /D= is required to be the final argument and must not be quoted.
    # Convert only the existing parent directory to 8.3 form; the final smoke
    # directory does not exist yet, so asking Windows for its short name would fail.
    $parentPath = Split-Path -Parent $Path
    $leafName = Split-Path -Leaf $Path
    if (-not (Test-Path -LiteralPath $parentPath -PathType Container)) {
        throw ('Smoke-test parent directory does not exist: ' + $parentPath)
    }

    $nsisParent = $parentPath
    if ($parentPath -match '\s') {
        $command = 'for %I in ("' + $parentPath + '") do @echo %~sI'
        $output = @(& $env:ComSpec /d /c $command 2>$null)
        if ($LASTEXITCODE -eq 0 -and $output.Count -gt 0) {
            $shortPath = ([string]($output | Select-Object -Last 1)).Trim()
            if (-not [string]::IsNullOrWhiteSpace($shortPath) -and $shortPath -notmatch '\s' -and (Test-Path -LiteralPath $shortPath -PathType Container)) {
                $nsisParent = $shortPath
            }
        }
    }

    $nsisPath = Join-Path $nsisParent $leafName
    if ($nsisPath -match '\s') {
        throw ('NSIS silent-install smoke-test cannot safely pass a path containing spaces to /D=. Short 8.3 parent path is unavailable for: ' + $parentPath)
    }
    return $nsisPath
}
function Invoke-WorkerVerifier([string]$WorkerPath, [string]$TrainingPythonPath) {
    Write-Host ('Проверка Worker из установленного пакета: ' + $WorkerPath) -ForegroundColor Cyan
    $previous = $ErrorActionPreference
    $code = 1
    try {
        $ErrorActionPreference = 'Continue'
        & $PythonPath $WorkerVerifier --worker $WorkerPath --training-python $TrainingPythonPath 2>&1 | ForEach-Object {
            Write-Host ([string]$_)
        }
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    if ($null -eq $code -or $code -ne 0) {
        throw ('Установленный Worker не прошёл протокольную проверку (код: ' + $code + ').')
    }
}

function Invoke-SilentUninstall([string]$Root) {
    $candidates = @(
        (Join-Path $Root 'uninstall.exe'),
        (Join-Path $Root 'unins000.exe')
    )
    $uninstaller = $candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if ($uninstaller) {
        try {
            $process = Start-Process -FilePath $uninstaller -ArgumentList '/S' -Wait -PassThru -WindowStyle Hidden
            if ($process.ExitCode -ne 0) {
                Write-Warning ('Тихий деинсталлятор smoke-test завершился с кодом ' + $process.ExitCode + '; будет удалён только временный каталог теста.')
            }
        } catch {
            Write-Warning ('Не удалось запустить временный деинсталлятор: ' + $_.Exception.Message)
        }
    }
}

$failureMessage = $null
try {
    foreach ($required in @($Installer, $PythonPath, $WorkerVerifier)) {
        if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
            throw ('Не найден обязательный файл smoke-test: ' + $required)
        }
    }
    if (Test-Path -LiteralPath $InstallRoot) {
        throw ('Временный каталог smoke-test уже существует; он не будет перезаписан: ' + $InstallRoot)
    }

    $nsisInstallRoot = Get-NsisInstallDirectoryArgument -Path $InstallRoot
    Write-Host 'Установка точного NSIS Setup в изолированный временный каталог...' -ForegroundColor Cyan
    $installerArgs = '/S /D=' + $nsisInstallRoot
    Write-Host ('NSIS arguments: /S /D=' + $nsisInstallRoot) -ForegroundColor DarkGray
    $setupProcess = Start-Process -FilePath $Installer -ArgumentList $installerArgs -Wait -PassThru -WindowStyle Hidden
    if ($setupProcess.ExitCode -ne 0) {
        throw ('Тихая установка завершилась с кодом ' + $setupProcess.ExitCode + '. NSIS post-install resource gate мог обнаружить отсутствующий компонент.')
    }

    $resourceRoot = $InstallRoot # Tauri NSIS stores bundle.resources targets directly below $INSTDIR on Windows.
    $workerCandidates = @(
        (Join-Path $resourceRoot 'python-runtime\az_worker\az_worker.exe'),
        (Join-Path $resourceRoot 'python-runtime\az_worker.exe')
    )
    $worker = $workerCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (-not $worker) {
        throw ('Установленный Setup не положил Worker ни по одному поддерживаемому пути: ' + ($workerCandidates -join ' | '))
    }

    $trainingPython = Join-Path $resourceRoot 'training-runtime\python\python.exe'
    if (-not (Test-Path -LiteralPath $trainingPython -PathType Leaf)) {
        throw ('Установленный Setup не содержит встроенный Python Runtime: ' + $trainingPython)
    }
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $trainingVersion = (& $trainingPython --version 2>&1 | Out-String).Trim()
        $trainingVersionExit = $LASTEXITCODE
        $pipVersion = (& $trainingPython -m pip --version 2>&1 | Out-String).Trim()
        $pipVersionExit = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousPreference
    }
    if ($trainingVersionExit -ne 0 -or $trainingVersion -ne 'Python 3.13.17') {
        throw ('Встроенный Python Runtime не прошёл проверку версии: ' + $trainingVersion)
    }
    if ($pipVersionExit -ne 0 -or $pipVersion -notmatch 'pip\s+26\.3\.1') {
        throw ('Встроенный Python Runtime не содержит рабочий pip 26.3.1: ' + $pipVersion)
    }

    $appExecutables = @(Get-ChildItem -LiteralPath $InstallRoot -File -Filter '*.exe' -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch '^(uninstall|unins\d*)\.exe$' })
    if ($appExecutables.Count -ne 1) {
        throw ('В корне установленного приложения ожидался один основной EXE, найдено: ' + $appExecutables.Count)
    }
    foreach ($required in @(
        (Join-Path $resourceRoot 'python\lora_adapter_tools.py'),
        (Join-Path $resourceRoot 'icons\ASKOZERO.ico')
    )) {
        if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
            throw ('Установленный Setup не содержит обязательный ресурс: ' + $required)
        }
    }

    Invoke-WorkerVerifier -WorkerPath $worker -TrainingPythonPath $trainingPython

    $installedFiles = @(Get-ChildItem -LiteralPath $InstallRoot -File -Recurse -Force -ErrorAction Stop)
    $installedBytes = [int64](($installedFiles | Measure-Object -Property Length -Sum).Sum)
    $workerRoot = Split-Path -Parent $worker
    $workerFiles = @(Get-ChildItem -LiteralPath $workerRoot -File -Recurse -Force -ErrorAction Stop)
    $workerBytes = [int64](($workerFiles | Measure-Object -Property Length -Sum).Sum)
    $setupBytes = [int64](Get-Item -LiteralPath $Installer).Length

    # Keep successful metrics until cleanup has completed. Do not print PASS
    # before the temporary install directory has been handled successfully.
    $script:SmokeMetrics = [ordered]@{
        AppName = $appExecutables[0].Name
        WorkerPath = $worker
        SetupBytes = $setupBytes
        InstalledBytes = $installedBytes
        InstalledFileCount = $installedFiles.Count
        WorkerBytes = $workerBytes
    }
} catch {
    $failureMessage = $_.Exception.Message
} finally {
    # The NSIS uninstaller normally removes $InstallRoot itself. Re-check after
    # it exits: an already-removed directory is a successful cleanup, not an
    # error. Only report failure if the path still exists and cannot be removed.
    if (Test-Path -LiteralPath $InstallRoot -PathType Container) {
        Invoke-SilentUninstall -Root $InstallRoot
    }

    if (Test-Path -LiteralPath $InstallRoot) {
        try {
            Remove-Item -LiteralPath $InstallRoot -Recurse -Force -ErrorAction Stop
        } catch {
            # Another cleanup path can remove the directory between Test-Path
            # and Remove-Item. Treat that race exactly like successful cleanup.
            if (Test-Path -LiteralPath $InstallRoot) {
                if ([string]::IsNullOrWhiteSpace($failureMessage)) {
                    $failureMessage = 'Не удалось удалить временный каталог smoke-test: ' + $InstallRoot + '. ' + $_.Exception.Message
                } else {
                    Write-Warning ('Не удалось полностью удалить временный каталог smoke-test: ' + $InstallRoot + '. ' + $_.Exception.Message)
                }
            }
        }
    }

    if (Test-Path -LiteralPath $InstallRoot) {
        if ([string]::IsNullOrWhiteSpace($failureMessage)) {
            $failureMessage = 'Временный каталог smoke-test остался после очистки: ' + $InstallRoot
        }
    }
}

if (-not [string]::IsNullOrWhiteSpace($failureMessage)) {
    Write-Host ('Установочный smoke-test: FAIL — ' + $failureMessage) -ForegroundColor Red
    exit 1
}

if ($null -eq $script:SmokeMetrics) {
    Write-Host 'Установочный smoke-test: FAIL — проверка не сформировала итоговые метрики.' -ForegroundColor Red
    exit 1
}

Write-Host 'Установочный smoke-test: PASS' -ForegroundColor Green
Write-Host ('Основное приложение: ' + $script:SmokeMetrics.AppName)
Write-Host ('Worker: ' + $script:SmokeMetrics.WorkerPath)
Write-Host 'LoRA utility, branded icon и app-local Python runtime: присутствуют'
Write-Host ('Размер Setup: {0:N1} MB' -f ($script:SmokeMetrics.SetupBytes / 1MB)) -ForegroundColor Cyan
Write-Host ('Фактический установленный объём: {0:N1} MB ({1} файлов)' -f ($script:SmokeMetrics.InstalledBytes / 1MB), $script:SmokeMetrics.InstalledFileCount) -ForegroundColor Cyan
Write-Host ('В том числе Worker: {0:N1} MB' -f ($script:SmokeMetrics.WorkerBytes / 1MB)) -ForegroundColor Cyan
exit 0
