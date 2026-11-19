# VeraGrid–ANDES RMS audit benchmarks

`count_audit_scope.py` records the RMS Python-file inventory and the subset explicitly cited in non-table report prose in `audit_file_citations.csv`. A citation is not a verification, and a Python file is not necessarily a single model; these counts cannot be used as a models-checked percentage.

`build_registry_ledger.py` indexes all 340 current `InternationalStandardModel` entries in `international_registry_evidence.csv`, including the actual dispatched builder file and automatic pointers to report prose and benchmark scripts. All 340 initially classified registry entries are recorded in `international_reviewed_evidence.csv`: eight have connected ANDES comparisons, ten have component comparisons against actual ANDES code, 217 have source comparisons, 20 have VeraGrid-only component checks, and eighty-five have no complete counterpart found in the inspected ANDES model directories. These checks cover stated conditions and do not certify entire models. Classification records the available evidence and does not mean every equation or operating configuration has been verified. This registry is only part of the RMS model surface. Automated text matches are evidence locators, not verified coverage: models can share a builder, scripts can mention a module without testing every model it builds, and alternate entry points can use different implementations.

`GENROW_classical/` compares both GENROW template state equations and initialized algebraic residuals with an initialized ANDES GENCLS machine.

`ESAC1A_limiters/` compares catalog ESAC1A state derivatives and prescribed limiter paths with actual initialized ANDES equations.

`EXAC2_initialization/` compares catalog initialization expressions with actual ANDES initialization and probes an exact limiter-reference boundary.

`IEEL_ZIP_voltage/` compares the built IEEL wrapper's voltage-dependent load equations with an initialized ANDES ZIP model under prescribed voltages.

`EXAC1_transducer/` compares actual ANDES and built VeraGrid voltage-sensing equations under prescribed terminal voltages.

`ST2CUT_zero_T3/` compares the actual ST2CUT washout equations for zero and positive T3, with ANDES cases, data and a plot.

`HYGOV_reset_time/` includes isolated equation checks and a connected Kundur reference-step comparison accounting for all four ANDES HYGOV states.

`IEEEG1_stage_fractions/` evaluates actual built first-shaft output equations for unit and non-unit stage-fraction sums; it includes ANDES cases, data and a plot.

`GAST_reference_step/` contains a connected Kundur case and both simulators' trajectories for a GAST reference step; all three GAST states are mapped.

`IEESGO_zero_time/` checks actual ANDES initialization and VeraGrid graph construction for three sets of controller time constants; it includes the ANDES cases, results and plot.

`ESD1_energy_base/ieee14_esd1.veragrid` is the saved, reopened IEEE14 battery fixture used to verify the compiled ESD1 power/capacity mapping and SOC trajectory; the associated CSV and figure are in the same folder.

`Kundur/kundur_ieee_no_shunt.json` is the archived ANDES input used by the isolated HYGOV and TGOV1 equation checks. Their scripts load this copy; `Kundur/kundur.veragrid` is the separate VeraGrid network fixture.

`Kundur/check_relative_angles.py` computes rotor angles relative to machine 1 for both saved Kundur scenarios, including the full relative-angle discrepancy and the discrepancy in its change from the initial point. The CSVs and figures are in `Kundur/base/` and `Kundur/event/`. Subtracting each initial relative-angle discrepancy for the latter metric isolates changes but deliberately hides the initial operating-point mismatch; the full discrepancy is recorded separately.

These are fresh, single-run base-case and event comparisons performed for the RMS template audit. They are **not** ten-repetition timing benchmarks and do not establish model conformance. The full audit and source revisions are recorded in [`VERAGRID_RMS_ANDES_AUDIT.md`](../../src/VeraGridEngine/Templates/Rms/VERAGRID_RMS_ANDES_AUDIT.md).

| Base case | Directly matched coupled states | Initially unmatched ANDES states | Max absolute difference | Combined RMSE |
| --- | ---: | ---: | ---: | ---: |
| Kundur | 8 | 0 | 4.61409e-7 | 1.63431e-7 |
| IEEE14 | 56 | 10 | 1.16962e-4 | 1.18958e-5 |
| IEEE39 | 130 | 90 | 5.69450e-6 | 7.33912e-7 |
| NPCC140 | 334 | 48 | 4.77674e-7 | 6.55434e-8 |

Each `CASE/base` or `CASE/event` folder holds the two engines' original state and algebraic trajectories and metadata, a per-state error CSV, an unpaired-state CSV, a summary, and a PNG of the four matched states with the largest absolute errors. Plot values for rotor angles include the common reference adjustment. State quantities have different units; the combined errors should not be treated as a universal tolerance.

