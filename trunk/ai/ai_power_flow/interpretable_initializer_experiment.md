# Interpretable power-flow initialization experiment

## Question and relationship to the paper

The paper *Interpretable weight-space programming builds transparent transformers and brain encoding models* proposes agent-written, interpretable computations, selected through repeated evaluation without gradient training of those computations. The experiment here takes the narrower idea of writing a transparent, physically motivated computation and selecting its scalar damping on development cases. It does **not** implement the paper's agentic search, program transformer weights, reproduce its interpretability audit, or establish that the method works for power systems. The tested formula is a fast-decoupled-style approximation, not a new neural model.

The question is whether a cheap, explainable initial voltage can reduce the cost of VeraGrid's Newton power flow after load changes and individual line outages. The experiment compares:

1. **Compiled:** VeraGrid's compiled initial voltage; it is not necessarily a flat start.
2. **Linear:** VeraGrid's `SolverType.Linear` power flow, using its resulting voltage as the Newton guess. This is the existing linear-initialization baseline.
3. **Corrected:** the same linear guess followed by one explicit reactive-power correction at PQ buses.
4. **VeraGrid GNN:** the existing `GeneralPurposeTypedGNNSolver`, trained on the development snapshots and used to initialize Newton.

No solved voltages or solved injections are inputs to any initializer. The GNN uses solved development voltages as supervised training targets, but only compiled scheduled injections and voltage guesses as inference inputs. All methods use the same compiled scenario, Newton settings, and specified power injections.

The GNN uses the existing model and training loop with a small CPU configuration: embedding size 16, hidden size 32, two unrolled layers, one message step, 100 optimizer steps, two sampled snapshots per step, learning rate 0.001, and seed 0. Training uses Cartesian voltage loss only. Physics and branch-loss weights are zero: the current general-purpose training loss includes all-bus injection mismatches, including unknown slack and PV quantities, so it should not be treated as a correctly masked PF loss here. Input ZIP power is evaluated at the initial voltage; the GNN physics itself does not update voltage-dependent ZIP injections. Each graph contains the active island's branches. The prediction is projected back onto prescribed slack voltage and PV magnitudes before Newton. This is a small scratch-trained baseline, not an optimized or pretrained model.

## Correction

With linear guess `V`, bus admittance `Y`, and specified voltage-dependent ZIP injection `S_spec(|V|)`, calculate

```text
Q_mismatch = Im(S_spec(|V|) - V * conj(Y V))
(-Im(Y))[PQ,PQ] * delta_V = Q_mismatch[PQ] / |V[PQ]|
|V_new[PQ]| = clip(|V[PQ]| + damping * delta_V, 0.8, 1.2)
```

Angles and slack/PV voltage magnitudes remain unchanged. The clip is a heuristic bound, not a physical operating-limit enforcement. The sparse reduced system is solved using SciPy. The correction is an approximation to the reactive-power/voltage block, not a full AC Jacobian or a converged power flow. Newton remains responsible for solving the AC equations.

The full compiled circuit's `get_admittance_matrices()` includes inactive branches. VeraGrid's power-flow worker first splits the circuit into active islands. The experiment similarly uses the single connected active island before evaluating residuals or constructing the correction; otherwise outage residuals and corrections would be wrong. It checks that island bus order remains the original order.

## Data and protocol

