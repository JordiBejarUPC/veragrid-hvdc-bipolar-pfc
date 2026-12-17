# PSSe Dynamics Benchmarks

| Case | Kind | Buses | Gens | DYR Converted | Import (s) | PF Conv | PF (s) | RMS Init | RMS Conv | RMS (s) | Notes |
|---|---|---:|---:|---:|---:|:---:|---:|:---:|:---:|---:|---|
| savnw_v33_sav | SAV+DYR | 23 | 6 | 16/16 | 0.111 | True | 0.363 | True | True | 1.753 |  |
| savnw_v33_raw | RAW+DYR | 23 | 6 | 16/16 | 0.168 | True | 0.055 | True | True | 0.427 |  |
| savnw_v35_sav | SAV+DYR | 23 | 6 | 16/16 | 0.091 | True | 0.053 | True | True | 0.388 |  |
| savnw_v35_raw | RAW+DYR | 23 | 6 | 16/16 | 0.085 | True | 0.05 | True | True | 0.396 |  |
| bench_v33_sav | SAV+DYR | 1648 | 313 | 570/570 | 3.602 | True | 2.097 | True | True | 174.543 | 28 logger errors |
| bench_v33_raw | RAW+DYR | 1648 | 313 | 570/570 | 5.033 | True | 2.107 | True | True | 99.518 | 28 logger errors |
| bench_v35_sav | SAV+DYR | 1648 | 313 | 570/570 | 6.189 | True | 1.833 | True | True | 103.157 | 28 logger errors |
| bench_v35_raw | RAW+DYR | 1648 | 313 | 570/570 | 3.662 | True | 2.068 | True | True | 112.385 | 28 logger errors |
| activsg25k_reduced | RAW+DYR | 2 | 2 | 8/8 | 0.041 | True | 0.018 | True | True | 3.303 |  |
| activsg70k_reduced | RAW+DYR | 2 | 1 | 4/4 | 0.019 | True | 0.04 | True | True | 0.495 |  |
| n44_v33_sav | SAV+DYR | 44 | 80 | 293/293 | 0.956 | True | 0.291 | False | False | 58.727 | TimeoutError: RMS benchmark timed out after 60s |
| n44_v33_raw | RAW+DYR | 44 | 80 | 293/293 | 0.913 | True | 0.097 | False | False | 58.964 | TimeoutError: RMS benchmark timed out after 60s |
| activsg500_v33_raw | RAW+DYR | 500 | 90 | 272/272 | 1.886 | True | 0.276 | False | False | 57.425 | TimeoutError: RMS benchmark timed out after 60s |
