# VeraGrid GNN generalization and interpretable initialization

## Question

Can the existing Tania-inspired `GeneralPurposeTypedGNNSolver` predict AC voltage and branch flows for operating conditions, line outages, and grids not seen in training? Does an interpretable starting calculation inspired by the paper *Interpretable weight-space programming builds transparent transformers and brain encoding models* improve the GNN?

This is a controlled initial experiment, not a reproduction of the paper. The paper uses agent-written, iteratively revised interpretable computations; this experiment does not run an agent search or write neural weights. It tests one explicit physics-based starting computation, then trains the existing GNN normally with gradients. Its scalar damping was selected earlier on IEEE 14/30 development scenarios in `interpretable_initializer_experiment.py`.

## Models and predictions

Both models have identical architecture, training data, initial random seed, optimizer, batch sampling and losses. They differ only in their input initial voltage:

- **Flat GNN:** PQ magnitudes 1 p.u.; PV magnitudes and slack voltage at their specified setpoints; non-slack angles at the slack angle.
- **Physics-start GNN:** VeraGrid's linear power flow from that same flat voltage, followed by one explicit approximate reactive-mismatch/PQ-voltage correction, with damping 1.0 and PQ magnitudes clipped to [0.8, 1.2] p.u. The formula and selection protocol are detailed in `interpretable_initializer_experiment.md`.
- **Physics start alone:** the same calculation without the GNN. This is essential to see whether the neural correction improves the starting calculation itself.

All runs use one snapshot at a time, so the GNN's temporal GRU sees a window of length one. At inference the network predicts a complex voltage. Slack voltage and PV voltage magnitudes are then restored to the specified values. Branch flows are calculated from that predicted voltage and the active network's exact terminal admittances; **there is no Newton correction**. Thus branch flow accuracy is a consequence of the voltage prediction, not a separate learned flow head.

Input injections come from the compiled scenario, not the solved reference. No solved voltage is passed to either model or to the physics initializer. Stored PQ voltages and non-slack voltage angles are discarded before constructing the initial guesses, since input files may contain a previous solution. This experiment rejects voltage-dependent current/admittance load injections and graph features unsupported by the existing GNN physics.

## Data split and training

Each scenario is independently loaded, modified and solved by VeraGrid for labels. A line outage physically removes the inactive line from the active-island graph. The reference must converge and its independent AC residual must be below `1e-5` p.u. The training physics' terminal powers are checked against VeraGrid admittances on a development and a held-out grid.

| Split | Grids | Loads | Line outages | Scenarios |
|---|---|---|---|---:|
| Training | IEEE 14, IEEE 30 | 0.8, 1.0, 1.2 | intact, 0, 1 | 18 |
| Validation | IEEE 14, IEEE 30 | 0.9, 1.1 | intact, 0, 1 | 12 |
| Unseen operating points and outages | IEEE 14, IEEE 30 | 0.85, 1.15 | 2, 3 | 8 |
| Unseen grids | IEEE 39, PEGASE 89 | 0.85, 1.15 | intact, 2, 3 | 12 |

Line indices are indices in each grid's `get_lines()` list. The IEEE 39 grid file has time profiles; the experiment scales its snapshot loads rather than using those profiles. Every selected case is connected, has one slack, and uses ordinary AC bus types. Unseen test cases are not used for checkpoint selection. The initializers and loss weights were designed before this test run, but these held-out grids were inspected in the preceding initializer experiment, so this is exploratory rather than a blind final evaluation. It is a small fixed research split, not a representative random sample of all possible networks and contingencies.

Each GNN has 32-dimensional embeddings, width 64, four learned iterations and two message steps per iteration. It trains for 600 optimizer steps with two sampled scenarios per step, AdamW at `0.001`, one CPU thread and seed 0. Every 50 steps the best model is selected by validation loss. Loss combines Cartesian voltage MSE, terminal branch-flow MSE in per unit weighted 0.1, and per-unit AC mismatch MSE weighted 0.01. The mismatch includes P only at non-slack buses and Q only at PQ buses: unknown slack injections and PV reactive injections are not treated as targets. Gradients are clipped to norm 1. Both models are trained from scratch; no checkpoint is written.

Metrics pool all buses or both branch ends across scenarios. Voltage magnitude MAE is in p.u.; angle MAE uses wrapped angle differences in radians; active/reactive branch-flow MAE is in MW/Mvar. Mismatch is the maximum absolute specified P/Q equation residual per scenario in p.u., reported as a median and worst case. Low voltage error alone does not establish physically accurate flows or a solved power flow.

Run from the repository root:

```bash
.venv/bin/python -m trunk.ai.ai_power_flow.gnn_generalization_experiment
```

## Observed run, 26 November 2026

Python 3.14.3, CPU, VeraGrid working tree based on `0832b985ca`. The flat model selected step 600 (validation loss 0.04698); the physics-start model selected step 200 (0.000967). These are the actual test outputs from this fixed run, not guaranteed accuracy on new data:

