$ErrorActionPreference = 'Stop'
$Host.UI.RawUI.WindowTitle = 'ASKOZERO AI Hub · Live Diagnostics'
try {
    $Host.UI.RawUI.BackgroundColor = 'Black'
    $Host.UI.RawUI.ForegroundColor = 'Gray'
    Clear-Host
} catch {}

function Write-Frame([string]$Text, [ConsoleColor]$Color = [ConsoleColor]::Cyan) {
    Write-Host $Text -ForegroundColor $Color
}
function Write-Entry([string]$Line) {
    if ([string]::IsNullOrWhiteSpace($Line)) { return }
    try {
        $entry = $Line | ConvertFrom-Json -ErrorAction Stop
        $stamp = [string]$entry.timestamp
        if (-not $stamp) { $stamp = (Get-Date).ToString('HH:mm:ss') }
        $level = ([string]$entry.level).ToUpperInvariant()
        $status = [string]$entry.status
        $task = [string]$entry.taskType
        $message = [string]$entry.message
        $tag = if ($task) { "[$task]" } else { '[APP]' }
        $color = switch ($level) {
            'ERROR' { [ConsoleColor]::Red }
            'WARNING' { [ConsoleColor]::Yellow }
            'SUCCESS' { [ConsoleColor]::Green }
            default { [ConsoleColor]::Cyan }
        }
        if ($status -eq 'failed') { $color = [ConsoleColor]::Red }
        $shortStamp = $stamp
        try { $shortStamp = ([DateTimeOffset]::Parse($stamp)).ToLocalTime().ToString('HH:mm:ss') } catch {}
        Write-Host ("{0} {1,-7} {2} {3}" -f $shortStamp, $level, $tag, $message) -ForegroundColor $color
        if ($entry.progress -ne $null) {
            Write-Host ("           progress: {0}%" -f [math]::Round([double]$entry.progress, 1)) -ForegroundColor DarkGray
        }
    } catch {
        Write-Host $Line -ForegroundColor DarkGray
    }
}

$appDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe = Join-Path $appDir 'ASKOZERO.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    $parentExe = Join-Path (Split-Path -Parent $appDir) 'ASKOZERO.exe'
    if (Test-Path -LiteralPath $parentExe -PathType Leaf) { $exe = $parentExe }
}
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    Write-Frame 'ASKOZERO.exe was not found beside this script or one folder above.' Red
    Read-Host 'Press Enter to close'
    exit 2
}

# The data root is always ASKOZERO_DATA at the executable drive root,
# unless the user explicitly selected another drive in Settings.
$dataRoot = $null
try {
    $configuredRoot = (Get-ItemProperty -LiteralPath 'HKCU:\Software\ASKOZERO\AIHub' -Name 'DataRoot' -ErrorAction Stop).DataRoot
    if ($configuredRoot -and [System.IO.Path]::IsPathRooted([string]$configuredRoot)) {
        $dataRoot = [string]$configuredRoot
    }
} catch {}
if (-not $dataRoot) {
    $driveRoot = [System.IO.Path]::GetPathRoot([System.IO.Path]::GetFullPath($exe))
    if (-not $driveRoot) {
        Write-Frame 'Could not determine the drive containing ASKOZERO.exe.' Red
        Read-Host 'Press Enter to close'
        exit 3
    }
    $dataRoot = Join-Path $driveRoot 'ASKOZERO_DATA'
}
$logDir = Join-Path $dataRoot 'logs'
$journal = Join-Path $logDir 'processes.jsonl'
Write-Frame '  ASKOZERO AI HUB  |  LIVE DIAGNOSTICS' Cyan
Write-Frame '  Existing process journal · no additional monitoring service' DarkGray
Write-Frame ('  Application: ' + $exe) Gray
Write-Frame ('  Journal:     ' + $journal) Gray
Write-Frame '  ----------------------------------------------' DarkCyan
Write-Frame '  Starting application. Close its window to end this console.' Green
Write-Host ''

# Attach at the current end of an existing journal so old sessions do not
# flood the console. If ASKOZERO creates/rotates the file after launch, reading
# starts at offset zero and captures the new session from its first entry.
$position = 0L
if (Test-Path -LiteralPath $journal -PathType Leaf) {
    try { $position = [long](Get-Item -LiteralPath $journal).Length } catch { $position = 0L }
}
$process = Start-Process -FilePath $exe -WorkingDirectory (Split-Path -Parent $exe) -PassThru
$lastMissingNotice = Get-Date '2000-01-01'
while ($true) {
    $process.Refresh()
    if (Test-Path -LiteralPath $journal -PathType Leaf) {
        $stream = $null
        $reader = $null
        try {
            $stream = [System.IO.File]::Open($journal, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
            if ($stream.Length -lt $position) { $position = 0L }
            [void]$stream.Seek($position, [System.IO.SeekOrigin]::Begin)
            $reader = [System.IO.StreamReader]::new($stream, [System.Text.Encoding]::UTF8, $true, 4096, $true)
            while (($line = $reader.ReadLine()) -ne $null) { Write-Entry $line }
            $position = $stream.Position
        } catch {
            Write-Host ('Journal read warning: ' + $_.Exception.Message) -ForegroundColor DarkYellow
        } finally {
            if ($reader) { $reader.Dispose() }
            if ($stream) { $stream.Dispose() }
        }
    } elseif (((Get-Date) - $lastMissingNotice).TotalSeconds -ge 5) {
        Write-Host 'Waiting for the application journal to be created...' -ForegroundColor DarkGray
        $lastMissingNotice = Get-Date
    }
    if ($process.HasExited) { break }
    Start-Sleep -Milliseconds 450
}

Write-Host ''
Write-Frame ('ASKOZERO exited. Exit code: ' + $process.ExitCode) $(if ($process.ExitCode -eq 0) { [ConsoleColor]::Green } else { [ConsoleColor]::Red })
Read-Host 'Press Enter to close this diagnostics window'
exit ([int]$process.ExitCode)
