[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$ProjectRoot
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

# Use CPython's official embeddable distribution, not the interactive/per-user
# Windows installer. The ZIP always extracts python.exe directly to RuntimeRoot,
# cannot silently install to AppData, and does not register Python or edit PATH.
$PythonVersion = '3.13.17'
$RuntimeArchiveName = 'python-3.13.17-embeddable-amd64.zip'
$RuntimeArchiveUrl = "https://www.python.org/ftp/python/$PythonVersion/$RuntimeArchiveName"
# SHA-256 from the official CPython Windows release manifest entry pythonembed-3.13-64 in windows-3.13.17.json. This is the checksum for the exact *embeddable-amd64.zip* URL below (not the similarly named embed-amd64.zip alias).
$RuntimeArchiveSha256 = '0ba1ee4bfcbdc3a559d27e2e9ce76d04a7839947a23f46375872c755c0d463b8'
$PipVersion = '26.3.1'
$PipWheelName = 'pip-26.3.1-py3-none-any.whl'
$PipWheelUrl = 'https://files.pythonhosted.org/packages/81/58/267b69da183283de67d6f1567dca30b7725f556a5a96451a096e426097e4/pip-26.3.1-py3-none-any.whl'
$PipWheelSha256 = '5a08f47025d7d2502ca1434017098ba9ad26ab253cbfde8065aa4accc0d22afb'
$RuntimeRoot = Join-Path $ProjectRoot 'python\runtime_bundle\training_runtime\python'
$RuntimeBundleRoot = Split-Path -Parent $RuntimeRoot
$CacheRoot = Join-Path $env:LOCALAPPDATA 'ASKOZERO\BuildCache'
$RuntimeArchivePath = Join-Path $CacheRoot $RuntimeArchiveName
$PipWheelPath = Join-Path $CacheRoot $PipWheelName
$PythonExe = Join-Path $RuntimeRoot 'python.exe'
$PythonDll = Join-Path $RuntimeRoot 'python313.dll'
$PythonStdlib = Join-Path $RuntimeRoot 'python313.zip'
$PythonPth = Join-Path $RuntimeRoot 'python313._pth'
$SitePackages = Join-Path $RuntimeRoot 'Lib\site-packages'
$SiteCustomizeSource = Join-Path $ProjectRoot 'python\runtime_support\sitecustomize.py'

function Write-Stage([string]$Message) {
    Write-Host ('[TRAINING RUNTIME] ' + $Message) -ForegroundColor Cyan
}

function Invoke-NativeCapture([string]$FilePath, [string[]]$Arguments) {
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $output = @(& $FilePath @Arguments 2>&1)
        $exitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousPreference
    }
    return [PSCustomObject]@{ Output = $output; ExitCode = $exitCode }
}