| Test group | Prediction | Voltage MAE p.u. | Angle MAE rad | P flow MAE MW | Q flow MAE Mvar | Median max mismatch p.u. |
|---|---|---:|---:|---:|---:|---:|
| Unseen outages, known grids | Flat GNN | 0.01904 | 0.11929 | 15.29 | 7.17 | 0.499 |
| Unseen outages, known grids | Physics start alone | 0.00203 | 0.00707 | 2.01 | 0.38 | 0.105 |
| Unseen outages, known grids | Physics-start GNN | 0.00261 | 0.01193 | 1.94 | 1.02 | 0.110 |
| Unseen IEEE 39 | Flat GNN | 0.01652 | 0.36986 | 530.47 | 145.47 | 59.23 |
| Unseen IEEE 39 | Physics start alone | 0.00151 | 0.05249 | 22.61 | 7.94 | 0.822 |
| Unseen IEEE 39 | Physics-start GNN | 0.00954 | 0.02829 | 136.77 | 95.06 | 18.32 |
| Unseen PEGASE 89 | Flat GNN | 0.03781 | 0.16399 | 3723.53 | 1326.74 | 1033.64 |
| Unseen PEGASE 89 | Physics start alone | 0.00134 | 0.00895 | 13.63 | 2.86 | 1.514 |
| Unseen PEGASE 89 | Physics-start GNN | 0.02885 | 0.02760 | 1384.22 | 1410.71 | 492.96 |

The physics-start GNN is substantially better than the flat-start GNN on these examples, but that does **not** show that the neural correction adds value: the physics start alone is more accurate on most reported metrics, particularly on the unseen grids. The GNN marginally improved active-flow MAE on the known-grid outage split and angle MAE on IEEE 39, while worsening several other metrics. All models retain substantial AC mismatch. In particular, the very large PEGASE 89 flow errors show that the trained GNN did not generalize well as a direct solver.

## Interpretation and limits

A physics-informed, interpretable component can make this particular GNN easier to train and yield a better result than a flat-start GNN. The experiment does not establish that the paper's full agentic approach improves VeraGrid, or that this GNN is capable or incapable of reliable generalization with more data and training. The physics calculation itself is doing most of the useful work in this run.

The corpus has only two small training grids, a few deterministic load scalings and single-line outages, one random seed, and one model size. It does not cover new generation patterns, multiple outages, islanding, control changes, voltage-dependent loads, distribution grids or a representative population of unseen networks. It does not establish speedups; the physics initialization requires a linear solve. Before selecting a production design, use substantially more diverse training grids and scenarios, independent unseen grids and contingencies, repeated training seeds, appropriate flow and residual thresholds, and explicit comparisons against the physics initializer alone. A residual-based fallback is a possible follow-up hypothesis, but must be evaluated on a fresh untouched test set after its rule is fixed.

## Follow-up: more training grids and a mismatch guard

`gnn_generalization_followup.py` tests whether broader training and an interpretable constraint improve the *same* physics-start GNN. It is a follow-up designed after examining the preceding results, not a blind replication of the first experiment.

Training now uses **60** solved snapshots from IEEE 14, IEEE 24 RTS, IEEE 30 and IEEE 39: load factors 0.8, 1.0 and 1.2, each intact or with line 0, 1, 5 or 6 out. Validation uses 24 separate load/topology combinations on those four grids, and the best checkpoint is selected only on validation loss. The same GNN configuration and loss as above are used for 1,200 steps, independently with seeds 0 and 1.

Tests include 16 snapshots with unseen loads and line 2 or 3 out on the training grids, and six snapshots each on previously untrained IEEE 57 and the bundled `IEEE118-1_3_1-3_5_1.gridcal` (a case already containing its named outages), with intact/line 2/line 3 snapshots at load factors 0.85 and 1.15. Supported connectivity and feature checks were run on the new grids before the experiment. PEGASE 89 is also reported, but as a **previously inspected repeat check**, not as a fresh blind test. The training/validation and test grids use independently solved labels; no test solution or test metrics select a checkpoint.

The new guard tests correction fractions 0, 0.25, 0.5, 0.75 and 1 between the physics start and the GNN prediction. It restores slack/PV setpoints and selects the candidate with the smallest infinity-norm AC P/Q mismatch. The guard uses only unsolved circuit inputs, not target voltages or flows. Fraction zero is the unchanged physics start; the script checks that the selected candidate never has a larger mismatch than that start. This guarantees **only non-increasing mismatch for the tested candidates**, not better voltage or flow accuracy, convergence, or speed. It adds up to five AC residual evaluations; execution time has not been benchmarked.

Run:

```bash
.venv/bin/python -m trunk.ai.ai_power_flow.gnn_generalization_followup
```

Observed on 26 November 2026, same CPU/Python environment as above. P-flow MAE is over both branch ends; the table shows the physics start versus the **guarded GNN**. Lower values are better.