The base cases use fixed-step backward Euler, 1 ms steps, a 1 s horizon, 1e-6 integration tolerance, and a 1e-4 pu initial speed perturbation. The Kundur, IEEE14 and NPCC140 event cases use the same step and tolerance over 2 s, with a 1e-4 pu speed step at 0.2 s instead of an initial perturbation. The source and fixture, options and metadata are described in the audit. Comparisons use `align_state_trajectories`, `align_rotor_angle_reference`, `calculate_per_state_frame` and `calculate_error_metrics` from `benchmarks/dynamics_andes/RMS/rms_results_comparison.py`. One common initial rotor-angle offset is removed; unmatched entries are excluded. The script's matching covers saved differential-state columns; values can also be available as VeraGrid algebraic variables, as the IEEE39 investigation in the audit demonstrates. The existing complete benchmark runners and reference generator are documented in `benchmarks/dynamics_andes/README.md`; they execute ten repetitions and write to their original results directories.

These comparisons cover small perturbations, not limits, protection or faults. They do not compare all variables or all RMS templates. The single-run artifacts contain no timing statistics.

IEEE39 additionally includes `algebraic_cross_mapping_metrics.csv` and `algebraic_cross_mapping.png`. They compare 50 entries initially unpaired by the state-only script against mapped VeraGrid algebraic values. The CSV records the divisor applied to each VeraGrid value, and the audit explains why those mappings apply to this zero-time fixture. The original unpaired-state list is retained as the output of the state-only matching process.

IEEE14 also includes an algebraic cross-mapping CSV and figure: the four ANDES `LAW1_y` values are compared with the corresponding saved VeraGrid algebraic `LAW1_y` variables. The six ANDES BusFreq states are accounted for separately by the offline replay described below.

IEEE14 event: the original state-only matcher paired 56 entries and omitted 10; its matched-state maximum absolute difference is `1.16962e-4`, and combined RMSE is `8.52258e-6`. All 66 ANDES labels are accounted for by the later coupled-meter fixture and its algebraic mappings described below. See `IEEE14/event/` for the original event trajectories and plot.

The archived `.veragrid` file in each case folder is the exact case fixture used for the fresh runs. IEEE39's `derived_derivative_metrics.csv` and `derived_derivative.png` compare 20 further zero-time filter values against backward differences of mapped VeraGrid algebraic values, excluding the initial sample. The original state-only unpaired list remains as a record of what that automatic matcher could not pair; see the audit for the additional mappings and the separate BusFreq replay.

IEEE39 base and IEEE14 base/event also include `frequency_meter_replay_trajectory.csv`, `frequency_meter_replay_metrics.csv` and a plot. These use the actual VeraGrid `_get_bus_frequency_measurement_block` state equations, integrated with backward Euler on saved VeraGrid bus-angle trajectories at the ANDES meter buses. They are an offline, one-way replay, not extra states included in the coupled simulations. They account for all 20 IEEE39 and six IEEE14 BusFreq entries omitted by the original state-only matcher; the original lists remain unchanged for transparency. Together with the direct and derivative mappings, the original unpaired entries are numerically accounted for in these configurations, with the qualifications in the audit.

The separate `IEEE14/event_coupled_meters/` run now attaches those six frequency-meter states to the actual VeraGrid buses. Its saved `.veragrid` case, trajectories, comparison and 66-row accounting are documented in that folder: 62 coupled state mappings and four coupled algebraic mappings leave no ANDES state labels unaccounted for in this event. The older replay remains available as an independently computed comparison.

`IEEE39/base_coupled_meters/` likewise includes all 20 frequency-meter states in a reopened, saved `.veragrid` case. Its 220-row accounting consists of 150 coupled states, 50 saved algebraic values and 20 backward-difference reconstructions. The largest meter-state difference against ANDES is `1.142514e-9`; see that folder for the mapping and remaining provenance limitations.

`WECC179/event_coupled_meters/` includes the 58 frequency-meter states in a reopened VeraGrid case and compares them to the original ANDES trajectory and the separately converged retry. The largest meter error against the retry is `1.020528e-5`; the retry's event instant is excluded because the saved traces use opposite sides of the step. Its new 708-row accounting recomputes the remaining coupled, algebraic, reduced and reconstructed comparisons for this modified run. The original run's endpoint warning and the separate mapping qualifications still apply as documented in that folder.

`WECC179/event_stabilizer_observables/` adds 35 ST2CUT reduced signals as actual coupled algebraic variables in a separate reopened `.veragrid` fixture. Their largest difference against the converged ANDES retry is `7.760013e-7`; compiled UID-to-column bindings were checked. Its recomputed 708-row accounting includes these 35 direct algebraic comparisons alongside the remaining coupled, reduced and reconstructed values.

`WECC179/event_input_observables/` additionally exposes four IEEEST input values and 25 disabled ST2CUT inputs in a separate reopened case. Its 708-row accounting now has 565 coupled states, 76 coupled-algebraic comparisons, 59 reduced coupled-state mappings and eight backward-difference reconstructions. The 72 observer comparisons use 64 distinct added algebraic variables because three zero-time IEEEST quantities share each of four input variables; see the folder for event-time and interpretation details.

