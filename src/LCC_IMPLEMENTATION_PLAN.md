# VSC & LCC Converter Support Plan Across VeraGrid Simulations

## Context

`compile_numerical_circuit_at` (`src/VeraGridEngine/Compilers/circuit_to_data.py`) currently guards LCC compilation with `allow_lcc: bool = False` and raises:

```python
NotImplementedError("LCC power-flow compilation is not implemented yet")
```

whenever `circuit.lcc_devices` is non-empty and the caller has not opted in.

**Final Goal**: Both VSC and LCC converters (`nc.converter_data`) are supported uniformly across all simulation methods, and the temporary `allow_lcc` flag is removed from `compile_numerical_circuit_at` and all callers.

## Current Status Summary

- [x] **Snapshot & Time-Series Power Flow** (`PowerFlow/power_flow_worker.py`, `PowerFlow/power_flow_ts_driver.py`, `PowerFlow/Formulations/pf_full_acdc_with_negative_poles.py`, `Derivatives/csc_derivatives.py`): full bridge, overlap, reactive, control, margin-transfer, tap-control, and negative-pole equations.
- [x] **Linear OPF** (`OPF/Formulations/linear_opf_ts.py`, `OPF/opf_driver.py`, `OPF/opf_ts_driver.py`, `OPF/opf_results.py`, `OPF/opf_ts_results.py`): unidirectional active-power dispatch, DC-voltage slack recognition, and `LccPowerFromPositive` / `LccLoading` result tables.
- [x] **Incremental Circuit Update** (`Compilers/update_data.py`): `update_converter_data` and `update_numerical_circuit_at` update `circuit.lcc_devices` in-place, validate `idtag` / `F` / `T` / `F_dcn`, and `linear_opf_ts.py` / `power_flow_ts_driver.py` reuse `nc` on LCC grids.
- [x] **GUI Compiled Arrays Inspector** (`VeraGrid/Gui/Main/SubClasses/Model/compiled_arrays_model.py`).
- [x] **Phase 1 — Short-Circuit** (`pf_full_acdc_with_negative_poles_sc.py`, `short_circuit_sequences.py`, `short_circuit_driver.py`, `tests/ShortCircuit/test_short_circuit_lcc.py`): LCC states, copper-loss derivatives, `calculate_lcc_residuals`, and `dLcc_*_csc` Jacobians implemented and verified.
- [x] **Phase 6 — Remove `allow_lcc` Flag**: `allow_lcc` parameter and `NotImplementedError` guard removed from `compile_numerical_circuit_at` (`Compilers/circuit_to_data.py`) and all callers.
- [ ] **Phase 2 (Partial)**: `linear_analysis.py`, `ntc_opf.py`, and `ntc_compact.py` handle LCC controls, but `ntc_opf.py` unidirectional flow bounds (`lcc_mode > 0` / `< 0`) and `LccDevice` contingency outage mapping / HELM rejection still need to be completed.
- [x] **Phase 3 — Nonlinear AC/DC Optimal Power Flow (`ac_opf_problem.py`)**:
  - Grounded / metallic-return (`F_dcn`) DC buses pinned to `1e-8` with degenerate real nodal-balance rows replaced by `Vm[return] - 1e-8 = 0`, eliminating `MatrixRankWarning: Matrix is exactly singular`.
  - Partitioned `nc.converter_data` into VSC (`lcc_mode == 0`) and LCC (`lcc_mode != 0`), added LCC `alpha_lcc` / `mu_lcc` variables, copper-loss, bridge, overlap, and reactive-power equality constraints, unidirectional flow & angle-limit inequalities, and exact analytical `Gx`, `Hx`, and `Gxx` derivatives.
  - Verified against finite differences (`< 1e-8`) and end-to-end OPF convergence on `01_6_pulse`, `02_12_pulse`, `03_hybrid_lcc_vsc`, and `04_6_pulse_no_neg_pole` (`src/tests/NonLinearOPF/test_ac_opf_lcc.py`).
- [x] **Phase 4 — State Estimation, Continuation PF & Delegating Drivers**:
  - `StateEstimation/state_estimation.py`: augmented WLS AC/DC + LCC/VSC solver (`_solve_se_acdc`, `_build_acdc_se_jacobian`, `_find_return_buses`) supporting `LM`, `NR`, `GN`, and `Decoupled_LU` fallback, reusing `calculate_lcc_residuals` and `dLcc_*_csc` Jacobians and populating converter results (`Pf_vsc`, `St_vsc`, `If_vsc`, `It_vsc`, `losses_vsc`, `loading_vsc`).
  - `ContinuationPowerFlow/continuation_power_flow_driver.py` & `SigmaAnalysis/sigma_analysis_driver.py`: explicit LCC diagnostic rejection (`logger.add_error(...)`) instead of singular matrix / empty results failures.
  - Delegating drivers (`Stochastic`, `Reliability`, `InvestmentsEvaluation`, `AI`) inherit PF/OPF/LinearAnalysis LCC support.
  - Verified with `src/tests/StateEstimation/test_state_estimation_lcc.py`.
