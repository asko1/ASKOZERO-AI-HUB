# ASKOZERO AI Hub developer test launcher.
# Keep CMD wrappers intentionally tiny; all validation runs in PowerShell.
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
$Root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'resolve_rust_toolchain.ps1')
$rustToolchain = Initialize-RustToolchain -ProjectRoot $Root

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
    if ($code -ne 0) { throw ($FailureMessage + ' (код завершения: ' + $code + ')') }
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


function Test-NpmDependencyTree {
    # npm may write notices/warnings to stderr. Check the process exit code,
    # not PowerShell's interpretation of native stderr text.
    $previousErrorActionPreference = $ErrorActionPreference
    $code = 1
    try {
        $ErrorActionPreference = 'Continue'
        & npm.cmd ls --depth=0 2>&1 | Out-Null
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
    return ($code -eq 0)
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
        Write-Host 'package-lock.json отсутствует: выполняю npm install.' -ForegroundColor Yellow
        Invoke-Checked 'npm.cmd' @('install', '--no-audit', '--no-fund') $FailureMessage
    }
}

function Select-BuildPython {
    # Build tooling uses only the project-local .venv or a normal installed
    # Python. The user's separate training_env is never a build dependency.
    $preferredPythonPaths = @(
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
                Write-Host ('Python для проекта: py -' + $candidate) -ForegroundColor Green
                return
            }
        }
    }

    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'),
        (Join-Path $env:ProgramFiles 'Python311\python.exe'),
        (Join-Path $env:ProgramFiles 'Python312\python.exe'),
        (Join-Path $env:ProgramFiles 'Python313\python.exe')
    )
    $pythonCommand = Get-Command 'python.exe' -ErrorAction SilentlyContinue
    if ($pythonCommand) { $candidates = @($pythonCommand.Source) + $candidates }
    foreach ($candidatePath in $candidates) {
        if (-not (Test-Path -LiteralPath $candidatePath -PathType Leaf)) { continue }
        $versionText = & $candidatePath --version 2>&1 | Out-String
        if ($LASTEXITCODE -eq 0 -and $versionText -match 'Python\s+(3\.(11|12|13))(?:\.|\s|$)') {
            $script:PythonProgram = $candidatePath
            $script:PythonPrefix = @()
            Write-Host ('Python для проекта: ' + $versionText.Trim()) -ForegroundColor Green
            return
        }
    }

    if (Test-Command 'winget.exe') {
        $answer = Read-Host 'Нужен Python 3.11–3.13. Установить Python 3.13 x64 через winget? (Y/N)'
        if ($answer -match '^(Y|Д|YES|ДА)$') {
            Invoke-Checked 'winget.exe' @('install', '--id', 'Python.Python.3.13', '--exact', '--silent', '--accept-package-agreements', '--accept-source-agreements') 'Не удалось установить Python 3.13.'
            $launcher = Get-Command 'py.exe' -ErrorAction SilentlyContinue
            if ($launcher) {
                & $launcher.Source '-3.13' '--version' *> $null
                if ($LASTEXITCODE -eq 0) {
                    $script:PythonProgram = $launcher.Source
                    $script:PythonPrefix = @('-3.13')
                    return
                }
            }
            $installed = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
            if (Test-Path -LiteralPath $installed -PathType Leaf) {
                $script:PythonProgram = $installed
                $script:PythonPrefix = @()
                return
            }
        }
    }
    throw 'Для этого проекта нужна Python 3.11, 3.12 или 3.13. Python 3.14/3.15 пока не поддерживается используемыми зависимостями.'
}

function Invoke-SelectedPython([string[]]$Arguments, [string]$FailureMessage) {
    Invoke-Checked $script:PythonProgram (@($script:PythonPrefix) + @($Arguments)) $FailureMessage
}

