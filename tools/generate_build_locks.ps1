[CmdletBinding()]
param([switch]$Force)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
$Root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'resolve_rust_toolchain.ps1')
$rustToolchain = Initialize-RustToolchain -ProjectRoot $Root

Set-Location -LiteralPath $Root

function Invoke-LockCommand([string]$Program, [string[]]$Arguments, [string]$FailureMessage) {
    Write-Host ('> ' + $Program + ' ' + ($Arguments -join ' ')) -ForegroundColor DarkGray
    $previous = $ErrorActionPreference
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
    } finally { $ErrorActionPreference = $previous }
    if ($null -eq $code -or $code -ne 0) {
        throw ($FailureMessage + ' (код завершения: ' + $code + ')')
    }
}

function Test-PythonVersion([string]$Program, [string[]]$Prefix) {
    try {
        $previous = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        $versionArgs = @($Prefix) + @('--version')
        $output = & $Program @versionArgs 2>&1
        $code = $LASTEXITCODE
        $ErrorActionPreference = $previous
        $versionText = ($output | Out-String).Trim()
        return ($code -eq 0 -and $versionText -match '^Python\s+3\.(11|12|13)(?:\.|$)')
    } catch {
        $ErrorActionPreference = $previous
        return $false
    }
}

function Select-LockPython {
    # Lock generation uses the project-local .venv or a normal installed Python.
    # It never requires the sibling training_env used by older development builds.
    $localVenv = Join-Path $Root '.venv\Scripts\python.exe'
    $pathCandidates = @($localVenv)
    foreach ($candidatePath in $pathCandidates) {
        if ((Test-Path -LiteralPath $candidatePath -PathType Leaf) -and (Test-PythonVersion $candidatePath @())) {
            $script:LockPythonProgram = $candidatePath
            $script:LockPythonPrefix = @()
            Write-Host ('Python для генерации requirements.lock: ' + $candidatePath) -ForegroundColor Green
            return
        }
    }

    $launcher = Get-Command 'py.exe' -ErrorAction SilentlyContinue
    if ($launcher) {
        foreach ($candidate in @('3.11', '3.12', '3.13')) {
            if (Test-PythonVersion $launcher.Source @('-' + $candidate)) {
                $script:LockPythonProgram = $launcher.Source
                $script:LockPythonPrefix = @('-' + $candidate)
                Write-Host ('Python для генерации requirements.lock: py -' + $candidate) -ForegroundColor Green
                return
            }
        }
    }

    $pythonCommand = Get-Command 'python.exe' -ErrorAction SilentlyContinue
    if ($pythonCommand -and (Test-PythonVersion $pythonCommand.Source @())) {
        $script:LockPythonProgram = $pythonCommand.Source
        $script:LockPythonPrefix = @()
        Write-Host ('Python для генерации requirements.lock: ' + $pythonCommand.Source) -ForegroundColor Green
        return
    }

    $knownPaths = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'),
        (Join-Path $env:ProgramFiles 'Python311\python.exe'),
        (Join-Path $env:ProgramFiles 'Python312\python.exe'),
        (Join-Path $env:ProgramFiles 'Python313\python.exe')
    )
    foreach ($candidatePath in $knownPaths) {
        if ((Test-Path -LiteralPath $candidatePath -PathType Leaf) -and (Test-PythonVersion $candidatePath @())) {
            $script:LockPythonProgram = $candidatePath
            $script:LockPythonPrefix = @()
            Write-Host ('Python для генерации requirements.lock: ' + $candidatePath) -ForegroundColor Green
            return
        }
    }

    throw 'Не найден Python 3.11–3.13. Проверены .venv проекта, py launcher и стандартные пути установки. Установите поддерживаемый Python для сборки; отдельная training_env не нужна.'
}

foreach ($tool in @('npm.cmd', 'cargo.exe')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "Не найден $tool. Установите Node.js 22.12+ и Rust stable с rustup."
    }
}

$packageLock = Join-Path $Root 'package-lock.json'
if ($Force -or -not (Test-Path -LiteralPath $packageLock -PathType Leaf)) {
    Invoke-LockCommand 'npm.cmd' @('install', '--package-lock-only', '--ignore-scripts', '--no-audit', '--no-fund') 'Не удалось создать package-lock.json.'
} else {
    Write-Host 'package-lock.json уже существует — сохраняю текущие закреплённые версии.' -ForegroundColor Green
}

