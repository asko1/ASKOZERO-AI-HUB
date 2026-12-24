# ASKOZERO AI Hub Windows release builder.
# All non-trivial logic lives in PowerShell to avoid CMD quoting/parentheses bugs.
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root
$Version = '0.9.9'

function Write-Stage([string]$Message) {
    Write-Host ''
    Write-Host ('=' * 68) -ForegroundColor DarkCyan
    Write-Host $Message -ForegroundColor Cyan
    Write-Host ('=' * 68) -ForegroundColor DarkCyan
}

function Invoke-Checked([string]$Program, [string[]]$Arguments, [string]$FailureMessage) {
    Write-Host ('> ' + $Program + ' ' + ($Arguments -join ' ')) -ForegroundColor DarkGray

    # Windows PowerShell 5.1 can promote native stderr text (for example,
    # `npm notice`) into a terminating NativeCommandError when the global
    # ErrorActionPreference is Stop. Merge stderr into the output stream and
    # temporarily use Continue; only the native process exit code decides
    # whether the command failed. Output remains streamed for long-running
    # commands such as `npm run tauri -- dev`.
    $previousErrorActionPreference = $ErrorActionPreference
    $code = 1
    try {
        $ErrorActionPreference = 'Continue'
        & $Program @Arguments 2>&1 | ForEach-Object {
            if ($_ -is [System.Management.Automation.ErrorRecord]) {
                Write-Host ([string]$_.ToString())
            } else {
                Write-Host ([string]$_)
            }
        }
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }

    if ($null -eq $code) { $code = 1 }
    if ($code -ne 0) {
        throw ($FailureMessage + ' (код завершения: ' + $code + ')')
    }
}
function Test-Command([string]$Name) {
    return ($null -ne (Get-Command $Name -ErrorAction SilentlyContinue))
}

function Ensure-AsciiDiagnosticLauncher {
    $launcherPath = Join-Path $Root 'START_ASKOZERO_WITH_DIAGNOSTICS.bat'
    $launcherLines = @(
        '@echo off'
        'setlocal'
        'set "SCRIPT=%~dp0START_ASKOZERO_WITH_DIAGNOSTICS.ps1"'
        'if not exist "%SCRIPT%" ('
        '  echo ASKOZERO diagnostics script was not found: "%SCRIPT%"'
        '  pause'
        '  exit /b 2'
        ')'
        'start "ASKOZERO AI Hub - Live Diagnostics" powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%"'
        'exit /b 0'
    )
    $expectedBytes = [System.Text.Encoding]::ASCII.GetBytes((($launcherLines -join "`r`n") + "`r`n"))
    $needsRepair = $true

    if (Test-Path -LiteralPath $launcherPath -PathType Leaf) {
        try {
            $currentBytes = [System.IO.File]::ReadAllBytes($launcherPath)
            if ($currentBytes.Length -eq $expectedBytes.Length) {
                $needsRepair = $false
                for ($index = 0; $index -lt $expectedBytes.Length; $index++) {
                    if ($currentBytes[$index] -ne $expectedBytes[$index]) {
                        $needsRepair = $true
                        break
                    }
                }
            }
        } catch {
            $needsRepair = $true
        }
    }

    if ($needsRepair) {
        [System.IO.File]::WriteAllBytes($launcherPath, $expectedBytes)
    }

    $verifiedBytes = [System.IO.File]::ReadAllBytes($launcherPath)
    if ($verifiedBytes.Length -lt 9 -or [System.Text.Encoding]::ASCII.GetString($verifiedBytes, 0, 9) -ne '@echo off') {
        throw 'Не удалось восстановить START_ASKOZERO_WITH_DIAGNOSTICS.bat как ASCII-файл.'
    }
    foreach ($value in $verifiedBytes) {
        if ($value -eq 0 -or $value -gt 127) {
            throw 'Диагностический BAT содержит NUL или не-ASCII байты после восстановления.'
        }
    }
    Write-Host 'Диагностический BAT проверен: plain ASCII, без NUL/UTF-16.' -ForegroundColor Green
}


function Install-PythonDependencies([string[]]$FallbackArguments, [string]$FailureMessage) {
    $lockFile = Join-Path $Root 'requirements.lock'
    if (Test-Path -LiteralPath $lockFile -PathType Leaf) {
        Write-Host 'Найден requirements.lock: устанавливаю Python-зависимости с проверкой SHA-256.' -ForegroundColor Green
        Invoke-Checked $venvPython @('-m', 'pip', 'install', '--require-hashes', '-r', 'requirements.lock') $FailureMessage
    } else {
        Write-Host 'requirements.lock отсутствует: использую диапазоны requirements*.txt. Для воспроизводимых сборок один раз запустите GENERATE_BUILD_LOCKS.bat.' -ForegroundColor Yellow
        $arguments = @('-m', 'pip', 'install') + $FallbackArguments
        Invoke-Checked $venvPython $arguments $FailureMessage
    }
}

function Install-NpmDependencies([string]$FailureMessage) {
    $lockFile = Join-Path $Root 'package-lock.json'
    if (Test-Path -LiteralPath $lockFile -PathType Leaf) {
        Write-Host 'Найден package-lock.json: устанавливаю точные версии через npm ci.' -ForegroundColor Green
        Invoke-Checked 'npm.cmd' @('ci', '--no-audit', '--no-fund') $FailureMessage
    } else {
        Write-Host 'package-lock.json отсутствует: выполняю npm install. npm создаст lock-файл для следующих сборок.' -ForegroundColor Yellow
        Invoke-Checked 'npm.cmd' @('install', '--no-audit', '--no-fund') $FailureMessage
    }
}

function Set-VsDeveloperEnvironment {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswhere -PathType Leaf)) {
        if (Test-Command 'cl.exe') { return }
        throw 'Не найден vswhere.exe. Установите Visual Studio Build Tools с компонентом Desktop development with C++.'
    }

    $vsRoot = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace(($vsRoot | Select-Object -First 1))) {
        if (Test-Command 'cl.exe') { return }
        throw 'Visual Studio C++ Build Tools не обнаружены. Установите workload Desktop development with C++.'
    }
    $vsRoot = [string]($vsRoot | Select-Object -First 1)
    $devCmd = Join-Path $vsRoot 'Common7\Tools\VsDevCmd.bat'
    if (-not (Test-Path -LiteralPath $devCmd -PathType Leaf)) {
        throw ('Не найден VsDevCmd.bat: ' + $devCmd)
    }

    # Run VsDevCmd in a child CMD and import its environment into this PowerShell process.
    $commandLine = 'call "' + $devCmd + '" -no_logo -arch=x64 -host_arch=x64 >nul && set'
    $environmentDump = & $env:ComSpec /d /c $commandLine
    if ($LASTEXITCODE -ne 0) {
        throw 'Не удалось активировать окружение Visual Studio C++.'
    }
    foreach ($line in $environmentDump) {
        $separator = $line.IndexOf('=')
        if ($separator -gt 0) {
            $name = $line.Substring(0, $separator)
            $value = $line.Substring($separator + 1)
            [Environment]::SetEnvironmentVariable($name, $value, 'Process')
        }
    }
    if (-not (Test-Command 'cl.exe')) {
        throw 'Компилятор cl.exe не найден после активации Visual Studio.'
    }
    Write-Host ('Visual Studio C++: ' + $vsRoot) -ForegroundColor Green
}