Each scenario now has `comparison_coverage.csv`, a row-by-row accounting against the complete saved ANDES state-column list. There are **zero unaccounted ANDES entries** in these seven scenarios, after the explicitly identified supplemental comparisons. The original table's “unpaired” count refers only to the initial coupled-state matcher:

| Scenario | Coupled state | Saved algebraic | Derived backward difference | Offline meter replay | Unaccounted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kundur base | 8 | 0 | 0 | 0 | 0 |
| Kundur event | 8 | 0 | 0 | 0 | 0 |
| IEEE14 base | 56 | 4 | 0 | 6 | 0 |
| IEEE14 event | 56 | 4 | 0 | 6 | 0 |
| IEEE39 base | 130 | 50 | 20 | 20 | 0 |
| NPCC140 base | 334 | 48 | 0 | 0 | 0 |
| NPCC140 event | 334 | 48 | 0 | 0 | 0 |

These methods do not carry equal evidential weight: the meter replay is not a state in the original coupled VeraGrid fixture, and derivative reconstruction excludes the initial sample. Zero unaccounted entries is a coverage result, not a claim of exact numerical equality or of coverage for other model variants.

`TGOV1_limit/` contains isolated symbolic and direct-equation checks, plus a connected upper-limit experiment with both engines, its `.veragrid` case, ANDES input, raw data and plots. The connected comparison interpolates ANDES output onto the VeraGrid grid; see the folder for the conditions.

`REECB_limit/` contains an isolated symbolic reactive-limit sweep against the related ANDES limiter equation, with CSV and figure; it is not a coupled simulation.

`WT12T1_shaft/` contains an isolated two-mass shaft comparison using the actual VeraGrid symbolic equations and an independently integrated ANDES-equation reference. It is not a coupled ANDES run.

`GFM_current_limit/` contains an isolated sweep of the actual symbolic current-reference limits against a mathematical current circle. It is not an ANDES or coupled simulation.

`DC_exciter_saturation/` compares an actual VeraGrid symbolic saturation expression with the analytical ANDES quadratic equation. It is not an ANDES or coupled simulation.

`AC_rectifier_fex/` compares the actual VeraGrid symbolic rectifier characteristic with the ordered analytical ANDES ESAC1A branches, including exact breakpoints. It is not an ANDES or coupled simulation.

NPCC140 base includes 48 supplemental IEEEX1 algebraic mappings; their largest absolute difference is 4.86e-10. The original state-only unpaired list remains available.

NPCC140 event: 334 coupled states, 48 supplemental algebraic values, zero unaccounted; maximum coupled-state difference `4.77750e-7`, combined RMSE `6.55430e-8`. See `NPCC140/event/`.

Kundur event: all eight ANDES states pair directly with coupled VeraGrid states; maximum absolute difference `4.61409e-7`, combined RMSE `1.62360e-7`. `Kundur/run_event.py` and `Kundur/export_event.py` preserve the run and export procedure. The run script writes intermediate results into the existing dynamics benchmark tree; the export copies them here.

WECC179 event is a **diagnostic run**, excluded from the seven scenarios above because ANDES emitted a time-step convergence warning at the end and its raw convergence flag is false, although both saved grids have 2,001 samples. The initial matcher paired 507 states and left 201 ANDES states unmatched; its maximum matched-state error was `0.00153553` and combined RMSE `3.82781e-5`. Supplemental checks account for 59 IEEEG1 reduced stages, four ESST3A algebraic values, 25 disabled ST2CUT inputs, 16 derived ST2CUT inputs, 19 derived ST2CUT lead-lag signals, 20 derived IEEEST values and 58 offline BusFreq replay values: **zero entries remain unaccounted**. The IEEEG1 and ESST3A groups' maximum mapped errors are `0.000357790` and `0.0000421883`; all disabled inputs are zero, and ST2CUT input and lead-lag reconstructions differ by at most `7.76e-7` and `4.65e-7`. For IEEEST the largest direct-input difference is `9.89e-6`; the largest backward-difference error is `7.80e-5` and excludes the initial sample. The offline frequency-meter replay differs by at most `1.02053e-5`. It uses the actual VeraGrid meter equations driven by saved bus angles, but its states were not included in the coupled simulation. `WECC179/event/comparison_coverage.csv` identifies all methods; run `map_ieeeg1.py`, `map_esst3a.py`, `map_st2_disabled.py`, `map_st2_speed.py`, `map_st2_leadlag.py`, `map_ieeest.py` and `replay_busfreq.py` after `export_event.py` to reproduce the accounting. Zero unaccounted is a coverage result, not a clean simulation pass or proof of equivalent coupled models.