function Set-VsDeveloperEnvironment {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswhere -PathType Leaf)) {
        if (Test-Command 'cl.exe') { return }
        throw 'Не найден Visual Studio Build Tools. Установите workload Desktop development with C++.'
    }
    $vsRootOutput = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось определить Visual Studio C++ Build Tools.' }
    $vsRoot = [string]($vsRootOutput | Select-Object -First 1)
    if ([string]::IsNullOrWhiteSpace($vsRoot)) {
        if (Test-Command 'cl.exe') { return }
        throw 'Компонент C++ Build Tools не найден.'
    }
    $devCmd = Join-Path $vsRoot 'Common7\Tools\VsDevCmd.bat'
    if (-not (Test-Path -LiteralPath $devCmd -PathType Leaf)) { throw ('Не найден VsDevCmd.bat: ' + $devCmd) }
    $commandLine = 'call "' + $devCmd + '" -no_logo -arch=x64 -host_arch=x64 >nul && set'
    $environmentDump = & $env:ComSpec /d /c $commandLine
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось активировать окружение Visual Studio C++.' }
    foreach ($line in $environmentDump) {
        $separator = $line.IndexOf('=')
        if ($separator -gt 0) {
            [Environment]::SetEnvironmentVariable($line.Substring(0, $separator), $line.Substring($separator + 1), 'Process')
        }
    }
    if (-not (Test-Command 'cl.exe')) { throw 'Компилятор cl.exe не найден после активации Visual Studio.' }
    Write-Host ('Visual Studio C++: ' + $vsRoot) -ForegroundColor Green
}

