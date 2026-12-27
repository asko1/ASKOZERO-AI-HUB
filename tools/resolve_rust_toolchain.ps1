# Automatic Rust/Cargo discovery for Windows builds.
# No manual CARGO_HOME/RUSTUP_HOME/PATH setup is required.
# The resolver reads process/user/machine environment, Windows PATH, the
# project volume, standard Rustup locations on fixed drives, and command lookup.

function Get-RustEnvironmentValues {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)][string]$Name)

    $values = New-Object System.Collections.Generic.List[string]
    foreach ($target in @(
        [System.EnvironmentVariableTarget]::Process,
        [System.EnvironmentVariableTarget]::User,
        [System.EnvironmentVariableTarget]::Machine
    )) {
        try {
            $value = [Environment]::GetEnvironmentVariable($Name, $target)
            if (-not [string]::IsNullOrWhiteSpace($value)) {
                $expanded = [Environment]::ExpandEnvironmentVariables($value.Trim().Trim('"'))
                if (-not [string]::IsNullOrWhiteSpace($expanded) -and
                    -not ($values | Where-Object { $_.TrimEnd('\') -ieq $expanded.TrimEnd('\') })) {
                    $values.Add($expanded)
                }
            }
        } catch { }
    }

    # Registry reads cover custom environment values that were saved after the
    # current Explorer/terminal process started and therefore are not inherited.
    $registryPaths = @(
        'HKCU:\Environment',
        'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment'
    )
    foreach ($registryPath in $registryPaths) {
        try {
            $properties = Get-ItemProperty -LiteralPath $registryPath -ErrorAction Stop
            $property = $properties.PSObject.Properties[$Name]
            if ($null -ne $property -and -not [string]::IsNullOrWhiteSpace([string]$property.Value)) {
                $expanded = [Environment]::ExpandEnvironmentVariables(([string]$property.Value).Trim().Trim('"'))
                if (-not ($values | Where-Object { $_.TrimEnd('\') -ieq $expanded.TrimEnd('\') })) {
                    $values.Add($expanded)
                }
            }
        } catch { }
    }

    return @($values.ToArray())
}

function Add-RustUniquePath {
    param(
        # Empty candidate collections are normal during auto-discovery (for
        # example, when PATH or CARGO_HOME is not defined). PowerShell 5.1
        # otherwise rejects an empty collection before the function can add
        # the next discovered path.
        [Parameter(Mandatory = $true)]
        [AllowEmptyCollection()]
        [System.Collections.Generic.List[string]]$List,
        [string]$Path
    )
    if ([string]::IsNullOrWhiteSpace($Path)) { return }
    $candidate = [Environment]::ExpandEnvironmentVariables($Path.Trim().Trim('"'))
    if ([string]::IsNullOrWhiteSpace($candidate)) { return }
    foreach ($existing in $List) {
        if ($existing.TrimEnd('\') -ieq $candidate.TrimEnd('\')) { return }
    }
    $List.Add($candidate)
}

function Initialize-RustToolchain {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProjectRoot
    )

    $resolvedRoot = (Resolve-Path -LiteralPath $ProjectRoot -ErrorAction Stop).Path
    $projectDriveRoot = [System.IO.Path]::GetPathRoot($resolvedRoot)

    $driveRoots = New-Object System.Collections.Generic.List[string]
    if (-not [string]::IsNullOrWhiteSpace($projectDriveRoot)) {
        Add-RustUniquePath -List $driveRoots -Path $projectDriveRoot
    }
    try {
        foreach ($drive in [System.IO.DriveInfo]::GetDrives()) {
            try {
                if ($drive.IsReady -and $drive.DriveType -eq [System.IO.DriveType]::Fixed) {
                    Add-RustUniquePath -List $driveRoots -Path $drive.RootDirectory.FullName
                }
            } catch { }
        }
    } catch { }

    $pathDirectories = New-Object System.Collections.Generic.List[string]
    foreach ($pathValue in (Get-RustEnvironmentValues -Name 'Path')) {
        foreach ($entry in ($pathValue -split ';')) {
            if (-not [string]::IsNullOrWhiteSpace($entry)) {
                Add-RustUniquePath -List $pathDirectories -Path $entry
            }
        }
    }

    $cargoHomes = New-Object System.Collections.Generic.List[string]
    foreach ($value in (Get-RustEnvironmentValues -Name 'CARGO_HOME')) {
        Add-RustUniquePath -List $cargoHomes -Path $value
    }
    if (-not [string]::IsNullOrWhiteSpace($env:USERPROFILE)) {
        Add-RustUniquePath -List $cargoHomes -Path (Join-Path $env:USERPROFILE '.cargo')
    }
    foreach ($driveRoot in $driveRoots) {
        Add-RustUniquePath -List $cargoHomes -Path (Join-Path $driveRoot '.cargo')
    }

    $cargoCandidates = New-Object System.Collections.Generic.List[string]
    foreach ($cargoHome in $cargoHomes) {
        Add-RustUniquePath -List $cargoCandidates -Path (Join-Path $cargoHome 'bin\cargo.exe')
    }
    foreach ($directory in $pathDirectories) {
        Add-RustUniquePath -List $cargoCandidates -Path (Join-Path $directory 'cargo.exe')
    }
    $cargoCommand = Get-Command 'cargo.exe' -CommandType Application -ErrorAction SilentlyContinue
    if ($null -ne $cargoCommand) {
        $commandPath = if (-not [string]::IsNullOrWhiteSpace($cargoCommand.Source)) { $cargoCommand.Source } else { $cargoCommand.Definition }
        Add-RustUniquePath -List $cargoCandidates -Path $commandPath
    }
    $whereExe = Join-Path $env:SystemRoot 'System32\where.exe'
    if (Test-Path -LiteralPath $whereExe -PathType Leaf) {
        try {
            $whereResults = & $whereExe cargo.exe 2>$null
            foreach ($whereResult in $whereResults) { Add-RustUniquePath -List $cargoCandidates -Path ([string]$whereResult) }
        } catch { }
    }

    $cargoPath = $null
    foreach ($candidate in $cargoCandidates) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            $cargoPath = (Resolve-Path -LiteralPath $candidate).Path
            break
        }
    }
    if ($null -eq $cargoPath) {
        $checked = ($cargoCandidates | Select-Object -Unique) -join '; '
        throw ('Cargo не найден автоматически. Проверены CARGO_HOME из окружения/реестра, Windows PATH, профиль пользователя и стандартные .cargo\bin на локальных дисках. Проверенные пути: ' + $checked)
    }

    $cargoBin = Split-Path -Parent $cargoPath
    $cargoHome = Split-Path -Parent $cargoBin
    $cargoHomeIsRustHome = ((Split-Path -Leaf $cargoHome) -ieq '.cargo')

    $rustupHomes = New-Object System.Collections.Generic.List[string]
    foreach ($value in (Get-RustEnvironmentValues -Name 'RUSTUP_HOME')) {
        Add-RustUniquePath -List $rustupHomes -Path $value
    }
    if (-not [string]::IsNullOrWhiteSpace($env:USERPROFILE)) {
        Add-RustUniquePath -List $rustupHomes -Path (Join-Path $env:USERPROFILE '.rustup')
    }
    foreach ($driveRoot in $driveRoots) {
        Add-RustUniquePath -List $rustupHomes -Path (Join-Path $driveRoot '.rustup')
    }
    $cargoHomeParent = Split-Path -Parent $cargoHome
    if (-not [string]::IsNullOrWhiteSpace($cargoHomeParent)) {
        Add-RustUniquePath -List $rustupHomes -Path (Join-Path $cargoHomeParent '.rustup')
    }

    $rustupCandidates = New-Object System.Collections.Generic.List[string]
    Add-RustUniquePath -List $rustupCandidates -Path (Join-Path $cargoBin 'rustup.exe')
    foreach ($directory in $pathDirectories) {
        Add-RustUniquePath -List $rustupCandidates -Path (Join-Path $directory 'rustup.exe')
    }
    foreach ($cargoHomeCandidate in $cargoHomes) {
        Add-RustUniquePath -List $rustupCandidates -Path (Join-Path $cargoHomeCandidate 'bin\rustup.exe')
    }
    $rustupCommand = Get-Command 'rustup.exe' -CommandType Application -ErrorAction SilentlyContinue
    if ($null -ne $rustupCommand) {
        $commandPath = if (-not [string]::IsNullOrWhiteSpace($rustupCommand.Source)) { $rustupCommand.Source } else { $rustupCommand.Definition }
        Add-RustUniquePath -List $rustupCandidates -Path $commandPath
    }
    if (Test-Path -LiteralPath $whereExe -PathType Leaf) {
        try {
            $whereResults = & $whereExe rustup.exe 2>$null
            foreach ($whereResult in $whereResults) { Add-RustUniquePath -List $rustupCandidates -Path ([string]$whereResult) }
        } catch { }
    }

    $rustupPath = $null
    foreach ($candidate in $rustupCandidates) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            $rustupPath = (Resolve-Path -LiteralPath $candidate).Path
            break
        }
    }
    if ($null -eq $rustupPath) {
        $checked = ($rustupCandidates | Select-Object -Unique) -join '; '
        throw ('Cargo найден, но rustup.exe не найден автоматически. Проверены каталог Cargo, Windows PATH, CARGO_HOME из окружения/реестра и стандартные Rustup locations. Проверенные пути: ' + $checked)
    }

    # Pick a real Rustup home. The command's own `show home` is the authoritative
    # fallback for custom installations that are not in a conventional folder.
    $rustupHome = $null
    foreach ($candidate in $rustupHomes) {
        if (Test-Path -LiteralPath (Join-Path $candidate 'toolchains') -PathType Container) {
            $rustupHome = (Resolve-Path -LiteralPath $candidate).Path
            break
        }
    }
    if ($null -eq $rustupHome) {
        $savedRustupHome = $env:RUSTUP_HOME
        try {
            Remove-Item Env:RUSTUP_HOME -ErrorAction SilentlyContinue
            $homeOutput = & $rustupPath show home 2>&1
            $homeExit = $LASTEXITCODE
            if ($homeExit -eq 0) {
                $homeCandidate = [string]($homeOutput | Select-Object -Last 1)
                $homeCandidate = $homeCandidate.Trim()
                if (-not [string]::IsNullOrWhiteSpace($homeCandidate) -and
                    (Test-Path -LiteralPath (Join-Path $homeCandidate 'toolchains') -PathType Container)) {
                    $rustupHome = (Resolve-Path -LiteralPath $homeCandidate).Path
                }
            }
        } finally {
            if ([string]::IsNullOrWhiteSpace($savedRustupHome)) {
                Remove-Item Env:RUSTUP_HOME -ErrorAction SilentlyContinue
            } else {
                $env:RUSTUP_HOME = $savedRustupHome
            }
        }
    }
    if ($null -eq $rustupHome) {
        $checked = ($rustupHomes | Select-Object -Unique) -join '; '
        throw ('Найден Cargo и rustup.exe, но не найдено установленное Rust toolchain home. Проверены RUSTUP_HOME из окружения/реестра, профиль пользователя, корни локальных дисков и `rustup show home`. Проверенные пути: ' + $checked)
    }

    # Set only the Rust variables needed by this build process. These values are
    # inherited by nested PowerShell/CMD/npm/Cargo processes; Windows settings
    # are not permanently changed.
    if ($cargoHomeIsRustHome -or (Test-Path -LiteralPath (Join-Path $cargoHome 'registry') -PathType Container)) {
        $env:CARGO_HOME = $cargoHome
    } elseif ([string]::IsNullOrWhiteSpace($env:CARGO_HOME)) {
        $profileCargo = if (-not [string]::IsNullOrWhiteSpace($env:USERPROFILE)) { Join-Path $env:USERPROFILE '.cargo' } else { $null }
        if (-not [string]::IsNullOrWhiteSpace($profileCargo) -and (Test-Path -LiteralPath $profileCargo -PathType Container)) {
            $env:CARGO_HOME = $profileCargo
        }
    }
    $env:RUSTUP_HOME = $rustupHome

    $prepend = New-Object System.Collections.Generic.List[string]
    Add-RustUniquePath -List $prepend -Path $cargoBin
    $rustupBin = Split-Path -Parent $rustupPath
    Add-RustUniquePath -List $prepend -Path $rustupBin
    $existingPath = New-Object System.Collections.Generic.List[string]
    foreach ($entry in ($env:Path -split ';')) {
        if (-not [string]::IsNullOrWhiteSpace($entry)) { Add-RustUniquePath -List $existingPath -Path $entry }
    }
    $mergedPath = New-Object System.Collections.Generic.List[string]
    foreach ($entry in $prepend) { Add-RustUniquePath -List $mergedPath -Path $entry }
    foreach ($entry in $existingPath) { Add-RustUniquePath -List $mergedPath -Path $entry }
    $env:Path = $mergedPath -join ';'

    # rustup --version writes its informational banner (including the active
    # rustc version) to stderr on supported releases. Windows PowerShell 5.1
    # converts native stderr into NativeCommandError records; with the build's
    # global ErrorActionPreference='Stop' this can abort even when rustup exits
    # successfully. Treat native stderr as captured diagnostic output here and
    # decide success exclusively from each executable's exit code.
    $previousVersionErrorActionPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $cargoVersion = (& $cargoPath '--version' 2>&1 | Out-String).Trim()
        $cargoExitCode = $LASTEXITCODE
        $rustupVersion = (& $rustupPath '--version' 2>&1 | Out-String).Trim()
        $rustupExitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousVersionErrorActionPreference
    }

    if ($cargoExitCode -ne 0) {
        throw ('Cargo найден, но не запускается: ' + $cargoPath + ' ' + $cargoVersion)
    }
    if ($rustupExitCode -ne 0) {
        throw ('rustup найден, но не запускается: ' + $rustupPath + ' ' + $rustupVersion)
    }

    Write-Host ('Rust/Cargo автоматически обнаружены: ' + $cargoPath + ' (' + $cargoVersion.Trim() + ')') -ForegroundColor Green
    Write-Host ('rustup: ' + $rustupPath + ' (' + $rustupVersion.Trim() + ')') -ForegroundColor Green
    Write-Host ('CARGO_HOME: ' + $(if (-not [string]::IsNullOrWhiteSpace($env:CARGO_HOME)) { $env:CARGO_HOME } else { '(Cargo default)' })) -ForegroundColor DarkGray
    Write-Host ('RUSTUP_HOME: ' + $rustupHome) -ForegroundColor DarkGray

    return [pscustomobject]@{
        CargoPath = $cargoPath
        RustupPath = $rustupPath
        CargoHome = $env:CARGO_HOME
        RustupHome = $rustupHome
    }
}