A separate repeat, `WECC179/diagnose_andes_end.py`, recorded the ANDES termination details in `event/andes_terminal_diagnostic.csv`: the last stored and terminal solver time was `1.9999999999998905` s, about `1.095e-13` s below the target, and the final reported step size was zero. Re-evaluating that repeat's final stored point and preceding state gave maximum backward-Euler differential and algebraic residuals of `9.04e-14` and `1.84e-12`, respectively. This supports the tiny trailing-step explanation for that repeat; the raw solver failure remains, and this check does not establish the residual of every stored step or the original run independently.

The three isolated component folders also preserve their original `*_check.py` scripts, and `NPCC140/scripts/` preserves the available original export, mapping and coverage scripts. These are historical analysis scripts, not a portable benchmark runner: they contain absolute paths to this checkout, may depend on the original environment and intermediate result directories, and overwrite their outputs if rerun. The scripts used for every earlier scenario and reconstruction were not all available in `/tmp`; the trajectories, case fixtures, metrics and plots remain archived here, but exact regeneration of every artifact has not been demonstrated.

`GovCT2_droop/` evaluates the actual symbolic speed-error residual for all three feedback selections. It is an isolated component check, not an ANDES simulation or network case.

`ST6B_integral/` contains an isolated evaluation of the actual integral-state derivative at and around its PI limits. Its directional comparison is analytical, not an ANDES simulation or network case.

`AC6A_limiter_sign/` compares the actual symbolic filter-state equations of two VeraGrid CGMES variants. It is an isolated component check, not an ANDES simulation or network case.

`PSS5_adaptation/` contains a symbolic output-residual sweep for the adaptation selector. It is an isolated component check, not an ANDES simulation or network case.

`GENQEC_damper_time/` inspects the constructed GENQEC damper derivatives and compares their time dependence to the analytical ANDES equation form. It is not a coupled simulation or network case.

`Induction_motor_torque/` sweeps the actual shared VeraGrid motor torque expression against the analytical ANDES polynomial with an explicit coefficient mapping. It is not a coupled simulation or network case.

`IEC_pitch_sign/` compares the built IEC pitch power-integrator derivative to the analytical WTPTA1 error input under an explicit reference mapping. It is not a coupled simulation or network case.

`IEC_current_priority/` evaluates the built IEC limiter residuals over a reactive-command sweep and plots a hypothetical capped-command circle. This isolated equation check is not an ANDES simulation or a network case.

`IEC_pitch_power_ramp/` evaluates the built IEC pitch-power ramp derivative with a fixed fault condition. This is an isolated equation check, not a coupled ANDES simulation or a network case.

`PFVAr_common_state_rhs/` checks the constructed PF/VAr Common1 state right-hand side for a self-referenced derivative and saves a sweep and plot. It is an isolated symbolic check, not an ANDES run or a network case.

`PV_load_reference/` rebuilds the PV-load graph across supplied voltage references and evaluates its initialization expression. This isolated graph check is not a network simulation or an ANDES run.

`WECC179/retry_terminal_time.py` repeats the ANDES event using the exact last accepted time from the separate terminal diagnostic as the target. Its raw solver result, 708-state retry trajectory, comparison metrics, plot and log are saved in `WECC179/event/andes_retry*`; the existing `WECC179/wecc179.veragrid` is the network fixture. The comparison excludes the event instant when summarizing numerical agreement because the archived trajectory records the post-step value and the retry stores the pre-step value there. The retry checks the ANDES endpoint issue; it does not replace the original cross-engine run.

`WECC179/compare_retry.py` compares the converged ANDES retry's 507 directly paired states to the saved coupled VeraGrid run, excluding the event instant because the exports record different sides of the discontinuity. Its per-state metrics, summary and largest-error plot are `WECC179/event/retry_cross_engine*`. The 201 other ANDES entries remain accounted for by the original coverage ledger's separately identified algebraic, reduced, derived, disabled and replay methods; this retry comparison does not turn them into direct coupled-state pairs.

`WECC179/diagnose_esst3a26.py` analyzes the largest matched WECC error using saved state and algebraic trajectories, and records the inferred ANDES rectifier supply, VeraGrid supply, lag input and lag error in `event/esst3a26_diagnostic*`. It uses the original saved ANDES run, whose raw endpoint flag was false; the independently converged retry agrees with its state values away from the event as documented above. The calculation establishes an equation-consistent error pathway, not an isolated causal experiment.

`WECC179/event_live_rectifier/` contains a controlled rerun with only the first ESST3A source changed from an initialized value to a live algebraic value. The modified network is saved as `WECC179/wecc179_live_rectifier.veragrid`; scripts, trajectories, metadata, per-state comparisons, plot and log are archived. This one-point experiment does not validate other ESST3A limits or variants.

`WECC179/diagnose_ieeeg1_17.py` compares the original saved IEEEG1 17 valve, rate and generator torque signals and saves a trajectory, metrics and figure as `WECC179/event/ieeeg1_17_diagnostic*`. It examines the original baseline and does not establish the root cause of the torque initialization difference or validate active governor limits.