try {
    $docsCleanup = Join-Path $PSScriptRoot 'cleanup_build_history.ps1'
    if (-not (Test-Path -LiteralPath $docsCleanup -PathType Leaf)) { throw 'Не найден tools\cleanup_build_history.ps1.' }
    & $docsCleanup -ProjectRoot $Root
    Write-Host ('ASKOZERO AI Hub ' + $Version + ' — developer test') -ForegroundColor Cyan
    Write-Host ('Папка проекта: ' + $Root)

    $oldLauncher = Join-Path $Root 'START_ASKOZERO.bat'
    if (Test-Path -LiteralPath $oldLauncher) {
        Remove-Item -LiteralPath $oldLauncher -Force
        if (Test-Path -LiteralPath $oldLauncher) { throw 'Не удалось удалить устаревший START_ASKOZERO.bat.' }
        Write-Host 'Удалён устаревший START_ASKOZERO.bat.' -ForegroundColor Yellow
    }

    Ensure-AsciiDiagnosticLauncher

    Write-Stage '[1/6] Проверка инструментов'
    Select-BuildPython
    foreach ($tool in @('node.exe', 'npm.cmd', 'cargo.exe', 'rustc.exe', 'rustup.exe')) {
        if (-not (Test-Command $tool)) { throw ('Не найден обязательный инструмент: ' + $tool) }
    }
    $nodeVersion = (& node.exe -p 'process.versions.node').Trim()
    if ($nodeVersion -notmatch '^\d+\.\d+\.\d+$' -or [version]$nodeVersion -lt [version]'22.12.0') { throw ('Нужен Node.js 22.12+. Обнаружен: ' + $nodeVersion) }
    $npmVersion = (& npm.cmd --version).Trim()
    if ($LASTEXITCODE -ne 0 -or $npmVersion -notmatch '^\d+\.\d+\.\d+$' -or [version]$npmVersion -lt [version]'10.8.0') { throw ('Нужен npm 10.8+. Обнаружен: ' + $npmVersion) }
    Write-Host ('Node.js ' + $nodeVersion + ' / npm ' + $npmVersion) -ForegroundColor Green
    $rustVersionText = (& rustc.exe --version 2>&1 | Out-String).Trim()
    $rustVersionMatch = [regex]::Match($rustVersionText, '^rustc\s+(\d+\.\d+\.\d+)')
    if ($LASTEXITCODE -ne 0 -or -not $rustVersionMatch.Success) { throw ('Не удалось определить версию Rust: ' + $rustVersionText) }
    $rustVersion = [version]$rustVersionMatch.Groups[1].Value
    if ($rustVersion -lt [version]'1.94.0') { throw ('Для Tauri Opener требуется Rust 1.94 или новее. Обнаружен: ' + $rustVersionText) }
    Set-VsDeveloperEnvironment
    # VsDevCmd may replace PATH; restore the discovered Cargo/Rustup locations.
    $rustToolchain = Initialize-RustToolchain -ProjectRoot $Root

    $installedTargets = & rustup.exe target list --installed
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось прочитать список установленных Rust targets.' }
    if (-not ($installedTargets -contains 'x86_64-pc-windows-msvc')) {
        Invoke-Checked 'rustup.exe' @('target', 'add', 'x86_64-pc-windows-msvc') 'Не удалось установить Windows MSVC target для Rust.'
    }

    Write-Stage '[2/6] Подготовка и проверка lock-файлов зависимостей'
    $cargoLockHelper = Join-Path $Root 'tools\ensure_cargo_lock.ps1'
    if (-not (Test-Path -LiteralPath $cargoLockHelper -PathType Leaf)) { throw 'Не найден tools\ensure_cargo_lock.ps1 для проверки Cargo.lock.' }
    $cargoLockHelperArgs = @('-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $cargoLockHelper, '-CargoPath', $rustToolchain.CargoPath, '-RustupHome', $rustToolchain.RustupHome)
    if (-not [string]::IsNullOrWhiteSpace([string]$rustToolchain.CargoHome)) { $cargoLockHelperArgs += @('-CargoHome', $rustToolchain.CargoHome) }
    Invoke-Checked 'powershell.exe' $cargoLockHelperArgs 'Не удалось синхронизировать Cargo.lock с src-tauri\Cargo.toml.'
    $requiredLocks = @(
        (Join-Path $Root 'package-lock.json'),
        (Join-Path $Root 'src-tauri\Cargo.lock'),
        (Join-Path $Root 'requirements.lock')
    )
    $missingLocks = @($requiredLocks | Where-Object { -not (Test-Path -LiteralPath $_ -PathType Leaf) })
    $requirementsLockPath = Join-Path $Root 'requirements.lock'
    $requirementsLockHasHashes = $false
    $requirementsLockHasPins = $false
    if (Test-Path -LiteralPath $requirementsLockPath -PathType Leaf) {
        $existingLockText = [System.IO.File]::ReadAllText($requirementsLockPath)
        $requirementsLockHasHashes = ($existingLockText -match '(?m)^\s+--hash=sha256:')
        $requirementsLockHasPins = ($existingLockText -match '(?m)^[A-Za-z0-9_.-]+==')
    }
    if ($missingLocks.Count -gt 0 -or -not $requirementsLockHasHashes -or -not $requirementsLockHasPins) {
        $generatorPath = Join-Path $Root 'tools\generate_build_locks.ps1'
        if (-not (Test-Path -LiteralPath $generatorPath -PathType Leaf)) {
            throw 'Не найден tools\generate_build_locks.ps1. Распакуйте полный исходный пакет приложения.'
        }
        Write-Host 'Генерирую недостающие npm/Cargo/Python lock-файлы до установки зависимостей...' -ForegroundColor Yellow
        Invoke-Checked 'powershell.exe' @('-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $generatorPath) 'Не удалось подготовить dependency lock-файлы. Проверьте вывод генератора.'
    }
    $missingLocks = @($requiredLocks | Where-Object { -not (Test-Path -LiteralPath $_ -PathType Leaf) })
    if ($missingLocks.Count -gt 0) {
        $missingNames = ($missingLocks | ForEach-Object { $_.Substring($Root.Length + 1) }) -join ', '
        throw ('После генерации отсутствуют lock-файлы: ' + $missingNames + '.')
    }
    $verifiedRequirementsLock = [System.IO.File]::ReadAllText($requirementsLockPath)
    if ($verifiedRequirementsLock -notmatch '(?m)^\s+--hash=sha256:' -or $verifiedRequirementsLock -notmatch '(?m)^[A-Za-z0-9_.-]+==') {
        throw 'requirements.lock должен содержать закреплённые версии пакетов и SHA-256-хеши после генерации.'
    }
    Write-Host 'Все три dependency lock-файла на месте; тестовая установка будет воспроизводимой.' -ForegroundColor Green

    Write-Stage '[3/6] Подготовка изолированного Python-окружения'
    $venvPython = Join-Path $Root '.venv\Scripts\python.exe'
    $useExisting = $false
    if (Test-Path -LiteralPath $venvPython -PathType Leaf) {
        # Use the interpreter's version banner instead of an inline source string: this
        # avoids PowerShell 5.1 native-argument quoting differences on Windows.
        $existingVersionOutput = & $venvPython --version 2>&1
        $existingVersionExit = $LASTEXITCODE
        $existingVersion = ($existingVersionOutput | Out-String).Trim()
        if ($existingVersionExit -eq 0 -and $existingVersion -match '^Python\s+3\.(11|12|13)(?:\.|$)') { $useExisting = $true }
    }
    if (-not $useExisting) {
        $oldVenv = Join-Path $Root '.venv'
        if (Test-Path -LiteralPath $oldVenv) { Remove-Item -LiteralPath $oldVenv -Recurse -Force }
        Invoke-SelectedPython @('-m', 'venv', '.venv') 'Не удалось создать виртуальное окружение Python.'
    }
    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) { throw 'Виртуальное окружение не создало .venv\Scripts\python.exe.' }
    Invoke-Checked $venvPython @('-m', 'pip', 'install', 'pip==26.3.1') 'Не удалось установить закреплённую версию pip 26.3.1.'
    Install-PythonDependencies -FallbackArguments @('-r', 'requirements.txt', '-r', 'test-requirements.txt') -FailureMessage 'Не удалось установить Python- и тестовые зависимости.'

    Write-Stage '[4/6] Проверка frontend-зависимостей'
    $needNpmInstall = -not (Test-Path -LiteralPath (Join-Path $Root 'node_modules\.bin\vite.cmd') -PathType Leaf) -or -not (Test-Path -LiteralPath (Join-Path $Root 'node_modules\.bin\tauri.cmd') -PathType Leaf)
    if (-not $needNpmInstall -and -not (Test-NpmDependencyTree)) {
        $needNpmInstall = $true
    }
    if ($needNpmInstall) { Install-NpmDependencies 'Не удалось установить frontend-зависимости.' }

    Write-Stage '[5/6] Python, frontend и Rust проверки'
    Invoke-Checked $venvPython @('-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests') 'Полный набор основных Python-тестов завершился с ошибкой.'
    Invoke-Checked $venvPython @('tools\audit_localization.py', '--strict-ui') 'Строгий аудит локализации завершился с ошибкой.'
    Invoke-Checked $venvPython @('tools\audit_project_hygiene.py') 'Аудит ресурсов и структуры документации завершился с ошибкой.'
    Invoke-Checked $venvPython @('tools\audit_worker_protocol.py') 'Контракт IPC Worker расходится между Rust, TypeScript и Python.'
    # Run every executable Node contract suite, plus cross-runtime parity.
    Invoke-Checked 'node.exe' @('tools\audit_backend_localization.cjs') 'Backend localization contracts are not synchronized.'
    Invoke-Checked 'node.exe' @('tools\run_node_contract_tests.cjs') 'One or more Node.js contract tests failed.'
    Invoke-Checked $venvPython @('tools\check_python_sources.py') 'Проверка синтаксиса Python-модулей ASKOZERO завершилась с ошибкой.'
    Invoke-Checked 'npm.cmd' @('run', 'build') 'TypeScript/Vite build завершился с ошибкой.'
    $cargoLockArgs = if (Test-Path -LiteralPath (Join-Path $Root 'src-tauri\Cargo.lock') -PathType Leaf) { @('--locked') } else { @() }
    Invoke-Checked 'cargo.exe' (@('test') + $cargoLockArgs + @('--manifest-path', 'src-tauri\Cargo.toml')) 'Rust unit tests завершились с ошибкой.'
    $cargoLockArgs = if (Test-Path -LiteralPath (Join-Path $Root 'src-tauri\Cargo.lock') -PathType Leaf) { @('--locked') } else { @() }
    Invoke-Checked 'cargo.exe' (@('check') + $cargoLockArgs + @('--manifest-path', 'src-tauri\Cargo.toml', '--target', 'x86_64-pc-windows-msvc')) 'Rust/Tauri cargo check завершился с ошибкой.'

    Write-Stage '[6/6] Запуск ASKOZERO в режиме разработки'
    Write-Host 'Оставьте это окно открытым во время проверки приложения. Для остановки нажмите Ctrl+C.' -ForegroundColor Yellow
    Invoke-Checked 'npm.cmd' @('run', 'tauri', '--', 'dev') 'Не удалось запустить Tauri development app.'
    exit 0
}
catch {
    Write-Host ''
    Write-Host ('ОШИБКА: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host 'Исправьте указанную проблему и снова запустите BUILD_TEST.bat.' -ForegroundColor Yellow
    exit 1
}