$cargoLock = Join-Path $Root 'src-tauri\Cargo.lock'
if ($Force -or -not (Test-Path -LiteralPath $cargoLock -PathType Leaf)) {
    Invoke-LockCommand 'cargo.exe' @('generate-lockfile', '--manifest-path', 'src-tauri\Cargo.toml') 'Не удалось создать Cargo.lock.'
} else {
    $cargoLockHelper = Join-Path $PSScriptRoot 'ensure_cargo_lock.ps1'
    if (-not (Test-Path -LiteralPath $cargoLockHelper -PathType Leaf)) {
        throw 'Не найден tools\ensure_cargo_lock.ps1 для безопасной синхронизации Cargo.lock.'
    }
    $cargoLockHelperArgs = @('-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $cargoLockHelper, '-CargoPath', $rustToolchain.CargoPath, '-RustupHome', $rustToolchain.RustupHome)
    if (-not [string]::IsNullOrWhiteSpace([string]$rustToolchain.CargoHome)) { $cargoLockHelperArgs += @('-CargoHome', $rustToolchain.CargoHome) }
    Invoke-LockCommand 'powershell.exe' $cargoLockHelperArgs 'Не удалось синхронизировать Cargo.lock с Cargo.toml.'
}

$requirementsInputs = @('requirements.txt', 'build-requirements.txt', 'test-requirements.txt')
foreach ($inputName in $requirementsInputs) {
    $inputPath = Join-Path $Root $inputName
    if (-not (Test-Path -LiteralPath $inputPath -PathType Leaf)) {
        throw ('Невозможно создать requirements.lock: отсутствует входной файл ' + $inputName + '.')
    }
}

$requirementsLock = Join-Path $Root 'requirements.lock'
if ((Test-Path -LiteralPath $requirementsLock -PathType Leaf) -and -not $Force) {
    $existingText = [System.IO.File]::ReadAllText($requirementsLock)
    $existingHasHashes = ($existingText -match '(?m)^\s+--hash=sha256:')
    $existingHasPins = ($existingText -match '(?m)^[A-Za-z0-9_.-]+==')
    if ($existingHasHashes -and $existingHasPins) {
        Write-Host 'requirements.lock уже содержит закреплённые версии и SHA-256-хеши — сохраняю его.' -ForegroundColor Green
    } else {
        Write-Host 'Существующий requirements.lock неполный: отсутствуют закреплённые версии или SHA-256. Пересоздаю безопасно через временный файл.' -ForegroundColor Yellow
        $Force = $true
    }
}

if ($Force -or -not (Test-Path -LiteralPath $requirementsLock -PathType Leaf)) {
    Select-LockPython
    $tempVenv = Join-Path $env:TEMP ('asko-locktools-' + [Guid]::NewGuid().ToString('N'))
    $generatedLock = Join-Path $Root ('.requirements.lock.generated-' + [Guid]::NewGuid().ToString('N'))
    try {
        $venvArgs = @($script:LockPythonPrefix) + @('-m', 'venv', $tempVenv)
        Invoke-LockCommand $script:LockPythonProgram $venvArgs 'Не удалось создать временное окружение для pip-tools.'

        $tempPython = Join-Path $tempVenv 'Scripts\python.exe'
        if (-not (Test-Path -LiteralPath $tempPython -PathType Leaf)) {
            throw ('Временное Python-окружение создано без ожидаемого интерпретатора: ' + $tempPython)
        }
        Invoke-LockCommand $tempPython @('-m', 'pip', 'install', '--disable-pip-version-check', 'pip==26.3.1', 'pip-tools==7.7.0') 'Не удалось установить совместимую пару pip 26.3.1 и pip-tools 7.7.0.'
        Invoke-LockCommand $tempPython @('-c', "import importlib.metadata as m; assert m.version('pip') == '26.3.1'; assert m.version('pip-tools') == '7.7.0'; print('Resolver compatibility verified: pip 26.3.1 / pip-tools 7.7.0')") 'Установленные версии pip/pip-tools не прошли проверку совместимости.'

        $compileArgs = @(
            '-m', 'piptools', 'compile',
            '--resolver=backtracking',
            '--generate-hashes',
            '--allow-unsafe',
            '--strip-extras',
            '--output-file', $generatedLock
        )
        foreach ($inputName in $requirementsInputs) { $compileArgs += (Join-Path $Root $inputName) }
        Invoke-LockCommand $tempPython $compileArgs 'Не удалось сгенерировать requirements.lock из runtime/build/test requirements.'

        if (-not (Test-Path -LiteralPath $generatedLock -PathType Leaf)) {
            throw 'pip-tools завершился без ошибки, но временный requirements.lock не был создан.'
        }
        $generatedText = [System.IO.File]::ReadAllText($generatedLock)
        $hashMatches = [regex]::Matches($generatedText, '(?m)^\s+--hash=sha256:[0-9a-f]{64}\s*$')
        if ($hashMatches.Count -lt 3) {
            throw ('Сгенерированный requirements.lock содержит недостаточно SHA-256-хешей (' + $hashMatches.Count + '). Исходный lock-файл не изменён.')
        }
        if ($generatedText -notmatch '(?m)^([A-Za-z0-9_.-]+)==[^\r\n]+\\?$') {
            throw 'Сгенерированный requirements.lock не содержит закреплённых версий пакетов. Исходный lock-файл не изменён.'
        }

        # Publish only after the output passed hash and pin validation. Existing lock survives failure.
        Move-Item -LiteralPath $generatedLock -Destination $requirementsLock -Force
        Write-Host ('requirements.lock создан и проверен: ' + $hashMatches.Count + ' SHA-256-хешей.') -ForegroundColor Green
    } finally {
        if (Test-Path -LiteralPath $generatedLock) { Remove-Item -LiteralPath $generatedLock -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $tempVenv) { Remove-Item -LiteralPath $tempVenv -Recurse -Force -ErrorAction SilentlyContinue }
    }
}

Invoke-LockCommand 'cargo.exe' @('metadata','--locked','--format-version','1','--manifest-path','src-tauri\Cargo.toml') 'Проверка Cargo.lock завершилась ошибкой.'

$finalRequirementsText = [System.IO.File]::ReadAllText($requirementsLock)
if ($finalRequirementsText -notmatch '(?m)^\s+--hash=sha256:' -or $finalRequirementsText -notmatch '(?m)^[A-Za-z0-9_.-]+==') {
    throw 'Финальная проверка не пройдена: requirements.lock отсутствует, не закрепляет версии или не содержит SHA-256-хешей.'
}
Write-Host ''
Write-Host 'Файлы зависимостей закреплены и проверены:' -ForegroundColor Green
Write-Host '  package-lock.json'
Write-Host '  src-tauri\Cargo.lock'
Write-Host '  requirements.lock'
Write-Host 'Сохраните эти три файла вместе с исходниками. Не удаляйте их перед сборкой.' -ForegroundColor Yellow