| Held-out group | Physics start: P MAE | Guarded GNN seed 0: P MAE | Guarded GNN seed 1: P MAE | Physics start: median max mismatch | Guarded seed 0 / seed 1 mismatch |
|---|---:|---:|---:|---:|---:|
| 16 unseen outages, training grids | 10.55 MW | 8.00 MW | 7.42 MW | 0.343 p.u. | 0.158 / 0.165 p.u. |
| 6 IEEE 57 scenarios | 3.09 MW | 3.06 MW | 2.94 MW | 0.317 p.u. | 0.293 / 0.287 p.u. |
| 6 IEEE 118 scenarios | 5.98 MW | 5.72 MW | 5.44 MW | 0.422 p.u. | 0.350 / 0.289 p.u. |
| 6 previously inspected PEGASE 89 scenarios | 13.63 MW | 13.63 MW | 13.63 MW | 1.514 p.u. | 1.514 / 1.514 p.u. |

The guarded GNN accepted a nonzero correction in 15/16 known-grid outage scenarios for both seeds; in 3/6 IEEE 57 scenarios for both seeds; in 6/6 IEEE 118 scenarios for both seeds; and in **0/6 PEGASE 89** scenarios for both seeds. The guard therefore avoided the severe PEGASE degradation observed with the raw GNN, but produced no improvement there. On IEEE 118, guarded Q-flow MAE was 1.78/1.45 Mvar versus 1.43 Mvar for the physics start, so reduced mismatch and active-flow error did not consistently improve reactive flows. Worst-case per-scenario mismatch remained 0.813/0.370 p.u. on the known-grid outages, 0.357/0.332 on IEEE 57 and 0.412/0.345 on IEEE 118.

The more varied training and explicit guard make the GNN a modestly useful correction in this sample, rather than a replacement for the physics start. These errors and mismatches are still too high to claim a converged AC solution. The test remains small and uses only deterministic scaling and single-line outages. The checkpoints are kept in memory and are not saved.

## Linear, GNN and nonlinear flow comparison

The follow-up also compares **the actual outputs** of VeraGrid's linear PF, the physics start, the guarded GNN, and Newton AC PF. For the linear method, it uses the solver's reported branch-end `Sf` and `St`: these contain active DC flows and zero reactive flow. For the physics start and GNN, it evaluates AC branch equations at the predicted voltages. The nonlinear reference uses VeraGrid's NR solver with its built-in linear angle initialization, and the same disabled Q-limit, tap and remote controls used to obtain the labels. AC outputs are checked against the separately obtained reference solution; this is a solver-consistency check, not an independent measurement of physical ground truth.

All methods receive the same compiled active-island circuit and flat voltage guess. Each path is warmed, then measured three times per scenario with rotated method order. Median wall time includes the linear solve and flow recovery, and for the guarded GNN includes graph/tensor construction, model inference and the mismatch search. The AC time includes its linear initialization and Newton solve. Loading, compilation, label generation and model training are excluded. Tests ran on one CPU thread for PyTorch; they are small-network, in-process measurements and do not establish large-network or batched performance.

Example results from seed 0 on 26 November 2026. Each P/Q error is the mean over both branch ends; DC's Q error is the error of a zero-Q estimate.

| Test group | Method | P MAE MW | Q MAE Mvar | Median time ms | Solver success |
|---|---|---:|---:|---:|---:|
| 16 unseen outages on training grids | Linear PF | 4.82 | 36.21 | 4.58 | 16/16 |
|  | Physics start | 10.55 | 3.15 | 7.22 | 16/16 |
|  | Guarded GNN | 8.00 | 3.44 | 19.03 | 16/16 |
|  | NR with linear initialization | approximately 0 | approximately 0 | 9.18 | 16/16 |
| 6 unseen IEEE 57 snapshots | Linear PF | 1.82 | 9.78 | 4.72 | 6/6 |
|  | Physics start | 3.09 | 0.90 | 7.42 | 6/6 |
|  | Guarded GNN | 3.06 | 0.89 | 19.84 | 6/6 |
|  | NR with linear initialization | approximately 0 | approximately 0 | 9.79 | 6/6 |
| 6 unseen IEEE 118 snapshots | Linear PF | 4.85 | 16.63 | 6.07 | 6/6 |
|  | Physics start | 5.98 | 1.43 | 9.01 | 6/6 |
|  | Guarded GNN | 5.72 | 1.78 | 23.22 | 6/6 |
|  | NR with linear initialization | approximately 0 | approximately 0 | 11.77 | 6/6 |

Seed 1 showed similar timing and the accuracy values in the preceding table. On previously inspected PEGASE 89, linear, guarded GNN and NR with linear initialization gave P MAE 5.69, 13.63 and approximately 0 MW; Q MAE 52.80, 2.86 and approximately 0 Mvar; and median times 5.67, 22.88 and 11.91 ms for seed 0. NR with linear initialization converged in all 34 test snapshots. For context, NR from a flat start without fallback converged in only 3/16 known-grid outage snapshots and 0/6 on each unseen grid and PEGASE; failed solves are reported separately and excluded from flow-error averages.

In this sample, linear PF is faster and more accurate for active flow; the GNN provides a reactive-flow estimate much closer to AC than linear PF's zero-Q output. The physics start alone achieves similar or better reactive-flow accuracy without GNN overhead. The current Python GNN and mismatch guard are slower than the initialized nonlinear solver on these small cases. A useful continuation would include larger grids and batches, optimize the guard/graph conversion, and judge P and Q errors against task-specific screening tolerances.