- **Development:** bundled IEEE 14 and IEEE 30, load factors 0.8, 1.0 and 1.2; intact topology and outages of lines 0 or 1, giving 18 scenarios. Damping candidates 0, 0.5 and 1 are selected by the mean initial AC residual infinity norm, not by final solution error or runtime.
- **Held out:** bundled IEEE 39 and PEGASE 89, load factors 0.9 and 1.1; intact topology and outages of lines 2 or 3, giving 12 scenarios. These cases are not used for selecting damping. Line indices refer to `MultiCircuit.get_lines()` on each input file. The IEEE 39 file has profiles, but the experiment uses its snapshot load values rather than its time-series profiles.
- Each scenario is independently loaded and compiled. Connectivity, one slack, ordinary PQ/PV/slack bus types and AC-only scope are checked. Unsupported or disconnected scenarios stop the experiment rather than being silently discarded.
- Newton uses the same tolerance and iteration defaults for each method, with fallback methods, Q-limit switching and tap/remote controls disabled. Initial residual is the infinity norm of P mismatch at non-slack buses and Q mismatch at PQ buses, including ZIP injections. The script reports convergence and iteration counts for each method and checks converged results agree within `1e-5` absolute and relative tolerance.
- The self-check verifies that the correction preserves angles and slack/PV magnitudes and that a development outage converges with residual below `1e-5` p.u. on the active topology. Every converged prediction is compared with the compiled-start reference even if another method fails.
- Timing is wall-clock, after a warm-up and with method order rotated. `Newton` times only the solve; `total` includes the initializer plus Newton, but excludes loading, network compilation, initial-residual measurement, and setup of solver options. GNN inference time includes conversion of the compiled snapshot to its graph and tensors; training is excluded. There is one timed sample per scenario, so timings are indicative and sensitive to cache and system load. The GNN uses one CPU thread; the experiment sets this before all held-out timings.

Run from the VeraGrid repository root, using the environment where VeraGrid is installed:

```bash
.venv/bin/python -m trunk.ai.ai_power_flow.interpretable_initializer_experiment
```

The script prints every held-out scenario and the aggregate results; it creates no datasets or checkpoints.

## Observed run, 26 November 2026

VeraGrid checkout `0832b985ca` with the local working tree, Python 3.14.3, AMD Ryzen 9 5950X CPU, CPU execution. The 18 development scenarios gave mean initial residuals of 0.712356, 0.367743 and 0.147585 p.u. for damping 0, 0.5 and 1.0 respectively, selecting **1.0**. Results for 12 held-out scenarios:

| Initializer | Converged | Mean initial residual, p.u. | Mean Newton iterations | Median Newton time, ms | Median total time, ms |
|---|---:|---:|---:|---:|---:|
| Compiled | 12/12 | 166.336 | 4.000 | 5.858 | 5.859 |
| Linear | 12/12 | 162.933 | 3.500 | 5.590 | 10.923 |
| Corrected | 12/12 | 1.139 | 2.750 | 5.440 | 12.040 |
| VeraGrid GNN | 6/12 | 455.154 | 14.500 | 11.123 | 14.175 |

The compiled, linear and corrected starts converged in all 12 cases. The GNN start converged in all six IEEE-39 scenarios and none of the six PEGASE-89 scenarios, which reached the 25-iteration limit. Every converged result matched its reference at the tolerance above. The GNN's mean per-scenario initial voltage errors across all held-out cases were 0.0521 p.u. in magnitude and 0.2122 radians in angle. Its mean iteration count includes the six failed 25-iteration attempts and must not be read as a convergence speedup. These findings apply only to this small, briefly trained configuration.

The correction reduced the initial residual and average iteration count in this sample, but **did not reduce end-to-end time**: the extra linear solve and correction cost more than the Newton work saved. The mean residual is strongly influenced by PEGASE 89, whose compiled and linear initial residuals were above 322 p.u.; IEEE 39 results were much smaller. Reported timings are not a statistically robust benchmark.

## Limits and next steps

These are two small development grids and two held-out grids, with only one-line outages and two held-out load levels. They do not establish generalization to severe stress, islanding, multi-element contingencies, control changes, other device types, large networks or multi-slack operation. The selected damping and clipping range may fail elsewhere. More robust benchmarking should use more training data and tuning, properly masked physics losses, repeated paired timings, controlled solver and hardware settings, larger independent grids, and convergence and residual distributions. No performance or accuracy claim is made for unseen cases beyond the listed scenarios.