`WECC179/diagnose_initial_power.py` maps workbook generator order to the saved initial powers and identifies the slack generator. It saves a 29-generator comparison and figure in `WECC179/event/initial_generator_power_comparison*`; this narrows the initial governor offset to the solved slack dispatch without proving which network equation causes the difference.

`LCFB1_proportional_clip/` evaluates the two built LCFB1 correction equations under matched prescribed signals and saves a sweep and plot. This is an isolated VeraGrid component comparison, not an ANDES or network simulation.

`MAXEX2_curve/` evaluates the built MAXEX2 delay and OverexcLimX1 reported time characteristic with matched points; a CSV and plot show their high-range difference. It is an isolated component check, not an ANDES or coupled simulation.

`MAXEX2_curve/check_interrupted_contact.py` additionally replays the built history-delay contact with an interrupted overload and compares a sustained-timer counterfactual. Its plot and sampled outputs are archived in the same folder; it does not simulate the coupled limiter output.

`ELIN1_zero_vpi/` reproduces an ExcELIN1 graph-construction failure at zero VPI and records sampled nonzero controls. It is a construction check, not an ANDES or network simulation.

`VSC_AC2AC_structure/` records the built AC2AC converter's algebraic incidence, a sample numerical Jacobian and a plot. It is a structural graph check, not a solved network or ANDES comparison.

`GovHydro4_damping/` compares the built CGMES GovHydro4 mechanical output's damping term against the analytical ANDES HYGOV4 term under an explicit equal-numeric mapping. It is an isolated expression check, not a coupled simulation.

`ExcST4B_feedback_limit/` evaluates the built CGMES ExcST4B inner PI derivative and the analytical ANDES ESST4B feedback-limit placement with matched prescribed inputs. It is an isolated equation check, not a coupled simulation.

`AC2A_amplifier_limit/` evaluates the built ExcAC2A and ExcIEEEAC2A amplifier-stage equations under prescribed signals and saves a sweep and plot. This is an isolated component comparison, not an ANDES run or network simulation.

`IEC_Type3_procedural_merge/` compares procedural-entry counts and input dependencies of the built IEC Type 3 component and composite graphs. It is a structural check, not a connected network or ANDES simulation.

`Line_ML_receiving_sign/` compares actual built multilinear and polar terminal-power equations at matched prescribed voltages, with data and a plot. `Complex_line_mapping/` inspects the built complex-line external mappings. Neither is a coupled network or ANDES simulation.

`Generated_PSS_washout_time/` constructs the PssKundur, Pss1aOmega and Pss1aPgen graphs, varies registered washout settings and records equation dependencies. The plot and CSVs are an isolated graph check, not an ANDES or network simulation.

`ESD1_energy_base/` includes an isolated system-base SOC sweep and connected charge, discharge and reference-step battery simulations in both engines, with saved cases, data and plots. See the folder for operating-point matching and limitations.

`Generated_PV_priority_flags/` constructs three generated PV assemblies and records the direct state, algebraic and event-expression dependencies of their registered current-priority flags. This is a graph check, not a connected ANDES simulation.

`Generated_REEC_priority_flags/` checks registered PQFlag dependencies in four generated wind current-source assemblies and one battery assembly. It records a graph inspection, not an ANDES or network run.

`Generated_REEC_current_headroom/` evaluates actual active-current-limit residuals in representative generated PV, wind and battery assemblies with inactive freeze/SOC restrictions. The plotted reactive signals have model-specific meanings; this is not a full priority or network simulation.

`BESS_generated_soc_limits/` sweeps the actual generated BESSCB active-current limit residuals across SOC and plots an analytical ANDES-form directional comparison. It is not a coupled battery or ANDES run.

`AC9C_integrator_limits/` evaluates the built AC9C voltage PID and field-current PI output and derivative equations while their outputs saturate. It is an isolated component check, not a full AC9C or ANDES simulation.

`IEC_frame_angle_wrap/` evaluates the actual wind frame filter at an angle branch cut and below its freeze threshold, with a CSV and plot. The shortest-angle line is an analytical diagnostic, not an ANDES result; no coupled trajectory or `.veragrid` fixture is involved.

`HYGOV_reset_time/` compares the actual built VeraGrid desired-gate derivative to the analytical ANDES HYGOV source equations at a matched prescribed, unsaturated point and sweeps Tr. It includes script, data and plot; it is not a coupled trajectory and has no network fixture.

The HYGOV folder also includes `check_andes_equations.py`, which evaluates the initialized local ANDES HYGOV equations at two prescribed points and checks the analytical reference. It manually maps internal per-unit values and is not a coupled trajectory.

