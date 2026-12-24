# Safely archive obsolete root-level update instructions during in-place source upgrades.
# Only root-level files matching the historical build-guide naming convention are handled; user data and unrelated files are untouched.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectRoot
)

$ErrorActionPreference = 'Stop'
$root = [System.IO.Path]::GetFullPath($ProjectRoot)
$archiveDirectory = Join-Path $root 'docs\archive'
$currentGuide = 'BUILD110_UPDATE_INSTRUCTIONS.txt'
$historicalGuides = @(
    'BUILD98_UPDATE_INSTRUCTIONS.txt',
    'BUILD99_UPDATE_INSTRUCTIONS.txt',
    'BUILD101_UPDATE_INSTRUCTIONS.txt',
    'BUILD107_UPDATE_INSTRUCTIONS.txt',
    'BUILD108_UPDATE_INSTRUCTIONS.txt',
    'BUILD109_UPDATE_INSTRUCTIONS.txt'
)
# Also capture older guides left behind by in-place ZIP extraction (for example Build 103, 105 or 106).
$rootGuides = Get-ChildItem -LiteralPath $root -File -Filter 'BUILD*_UPDATE_INSTRUCTIONS.txt' -ErrorAction SilentlyContinue
foreach ($rootGuide in $rootGuides) {
    if ($rootGuide.Name -ne $currentGuide -and $rootGuide.Name -match '^BUILD\d+(?:_R\d+)?_UPDATE_INSTRUCTIONS\.txt$' -and $historicalGuides -notcontains $rootGuide.Name) {
        $historicalGuides += $rootGuide.Name
    }
}

foreach ($fileName in ($historicalGuides | Sort-Object -Unique)) {
    $legacyPath = Join-Path $root $fileName
    if (-not (Test-Path -LiteralPath $legacyPath -PathType Leaf)) {
        continue
    }

    if (-not (Test-Path -LiteralPath $archiveDirectory -PathType Container)) {
        New-Item -ItemType Directory -Path $archiveDirectory -Force | Out-Null
    }

    $canonicalArchivePath = Join-Path $archiveDirectory $fileName
    if (-not (Test-Path -LiteralPath $canonicalArchivePath -PathType Leaf)) {
        Move-Item -LiteralPath $legacyPath -Destination $canonicalArchivePath
        if (Test-Path -LiteralPath $legacyPath) {
            throw ("Не удалось перенести устаревшую инструкцию {0} в docs\archive." -f $fileName)
        }
        Write-Host ("Устаревшая инструкция {0} перемещена в docs\archive." -f $fileName) -ForegroundColor Yellow
        continue
    }

    $legacyHash = (Get-FileHash -LiteralPath $legacyPath -Algorithm SHA256).Hash
    $archiveHash = (Get-FileHash -LiteralPath $canonicalArchivePath -Algorithm SHA256).Hash

    if ($legacyHash -eq $archiveHash) {
        Remove-Item -LiteralPath $legacyPath -Force
        if (Test-Path -LiteralPath $legacyPath) {
            throw ("Не удалось удалить точный дубликат инструкции {0} из корня проекта." -f $fileName)
        }
        Write-Host ("Удалена только точная дублирующая копия инструкции {0}; архивная версия сохранена." -f $fileName) -ForegroundColor Yellow
        continue
    }

    # Preserve a differing legacy file rather than overwriting the canonical archive.
    $stem = [System.IO.Path]::GetFileNameWithoutExtension($fileName)
    $extension = [System.IO.Path]::GetExtension($fileName)
    $hashSuffix = $legacyHash.Substring(0, 12).ToLowerInvariant()
    $preservedName = ($stem + '.legacy-' + $hashSuffix + $extension)
    $preservedPath = Join-Path $archiveDirectory $preservedName
    $index = 1
    $duplicateFound = $false
    while (Test-Path -LiteralPath $preservedPath) {
        $existingHash = (Get-FileHash -LiteralPath $preservedPath -Algorithm SHA256).Hash
        if ($existingHash -eq $legacyHash) {
            Remove-Item -LiteralPath $legacyPath -Force
            Write-Host ("Удалена точная дублирующая копия старой инструкции {0}; отличающаяся архивная версия сохранена." -f $fileName) -ForegroundColor Yellow
            $duplicateFound = $true
            break
        }
        $preservedName = ($stem + '.legacy-' + $hashSuffix + '-' + $index + $extension)
        $preservedPath = Join-Path $archiveDirectory $preservedName
        $index++
    }
    if ($duplicateFound) {
        continue
    }

    Move-Item -LiteralPath $legacyPath -Destination $preservedPath
    if (Test-Path -LiteralPath $legacyPath) {
        throw ("Не удалось сохранить прежнюю инструкцию {0} в архиве." -f $fileName)
    }
    Write-Host ("Отличающаяся инструкция {0} сохранена отдельно: {1}" -f $fileName, $preservedPath) -ForegroundColor Yellow
}
