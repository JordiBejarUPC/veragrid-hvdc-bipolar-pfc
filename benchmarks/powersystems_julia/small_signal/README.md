# PowerSimulationsDynamics.jl and VeraGrid small-signal benchmark

PowerSystems.jl provides the case data. PowerSimulationsDynamics.jl runs
`small_signal_analysis` on an initialized residual model. The two engines
calculate dense spectra for the two-bus OMIB, three-bus, IEEE nine-bus, and
WECC240 cases. The benchmark uses the existing WECC small-signal fixture.

Run both solvers sequentially from the repository root:

```bash
mkdir -p /tmp/veragrid_ssa_run
julia --startup-file=no --project='../power systems julia' benchmarks/powersystems_julia/small_signal/benchmark.jl /tmp/veragrid_ssa_run
.venv/bin/python benchmarks/powersystems_julia/run_small_signal.py --measure-time --timing-runs 5 --blas-threads 1 --reference-dir /tmp/veragrid_ssa_run --cache /tmp/veragrid_ssa_run/blocks.sqlite --output /tmp/veragrid_ssa_run/veragrid.csv
```

The measured phase is the full modal analysis on an already initialized
problem, including Jacobian construction and eigensolution as performed by
each engine. Setup is measured separately. Each engine warms up once and
then takes five samples with BLAS limited to one thread.

Both engines ran on the same AMD Ryzen 7 6800H host. Julia 1.11.3 used
PowerSystems 5.12.2 and PowerSimulationsDynamics 0.16.2. The Julia CSV
records all six analysis samples per case, with repetition 0 as warmup.
The VeraGrid CSV reports the median of its five timed analyses and checks
the spectra against the Julia files written by this run.

Both engines compute a full dense spectrum. Matching uses a one-to-one
assignment in the complex plane. It covers every mode in the three small
cases and the Julia modes with real part at least −0.1 s⁻¹ in WECC240.
The WECC port was designed around that stability window. The timing runs
use the dedicated small-signal fixture and do not assess time-domain
trajectory accuracy.

| Case | Modes per engine | Matched modes | VeraGrid median | Julia median | Maximum matched distance (s⁻¹) |
|---|---:|---:|---:|---:|---:|
| Two-bus OMIB | 2 | 2 | 1.001 ms | 0.0226 ms | 1.23e-10 |
| Three-bus | 27 | 27 | 1.775 ms | 0.231 ms | 5.29e-6 |
| IEEE nine-bus | 45 | 45 | 1.828 ms | 0.545 ms | 1.12e-4 |
| WECC240 | 1,658 | 232 | 2.307 s | 3.398 s | 7.45e-7 |

The WECC row was refreshed in separate processes with reactive-limit
checks enabled in both solvers. Julia switched bus 3731 to PQ and
initialized using the clamped reactive dispatch. VeraGrid reads the saved
Julia sharing from the benchmark fixture and reconciles it with its own
solved bus totals within generator limits. Both runners reject
WECC equilibrium residuals above 1e-8 pu.

| WECC initialization check | VeraGrid | Julia |
|---|---:|---:|
| Maximum differential residual | 1.11e-13 pu | 9.88e-10 pu |
| Maximum algebraic residual | 5.97e-12 pu | 2.02e-12 pu |

Julia had the lower median modal time for all three smaller cases.
The IEEE nine-bus case reproduces the positive real mode near +2009.315
s⁻¹ in both engines. The WECC rightmost mode agrees within 1.0e-10 s⁻¹.
The largest remaining WECC gap is on a pair near −0.060 ± 3.952i s⁻¹.
The solvers calculate their bus operating points independently.

[Julia samples](julia_timings.csv) · [VeraGrid timings and mode matching](veragrid.csv)

## Historical operating-point diagnostic

