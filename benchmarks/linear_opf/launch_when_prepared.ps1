function Invoke-PreparedPglibBenchmark {
    <#
    Launch the authorized AC-only 1a suite after all model preparation completes.

    :param BenchmarkRoot: Absolute benchmark directory.
    :return: None.
    #>
    param([string]$BenchmarkRoot)
    [string]$resultsPath = Join-Path $BenchmarkRoot 'pglib_results'
    [int]$preparedCount = 0
    while ($preparedCount -lt 204) {
        $preparedCount = @(Get-ChildItem -LiteralPath $resultsPath -Recurse -Filter 'model_preparation.json' -File).Count
        if ($preparedCount -lt 204) {
            Write-Output "Waiting for models: $preparedCount / 204"
            Start-Sleep -Seconds 30
        } else {
            Write-Output 'All 204 preparation outcomes are present.'
        }
    }
    # MATPOWER and the single Python worker run sequentially to reduce peak memory.
    # Valid MATPOWER checkpoints survive a reboot and use unchanged source costs.
    & 'C:/Program Files/MATLAB/R2025b/bin/matlab.exe' -sd $BenchmarkRoot -batch "run_pglib_matpower('solve');"
    if ($LASTEXITCODE -ne 0) {
        throw 'MATPOWER batch failed; inspect the launch log before continuing.'
    } else {
        Write-Output 'MATPOWER AC-only 1a batch finished.'
    }
    & (Join-Path $BenchmarkRoot '.venv/Scripts/python.exe') -u (Join-Path $BenchmarkRoot 'run_pglib_benchmark.py') --study 1a --ac-only --rerun --workers 1 --wall-seconds 900
    if ($LASTEXITCODE -ne 0) {
        throw 'Python benchmark batch failed; inspect its checkpoints.'
    } else {
        Write-Output 'AC-only 1a suite finished.'
    }
}

Invoke-PreparedPglibBenchmark -BenchmarkRoot $PSScriptRoot
