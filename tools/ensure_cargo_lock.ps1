[CmdletBinding()]
param(
    [string]$CargoPath = '',
    [string]$CargoHome = '',
    [string]$RustupHome = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
$Root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'resolve_rust_toolchain.ps1')

if (-not [string]::IsNullOrWhiteSpace($CargoPath)) {
    # The parent build script passes the already-resolved executable paths
    # explicitly. This avoids depending on child-process PATH inheritance.
    if (-not (Test-Path -LiteralPath $CargoPath -PathType Leaf)) {
        throw ('Переданный сборщиком Cargo не найден: ' + $CargoPath)
    }
    if (-not [string]::IsNullOrWhiteSpace($CargoHome)) { $env:CARGO_HOME = $CargoHome }
    if (-not [string]::IsNullOrWhiteSpace($RustupHome)) { $env:RUSTUP_HOME = $RustupHome }
    $cargoBin = Split-Path -Parent $CargoPath
    $env:Path = $cargoBin + ';' + $env:Path
    $rustToolchain = [pscustomobject]@{ CargoPath = (Resolve-Path -LiteralPath $CargoPath).Path }
} else {
    # Standalone/manual invocation remains self-contained and auto-discovers Rust.
    $rustToolchain = Initialize-RustToolchain -ProjectRoot $Root
}

Set-Location -LiteralPath $Root

$manifest = 'src-tauri\Cargo.toml'
$lockPath = Join-Path $Root 'src-tauri\Cargo.lock'

function Invoke-CargoMetadata([string[]]$Arguments, [string]$Label) {
    Write-Host ('> cargo.exe ' + ($Arguments -join ' ')) -ForegroundColor DarkGray
    $previous = $ErrorActionPreference
    $code = 1
    try {
        $ErrorActionPreference = 'Continue'
        & $rustToolchain.CargoPath @Arguments 2>&1 | ForEach-Object {
            $line = [string]$_
            # `cargo metadata` emits one very large JSON line on success. Keep
            # diagnostics visible without flooding the build console with JSON.
            if (-not [string]::IsNullOrWhiteSpace($line) -and $line -notmatch '^\s*\{') {
                Write-Host $line
            }
        }
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    if ($null -eq $code) { $code = 1 }
    if ($code -ne 0) {
        Write-Host ($Label + ' (код завершения: ' + $code + ')') -ForegroundColor Yellow
    }
    return [int]$code
}

if (-not (Test-Path -LiteralPath $rustToolchain.CargoPath -PathType Leaf)) {
    throw ('Не найден исполняемый Cargo: ' + $rustToolchain.CargoPath)
}
if (-not (Test-Path -LiteralPath (Join-Path $Root $manifest) -PathType Leaf)) {
    throw ('Не найден манифест Cargo: ' + $manifest)
}

# Preserve reproducible builds when the existing lock is already current.
if (Test-Path -LiteralPath $lockPath -PathType Leaf) {
    $currentCode = Invoke-CargoMetadata @('metadata', '--locked', '--format-version', '1', '--manifest-path', $manifest) 'Текущий Cargo.lock не прошёл проверку.'
    if ($currentCode -eq 0) {
        Write-Host 'Cargo.lock соответствует Cargo.toml; закреплённые версии сохранены.' -ForegroundColor Green
        exit 0
    }
    Write-Host 'Cargo.lock устарел относительно Cargo.toml. Выполняю безопасное обновление lock-файла...' -ForegroundColor Yellow
} else {
    Write-Host 'Cargo.lock отсутствует. Создаю lock-файл из текущего Cargo.toml...' -ForegroundColor Yellow
}

$hadOriginal = Test-Path -LiteralPath $lockPath -PathType Leaf
$backupPath = Join-Path $env:TEMP ('asko-cargo-lock-' + [Guid]::NewGuid().ToString('N') + '.bak')
if ($hadOriginal) {
    Copy-Item -LiteralPath $lockPath -Destination $backupPath -Force -ErrorAction Stop
}

function Restore-CargoLock {
    if ($hadOriginal -and (Test-Path -LiteralPath $backupPath -PathType Leaf)) {
        Copy-Item -LiteralPath $backupPath -Destination $lockPath -Force -ErrorAction Stop
    } elseif (-not $hadOriginal -and (Test-Path -LiteralPath $lockPath -PathType Leaf)) {
        Remove-Item -LiteralPath $lockPath -Force -ErrorAction Stop
    }
}

try {
    # Prefer the local registry/cache so a manifest-only lock refresh does not
    # require network access. Cargo updates Cargo.lock only after resolution.
    $resolveCode = Invoke-CargoMetadata @('metadata', '--offline', '--format-version', '1', '--manifest-path', $manifest) 'Офлайн-обновление Cargo.lock недоступно.'
    if ($resolveCode -ne 0) {
        Restore-CargoLock
        Write-Host 'В локальном Cargo-кэше недостаточно данных. Повторяю разрешение зависимостей с доступом к сети...' -ForegroundColor Yellow
        $resolveCode = Invoke-CargoMetadata @('metadata', '--format-version', '1', '--manifest-path', $manifest) 'Не удалось обновить Cargo.lock даже с доступом к сети.'
        if ($resolveCode -ne 0) {
            throw 'Cargo не смог разрешить зависимости. Исходный Cargo.lock будет восстановлен.'
        }
    }

    if (-not (Test-Path -LiteralPath $lockPath -PathType Leaf)) {
        throw 'Cargo завершил разрешение зависимостей, но Cargo.lock не появился.'
    }

    # The generated lock must now pass the exact same frozen check used by
    # Cargo test/check/Tauri release commands.
    $verifyCode = Invoke-CargoMetadata @('metadata', '--locked', '--format-version', '1', '--manifest-path', $manifest) 'Обновлённый Cargo.lock не прошёл повторную проверку --locked.'
    if ($verifyCode -ne 0) {
        throw 'Обновлённый Cargo.lock не соответствует манифесту.'
    }

    Write-Host 'Cargo.lock обновлён и повторно подтверждён через --locked.' -ForegroundColor Green
} catch {
    Restore-CargoLock
    throw
} finally {
    if (Test-Path -LiteralPath $backupPath -PathType Leaf) {
        Remove-Item -LiteralPath $backupPath -Force -ErrorAction SilentlyContinue
    }
}
