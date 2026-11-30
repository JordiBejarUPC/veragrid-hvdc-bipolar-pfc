function Invoke-PglibSnapshotRerun {
    <#
    Resume the isolated base/API snapshot benchmark and generate its reports.

    :param BenchmarkRoot: Absolute benchmark directory.
    :return: None.
    #>
    param([string]$BenchmarkRoot)
    [string]$resultsRoot = (Get-Content -LiteralPath (Join-Path $BenchmarkRoot 'current_1a_run.txt') -Raw).Trim()
    if (-not [IO.Path]::IsPathRooted($resultsRoot)) {
        $resultsRoot = Join-Path $BenchmarkRoot $resultsRoot
    } else {
        # Older run pointers may already contain an absolute path.
    }
    [string]$matlabResultsRoot = $resultsRoot.Replace("'", "''").Replace('\', '/')
    [string]$matlabCommand = "run_pglib_matpower('solve', '', false, true, true, '$matlabResultsRoot', 10000);"
    [int]$expectedCases = (Get-Content -LiteralPath (Join-Path $resultsRoot 'run_manifest.json') -Raw | ConvertFrom-Json).case_count
    [int]$matpowerCheckpoints = @(Get-ChildItem -LiteralPath $resultsRoot -Recurse -Filter 'matpower_1a_step_control_500.mat').Count
    if ($matpowerCheckpoints -lt $expectedCases) {
        & 'C:/Program Files/MATLAB/R2025b/bin/matlab.exe' -sd $BenchmarkRoot -batch $matlabCommand -logfile (Join-Path $resultsRoot 'matpower.log')
        if ($LASTEXITCODE -eq 0) {
            Write-Output 'MATPOWER 1a rerun completed.'
        } else {
            throw 'MATPOWER batch failed; completed checkpoints are preserved for resumption.'
        }
    } else {
        Write-Output 'MATPOWER checkpoints already complete; preserving them.'
    }
    # One interpreter avoids loading the engines in both supervisor and worker.
    # Exit 75 means the watchdog saved a resource outcome and requests a fresh process.
    [int]$pythonExit = 75
    while ($pythonExit -eq 75) {
        & (Join-Path $BenchmarkRoot '.venv/Scripts/python.exe') -u (Join-Path $BenchmarkRoot 'run_pglib_benchmark.py') --phase solve --study 1a --ac-only --exclude-sad --max-buses 10000 --matpower-trial --results-root $resultsRoot --single-process --wall-seconds 900 *>> (Join-Path $resultsRoot 'python.log')
        $pythonExit = $LASTEXITCODE
        if ($pythonExit -eq 75) {
            Write-Output 'Resource-limited case checkpointed; resuming remaining cases.'
        } else {
            # Completion and unexpected failures are handled after the loop.
        }
    }
    if ($pythonExit -eq 0) {
        Write-Output "All 1a jobs and reports completed: $resultsRoot"
    } else {
        throw 'Python batch failed; completed checkpoints are preserved for resumption.'
    }
}

Invoke-PglibSnapshotRerun -BenchmarkRoot $PSScriptRoot