- [ ] **Phase 5 (Pending)**: 3ph PF, Harmonics 3ph (`harmonic_worker.py` only checks `vsc_devices`), RMS (`rms_problem_template.py`), Small-Signal (`island_filter.py` only filters `vsc_devices`), and EMT (`emt_problem_dae.py` only iterates `vsc_devices`) lack LCC models.

---

## Target Simulation Modules

Below is the complete list of remaining simulation modules that call `compile_numerical_circuit_at`, grouped by implementation phase.

### Phase 1 — Short-Circuit (`pf_full_acdc_with_negative_poles_sc.py`)
`Simulations/ShortCircuitStudies/short_circuit_driver.py` already uses `Simulations/PowerFlow/Formulations/pf_full_acdc_with_negative_poles_sc.py`, which shares the same structure as `pf_full_acdc_with_negative_poles.py`.
- **Work**:
  - Extend `PfAcDcWithNegativePolesSc` in `pf_full_acdc_with_negative_poles_sc.py` using the same pattern as `PfAcDcWithNegativePoles`:
    - Add LCC state variables (`lcc_alpha`, `lcc_overlap`, `lcc_indices`, `return_rows`, `source_return_rows`, `control_source`, and control row groups).
    - Reuse `calculate_lcc_residuals` and the `dLcc_dVm_csc`, `dLcc_dIfp_csc`, `dLcc_dQt_csc`, `dLcc_dAlpha_csc`, `dLcc_dOverlap_csc` kernels from `Derivatives/csc_derivatives.py` in `sc_jacobian` / `compute_f` / `fx` / `var2x` / `x2var` (keeping pre-fault vs faulted LCC current/control behavior consistent).
    - Update `short_circuit_driver.py` to pass `allow_lcc=True` to `compile_numerical_circuit_at`.

### Phase 2 — Linear Factors, Contingency Analysis, ATC & NTC
These modules share the linear DC/PTDF/LODF/OTDF sensitivity and MIP/screening infrastructure (`nc.converter_data`):

1. **Linear Analysis**
   - `Simulations/LinearFactors/linear_analysis.py` (`LinearAnalysis`)
   - `Simulations/LinearFactors/linear_analysis_driver.py`
   - `Simulations/LinearFactors/linear_analysis_ts_driver.py`
   - **Work**:
     - In `linear_analysis.py` (where `nc.converter_data` is iterated at lines ~400, ~652, ~766), treat LCCs (`lcc_mode != 0`) as controllable DC/AC active-power transfers (no angle droop, fixed/scheduled `P_dc` or unidirectional transfer consistent with `linear_opf_ts.py`).
     - Ensure `consider_grounded_buses=grid.get_converter_number() > 0` and `allow_lcc=True`.

2. **Contingency Analysis**
   - `Simulations/ContingencyAnalysis/contingency_analysis_driver.py`
   - `Simulations/ContingencyAnalysis/contingency_analysis_ts_driver.py`
   - `Simulations/ContingencyAnalysis/Methods/helm_contingency_analysis.py`
   - `Simulations/ContingencyAnalysis/Methods/optimal_linear_contingency_analysis.py`
   - **Work**:
     - Support LCC outage contingencies (`LccDevice` in contingency events -> deactivate converter in `nc.converter_data`).
     - Pass `allow_lcc=True` for linear, optimal-linear, and power-flow-based contingency screening; reject or warn cleanly in HELM contingency if HELM does not support LCC bridge equations.

3. **ATC & NTC**
   - `Simulations/ATC/available_transfer_capacity_driver.py`
   - `Simulations/ATC/available_transfer_capacity_ts_driver.py`
   - `Simulations/NTC/ntc_driver.py`
   - `Simulations/NTC/ntc_opf.py`
   - `Simulations/NTC/ntc_compact.py`
   - **Work**:
     - In `ntc_opf.py` (uses `nc.converter_data` at lines ~2943, ~3138, ~3352, ~3522, ~3600), enforce unidirectional LCC flow bounds (`lcc_mode > 0` rectifier `<= 0`, `lcc_mode < 0` inverter `>= 0`) and DC-voltage slack (`LccControlType.DcVoltage`), matching `linear_opf_ts.py`.
     - Ensure `ntc_compact.py` maps LCC outage contingencies onto `nc.converter_data`.
     - Pass `allow_lcc=True` and `consider_grounded_buses=grid.get_converter_number() > 0`.

---