In the original unconstrained Julia comparison, the engines linearized at different equilibria. VeraGrid enforces
reactive power limits in this benchmark, while the Julia simulation's
default power-flow setup leaves those checks disabled. At bus 3731, the
VeraGrid setup voltage was 1.018170 pu and the saved initialized Julia
voltage was 0.999050 pu. Disabling the checks in VeraGrid aligned the
bus magnitudes to within 2.65e-6 pu. Matching the linearization also
required Julia's saved per-generator active and reactive setpoints and
renormalizing the constant-impedance loads to the new bus voltages.

| Diagnostic variant | Distance for the originally worst pair (s⁻¹) | Maximum modal distance (s⁻¹) |
|---|---:|---:|
| Original small-signal fixture and setup | 7.64e-4 | 7.64e-4 |
| Disable reactive limit checks | 7.73e-4 | 7.73e-4 |
| Also use Julia generator setpoints | 5.95e-5 | 5.95e-5 |
| Also renormalize the load impedances | 1.83e-7 | 7.05e-7 |

This diagnostic used the committed historical Julia spectrum, which has
234 modes in the matching window. The intermediate variants had a large
algebraic initialization residual. The final variant reduced that
residual to 3.05e-3 pu, so its agreement is evidence for the operating
point explanation and remains an approximate comparison. The current benchmark uses the validated reactive-limited setup above instead of these diagnostic inputs. A separate Julia check
replaced the explicit algebraic matrix inverse with a direct solve and
changed the disputed eigenvalue by about 1.5e-14 s⁻¹.

## Follow-up audit with reactive limits enabled

The two WECC power flows agree on voltage magnitudes within 2.65e-6 pu
across all 243 buses. They allocate reactive power differently among
generators sharing a bus. For example, generator 7031_G is initialized
at 5.522 pu reactive power in VeraGrid and 6.071 pu in Julia on the
100 MVA system base. Its rotor speed and angle have the two highest
participation factors in the disputed mode on the VeraGrid side.

In a diagnostic rerun, VeraGrid took Julia's per-generator reactive
dispatch and removed its mean difference at each bus. This changed
only the sharing between online generators at that bus and preserved
VeraGrid's solved total reactive injection. The maximum algebraic
residual stayed at 5.97e-12 pu. The original worst pair's gap dropped
from 8.27e-4 to 1.50e-7 s⁻¹. The largest distance across all 232
matched modes dropped to 7.54e-7 s⁻¹. The saved fixture now carries the
Julia generator setpoints. During initialization, the runner distributes
the small remaining bus-total difference using generator headroom. The
validated fixture achieves 7.45e-7 s⁻¹ over the window and 1.52e-7 s⁻¹ for
the original worst pair. The time-domain fixture is separate.

To refresh the dispatch in the fixture after running Julia:

```bash
.venv/bin/python benchmarks/powersystems_julia/generate_wecc_ssa_dispatch.py --dispatch /tmp/veragrid_ssa_run/wecc_240_julia_dispatch.csv
```

For IEEE nine-bus, the 1.12e-4 s⁻¹ maximum occurs on the positive real
mode near 2009.315 s⁻¹, a 5.57e-8 relative difference. The maximum
relative distance among nonzero modes is 7.54e-8. Rebuilding the Julia
network Jacobian block in Float64 at the same operating point moved
the positive mode by −2.01e-5 s⁻¹ and increased its gap to 1.32e-4 s⁻¹.
That controlled change rules out network Jacobian rounding alone as
the explanation. The remaining IEEE nine-bus error has not been isolated.

Aligning all 45 IEEE nine-bus differential states localized the remaining
gap to the six stator-flux equations in the reduced Jacobian. Replacing
just those rows in the VeraGrid matrix with their Julia counterparts
reduced the fast-mode gap from 1.12e-4 to 9.92e-7 s⁻¹. Replacing the rotor
angle rows changed the gap by about 5e-12 s⁻¹. The initialized bus voltages
already agree within 4.96e-8 pu in magnitude. The row replacement is a
diagnostic and the individual network and machine derivatives behind the
flux-row differences remain under investigation.
