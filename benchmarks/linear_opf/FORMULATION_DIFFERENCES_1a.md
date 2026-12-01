# Formulation differences behind the 1a mismatches

## November 30 tap-corrected results

The current [quantity report](pglib_results_1a_tap_20261130_01/QUANTITY_COMPARISON_1a.md)
supersedes the pre-correction numerical results below. Linear OPF now uses
`1 / (X * tap_module)`, matching the existing linear PF and factor calculations.
All 114 VeraGrid cases solved optimally; 99 MATPOWER and 109 PyPSA results are
accepted. Median per-grid maximum VeraGrid/MATPOWER differences are 2.19e-8
loading percentage points, 5.38e-8 MW generation per bus, and 1.54e-9 degrees.
The largest generation-cost gap fell from 3.68% to 0.290%.

Large component differences can remain at equal total cost across different
buses: 14 of 27 grids with bus-generation differences above 1 MW have matching
cost within max(0.01, abs(reference cost) * 1e-8), for both VeraGrid/MATPOWER and
VeraGrid/PyPSA. For case60_c, both VeraGrid and PyPSA cost 90,700 while bus
generation differs by 890 MW; all materially changed generators cost 10 per MW.
Case2383wp_k API similarly redistributes zero-marginal-cost generation. These
are consistent with alternative optima; equal cost alone does not prove every
constraint is equivalent.

Remaining genuine formulation differences include GS consumption (14 VeraGrid
balance flags), source branch-angle constraints, and optional shedding. For
case4020_goc API, VeraGrid sheds 1.015933 MW with total cost 1,050,999.10,
including the penalty, versus PyPSA's fixed-load cost of 1,053,849.49. There are
no material VeraGrid branch overloads. Phase-shift angle reconstruction still
affects PyPSA's reported angles.

## Historical investigation before the correction

This investigation uses the saved base/API results below 10,000 buses, the benchmark adapters, and the installed solver implementations. No benchmark was restarted. Numerical checks reconstruct equations from saved arrays; they do not re-optimize the cases.

## Findings

| Item | MATPOWER | PyPSA benchmark | VeraGrid benchmark | Consequence |
|---|---|---|---|---|
| AC-branch DC coefficient | `1 / (X * tap)` | Effective reactance includes tap ratio | Linear OPF flow expression uses `1 / X` | Different feasible network flows and optimal dispatch |
| Transformer phase shift | Explicit flow and bus-injection offsets | Included in optimization KVL; missing from saved-angle reconstruction | Included in branch flow expression | Some PyPSA angle discrepancies are reporting/post-processing errors, not flow errors |
| Active bus shunt GS | Fixed consumption at unit voltage | Adapter creates fixed `gs_*` loads | Adapter creates shunt devices; linear OPF balance adds loads/generation/branches, not GS | Different nodal demand |
| Branch ANGMIN/ANGMAX | Hard difference constraints | Adapter leaves branch angle limits unconfigured | No equivalent source branch constraints in this formulation | Different feasible sets even for base/API cases |
| Thermal limits | Hard RATE_A limits | Hard branch limits | Positive/negative penalized slacks | Different feasible sets; no material overload found in accepted report cases |
| Load | Fixed PD | Fixed demand; no added shedding | Positive demand can be shed at cost 10,000 | Explains some feasible VeraGrid versus infeasible PyPSA outcomes |
| Constant generator cost | Added in native currency objective | Source constants included in comparison accounting | Constant added to objective whose variable term uses per-unit generation | Multiplying the entire VeraGrid objective by baseMVA over-scales constants |

The snapshot dispatch formulation has no unit-commitment decisions enabled. These cases are continuous linear economic-dispatch problems despite VeraGrid using a MIP-capable modeling interface. Integer-search settings are not the leading explanation for these differences.

## 1. Transformer tap magnitude: confirmed equation difference

MATPOWER uses

`P_from = baseMVA * (theta_from - theta_to - shift) / (X * tap)`.

The VeraGrid linear branch expression uses

`P_from = baseMVA * (theta_from - theta_to - shift) / X`.

Its branch formula does not reference the tap-module array. The compiler stores X directly, apart from tap-changer impedance-correction factors; those corrections do not insert the source off-nominal ratio into this linear expression. Saved output confirms this is an operative difference:

| Case | Non-unit taps | Maximum residual using 1/X (MW) | Maximum residual using 1/(X*tap) (MW) |
|---|---:|---:|---:|
| case89_pegase API | 32 | 1.03e-11 | 35.4691 |
| case2312_goc API | 782 | 1.89e-11 | 5.07921 |
| case8387_pegase base | 1,136 | 3.10e-10 | 122.481 |

Example: canonical branch 178 (zero-based) in case89_pegase API has tap 0.901005. VeraGrid reports 322.82253 MW, matching the no-tap expression. Applying the MATPOWER coefficient to the same angles gives 358.29161 MW. This proves the equations differ; it does not mean those angles are the MATPOWER optimum.

Across the 111 accepted VeraGrid–PyPSA pairs, loading differences exceed 1 percentage point in 79 of 95 grids with non-unit taps, versus 1 of 16 without non-unit taps. The exception without non-unit taps is case200_activ API. This association supports the tap-coefficient finding, but alternate optima and the other formulation differences must still be considered for individual cases.