### Phase 3 — Nonlinear AC/DC Optimal Power Flow (`ac_opf_problem.py`)
- `Simulations/OPF/ac_opf_worker.py`
- `Simulations/OPF/opf_ts_driver.py`
- `Simulations/OPF/Formulations/ac_opf_problem.py`
- **Current Gap**: `NonLinearOptimalPfProblem` treats every entry in `nc.converter_data` (`self.nvsc`) as a free `Pt, Qt, Pf, It` VSC with IEC quadratic losses (`alpha1, alpha2, alpha3`) and current rating `It <= Imax`.
- **Work**:
  - Partition `nc.converter_data` into VSC indices (`lcc_mode == 0`) and LCC indices (`lcc_mode != 0`).
  - Add LCC state variables per active LCC station: `Ifp` (or `Pf`), `Qt`, `alpha` (firing angle, bounded `[alpha_min, alpha_max]`), `mu` (overlap angle, bounded `[0, pi]`), and optionally transformer tap `t` if controllable.
  - Add the 4 LCC equality constraints per station (bridge voltage equation, commutation overlap equation, reactive power consumption equation, and active/margin/voltage/angle bounds or free OPF dispatch with `alpha`/`gamma` limits) plus their analytical first derivatives (`Gx`, `Hx`) and second derivatives (`Gxx`, `Hxx`) for the interior-point solver (`ips`).
  - Handle return bus `F_dcn` (`>= 0`) in DC bus power/current balance and `consider_grounded_buses=True`.
  - Pass `allow_lcc=True` in `ac_opf_worker.py` and `opf_ts_driver.py`.

---

### Phase 4 — State Estimation, Continuation PF & Stochastic/Sigma/Reliability
1. **State Estimation**
   - `Simulations/StateEstimation/state_stimation_driver.py`
   - **Work**:
     - Extend AC/DC state estimation measurement & Jacobian model for LCC stations (`P_dc`, `Q_ac`, `I_dc`, `V_dc`, `alpha`) or exclude/flag unsupported measurements, then pass `allow_lcc=True`.

3. **Continuation Power Flow & Sigma / Stochastic / Reliability / Investments**
   - `Simulations/ContinuationPowerFlow/continuation_power_flow_driver.py`
   - `Simulations/SigmaAnalysis/sigma_analysis_driver.py`
   - `Simulations/Stochastic/stochastic_power_flow_driver.py`
   - `Simulations/Reliability/reliability_driver.py`, `blackout_driver.py`, `reliability_iterable.py`
   - `Simulations/InvestmentsEvaluation/CandidateGeneration/candidate_generation_driver.py`, `Problems/adequacy_problem.py`
   - `Simulations/AI/ai_trainer_iterable.py`
   - **Work**:
     - For drivers that delegate to `PowerFlowDriver` / `OptimalPowerFlowDriver` / `LinearAnalysis`, pass `allow_lcc=True` once the underlying solver supports LCC.
     - For `continuation_power_flow_driver.py` and `sigma_analysis_driver.py`, either integrate LCC equations into their formulations or explicitly reject LCCs with a clear diagnostic until supported.

---

### Phase 5 — Three-Phase Power Flow, Harmonics 3ph, RMS & Small-Signal Stability
1. **Three-Phase Power Flow & Harmonics**
   - `Simulations/PowerFlow3ph/power_flow_worker_3ph.py`
   - `Simulations/Harmonics3phase/harmonic_worker.py`
   - **Work**:
     - Model balanced/unbalanced 6-pulse/12-pulse LCC AC-side positive-sequence / three-phase P/Q injection and characteristic harmonic current spectra (`h = 6k ± 1` for 6-pulse, `12k ± 1` for 12-pulse), then pass `allow_lcc=True`.

2. **RMS, EMT & Small-Signal Stability**
   - `Simulations/Rms/problems/rms_problem_template.py`
   - `Simulations/EMT/problems/emt_problem_dae.py`
   - `Simulations/SmallSignalStabilityRms/island_filter.py`
   - **Work**:
     - Define quasi-steady-state / dynamic LCC algebraic & control blocks (current/power/CEA controllers, firing angle dynamics) initialized from `PowerFlowDriver` LCC results (`lcc_firing_angle`, `lcc_overlap_angle`, `Pfp_vsc`, `St_vsc`).
     - Update `island_filter.py` to filter `grid.lcc_devices` alongside `grid.vsc_devices`, and add LCC bridge/valve support in `emt_problem_dae.py`.

3. **External Backends (PGM & GSLV)**
   - `Compilers/circuit_to_pgm.py` and `Compilers/Gslv/conversion.py` currently raise `NotImplementedError` for LCC converters.

---

### Phase 6 — Remove `allow_lcc` Flag
Once Phases 1–5 are complete and both VSC and LCC converters are handled across all simulations:
- Remove `allow_lcc: bool = False` and the `NotImplementedError` guard from `compile_numerical_circuit_at` in `Compilers/circuit_to_data.py`.
- Remove `allow_lcc=True` from all callers (`power_flow_worker.py`, `power_flow_ts_driver.py`, `linear_opf_ts.py`, `compiled_arrays_model.py`, tests, and Phases 1–5 callers).

---

## Verification Strategy
For each phase:
1. Unit tests comparing analytical Jacobians/Hessians against finite differences (e.g., `ac_opf_problem`, `pf_full_acdc_with_negative_poles_sc`).
2. End-to-end tests on `Grids_and_profiles/grids/LCC examples/01_6_pulse.veragrid`, `02_12_pulse.veragrid`, and `03_hybrid_lcc_vsc.veragrid` (including negative pole and metallic return variants).
3. Cross-check OPF -> PowerFlow recycling (`PowerFlowDriver(..., opf_results=...)`) and contingency/NTC feasibility.