Run `.venv/bin/python -m benchmarks.andes_rms.check_coverage_integrity` from the repository root to recheck the eight archived coverage ledgers against the saved ANDES trajectory headers. It verifies one row per saved ANDES state, finite nonnegative stored error metrics, populated methods and sources, and no `unaccounted` method. It writes `coverage_integrity_summary.csv` and each scenario's `direct_state_sources.csv`, mapping directly paired ANDES labels to the actual saved VeraGrid state-column names. The matcher has exactly one VeraGrid column for each directly paired ANDES state in these scenarios. This is an integrity and provenance check: it uses the existing name-matching rules, does not establish the physical correctness of those rules, and does not independently reproduce supplemental mappings or numerical errors.

Run `.venv/bin/python -m benchmarks.andes_rms.check_direct_metrics` from the repository root after the coverage-integrity checker to recompute direct-state maximum absolute errors and RMSEs from the archived two-engine trajectories. It applies the original common initial rotor-angle reference adjustment and writes per-scenario `direct_metrics_recomputed.csv` plus `direct_metrics_recomputed_summary.csv`. Across the 1,433 direct entries in eight scenarios, maxima reproduce the stored values exactly and the largest RMSE rounding difference is 3.26e-19. It asserts agreement to 1e-15. This does not re-run either simulator, validate the physical name mappings, or recompute supplemental non-direct comparisons. The WECC179 check uses the original event trajectories, including their documented endpoint warning.

`TGOV1_limit/check_both_equations.py` now checks the actual VeraGrid and local ANDES TGOV1 differential equations at the same prescribed interior valve states, and saves an additional CSV and plot. It does not simulate either connected system or test the valve-limit boundary itself.

`IEEEST_zero_A4/` evaluates the actual ANDES F2 bypass residual and integrates the built VeraGrid reduced filter for a prescribed upstream step. It includes the script, numerical data and plot; it is not a coupled simulation.

The IEEEST folder also checks the first-filter A2=0 branches against actual ANDES residuals and VeraGrid structural reductions in `check_first_filter.py`. The saved residual sweep is an equation-level check, not a live disturbance simulation.

`WTARA1_initial_pitch/` saves the exact ANDES IEEE14 wind input workbook, script, initialization log, CSV and figure for a nonzero initial-pitch sweep. It compares ANDES network initialization residuals with the standalone VeraGrid aerodynamic correction; no paired VeraGrid network trajectory or `.veragrid` fixture was used.

`WTPTA1_PI_sign/` evaluates the actual ANDES and VeraGrid WTPTA1 PI state derivatives at matched, unsaturated inputs, saving a CSV and figure. It uses the ANDES workbook archived under `WTARA1_initial_pitch/`; it does not simulate a paired VeraGrid network.

`WTPTA1_PI_sign/check_pi_stops.py` also compares actual ANDES anti-windup and VeraGrid PI state derivatives at both bounds, including recovery; it saves a CSV and figure.

`WTPTA1_PI_sign/check_blade_rates.py` compares actual blade derivative limit handling in both models and saves data and a figure. For Tp=0.3 s, ANDES limits its unscaled equation residual while VeraGrid limits the derivative; the prescribed-point sweep is not a coupled trajectory.

`REGCA1_rate_scaling/` directly evaluates the actual ANDES and VeraGrid REGCA1 active-current equations with LVPL inactive. Its CSV and plot show the difference between limiting the ANDES unscaled lag residual and limiting the VeraGrid derivative; it is not a coupled network run.

`REGCA1_rate_scaling/check_reactive_rate.py` numerically confirms the corresponding reactive-current behavior under an explicit opposite command-sign mapping and positive-initial-Q condition; the check is prescribed-input, not network simulation.

`REGCA1_rate_scaling/check_reactive_threshold.py` examines both signs and exact/near-zero initial-Q branch selection with Tg=1, saving a CSV and plot. It assumes an equal-sign, equal-base Q mapping and prescribes ANDES's sign-service values.

`REECA1_pref_rate/` compares actual ANDES and catalog VeraGrid active-power reference-filter derivatives under prescribed inputs, saving the script, CSV and figure. It checks related stages with explicit bound and time assumptions, not a coupled network case.

`REECA1_pref_rate/check_pord_freeze.py` evaluates actual Pord state equations with a prescribed ANDES dip flag and saves a CSV and plot. It is a component comparison, not a network voltage-fault simulation.

`GENROU_saturation/` archives an ANDES input workbook and compares actual ANDES GENROU saturation residuals to the standalone VeraGrid saturation helper for two sample sets. CSV and plot are prescribed-flux component results; the connected VeraGrid machine uses a different fit.

`GENROU_saturation/check_connected_saturation.py` additionally compares the actual connected VeraGrid quadratic saturation constraint to ANDES over the same prescribed positive flux values, with its regularization reference set explicitly to zero.

`GENROU_saturation/check_connected_states.py` also evaluates all six connected GENROU state equations against the actual local ANDES model at mapped prescribed internal-base values. It saves per-state data and a plot; this does not solve the machine's algebraic equations or run a network trajectory.

