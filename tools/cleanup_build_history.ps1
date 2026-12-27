# Remove generated per-build documentation clutter from an existing source checkout.
# Only strict, versioned project-document naming patterns are touched. No directory
# trees, app data, settings, model files, datasets, logs or credentials are removed.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectRoot
)

$ErrorActionPreference = 'Stop'
$root = [System.IO.Path]::GetFullPath($ProjectRoot)
$docsRoot = Join-Path $root 'docs'
$scanDirectories = @($root, $docsRoot, (Join-Path $docsRoot 'archive'))
$obsoletePatterns = @(
    '^BUILD\d+(?:_R\d+)?_UPDATE_INSTRUCTIONS\.txt$',
    '^BUILD_\d+.*\.md$',
    '^BUILD_\d+_LOCALIZATION_AUDIT\.txt$',
    '^LOCALIZATION_BUILD_\d+_STATUS\.md$',
    '^CHANGELOG_BUILD\d+(?:_R\d+)?\.md$'
)

$removed = 0
foreach ($directory in $scanDirectories) {
    if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
        continue
    }
    foreach ($file in (Get-ChildItem -LiteralPath $directory -File -Force -ErrorAction SilentlyContinue)) {
        $isObsolete = $false
        foreach ($pattern in $obsoletePatterns) {
            if ($file.Name -match $pattern) {
                $isObsolete = $true
                break
            }
        }
        if ($isObsolete) {
            Remove-Item -LiteralPath $file.FullName -Force -ErrorAction Stop
            if (Test-Path -LiteralPath $file.FullName) {
                throw ('Could not remove obsolete project note: {0}' -f $file.FullName)
            }
            $removed++
        }
    }
}

$archiveDirectory = Join-Path $docsRoot 'archive'
if ((Test-Path -LiteralPath $archiveDirectory -PathType Container) -and
    -not (Get-ChildItem -LiteralPath $archiveDirectory -Force | Select-Object -First 1)) {
    Remove-Item -LiteralPath $archiveDirectory -Force -ErrorAction Stop
}

Write-Host ('Removed {0} obsolete per-build documentation file(s); project source and user data were not touched.' -f $removed) -ForegroundColor Green
