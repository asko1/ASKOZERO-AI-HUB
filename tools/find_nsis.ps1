# Locate NSIS even when winget installed it without adding makensis.exe to PATH.
# Prints exactly one path on success and exits with code 1 when no installation is found.
$ErrorActionPreference = 'SilentlyContinue'

function Test-MakensisPath([string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { return $null }
    $expanded = [Environment]::ExpandEnvironmentVariables($Path.Trim().Trim('"'))
    if (Test-Path -LiteralPath $expanded -PathType Leaf) {
        if ([IO.Path]::GetFileName($expanded) -ieq 'makensis.exe') { return (Resolve-Path -LiteralPath $expanded).Path }
    }
    foreach ($candidate in @(
        (Join-Path $expanded 'makensis.exe'),
        (Join-Path $expanded 'Bin\makensis.exe'),
        (Join-Path $expanded 'NSIS\makensis.exe')
    )) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    return $null
}

# First try normal PATH resolution.
$command = Get-Command 'makensis.exe' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if ($command -and (Test-Path -LiteralPath $command.Source -PathType Leaf)) {
    Write-Output $command.Source
    exit 0
}

$roots = @(
    $env:NSISDIR,
    (Join-Path $env:ProgramFiles 'NSIS'),
    (Join-Path ${env:ProgramFiles(x86)} 'NSIS'),
    (Join-Path $env:LOCALAPPDATA 'Programs\NSIS'),
    (Join-Path $env:LOCALAPPDATA 'NSIS'),
    (Join-Path $env:ProgramData 'NSIS'),
    (Join-Path $env:ChocolateyInstall 'lib\nsis\tools'),
    (Join-Path $env:ChocolateyInstall 'bin')
)
foreach ($root in $roots) {
    $found = Test-MakensisPath $root
    if ($found) { Write-Output $found; exit 0 }
}

# App Paths and uninstall records cover non-default installation directories.
$registryKeys = @(
    'HKCU:\Software\Microsoft\Windows\CurrentVersion\App Paths\makensis.exe',
    'HKLM:\Software\Microsoft\Windows\CurrentVersion\App Paths\makensis.exe',
    'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\makensis.exe'
)
foreach ($key in $registryKeys) {
    $entry = Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue
    if ($entry) {
        $found = Test-MakensisPath ([string]$entry.'(default)')
        if ($found) { Write-Output $found; exit 0 }
        $found = Test-MakensisPath ([string]$entry.Path)
        if ($found) { Write-Output $found; exit 0 }
    }
}

$uninstallKeys = @(
    'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
foreach ($key in $uninstallKeys) {
    foreach ($entry in (Get-ItemProperty -Path $key -ErrorAction SilentlyContinue)) {
        if (($entry.DisplayName -match 'Nullsoft Install System|\bNSIS\b') -or ($entry.InstallLocation -match 'NSIS')) {
            $locations = @([string]$entry.InstallLocation)
            if ($entry.DisplayIcon) {
                $icon = ([string]$entry.DisplayIcon -replace ',\s*\d+\s*$', '').Trim().Trim('"')
                $locations += $icon
            }
            foreach ($location in $locations) {
                $found = Test-MakensisPath $location
                if ($found) { Write-Output $found; exit 0 }
            }
        }
    }
}

# winget keeps package metadata under this directory; inspect only NSIS package folders.
$wingetRoots = @(
    (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages'),
    (Join-Path $env:ProgramFiles 'WinGet\Packages'),
    (Join-Path ${env:ProgramFiles(x86)} 'WinGet\Packages')
)
foreach ($root in $wingetRoots) {
    if (-not (Test-Path -LiteralPath $root -PathType Container)) { continue }
    $packages = Get-ChildItem -LiteralPath $root -Directory -Filter 'NSIS.NSIS_*' -ErrorAction SilentlyContinue
    foreach ($package in $packages) {
        $candidate = Get-ChildItem -LiteralPath $package.FullName -File -Filter 'makensis.exe' -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($candidate) { Write-Output $candidate.FullName; exit 0 }
    }
}

exit 1