function Select-BuildPython {
    # Prefer the user's dedicated sibling training_env; it is intentionally
    # outside the ASKOZERO source directory and must never be recreated/deleted.
    $preferredPythonPaths = @(
        (Join-Path (Split-Path -Parent $Root) 'training_env\Scripts\python.exe'),
        (Join-Path $Root '.venv\Scripts\python.exe')
    )
    foreach ($preferredPython in $preferredPythonPaths) {
        if (-not (Test-Path -LiteralPath $preferredPython -PathType Leaf)) { continue }
        $preferredVersionOutput = & $preferredPython --version 2>&1
        $preferredVersionExit = $LASTEXITCODE
        $preferredVersion = ($preferredVersionOutput | Out-String).Trim()
        if ($preferredVersionExit -eq 0 -and $preferredVersion -match '^Python\s+3\.(11|12|13)(?:\.|$)') {
            $script:PythonProgram = $preferredPython
            $script:PythonPrefix = @()
            Write-Host ('Python для проекта: ' + $preferredPython + ' (' + $preferredVersion + ')') -ForegroundColor Green
            return
        }
    }
    $launcher = Get-Command 'py.exe' -ErrorAction SilentlyContinue
    if ($launcher) {
        foreach ($candidate in @('3.11', '3.12', '3.13')) {
            & $launcher.Source ('-' + $candidate) '--version' *> $null
            if ($LASTEXITCODE -eq 0) {
                $script:PythonProgram = $launcher.Source
                $script:PythonPrefix = @('-' + $candidate)
                Write-Host ('Python build runtime: py -' + $candidate) -ForegroundColor Green
                return
            }
        }
    }

    $pythonCandidates = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'),
        (Join-Path $env:ProgramFiles 'Python311\python.exe'),
        (Join-Path $env:ProgramFiles 'Python312\python.exe'),
        (Join-Path $env:ProgramFiles 'Python313\python.exe')
    )
    $pythonCommand = Get-Command 'python.exe' -ErrorAction SilentlyContinue
    if ($pythonCommand) { $pythonCandidates = @($pythonCommand.Source) + $pythonCandidates }
    foreach ($candidatePath in $pythonCandidates) {
        if (-not (Test-Path -LiteralPath $candidatePath -PathType Leaf)) { continue }
        $versionText = & $candidatePath --version 2>&1 | Out-String
        if ($LASTEXITCODE -eq 0 -and $versionText -match 'Python\s+(3\.(11|12|13))(?:\.|\s|$)') {
            $script:PythonProgram = $candidatePath
            $script:PythonPrefix = @()
            Write-Host ('Python build runtime: ' + $versionText.Trim()) -ForegroundColor Green
            return
        }
    }

    if (Test-Command 'winget.exe') {
        Write-Host 'Подходящий Python 3.11–3.13 не найден. Устанавливаю Python 3.11 x64 через winget...' -ForegroundColor Yellow
        Invoke-Checked 'winget.exe' @('install', '--id', 'Python.Python.3.11', '--exact', '--silent', '--accept-package-agreements', '--accept-source-agreements') 'Не удалось установить Python 3.11 через winget.'
        $launcher = Get-Command 'py.exe' -ErrorAction SilentlyContinue
        if ($launcher) {
            & $launcher.Source '-3.11' '--version' *> $null
            if ($LASTEXITCODE -eq 0) {
                $script:PythonProgram = $launcher.Source
                $script:PythonPrefix = @('-3.11')
                Write-Host 'Python 3.11 установлен и готов.' -ForegroundColor Green
                return
            }
        }
        $newPython = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'
        if (Test-Path -LiteralPath $newPython -PathType Leaf) {
            $script:PythonProgram = $newPython
            $script:PythonPrefix = @()
            Write-Host ('Python 3.11 установлен: ' + $newPython) -ForegroundColor Green
            return
        }
        $newPython = Join-Path $env:ProgramFiles 'Python311\python.exe'
        if (Test-Path -LiteralPath $newPython -PathType Leaf) {
            $script:PythonProgram = $newPython
            $script:PythonPrefix = @()
            Write-Host ('Python 3.11 установлен: ' + $newPython) -ForegroundColor Green
            return
        }
    }
    throw 'Для сборки нужен Python 3.11, 3.12 или 3.13. Python 3.14/3.15 не используется из-за совместимости сборочных зависимостей.'
}

function Invoke-SelectedPython([string[]]$Arguments, [string]$FailureMessage) {
    $allArguments = @($script:PythonPrefix) + @($Arguments)
    Invoke-Checked $script:PythonProgram $allArguments $FailureMessage
}

