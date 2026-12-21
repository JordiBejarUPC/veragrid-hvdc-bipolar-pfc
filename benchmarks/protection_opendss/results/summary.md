# OpenDSS protection benchmark results

- Executable: `/home/santi/Git/GitHub/OpenDSS-C/OpenDSSC`
- OpenDSS banner: `OpenDSS console Version 10.0.0.1 @ C++ (64-bit build)`
- Cases: 150
- Comparisons: 332
- Passed: 330
- Different: 2
- Execution errors: 0

| Function | Cases | Comparisons | Pass | Different | Error |
|---|---:|---:|---:|---:|---:|
| fault currents | 9 | 27 | 27 | 0 | 0 |
| relay sequence end-to-end | 8 | 16 | 16 | 0 | 0 |
| primary-backup coordination | 6 | 12 | 12 | 0 | 0 |
| recloser sequence end-to-end | 3 | 39 | 39 | 0 | 0 |
| 32 reverse power | 8 | 16 | 16 | 0 | 0 |
| 67 directional overcurrent | 8 | 8 | 8 | 0 | 0 |
| 21 distance | 6 | 6 | 6 | 0 | 0 |
| 51 phase inverse | 14 | 14 | 14 | 0 | 0 |
| 51N ground inverse | 8 | 8 | 8 | 0 | 0 |
| 50/51 phase definite | 8 | 8 | 8 | 0 | 0 |
| 50N/51N ground definite | 8 | 8 | 8 | 0 | 0 |
| 50 phase instantaneous | 4 | 4 | 3 | 1 | 0 |
| 50N ground instantaneous | 4 | 4 | 3 | 1 | 0 |
| 46 negative current | 12 | 12 | 12 | 0 | 0 |
| 47 negative voltage | 4 | 8 | 8 | 0 | 0 |
| 27 undervoltage | 6 | 6 | 6 | 0 | 0 |
| 59 overvoltage | 4 | 4 | 4 | 0 | 0 |
| fuse melting | 12 | 12 | 12 | 0 | 0 |
| fuse sequence end-to-end | 8 | 24 | 24 | 0 | 0 |
| fuse-recloser coordination sequence | 4 | 24 | 24 | 0 | 0 |
| recloser sequence | 6 | 72 | 72 | 0 | 0 |

## Differences and errors

| Case | Metric | OpenDSS | VeraGrid | Tolerance | Note |
|---|---|---:|---:|---:|---|
| instant_10000_breaker_0.05 | first opening (s) | 0.11 | 0.06 | 0.001 | OpenDSS current comes from its exported pre-operation feeder solution. OpenDSS-C adds breaker time inside its instantaneous logic and again when queueing. |
| ground_instant_5000_breaker_0.05 | first opening (s) | 0.11 | 0.06 | 0.001 | OpenDSS current comes from its exported pre-operation feeder solution. OpenDSS-C adds breaker time inside its instantaneous logic and again when queueing. |

## Interpretation

Fault-current cases solve equivalent networks independently. Phase/ground overcurrent, 46, directional and isolated recloser timings use measurements exported by OpenDSS as shared inputs, isolating the protection algorithm from network-solver differences. Voltage, reverse-power, fuse and end-to-end sequence cases also solve the VeraGrid network independently. Recloser cases use a persistent fault; the isolated recloser calculation assumes the same current on each closed shot.

The time comparisons use the event log, which prints five significant digits. OpenDSS current exports are rounded; reconstructed residual and negative-sequence phasors also inherit the exported angle precision. Tolerances are recorded for each metric in `comparisons.csv`.

This is a benchmark of the listed models and cases, not a certification or a claim that all OpenDSS protection features are equivalent. See the parent README for coverage, assumptions, unsupported features and reproduction instructions.