function Ensure-VerifiedDownload([string]$Url, [string]$Destination, [string]$ExpectedSha256, [string]$Label) {
    $valid = $false
    if (Test-Path -LiteralPath $Destination -PathType Leaf) {
        $cachedHash = (Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash.ToLowerInvariant()
        $valid = ($cachedHash -eq $ExpectedSha256)
        if (-not $valid) {
            Remove-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue
        }
    }
    if (-not $valid) {
        Write-Stage "Downloading $Label..."
        Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing
    }
    if (-not (Test-Path -LiteralPath $Destination -PathType Leaf)) {
        throw ('Download did not create the expected file for {0}: {1}' -f $Label, $Destination)
    }
    $actualHash = (Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $ExpectedSha256) {
        Remove-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue
        throw "$Label SHA-256 mismatch. Expected $ExpectedSha256; received $actualHash."
    }
}

try {
    $ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
    New-Item -ItemType Directory -Force -Path $CacheRoot | Out-Null

    # A previous runtime is reusable only when the executable, standard library,
    # isolated path configuration, site hook and pinned pip are all present.
    $validRuntime = $false
    if ((Test-Path -LiteralPath $PythonExe -PathType Leaf) -and
        (Test-Path -LiteralPath $PythonDll -PathType Leaf) -and
        (Test-Path -LiteralPath $PythonStdlib -PathType Leaf) -and
        (Test-Path -LiteralPath $PythonPth -PathType Leaf) -and
        (Test-Path -LiteralPath (Join-Path $SitePackages 'pip\__init__.py') -PathType Leaf) -and
        (Test-Path -LiteralPath (Join-Path $SitePackages 'sitecustomize.py') -PathType Leaf)) {
        $pthText = Get-Content -LiteralPath $PythonPth -Raw
        $versionResult = Invoke-NativeCapture $PythonExe @('--version')
        $pipResult = Invoke-NativeCapture $PythonExe @('-m', 'pip', '--version')
        $versionText = ($versionResult.Output | Out-String).Trim()
        $pipText = ($pipResult.Output | Out-String).Trim()
        if ($versionResult.ExitCode -eq 0 -and $versionText -eq "Python $PythonVersion" -and
            $pipResult.ExitCode -eq 0 -and $pipText -match "pip\s+$([regex]::Escape($PipVersion))" -and
            $pthText -match '(?m)^import site\s*$' -and $pthText -match '(?m)^Lib\\site-packages\s*$') {
            $validRuntime = $true
            Write-Stage "Found isolated CPython $PythonVersion and pip $PipVersion."
        }
    }

    if (-not $validRuntime) {
        if (-not (Test-Path -LiteralPath $SiteCustomizeSource -PathType Leaf)) {
            throw "Missing ASKOZERO runtime site hook: $SiteCustomizeSource"
        }
        Ensure-VerifiedDownload $RuntimeArchiveUrl $RuntimeArchivePath $RuntimeArchiveSha256 'official CPython embeddable runtime'
        Ensure-VerifiedDownload $PipWheelUrl $PipWheelPath $PipWheelSha256 'pinned pip wheel'

        if (Test-Path -LiteralPath $RuntimeBundleRoot -PathType Container) {
            Remove-Item -LiteralPath $RuntimeBundleRoot -Recurse -Force -ErrorAction Stop
        }
        New-Item -ItemType Directory -Force -Path $RuntimeRoot | Out-Null
        Write-Stage 'Extracting the private CPython runtime into ASKOZERO resources (no installer, registry or PATH changes).'
        Expand-Archive -LiteralPath $RuntimeArchivePath -DestinationPath $RuntimeRoot -Force

        foreach ($requiredPath in @($PythonExe, $PythonDll, $PythonStdlib, $PythonPth)) {
            if (-not (Test-Path -LiteralPath $requiredPath -PathType Leaf)) {
                $presentFiles = (Get-ChildItem -LiteralPath $RuntimeRoot -File -Force | Select-Object -ExpandProperty Name) -join ', '
                throw "Official CPython archive did not produce required runtime file '$requiredPath'. Extracted root files: $presentFiles"
            }
        }

        # Embeddable Python is intentionally isolated. Enable only its own
        # stdlib, native extension directory and app-local site-packages.
        $pthContent = "python313.zip`r`n.`r`nLib\site-packages`r`nimport site`r`n"
        [System.IO.File]::WriteAllText($PythonPth, $pthContent, (New-Object System.Text.UTF8Encoding($false)))
        New-Item -ItemType Directory -Force -Path $SitePackages | Out-Null

        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [System.IO.Compression.ZipFile]::ExtractToDirectory($PipWheelPath, $SitePackages)
        Copy-Item -LiteralPath $SiteCustomizeSource -Destination (Join-Path $SitePackages 'sitecustomize.py') -Force

        if (-not (Test-Path -LiteralPath (Join-Path $SitePackages 'pip\__init__.py') -PathType Leaf)) {
            throw 'The verified pip wheel did not provide pip/__init__.py in the app-local Python runtime.'
        }
        Write-Stage 'Validating the extracted interpreter and pinned pip before Tauri bundling.'
    }

    $versionResult = Invoke-NativeCapture $PythonExe @('--version')
    $versionExit = $versionResult.ExitCode
    $versionText = ($versionResult.Output | Out-String).Trim()
    if ($versionExit -ne 0 -or $versionText -ne "Python $PythonVersion") {
        throw "Private Python version validation failed: $versionText (exit $versionExit)."
    }

    $pipResult = Invoke-NativeCapture $PythonExe @('-m', 'pip', '--version')
    $pipOutput = $pipResult.Output
    $pipExit = $pipResult.ExitCode
    $pipText = ($pipOutput | Out-String).Trim()
    if ($pipExit -ne 0 -or $pipText -notmatch "pip\s+$([regex]::Escape($PipVersion))") {
        throw "The private Python runtime does not provide pinned pip $PipVersion. Output: $pipText"
    }

    # Prove that the isolated runtime can load workspace packages through the
    # ASKOZERO-only environment variable without relying on PYTHONPATH, PATH or
    # changes to the user's global Python installation.
    $probeSite = Join-Path $CacheRoot 'training-runtime-probe-site'
    if (Test-Path -LiteralPath $probeSite -PathType Container) {
        Remove-Item -LiteralPath $probeSite -Recurse -Force -ErrorAction SilentlyContinue
    }
    New-Item -ItemType Directory -Force -Path $probeSite | Out-Null
    # Do not use python.exe -c with nested quotes here. Windows PowerShell 5.1
    # applies legacy native-command quoting rules and can strip quotes inside
    # the -c payload, turning valid Python into invalid source. A small UTF-8
    # probe file gives Python one ordinary path argument and behaves identically
    # in Windows PowerShell 5.1 and PowerShell 7.
    $probeScriptPath = Join-Path $CacheRoot 'training-runtime-site-probe.py'
    $probeScript = @'
import os
import sys

raw = os.environ.get("ASKOZERO_TRAINING_SITE_PACKAGES", "")
if not raw:
    raise SystemExit("ASKOZERO_TRAINING_SITE_PACKAGES was not provided")
expected = os.path.normcase(os.path.abspath(raw))
actual = {os.path.normcase(os.path.abspath(item or os.curdir)) for item in sys.path}
if expected not in actual:
    raise SystemExit("The explicit workspace site-packages directory is missing from sys.path")
print("site hook ok")
'@
    [System.IO.File]::WriteAllText($probeScriptPath, $probeScript, (New-Object System.Text.UTF8Encoding($false)))
    $probeEnvironment = [Environment]::GetEnvironmentVariable('ASKOZERO_TRAINING_SITE_PACKAGES', 'Process')
    try {
        $env:ASKOZERO_TRAINING_SITE_PACKAGES = $probeSite
        $probeResult = Invoke-NativeCapture $PythonExe @($probeScriptPath)
    } finally {
        if ($null -eq $probeEnvironment) { Remove-Item Env:\ASKOZERO_TRAINING_SITE_PACKAGES -ErrorAction SilentlyContinue }
        else { $env:ASKOZERO_TRAINING_SITE_PACKAGES = $probeEnvironment }
        Remove-Item -LiteralPath $probeSite -Recurse -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $probeScriptPath -Force -ErrorAction SilentlyContinue
    }
    if ($probeResult.ExitCode -ne 0 -or (($probeResult.Output | Out-String) -notmatch 'site hook ok')) {
        throw ('The private Python runtime could not resolve the selected data-root ML packages. ' + (($probeResult.Output | Out-String).Trim()))
    }

    $metadata = [ordered]@{
        runtime = 'ASKOZERO embedded CPython training runtime'
        python = $PythonVersion
        pip = $PipVersion
        architecture = 'win-amd64'
        source = 'python.org embeddable distribution'
        source_sha256 = $RuntimeArchiveSha256
        pip_wheel_sha256 = $PipWheelSha256
        install_scope = 'application-resource-only'
        modifies_path = $false
        modifies_registry = $false
        requires_external_training_env = $false
        workspace_package_path_variable = 'ASKOZERO_TRAINING_SITE_PACKAGES'
    }
    $metadataPath = Join-Path $RuntimeBundleRoot 'runtime-manifest.json'
    $metadata | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $metadataPath -Encoding UTF8
    Write-Stage "Verified isolated CPython $PythonVersion, pip $PipVersion and workspace package loading."
    return
} catch {
    Write-Host ('[TRAINING RUNTIME] ERROR: ' + $_.Exception.Message) -ForegroundColor Red
    throw
}
