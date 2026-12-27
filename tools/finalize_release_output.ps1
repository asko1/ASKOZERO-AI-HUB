[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$ProjectRoot
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
$nsisOutput = Join-Path $ProjectRoot 'src-tauri\target\release\bundle\nsis'
$releaseOutput = Join-Path $ProjectRoot 'release\windows-x64'
$canonicalName = 'ASKOZEROAIHub_Setup.exe'
$canonicalPath = Join-Path $releaseOutput $canonicalName
$pendingPath = Join-Path $releaseOutput ('.' + $canonicalName + '.pending')
$checksumPath = Join-Path $releaseOutput 'SHA256SUMS.txt'

if (-not (Test-Path -LiteralPath $nsisOutput -PathType Container)) {
    throw 'AZI-SETUP-1501 — NSIS output directory is missing; the release package was not produced.'
}
$candidates = @(Get-ChildItem -LiteralPath $nsisOutput -File -Filter '*setup.exe' | Sort-Object LastWriteTimeUtc -Descending)
if ($candidates.Count -ne 1) {
    throw "AZI-SETUP-1502 — Expected exactly one NSIS Setup EXE, found $($candidates.Count). The release will not publish ambiguous installers."
}
$source = $candidates[0]
if ($source.Length -lt 1MB) {
    throw 'AZI-SETUP-1503 — The NSIS Setup EXE is unexpectedly small; refusing to publish it.'
}

New-Item -ItemType Directory -Force -Path $releaseOutput | Out-Null
if (Test-Path -LiteralPath $pendingPath) { Remove-Item -LiteralPath $pendingPath -Force }
Copy-Item -LiteralPath $source.FullName -Destination $pendingPath -Force
$pendingHash = (Get-FileHash -LiteralPath $pendingPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($pendingHash -ne (Get-FileHash -LiteralPath $source.FullName -Algorithm SHA256).Hash.ToLowerInvariant()) {
    Remove-Item -LiteralPath $pendingPath -Force -ErrorAction SilentlyContinue
    throw 'AZI-SETUP-1504 — The copied Setup checksum does not match the verified NSIS output.'
}
$backupPath = Join-Path $releaseOutput ('.' + $canonicalName + '.previous')
if (Test-Path -LiteralPath $canonicalPath -PathType Leaf) {
    if (Test-Path -LiteralPath $backupPath) { Remove-Item -LiteralPath $backupPath -Force -ErrorAction SilentlyContinue }
    [System.IO.File]::Replace($pendingPath, $canonicalPath, $backupPath, $true)
} else {
    [System.IO.File]::Move($pendingPath, $canonicalPath)
}
$finalHash = (Get-FileHash -LiteralPath $canonicalPath -Algorithm SHA256).Hash.ToLowerInvariant()
$checksumPending = Join-Path $releaseOutput '.SHA256SUMS.txt.pending'
$utf8NoBom = New-Object System.Text.UTF8Encoding -ArgumentList $false
[System.IO.File]::WriteAllText($checksumPending, ($finalHash + '  ' + $canonicalName + [Environment]::NewLine), $utf8NoBom)
if (Test-Path -LiteralPath $checksumPath -PathType Leaf) {
    $checksumBackup = Join-Path $releaseOutput '.SHA256SUMS.txt.previous'
    if (Test-Path -LiteralPath $checksumBackup) { Remove-Item -LiteralPath $checksumBackup -Force -ErrorAction SilentlyContinue }
    [System.IO.File]::Replace($checksumPending, $checksumPath, $checksumBackup, $true)
    Remove-Item -LiteralPath $checksumBackup -Force -ErrorAction SilentlyContinue
} else {
    [System.IO.File]::Move($checksumPending, $checksumPath)
}
if (Test-Path -LiteralPath $backupPath) { Remove-Item -LiteralPath $backupPath -Force -ErrorAction SilentlyContinue }

# Only after the new canonical installer and its checksum are in place, remove stale
# generated installers/portable archives from this dedicated release-output folder.
Get-ChildItem -LiteralPath $releaseOutput -File | Where-Object {
    $_.FullName -ne $canonicalPath -and $_.FullName -ne $checksumPath -and
    $_.Extension.ToLowerInvariant() -in @('.exe', '.msi', '.zip', '.sha256')
} | Remove-Item -Force

$publishedExecutables = @(Get-ChildItem -LiteralPath $releaseOutput -File -Filter '*.exe')
if ($publishedExecutables.Count -ne 1 -or $publishedExecutables[0].Name -ne $canonicalName) {
    throw 'AZI-SETUP-1505 — Release output normalization failed; the folder does not contain exactly one canonical Setup EXE.'
}
Write-Host ('Published the single user installer: ' + $canonicalPath) -ForegroundColor Green
Write-Host ('SHA-256: ' + $finalHash) -ForegroundColor DarkGray