`GENROU_saturation/check_connected_algebraics.py` compares 15 actual connected GENROU algebraic residuals with ANDES on mapped prescribed values, suppressing the VeraGrid diagonal regularization terms by setting their references equal to the current values. Data and a plot are saved.

`GENROU_saturation/check_connected_initialization.py` compares the connected VeraGrid GENROU initial expressions to five initialized ANDES IEEE14 machines using ANDES's solved operating points and converted parameters. It saves per-value data and a plot; it does not independently solve a VeraGrid case.

`IEEE14/compare_genrou_algebraics.py` compares 17 physically mapped GENROU algebraic quantities for each of the five machines in both saved IEEE14 trajectories. Each scenario includes `genrou_algebraic_metrics.csv` and a plot of the four largest errors. The largest initial absolute difference is 8.26e-8; the largest over either trajectory is 5.115e-5 for `vf GENROU 1`. These quantities have different units and the comparison includes the associated exciter field voltage. The existing `IEEE14/ieee14.veragrid` is the VeraGrid network fixture. The script reads the archived runs; it does not rerun them or validate other cases.

`IEEE14/diagnose_esst3a.py` traces ESST3A 2 / GENROU 1 in the saved IEEE14 runs. It reconstructs ANDES rectifier source VE as `VB_x/FEX_y` and VeraGrid VE from `KC*XadIfd/IN`, checks the field-voltage alias, and saves trajectories, metrics and plots. ANDES VE ranges by 0.001634 pu, while inferred VeraGrid VE ranges by 4.48e-11 pu; the LAW2 error satisfies the saved backward-Euler lag-difference relation to 6.6e-14. These inferences use nonzero denominators and VeraGrid's small diagonal-regularization term makes its reconstruction approximate. The data alone do not prove causation; the separate controlled WECC experiment tests a similar source change.

`IEEE14/event_live_rectifier/` archives a controlled event rerun changing only generator 1's ESST3A source VE to a live algebraic expression. The modified fixture is `IEEE14/ieee14_live_rectifier.veragrid`. Against the saved ANDES event, the affected LAW2 maximum error decreases from 1.16962e-4 to 5.02899e-7, and generator 1 field-voltage error decreases from 5.11461e-5 to 1.407364e-6. The row-by-row ledger accounts for all 66 ANDES labels as 56 direct coupled states, four saved algebraic values and six offline meter replays; those methods are not interchangeable. See that folder's README for scripts, conditions and limits.

`IEEE14/event_all_live_rectifiers/` contains a second controlled event rerun with all four ESST3A sources changed to live algebraic variables. Its reopened fixture is `IEEE14/ieee14_all_live_rectifiers.veragrid`. The worst of 56 directly paired state errors falls from 1.16962e-4 to 3.27221e-7. Its coverage ledger accounts for all 66 ANDES labels as 56 direct states, four saved algebraics and six offline meter replays. See the folder README and per-exciter CSV for conditions and limitations.

`ESST3A_LAW2_limits/` directly compares actual ANDES and connected VeraGrid ESST3A LAW2 derivatives at upper/lower state bounds, with script, CSV and figure. The prescribed-point check is separate from the live-source network experiments.

`IEEE14/event_esst3a_limit/` is a coupled limit-entry event using matching ESST3A VMMAX=0.43595 pu; the ANDES workbook and reopened VeraGrid `.veragrid` fixture are saved under `IEEE14/`. ANDES reaches 0.43595 while VeraGrid reaches 0.4362372383. ANDES stored a nonuniform grid (2,006 samples), so raw data are retained and cross-engine metrics use explicitly labelled linear interpolation to the 2,001-point VeraGrid grid. The ledger accounts for all 66 ANDES labels as 56 coupled comparisons, four algebraic mappings and six offline meter replays, all against interpolated ANDES data. See the experiment README for details.

`REECB_limit/check_both_models.py` compares actual initialized ANDES REECB1 and built generated VeraGrid REECB limiter outputs with a prescribed common internal capability, saving the ANDES JSON case, data and plot. It does not test complete controller wiring or network-injection sign.

`REECB_priority/` evaluates actual ANDES REECB1 current-priority branches and generated VeraGrid REECB expressions at prescribed internal values. The saved CSV and plot distinguish ANDES calculated ceilings from VeraGrid's active command and positive IqMin variable; it is not a solved network comparison.

`ExcIEEEST5B_parameter_binding/` checks separate canonical-name and active coefficient entries in the built CGMES wrapper. `CGMES_ST6B_supply/` compares two built CGMES ST6B field-output paths under prescribed inputs. Both save scripts, data and plots; neither is a network or ANDES simulation.

`ExcPIC_zero_field_time/`, `ExcPIC_rectifier/` and `ExcELIN2_zero_time/` contain built-equation checks for additional CGMES excitation templates. The rectifier check uses the actual related ANDES ESST3A characteristic; the zero-time checks are structural/component evaluations, not network simulations.