Source: `src/VeraGridEngine/Simulations/OPF/Formulations/linear_opf_ts.py`, AC branch formulation; `.venv/share/matpower8.1/lib/makeBdc.m`; `src/VeraGridEngine/Compilers/circuit_to_data.py`.

## 2. PyPSA angle reconstruction: confirmed inconsistency with saved flows

The installed PyPSA optimizer includes transformer phase shifts in cycle KVL. Its post-processing calculates angles from net bus injections and the pseudoinverse of B without the corresponding phase-shift injection correction.

To check this without solving OPF, reconstruct branch angle differences from the saved optimal flows using `P * X * tap / baseMVA + shift`, then fit bus angles to those differences with sparse least squares. The fitted angles reproduce the saved flows, whereas the reported angles do not:

| Case | Reported-angle maximum equation residual (degrees) | Reconstructed-angle fit residual (degrees) |
|---|---:|---:|
| case1888_rte base | 9.95 | 2.96e-9 |
| case89_pegase API | 0.428189 | 2.37e-10 |
| case8387_pegase base | 33.15897 | 3.01e-8 |

This explains an important class of angle-only disagreements. It does not establish whether reconstructed angles satisfy source ANGMIN/ANGMAX; that must be audited separately. Original reports retain the saved angles and have not been silently corrected.

Source: installed `pypsa/optimization/constraints.py`, `define_kirchhoff_voltage_constraints`; installed `pypsa/optimization/optimize.py`, angle post-processing.

## 3. Active shunt consumption: confirmed balance signature

All 14 VeraGrid cases with source nodal residual greater than 0.001 MW balance to within 1.5e-7 MW when GS is removed from the demand equation. Their residual with GS equals the omitted shunt consumption. Examples:

| Case | Residual excluding GS (MW) | Residual including GS (MW) |
|---|---:|---:|
| case89_pegase API | 6.26e-11 | 0.447839 |
| case2746wop_k base | 2.68e-10 | 1.089 |
| case8387_pegase base | 1.87e-8 | 0.715884 |

The PyPSA adapter explicitly constructs fixed GS loads; the VeraGrid adapter constructs physical shunt devices that are absent from this linear balance expression. This is an adapter/formulation mismatch, not a convergence tolerance problem.

## 4. Source branch angle limits: omitted by the adapters

MATPOWER enforces ANGMIN/ANGMAX. The PyPSA builder does not transfer them, and the VeraGrid builder/formulation does not create the equivalent branch inequalities. VeraGrid's individual bus-angle bounds are a separate constraint.

The three material MATPOWER–PyPSA generation-cost gaps occur in case60_c API, case4837_goc API and case8387_pegase base. Reconstructing physical branch differences directly from saved flow using `P * X * tap / baseMVA + shift` confirms source-angle violations independently of the reported-angle problem:

| Case | Largest reconstructed source-angle violation (degrees) | Violating branches (>0.0001 degrees) |
|---|---:|---:|
| case60_c API | 1.250721 | 1 |
| case4837_goc API | 22.32809 | 1 |
| case8387_pegase base | 11.11298 | 5 |

Thus all three cost-outlier PyPSA dispatches violate constraints MATPOWER enforces. This confirms a feasible-set mismatch. It is not yet proof that adding angle constraints alone would remove every discrepancy; that requires targeted re-optimization.

## 5. Constant-cost accounting and soft constraints

For 31 of 32 grids with nonzero total constant costs, the difference between VeraGrid's reported system cost and independently reconstructed generation cost equals `(baseMVA - 1) * sum(c0)` within 0.01 cost units. The remaining case additionally includes its measured load-shedding penalty. This identifies cost-unit accounting, not altered economic dispatch: adding a fixed objective constant does not change the minimizer in this non-commitment model.

The isolated November 28 rerun corrects this report conversion and retains the raw conversion and correction as separate summary columns. Earlier reports remain unchanged. This does not modify the solver objective or the transformer, shunt and branch-angle formulations discussed above.

VeraGrid's shedding and overload variables are genuine formulation differences. The three report cases with shedding are case1951_rte API (3.516052 MW), case2868_rte API (4.819405 MW), and case4020_goc API (0.958888 MW). No branch loading above the report's numerical tolerance was observed, so thermal slack use is not an established cause of the observed loading differences.

## 6. Generator allocation can differ without a network discrepancy

Of the 31 accepted MATPOWER–PyPSA grids whose largest per-generator difference exceeds 1 MW, 13 have matching aggregate generation per bus within 0.001 MW and branch loading differences below 0.0001 percentage points. This is consistent with alternative equal-cost allocations between generators at the same bus. Such generator-level differences should be separated from different bus injections or network equations.

This does not explain most VeraGrid discrepancies: among its 71 grids with generator differences above 1 MW versus PyPSA, none has matching aggregate bus generation within 0.001 MW.

## Recommended order of correction and verification

1. Align transformer tap magnitudes and GS consumption between formulations.
2. Correct PyPSA's angle reconstruction in the benchmark reporting path and re-audit physical angles.
3. Transfer source branch-angle constraints consistently.
4. Separate constant objective costs from per-unit variable costs when reporting VeraGrid totals.
5. Make shedding/thermal slack policies explicit and equivalent for strict comparisons.
6. Re-solve only a few representative cases first: case89_pegase API, case2312_goc API, case1888_rte base and case60_c API. Broad reruns should follow only after those checks agree.

No engine or model-adapter correction is applied by this document. Recreated model files use the existing benchmark adapter so they remain reproducible against the saved runs.