function Find-NSIS {
    $finder = Join-Path $PSScriptRoot 'find_nsis.ps1'
    if (-not (Test-Path -LiteralPath $finder -PathType Leaf)) {
        throw 'В архиве отсутствует tools\find_nsis.ps1.'
    }
    $output = & powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File $finder 2>$null
    $code = $LASTEXITCODE
    if ($code -eq 0) {
        $candidate = [string]($output | Select-Object -First 1)
        if (-not [string]::IsNullOrWhiteSpace($candidate) -and (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    return $null
}

function Acquire-ReleaseBuildLock {
    $targetRelease = Join-Path $Root 'src-tauri\target\release'
    New-Item -ItemType Directory -Force -Path $targetRelease | Out-Null
    $lockPath = Join-Path $targetRelease '.askozero-release-build.lock'
    try {
        # FileShare.None prevents two build scripts from racing over the same Cargo/Tauri outputs.
        $script:BuildLockStream = [System.IO.File]::Open(
            $lockPath,
            [System.IO.FileMode]::OpenOrCreate,
            [System.IO.FileAccess]::ReadWrite,
            [System.IO.FileShare]::None
        )
    } catch [System.IO.IOException] {
        throw 'Похоже, другая сборка ASKOZERO уже выполняется. Дождитесь её завершения или закройте зависшее окно сборки и повторите запуск.'
    }
}

function Release-ReleaseBuildLock {
    if ($null -ne $script:BuildLockStream) {
        $script:BuildLockStream.Dispose()
        $script:BuildLockStream = $null
    }
}


function Get-ASKOZEROProcessDetails([string]$ExecutablePath) {
    $details = @()
    $expectedPath = [System.IO.Path]::GetFullPath($ExecutablePath)

    # Prefer CIM because it exposes the full image path. Access can be restricted
    # for elevated processes, so failure to query it must not stop the build.
    try {
        $processes = @(Get-CimInstance -ClassName Win32_Process -Filter "Name='ASKOZERO.exe'" -ErrorAction Stop)
        foreach ($process in $processes) {
            $processPath = [string]$process.ExecutablePath
            if ([string]::IsNullOrWhiteSpace($processPath)) { continue }
            try { $processPath = [System.IO.Path]::GetFullPath($processPath) } catch { continue }
            if ([string]::Equals($processPath, $expectedPath, [System.StringComparison]::OrdinalIgnoreCase)) {
                $details += ('PID ' + $process.ProcessId)
            }
        }
    } catch {
        # Do not fail a release because process enumeration is unavailable.
    }

    if ($details.Count -eq 0) {
        try {
            $sameName = @(Get-Process -Name 'ASKOZERO' -ErrorAction SilentlyContinue)
            foreach ($process in $sameName) { $details += ('PID ' + $process.Id + ' (путь процесса не удалось подтвердить)') }
        } catch { }
    }
    return $details
}

function Test-ReleaseDirectoryWritable {
    $probePath = Join-Path $Root ('.askozero-write-probe-' + [Guid]::NewGuid().ToString('N') + '.tmp')
    $stream = $null
    try {
        $stream = [System.IO.File]::Open(
            $probePath,
            [System.IO.FileMode]::CreateNew,
            [System.IO.FileAccess]::Write,
            [System.IO.FileShare]::None
        )
        $stream.WriteByte(0x41)
    } catch {
        throw ('Нет права создавать файлы в папке проекта: ' + $Root + '. Проверьте права NTFS/защиту папок Windows и убедитесь, что папка не открыта в режиме только чтения. Подробности: ' + $_.Exception.Message)
    } finally {
        if ($null -ne $stream) { $stream.Dispose() }
        if (Test-Path -LiteralPath $probePath) { Remove-Item -LiteralPath $probePath -Force -ErrorAction SilentlyContinue }
    }
}

function Assert-ReleaseOutputAccess {
    Test-ReleaseDirectoryWritable

    $outputs = @('ASKOZERO.exe', 'ASKOZERO_Setup.exe', 'ASKOZERO_Portable.zip', 'SHA256SUMS.txt', 'START_ASKOZERO_WITH_DIAGNOSTICS.bat', 'START_ASKOZERO_WITH_DIAGNOSTICS.ps1')
    foreach ($name in $outputs) {
        $path = Join-Path $Root $name
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { continue }

        $item = Get-Item -LiteralPath $path -ErrorAction Stop
        if (($item.Attributes -band [System.IO.FileAttributes]::ReadOnly) -ne 0) {
            throw ("Файл результата сборки помечен как Read-only: " + $path + ". Снимите атрибут 'Только чтение' и повторите сборку. Старый файл сохранён.")
        }

        $processInfo = ''
        if ($name -eq 'ASKOZERO.exe') {
            $running = @(Get-ASKOZEROProcessDetails -ExecutablePath $path)
            $confirmedRunning = @($running | Where-Object { $_ -notmatch 'путь процесса не удалось подтвердить' })
            if ($confirmedRunning.Count -gt 0) {
                $processInfo = ' Обнаружен процесс ASKOZERO: ' + ($confirmedRunning -join ', ') + '.'
                throw ("ASKOZERO.exe сейчас запущен." + $processInfo + " Закройте приложение обычным способом через меню/кнопку закрытия и повторите BUILD_RELEASE.bat. Сборщик не будет завершать его принудительно; предыдущая версия останется нетронутой.")
            }
            if ($running.Count -gt 0) {
                $processInfo = ' Обнаружен одноимённый процесс: ' + ($running -join ', ') + '; его путь не подтверждён.'
            }
        }

        $probe = $null
        $lastAccessError = $null
        for ($lockAttempt = 1; $lockAttempt -le 4; $lockAttempt++) {
            try {
                # FileShare.None detects Explorer preview, antivirus scanning,
                # or another process holding the output file.
                $probe = [System.IO.File]::Open(
                    $path,
                    [System.IO.FileMode]::Open,
                    [System.IO.FileAccess]::ReadWrite,
                    [System.IO.FileShare]::None
                )
                $lastAccessError = $null
                break
            } catch {
                $lastAccessError = $_.Exception
                if ($lockAttempt -lt 4 -and $_.Exception -is [System.IO.IOException]) {
                    Write-Host ("Файл '$name' временно занят. Повторная проверка " + ($lockAttempt + 1) + '/4...') -ForegroundColor Yellow
                    Start-Sleep -Seconds 2
                    continue
                }
            } finally {
                if ($null -ne $probe) { $probe.Dispose(); $probe = $null }
            }
        }
        if ($null -ne $lastAccessError) {
            throw ("Нельзя перезаписать результат '$name': файл занят другим процессом или доступ запрещён." + $processInfo + " Закройте ASKOZERO и окна, использующие этот EXE; проверьте карантин/исключения антивируса и права на папку. Сборщик не будет принудительно завершать процессы и не удалит старый результат. Затем повторите BUILD_RELEASE.bat. Подробности Windows: " + $lastAccessError.Message)
        }
    }
}

function Publish-ReleaseFile([string]$Source, [string]$Destination) {
    if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
        throw ('Не найден подготовленный файл для публикации: ' + $Source)
    }

    $name = [System.IO.Path]::GetFileName($Destination)
    $temporary = Join-Path $Root ('.' + $name + '.' + [Guid]::NewGuid().ToString('N') + '.new')
    $backup = Join-Path $Root ('.' + $name + '.' + [Guid]::NewGuid().ToString('N') + '.previous')
    try {
        # Copy to the same volume first. Only replace the visible deliverable
        # after the complete new file has been copied successfully.
        Copy-Item -LiteralPath $Source -Destination $temporary -Force -ErrorAction Stop
        if (Test-Path -LiteralPath $Destination -PathType Leaf) {
            try {
                [System.IO.File]::Replace($temporary, $Destination, $backup, $true)
            } catch {
                throw ("Не удалось безопасно заменить '$name'. Предыдущий файл сохранён. Вероятно, он открыт/запущен или доступ ограничен. Закройте приложение/просмотр файла и проверьте права папки. Подробности: " + $_.Exception.Message)
            }
            if (Test-Path -LiteralPath $backup) { Remove-Item -LiteralPath $backup -Force -ErrorAction SilentlyContinue }
        } else {
            [System.IO.File]::Move($temporary, $Destination)
        }
        if (-not (Test-Path -LiteralPath $Destination -PathType Leaf)) {
            throw ('Windows не создала итоговый файл: ' + $Destination)
        }
    } finally {
        if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue }
    }
}


function Publish-ReleaseDirectory([string]$SourceDirectory, [string]$DestinationDirectory) {
    if (-not (Test-Path -LiteralPath $SourceDirectory -PathType Container)) {
        throw ('Не найдена подготовленная папка ресурсов: ' + $SourceDirectory)
    }

    $backup = Join-Path $Root ('.resources.' + [Guid]::NewGuid().ToString('N') + '.previous')
    $hadPrevious = Test-Path -LiteralPath $DestinationDirectory -PathType Container
    if ($hadPrevious) {
        try {
            Move-Item -LiteralPath $DestinationDirectory -Destination $backup -ErrorAction Stop
        } catch {
            throw ('Не удалось безопасно заменить папку resources: предыдущая папка может использоваться запущенным приложением или другим процессом. Старые ресурсы сохранены. Подробности: ' + $_.Exception.Message)
        }
    }

    try {
        Move-Item -LiteralPath $SourceDirectory -Destination $DestinationDirectory -ErrorAction Stop
    } catch {
        if ($hadPrevious -and (Test-Path -LiteralPath $backup -PathType Container)) {
            try {
                Move-Item -LiteralPath $backup -Destination $DestinationDirectory -ErrorAction Stop
            } catch {
                throw ('Не удалось установить новую папку resources и автоматически вернуть старую. Предыдущая папка сохранена здесь: ' + $backup + '. Ошибка восстановления: ' + $_.Exception.Message)
            }
        }
        throw ('Не удалось опубликовать новую папку resources. Предыдущие ресурсы восстановлены. Подробности: ' + $_.Exception.Message)
    }

    if ($hadPrevious) { return $backup }
    return $null
}

function Restore-PreviousReleaseDirectory([string]$BackupDirectory, [string]$DestinationDirectory) {
    if ([string]::IsNullOrWhiteSpace($BackupDirectory) -or -not (Test-Path -LiteralPath $BackupDirectory -PathType Container)) {
        return
    }

    $failedDirectory = Join-Path $Root ('.resources.failed-' + [Guid]::NewGuid().ToString('N'))
    if (Test-Path -LiteralPath $DestinationDirectory -PathType Container) {
        Move-Item -LiteralPath $DestinationDirectory -Destination $failedDirectory -ErrorAction Stop
    }
    try {
        Move-Item -LiteralPath $BackupDirectory -Destination $DestinationDirectory -ErrorAction Stop
        if (Test-Path -LiteralPath $failedDirectory) {
            Remove-Item -LiteralPath $failedDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    } catch {
        throw ('Не удалось вернуть предыдущую папку resources. Резервная папка сохранена здесь: ' + $BackupDirectory + '. Подробности: ' + $_.Exception.Message)
    }
}

function Clear-StaleNsisInstallers([int]$WaitSeconds = 30) {
    $nsisOutput = Join-Path $Root 'src-tauri\target\release\bundle\nsis'
    if (-not (Test-Path -LiteralPath $nsisOutput -PathType Container)) {
        return
    }

    # Only remove generated setup EXEs in this project's Tauri NSIS output folder.
    # Never stop arbitrary processes or touch the user's root-level deliverables.
    $staleInstallers = @(Get-ChildItem -LiteralPath $nsisOutput -Filter '*-setup.exe' -File -ErrorAction SilentlyContinue)
    foreach ($staleInstaller in $staleInstallers) {
        $available = $false
        $elapsed = 0
        while ($elapsed -le $WaitSeconds) {
            $probe = $null
            try {
                $probe = [System.IO.File]::Open(
                    $staleInstaller.FullName,
                    [System.IO.FileMode]::Open,
                    [System.IO.FileAccess]::ReadWrite,
                    [System.IO.FileShare]::None
                )
                $available = $true
                break
            } catch [System.IO.IOException] {
                if ($elapsed -ge $WaitSeconds) { break }
                Write-Host ('Ожидание освобождения файла установщика: ' + $staleInstaller.Name) -ForegroundColor Yellow
                Start-Sleep -Seconds 3
                $elapsed += 3
            } finally {
                if ($null -ne $probe) { $probe.Dispose() }
            }
        }
        if (-not $available) {
            throw ('Файл установщика занят другим процессом: ' + $staleInstaller.FullName + '. Закройте запущенный установщик, предыдущую сборку и окно Проводника с предварительным просмотром этого файла, затем повторите BUILD_RELEASE.bat. Сборщик не будет принудительно завершать чужие процессы.')
        }
        try {
            Remove-Item -LiteralPath $staleInstaller.FullName -Force -ErrorAction Stop
        } catch {
            throw ('Не удалось удалить старый NSIS-установщик: ' + $staleInstaller.FullName + '. Закройте программы, использующие файл, и повторите сборку. Подробности: ' + $_.Exception.Message)
        }
        if (Test-Path -LiteralPath $staleInstaller.FullName) {
            throw ('Старый NSIS-установщик остался на месте и может быть заблокирован: ' + $staleInstaller.FullName)
        }
        Write-Host ('Удалён устаревший результат NSIS: ' + $staleInstaller.Name) -ForegroundColor DarkGray
    }
}

function Invoke-TauriBundleWithRetry {
    $cargoLock = Join-Path $Root 'src-tauri\Cargo.lock'
    if (Test-Path -LiteralPath $cargoLock -PathType Leaf) {
        Invoke-Checked 'cargo.exe' @('metadata', '--locked', '--format-version', '1', '--manifest-path', 'src-tauri\Cargo.toml') 'Cargo.lock не соответствует манифестам. Обновите lock-файл осознанно и повторите сборку.'
    } else {
        Write-Host 'Cargo.lock отсутствует: Cargo создаст его при первой сборке. Для воспроизводимых последующих сборок сохраните этот файл.' -ForegroundColor Yellow
    }
    $arguments = @('run', 'tauri', '--', 'build', '--bundles', 'nsis')
    $commandLine = 'npm.cmd ' + ($arguments -join ' ')
    Clear-StaleNsisInstallers -WaitSeconds 30

    for ($attempt = 1; $attempt -le 2; $attempt++) {
        $logId = [Guid]::NewGuid().ToString('N')
        $stdoutPath = Join-Path $env:TEMP ('askozero-tauri-' + $logId + '.stdout.log')
        $stderrPath = Join-Path $env:TEMP ('askozero-tauri-' + $logId + '.stderr.log')
        $process = $null
        $output = @()
        $diagnostic = ''
        $code = -1
        try {
            Write-Host ('> ' + $commandLine) -ForegroundColor DarkGray
            # Run npm.cmd through cmd.exe and obtain the real child-process exit code.
            # PowerShell 5.1's native .cmd output redirection can otherwise misreport
            # a successful Tauri run when npm writes informational output to stderr.
            $process = Start-Process -FilePath $env:ComSpec `
                -ArgumentList @('/d', '/c', $commandLine) `
                -WorkingDirectory $Root `
                -Wait -PassThru -NoNewWindow `
                -RedirectStandardOutput $stdoutPath `
                -RedirectStandardError $stderrPath
            $code = [int]$process.ExitCode

            $stdout = if (Test-Path -LiteralPath $stdoutPath) { Get-Content -LiteralPath $stdoutPath } else { @() }
            $stderr = if (Test-Path -LiteralPath $stderrPath) { Get-Content -LiteralPath $stderrPath } else { @() }
            $output = @($stdout) + @($stderr)
            foreach ($line in $output) { Write-Host ([string]$line) }
            $diagnostic = ($output | ForEach-Object { [string]$_ }) -join "`n"
        } catch {
            throw ('Не удалось запустить Tauri через cmd.exe: ' + $_.Exception.Message)
        } finally {
            Remove-Item -LiteralPath $stdoutPath, $stderrPath -Force -ErrorAction SilentlyContinue
        }

        if ($code -eq 0) { return }

        $isFileLock = $diagnostic -match '(?i)(os error 32|sharing violation|being used by another process|процесс не может получить доступ|файл занят)'
        if ($attempt -eq 1 -and $isFileLock) {
            Write-Host 'Windows сообщил о блокировке файла NSIS. Проверяю старый результат и повторяю упаковку один раз...' -ForegroundColor Yellow
            Clear-StaleNsisInstallers -WaitSeconds 45
            Start-Sleep -Seconds 2
            continue
        }

        if ($isFileLock) {
            throw 'NSIS не смог записать установщик: Windows продолжает блокировать выходной EXE (os error 32). Закройте ASKOZERO_Setup.exe, окна установки и Проводник с предварительным просмотром; при необходимости дождитесь завершения проверки антивирусом и повторите сборку.'
        }
        $tail = @($output | Select-Object -Last 25) -join "`n"
        throw ('Сборка Tauri/NSIS завершилась с кодом ' + $code + '.' + "`n" + 'Последние строки вывода:' + "`n" + $tail)
    }
}

$script:BuildLockStream = $null

try {
    $legacyDocsMigration = Join-Path $PSScriptRoot 'migrate_legacy_build_docs.ps1'
    if (-not (Test-Path -LiteralPath $legacyDocsMigration -PathType Leaf)) { throw 'Не найден tools\migrate_legacy_build_docs.ps1.' }
    & $legacyDocsMigration -ProjectRoot $Root
    Acquire-ReleaseBuildLock
    Write-Host ('ASKOZERO AI Hub ' + $Version + ' — Windows release') -ForegroundColor Cyan
    Write-Host ('Папка проекта: ' + $Root)

    # Remove obsolete launcher copies from in-place upgrades; do not touch unrelated files.
    $oldLauncher = Join-Path $Root 'START_ASKOZERO.bat'
    if (Test-Path -LiteralPath $oldLauncher) {
        Remove-Item -LiteralPath $oldLauncher -Force
        if (Test-Path -LiteralPath $oldLauncher) { throw 'Не удалось удалить устаревший START_ASKOZERO.bat.' }
        Write-Host 'Удалён устаревший START_ASKOZERO.bat.' -ForegroundColor Yellow
    }

    Ensure-AsciiDiagnosticLauncher

    # Check permissions and output-file locks before spending time on a full release build.
    # Existing successful deliverables are preserved until their replacements are complete.
    Write-Host 'Проверка lock-файлов зависимостей перед запуском Release...' -ForegroundColor Cyan
    $cargoLockHelper = Join-Path $Root 'tools\ensure_cargo_lock.ps1'
    if (-not (Test-Path -LiteralPath $cargoLockHelper -PathType Leaf)) { throw 'Не найден tools\ensure_cargo_lock.ps1 для проверки Cargo.lock.' }
    Invoke-Checked 'powershell.exe' @('-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $cargoLockHelper) 'Не удалось синхронизировать Cargo.lock с src-tauri\Cargo.toml.'
    $requiredLocks = @(
        (Join-Path $Root 'package-lock.json'),
        (Join-Path $Root 'src-tauri\Cargo.lock'),
        (Join-Path $Root 'requirements.lock')
    )
    $requirementsLockPath = Join-Path $Root 'requirements.lock'
    $missingLocks = @($requiredLocks | Where-Object { -not (Test-Path -LiteralPath $_ -PathType Leaf) })
    $requirementsLockHasHashes = $false
    $requirementsLockHasPins = $false
    if (Test-Path -LiteralPath $requirementsLockPath -PathType Leaf) {
        $existingRequirementsLockText = [System.IO.File]::ReadAllText($requirementsLockPath)
        $requirementsLockHasHashes = ($existingRequirementsLockText -match '(?m)^\s+--hash=sha256:')
        $requirementsLockHasPins = ($existingRequirementsLockText -match '(?m)^[A-Za-z0-9_.-]+==')
    }

    # Repair missing/invalid dependency locks automatically. The generator is safe:
    # it preserves valid existing locks and atomically publishes requirements.lock
    # only after pip-tools has produced pinned dependencies with SHA-256 hashes.
    if ($missingLocks.Count -gt 0 -or -not $requirementsLockHasHashes -or -not $requirementsLockHasPins) {
        $generatorPath = Join-Path $Root 'tools\generate_build_locks.ps1'
        if (-not (Test-Path -LiteralPath $generatorPath -PathType Leaf)) {
            throw 'Не найден tools\generate_build_locks.ps1. Распакуйте полный исходный пакет ASKOZERO Build 87 поверх текущего проекта.'
        }
        if ($missingLocks.Count -gt 0) {
            $missingNames = ($missingLocks | ForEach-Object { $_.Substring($Root.Length + 1) }) -join ', '
            Write-Host ('Отсутствуют lock-файлы: ' + $missingNames + '. Запускаю безопасную генерацию перед Release...') -ForegroundColor Yellow
        } else {
            Write-Host 'requirements.lock не содержит SHA-256-хешей. Запускаю безопасное пересоздание перед Release...' -ForegroundColor Yellow
        }
        Invoke-Checked 'powershell.exe' @('-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $generatorPath) 'Автоматическая генерация dependency lock-файлов не удалась. Проверьте сообщение генератора; Release не запускался.'

        $missingLocks = @($requiredLocks | Where-Object { -not (Test-Path -LiteralPath $_ -PathType Leaf) })
        if ($missingLocks.Count -gt 0) {
            $missingNames = ($missingLocks | ForEach-Object { $_.Substring($Root.Length + 1) }) -join ', '
            throw ('После генерации всё ещё отсутствуют lock-файлы: ' + $missingNames + '. Release остановлен до установки зависимостей.')
        }
        $requirementsLockText = [System.IO.File]::ReadAllText($requirementsLockPath)
        if ($requirementsLockText -notmatch '(?m)^\s+--hash=sha256:' -or $requirementsLockText -notmatch '(?m)^[A-Za-z0-9_.-]+==') {
            throw 'После генерации requirements.lock всё ещё не содержит закреплённых версий и SHA-256-хешей. Release остановлен.'
        }
    }
    Write-Host 'package-lock.json, Cargo.lock и requirements.lock присутствуют; npm, Cargo и pip будут использовать закреплённые версии.' -ForegroundColor Green

    Write-Stage '[0/7] Проверка доступа к результатам предыдущей сборки'
    Assert-ReleaseOutputAccess
    Write-Host 'Папка проекта доступна для записи; существующие результаты не заблокированы.' -ForegroundColor Green

    # Keep the existing runtime resources usable until a complete replacement is ready.

    Write-Stage '[1/7] Проверка инструментов сборки'
    Select-BuildPython

    if (-not (Test-Command 'node.exe')) { throw 'Node.js 22.12+ не найден. Установите Node.js и повторно откройте сборщик.' }
    if (-not (Test-Command 'npm.cmd')) { throw 'npm 10.8+ не найден. Установите Node.js вместе с npm.' }
    if (-not (Test-Command 'cargo.exe') -or -not (Test-Command 'rustup.exe')) { throw 'Rust/Cargo/rustup не найдены. Установите Rust stable с rustup.' }
    Invoke-Checked 'cargo.exe' @('metadata', '--locked', '--format-version', '1', '--manifest-path', 'src-tauri\Cargo.toml') 'Cargo.lock не соответствует src-tauri\Cargo.toml.'

    $nodeVersion = (& node.exe -p 'process.versions.node').Trim()
    if ($nodeVersion -notmatch '^\d+\.\d+\.\d+$' -or [version]$nodeVersion -lt [version]'22.12.0') {
        throw ('Нужен Node.js 22.12 или новее. Обнаружен: ' + $nodeVersion)
    }
    $npmVersion = (& npm.cmd --version).Trim()
    if ($LASTEXITCODE -ne 0 -or $npmVersion -notmatch '^\d+\.\d+\.\d+$' -or [version]$npmVersion -lt [version]'10.8.0') {
        throw ('Нужен npm 10.8 или новее. Обнаружен: ' + $npmVersion)
    }
    Write-Host ('Node.js ' + $nodeVersion + ' / npm ' + $npmVersion) -ForegroundColor Green

    $rustVersionText = (& rustc.exe --version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось проверить rustc.' }
    Write-Host $rustVersionText -ForegroundColor Green
    $rustVersionMatch = [regex]::Match($rustVersionText, '^rustc\s+(\d+\.\d+\.\d+)')
    if (-not $rustVersionMatch.Success) { throw ('Не удалось разобрать версию Rust: ' + $rustVersionText) }
    $rustVersion = [version]$rustVersionMatch.Groups[1].Value
    if ($rustVersion -lt [version]'1.94.0') { throw ('Для Tauri Opener требуется Rust 1.94 или новее. Обнаружен: ' + $rustVersionText) }

    Set-VsDeveloperEnvironment

    $installedTargets = & rustup.exe target list --installed
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось получить список Rust targets.' }
    if (-not ($installedTargets -contains 'x86_64-pc-windows-msvc')) {
        Invoke-Checked 'rustup.exe' @('target', 'add', 'x86_64-pc-windows-msvc') 'Не удалось установить Rust target x86_64-pc-windows-msvc.'
    }

    Write-Stage '[2/7] Поиск NSIS'
    $nsisExe = Find-NSIS
    if (-not $nsisExe) {
        if (-not (Test-Command 'winget.exe')) { throw 'NSIS не найден. Установите Nullsoft Install System (NSIS) 3.x и запустите сборку снова.' }
        $answer = Read-Host 'NSIS не найден. Установить NSIS 3.x автоматически через winget? (Y/N)'
        if ($answer -notmatch '^(Y|Д|YES|ДА)$') { throw 'Сборка отменена: для EXE-установщика необходим NSIS.' }
        Invoke-Checked 'winget.exe' @('install', '--id', 'NSIS.NSIS', '--exact', '--source', 'winget', '--silent', '--accept-package-agreements', '--accept-source-agreements') 'winget не смог установить NSIS.'
        $nsisExe = Find-NSIS
    }
    if (-not $nsisExe) { throw 'NSIS был установлен или уже присутствует, но makensis.exe всё равно не найден. Проверьте установку NSIS.' }
    $nsisDirectory = Split-Path -Parent $nsisExe
    $env:PATH = $nsisDirectory + ';' + $env:PATH
    Write-Host ('NSIS найден: ' + $nsisExe) -ForegroundColor Green

    Write-Stage '[3/7] Подготовка Python и npm-зависимостей'
    $venvPython = Join-Path $Root '.venv\Scripts\python.exe'
    $recreateVenv = $false
    if (Test-Path -LiteralPath $venvPython -PathType Leaf) {
        # Avoid inline Python source quoting across Windows PowerShell/native-process boundaries.
        # Python --version is stable, does not execute inline source, and writes to stderr
        # on some Python versions, so merge stderr before parsing.
        $venvVersionOutput = & $venvPython --version 2>&1
        $venvVersionExit = $LASTEXITCODE
        $venvVersion = ($venvVersionOutput | Out-String).Trim()
        if ($venvVersionExit -ne 0 -or $venvVersion -notmatch '^Python\s+3\.(11|12|13)(?:\.|$)') { $recreateVenv = $true }
    } else {
        $recreateVenv = $true
    }
    if ($recreateVenv) {
        $oldVenv = Join-Path $Root '.venv'
        if (Test-Path -LiteralPath $oldVenv) { Remove-Item -LiteralPath $oldVenv -Recurse -Force }
        Invoke-SelectedPython @('-m', 'venv', '.venv') 'Не удалось создать виртуальное окружение Python.'
    }
    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) { throw 'После создания .venv не найден .venv\Scripts\python.exe.' }
    Invoke-Checked $venvPython @('-m', 'pip', 'install', 'pip==25.3') 'Не удалось установить закреплённую версию pip 25.3.'
    Install-PythonDependencies -FallbackArguments @('-r', 'requirements.txt', '-r', 'build-requirements.txt', '-r', 'test-requirements.txt') -FailureMessage 'Не удалось установить Python- и сборочные зависимости.'
    Install-NpmDependencies 'Не удалось установить npm-зависимости.'

    Write-Stage '[4/7] Python-тесты и автономный worker'
    Invoke-Checked $venvPython @('-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests') 'Полный набор основных Python-тестов завершился с ошибкой.'
    Invoke-Checked $venvPython @('tools\audit_localization.py', '--strict-ui') 'Полная локализация интерфейса не подтверждена; выпуск заблокирован.'
    Invoke-Checked $venvPython @('tools\audit_project_hygiene.py') 'Аудит ресурсов и структуры документации завершился с ошибкой.'
    Invoke-Checked $venvPython @('tools\audit_worker_protocol.py') 'Контракт IPC Worker расходится между Rust, TypeScript и Python.'
    # Run every executable Node contract suite, plus cross-runtime parity.
    Invoke-Checked 'node.exe' @('tools\audit_backend_localization.cjs') 'Backend localization contracts are not synchronized.'
    Invoke-Checked 'node.exe' @('tools\run_node_contract_tests.cjs') 'One or more Node.js contract tests failed.'
    Invoke-Checked $venvPython @('-m', 'compileall', '-q', 'python') 'Python compileall завершился с ошибкой.'
    $workerDist = Join-Path $Root 'python\build-dist'
    $workerWork = Join-Path $Root 'python\build-work'
    $workerBundle = Join-Path $Root 'python\runtime_bundle\az_worker'
    foreach ($path in @($workerDist, $workerWork, $workerBundle)) {
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force }
    }
    Invoke-Checked $venvPython @('-m', 'PyInstaller', '--clean', '--noconfirm', '--distpath', 'python\build-dist', '--workpath', 'python\build-work', 'python\az_worker.spec') 'PyInstaller не смог собрать автономный worker.'
    $builtWorker = Join-Path $workerDist 'az_worker'
    if (-not (Test-Path -LiteralPath (Join-Path $builtWorker 'az_worker.exe') -PathType Leaf)) {
        throw 'PyInstaller завершился, но python\build-dist\az_worker\az_worker.exe не создан.'
    }
    New-Item -ItemType Directory -Force -Path $workerBundle | Out-Null
    Copy-Item -Path (Join-Path $builtWorker '*') -Destination $workerBundle -Recurse -Force
    if (-not (Test-Path -LiteralPath (Join-Path $workerBundle 'az_worker.exe') -PathType Leaf)) { throw 'Не удалось подготовить python\runtime_bundle\az_worker.' }
    Invoke-Checked $venvPython @('tools\verify_release_worker.py', '--worker', (Join-Path $workerBundle 'az_worker.exe'), '--training-python', $venvPython) 'Автономный Release Worker не прошёл проверку Native Trainer. Упаковка Release остановлена.'

    Write-Stage '[5/7] Frontend и Rust-проверки'
    Invoke-Checked 'npm.cmd' @('run', 'build') 'Сборка TypeScript/Vite завершилась с ошибкой.'
    $cargoLockArgs = if (Test-Path -LiteralPath (Join-Path $Root 'src-tauri\Cargo.lock') -PathType Leaf) { @('--locked') } else { @() }
    Invoke-Checked 'cargo.exe' (@('test') + $cargoLockArgs + @('--manifest-path', 'src-tauri\Cargo.toml')) 'Rust-тесты завершились с ошибкой.'

    Write-Stage '[6/7] Сборка приложения и NSIS-установщика'
    Invoke-TauriBundleWithRetry

    Write-Stage '[7/7] Подготовка и безопасная публикация файлов'
    # Final check immediately before staging/publishing in case the previous app was launched during the build.
    Assert-ReleaseOutputAccess
    $appExe = Join-Path $Root 'src-tauri\target\release\askozero-ai-hub.exe'
    if (-not (Test-Path -LiteralPath $appExe -PathType Leaf)) { throw 'Не найден файл src-tauri\target\release\askozero-ai-hub.exe.' }

    # Build every root deliverable in a private staging directory. Existing files
    # and resources remain intact until the replacement set is ready.
    $releaseStagingRoot = Join-Path $Root ('.askozero-release-staging-' + [Guid]::NewGuid().ToString('N'))
    $resourcesStaging = Join-Path $releaseStagingRoot 'resources'
    $stagedAppExe = Join-Path $releaseStagingRoot 'ASKOZERO.exe'
    $stagedInstaller = Join-Path $releaseStagingRoot 'ASKOZERO_Setup.exe'
    $portableZipStaging = Join-Path $env:TEMP ('ASKOZERO_Portable_' + [Guid]::NewGuid().ToString('N') + '.zip')
    $hashStaging = Join-Path $env:TEMP ('ASKOZERO_SHA256SUMS_' + [Guid]::NewGuid().ToString('N') + '.txt')
    $resourcesBackup = $null
    try {
        New-Item -ItemType Directory -Force -Path (Join-Path $resourcesStaging 'python') | Out-Null
        New-Item -ItemType Directory -Force -Path (Join-Path $resourcesStaging 'python-runtime') | Out-Null
        # The Tauri installer places bundle.resources below $INSTDIR\resources.
        # The standalone/portable release must mirror that exact $RESOURCE layout
        # beside ASKOZERO.exe, otherwise windows_shell.rs cannot load its branded ICO.
        $iconSource = Join-Path $Root 'src-tauri\icons\icon.ico'
        $iconResourceDirectory = Join-Path $resourcesStaging 'icons'
        $iconResource = Join-Path $iconResourceDirectory 'ASKOZERO.ico'
        if (-not (Test-Path -LiteralPath $iconSource -PathType Leaf)) {
            throw 'Исходная ASKOZERO ICO не найдена: src-tauri\icons\icon.ico.'
        }
        New-Item -ItemType Directory -Force -Path $iconResourceDirectory | Out-Null
        Copy-Item -LiteralPath $iconSource -Destination $iconResource -Force
        $sourceIconHash = (Get-FileHash -LiteralPath $iconSource -Algorithm SHA256).Hash
        $stagedIconHash = (Get-FileHash -LiteralPath $iconResource -Algorithm SHA256).Hash
        if ($sourceIconHash -ne $stagedIconHash) {
            throw 'Контрольная сумма ASKOZERO.ico в portable resources не совпадает с исходной иконкой.'
        }
        Write-Host ('Branded ICO staged for standalone/portable runtime: ' + $iconResource) -ForegroundColor Green
        Copy-Item -LiteralPath (Join-Path $Root 'python\az_worker.py') -Destination (Join-Path $resourcesStaging 'python\az_worker.py') -Force
        Copy-Item -LiteralPath (Join-Path $Root 'python\launch_config_evaluator.py') -Destination (Join-Path $resourcesStaging 'python\launch_config_evaluator.py') -Force
        Copy-Item -LiteralPath (Join-Path $Root 'python\compute_backends.py') -Destination (Join-Path $resourcesStaging 'python\compute_backends.py') -Force
        Copy-Item -LiteralPath (Join-Path $Root 'python\image_runtime.py') -Destination (Join-Path $resourcesStaging 'python\image_runtime.py') -Force
        Copy-Item -LiteralPath (Join-Path $Root 'python\training_runtime.py') -Destination (Join-Path $resourcesStaging 'python\training_runtime.py') -Force
        Copy-Item -LiteralPath (Join-Path $Root 'python\native_lora_trainer.py') -Destination (Join-Path $resourcesStaging 'python\native_lora_trainer.py') -Force
        Copy-Item -LiteralPath (Join-Path $Root 'python\lora_adapter_tools.py') -Destination (Join-Path $resourcesStaging 'python\lora_adapter_tools.py') -Force
        Copy-Item -Path (Join-Path $Root 'python\runtime_bundle\*') -Destination (Join-Path $resourcesStaging 'python-runtime') -Recurse -Force
        if (-not (Test-Path -LiteralPath (Join-Path $resourcesStaging 'python-runtime\az_worker\az_worker.exe') -PathType Leaf)) {
            throw 'В подготовленные resources не попал автономный Python worker.'
        }
        Copy-Item -LiteralPath $appExe -Destination $stagedAppExe -Force
        $diagnosticLauncher = Join-Path $Root 'START_ASKOZERO_WITH_DIAGNOSTICS.bat'
        $stagedDiagnosticLauncher = Join-Path $releaseStagingRoot 'START_ASKOZERO_WITH_DIAGNOSTICS.bat'
        $diagnosticScript = Join-Path $Root 'START_ASKOZERO_WITH_DIAGNOSTICS.ps1'
        $stagedDiagnosticScript = Join-Path $releaseStagingRoot 'START_ASKOZERO_WITH_DIAGNOSTICS.ps1'
        if (-not (Test-Path -LiteralPath $diagnosticLauncher -PathType Leaf)) { throw 'Diagnostic launcher is missing from the source root.' }
        Copy-Item -LiteralPath $diagnosticLauncher -Destination $stagedDiagnosticLauncher -Force
        if (-not (Test-Path -LiteralPath $diagnosticScript -PathType Leaf)) { throw 'Diagnostic PowerShell script is missing from the source root.' }
        Copy-Item -LiteralPath $diagnosticScript -Destination $stagedDiagnosticScript -Force

        $nsisOutput = Join-Path $Root 'src-tauri\target\release\bundle\nsis'
        $installer = Get-ChildItem -LiteralPath $nsisOutput -Filter '*.exe' -File -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if (-not $installer) { throw 'Tauri не создал NSIS EXE в src-tauri\target\release\bundle\nsis.' }
        Copy-Item -LiteralPath $installer.FullName -Destination $stagedInstaller -Force

        Compress-Archive -Path (Join-Path $releaseStagingRoot '*') -DestinationPath $portableZipStaging -Force
        if (-not (Test-Path -LiteralPath $portableZipStaging -PathType Leaf)) { throw 'Не удалось подготовить ASKOZERO_Portable.zip.' }

        $hashLines = @(
            ((Get-FileHash -LiteralPath $stagedAppExe -Algorithm SHA256).Hash + '  ASKOZERO.exe'),
            ((Get-FileHash -LiteralPath $stagedInstaller -Algorithm SHA256).Hash + '  ASKOZERO_Setup.exe'),
            ((Get-FileHash -LiteralPath $portableZipStaging -Algorithm SHA256).Hash + '  ASKOZERO_Portable.zip')
        )
        Set-Content -LiteralPath $hashStaging -Value $hashLines -Encoding ASCII

        # Publish independently downloadable artifacts first. The desktop app and
        # its companion resources are committed last, with rollback on EXE failure.
        Publish-ReleaseFile -Source $stagedInstaller -Destination (Join-Path $Root 'ASKOZERO_Setup.exe')
        Publish-ReleaseFile -Source $portableZipStaging -Destination (Join-Path $Root 'ASKOZERO_Portable.zip')
        Publish-ReleaseFile -Source $hashStaging -Destination (Join-Path $Root 'SHA256SUMS.txt')

        Assert-ReleaseOutputAccess
        $resourcesBackup = Publish-ReleaseDirectory -SourceDirectory $resourcesStaging -DestinationDirectory (Join-Path $Root 'resources')
        try {
            $publishedIcon = Join-Path $Root 'resources\icons\ASKOZERO.ico'
            if (-not (Test-Path -LiteralPath $publishedIcon -PathType Leaf)) {
                throw 'Опубликованный resources не содержит обязательную иконку resources\icons\ASKOZERO.ico.'
            }
            $publishedIconHash = (Get-FileHash -LiteralPath $publishedIcon -Algorithm SHA256).Hash
            if ($sourceIconHash -ne $publishedIconHash) {
                throw 'SHA-256 опубликованной ASKOZERO.ico не совпадает с исходной иконкой; EXE не будет заменён.'
            }
            Publish-ReleaseFile -Source $stagedAppExe -Destination (Join-Path $Root 'ASKOZERO.exe')
            Publish-ReleaseFile -Source $stagedDiagnosticLauncher -Destination (Join-Path $Root 'START_ASKOZERO_WITH_DIAGNOSTICS.bat')
            Publish-ReleaseFile -Source $stagedDiagnosticScript -Destination (Join-Path $Root 'START_ASKOZERO_WITH_DIAGNOSTICS.ps1')
        } catch {
            if ($null -ne $resourcesBackup) {
                Restore-PreviousReleaseDirectory -BackupDirectory $resourcesBackup -DestinationDirectory (Join-Path $Root 'resources')
                $resourcesBackup = $null
            }
            throw
        }

        if ($null -ne $resourcesBackup -and (Test-Path -LiteralPath $resourcesBackup -PathType Container)) {
            Remove-Item -LiteralPath $resourcesBackup -Recurse -Force -ErrorAction SilentlyContinue
            $resourcesBackup = $null
        }
    } finally {
        if (Test-Path -LiteralPath $releaseStagingRoot) { Remove-Item -LiteralPath $releaseStagingRoot -Recurse -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $portableZipStaging) { Remove-Item -LiteralPath $portableZipStaging -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $hashStaging) { Remove-Item -LiteralPath $hashStaging -Force -ErrorAction SilentlyContinue }
    }

    Write-Host ''
    Write-Host 'ГОТОВО! DEV 0.9.9 собран.' -ForegroundColor Green
    Write-Host '  ASKOZERO.exe          — запуск приложения'
    Write-Host '  ASKOZERO_Setup.exe    — установщик Windows'
    Write-Host '  ASKOZERO_Portable.zip — переносимая версия с ресурсами'
    Write-Host '  SHA256SUMS.txt        — контрольные суммы'
    Write-Host '  START_ASKOZERO_WITH_DIAGNOSTICS.bat — запуск с живым журналом процессов'
    Write-Host 'EXE использует Windows GUI subsystem: консоль при обычном запуске не открывается.'
    if (-not $env:GITHUB_ACTIONS) { Start-Process explorer.exe -ArgumentList ('"' + $Root + '"') }
    Release-ReleaseBuildLock
    exit 0
}
catch {
    Write-Host ''
    Write-Host ('ОШИБКА СБОРКИ: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host 'Исправьте указанную проблему и снова запустите BUILD_RELEASE.bat.' -ForegroundColor Yellow
    Release-ReleaseBuildLock
    exit 1
}