`ExcIEEEST3A_regulator_limit/` compares the actual positive-TA CGMES regulator-state limiter with ANDES ESST3A. `CGMES_ExcST1A_feedback/` checks a second feedback subtraction against the actual ANDES input equation. `CGMES_AC7B_field_limit/` evaluates an equivalent-field stop with saturation. Each folder saves its script, data and plot; these are prescribed-input checks.

`DEC3A_parameter_binding/` checks the actual CGMES DEC3A procedural relay threshold and delay expressions against its separately registered canonical event entries. It saves a script, CSV and plot; this is not a running relay or network simulation.

`DERA1_priority_negative_command/` compares built DERA1 generator-mode current-circle equations to the actual related ANDES PVD1 limiters at prescribed internal currents. It archives the ANDES JSON, script, data and plot; this is not a complete DERA1/PVD1 network comparison.
`LoadGenericNonLinear_recovery/` evaluates and plots the built generic-load recovery derivatives; it is a VeraGrid-only equation check with no network case or direct ANDES counterpart.

`BusComplex_structure/` records local complex-bus voltage symbol ownership; it is a structural check and does not simulate an assembled network.

`OEL3C_input_and_stop/` checks input dependency and plots the generated OEL3C integrator rate; it is an isolated VeraGrid graph check.

`SCL1C_hysteresis/` evaluates the generated overexcitation PI flags, switch control and integrator rate at prescribed signals, with a CSV and plot.

`FLoad_voltage_normalization/` evaluates actual ANDES FLoad and VeraGrid frequency-load active-power equations across voltage, saving the added-device ANDES case, CSV and plot.

`ZIP_voltage_sweep/` compares actual ANDES ZIP and VeraGrid P/Q equations at matched solved parameters and voltage samples, saving the ANDES case, CSV and plot.

`IEEE14/check_injection_bindings.py` audits a saved baseline case's scalar-DAE injection inputs and polar branch-terminal-to-bus bindings. Run it as a module with the `.veragrid` path for Kundur, IEEE39, NPCC140 or WECC179, or without an argument for IEEE14. It writes `injection_input_bindings.csv` and `branch_terminal_bindings.csv` beside the selected case.

`ESD1_energy_base/check_andes_direct.py` directly evaluates initialized ANDES and VeraGrid ESD1 SOC derivatives at matched prescribed charge and discharge powers; its folder saves the ANDES case, data, plot and log.

`check_coverage_integrity.py` and `check_direct_metrics.py` check all eleven archived coverage ledgers, including controlled IEEE14 cases; they record the shared ANDES event source and the separately interpolated active-limit source.

`check_nondirect_metrics.py` recomputes saved-algebraic and offline-replay errors. IEEE39's 30 stabilizer torque rows explicitly record their machine-base conversion in the coverage ledger, using ratings from the saved case.

`check_derived_stabilizer_metrics.py` recomputes IEEE39 and WECC179 derived IEEEST input/derivative errors, including their machine-base conversions and omission of the initial derivative sample.

`WECC179/check_reduced_metrics.py` recomputes the remaining 119 WECC reduced governor, disabled-input and reconstructed stabilizer metrics. Its source workbook is archived as `WECC179/wecc_full.xlsx`.

`REPCA1_active_flags/` evaluates ANDES plant-control switch paths and the built VeraGrid active integrator at prescribed internal signals, saving the data and plot.

`REPCA1_reactive_freeze/` evaluates the actual ANDES hold service and PI equations alongside VeraGrid's reactive freeze equations at prescribed internal signals.

`REECA1_priority/` directly checks ANDES and VeraGrid reactive-priority current capability at a prescribed reactive limit, saving a sweep and plot.

`REECA1_voltage_injection/` compares actual fault-injection equations before final current limiting using prescribed dip and error signals.

`WTTQA1_error_sign/` directly evaluates ANDES and VeraGrid torque PI error selections in speed and power modes at prescribed signals.

`WTDTA1_frequency_scaling/` directly evaluates the ANDES shaft stiffness/torque residual and extracts VeraGrid stiffness from the built state equation over a frequency sweep.

`Generated_REPCA_structure/` records input usage and structural algebraic-equation incidence for the separate generated REPCA graph; it is not a numerical rank or assembled-network check.

The ANDES source workbooks used for the WECC179, NPCC140, IEEE39 and Kundur IEEEST checks are archived beside those checks (`WECC179/wecc_full.xlsx`, `NPCC140/npcc.xlsx`, `IEEE39/ieee39_full.xlsx`, and `IEEEST_zero_A4/kundur_ieeest.xlsx`). The affected WECC, NPCC and Kundur component scripts read these archived copies. Running ANDES itself still requires the local ANDES software checkout and its dependencies.
