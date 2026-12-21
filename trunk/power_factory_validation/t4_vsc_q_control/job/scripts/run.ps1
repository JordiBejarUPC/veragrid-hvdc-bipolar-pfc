[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string] $Script,

    [int] $WatchdogSeconds = 1680
)

# Run one PowerFactory probe with the Python that matches the PowerFactory 2024 binding.
# Python writes straight to files under output/, and a watchdog stops it before the
# gateway timeout, so a stuck run still returns its progress log and finished files.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

[string] $outputDirectory = Join-Path (Get-Location).Path 'output'
if (-not [IO.Directory]::Exists($outputDirectory)) {
    [void] [IO.Directory]::CreateDirectory($outputDirectory)
}
else {
    # The gateway may create the output directory before starting the job.
}

[string] $probe = Join-Path $PSScriptRoot $Script
[string] $stdoutLog = Join-Path $outputDirectory 'python.log'
[string] $stderrLog = Join-Path $outputDirectory 'python_stderr.log'
$process = Start-Process -FilePath 'C:\Program Files\Python312\python.exe' `
    -ArgumentList @('-u', ('"' + $probe + '"')) `
    -WorkingDirectory (Get-Location).Path `
    -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog `
    -NoNewWindow -PassThru
[int] $exitCode = 0
if ($process.WaitForExit($WatchdogSeconds * 1000)) {
    $exitCode = $process.ExitCode
}
else {
    # Stuck: stop Python so the gateway still returns output/.
    $process.Kill()
    $process.WaitForExit()
    Add-Content -LiteralPath $stdoutLog -Value ('WATCHDOG: stopped after ' + $WatchdogSeconds + ' s')
    $exitCode = 124
}
Get-Content -LiteralPath $stdoutLog
Get-Content -LiteralPath $stderrLog
# Exit 0 after a watchdog stop as well, so the gateway keeps the output files.
if ($exitCode -eq 124) {
    exit 0
}
else {
    exit $exitCode
}
