# ElmTr2 PowerFactory comparisons

The plots were generated on 20 November 2026 from native PowerFactory 2024 DGS and CSV files and VeraGrid runs using a 1 ms Backward Euler step.

- [Voltage control, baseline and fault](voltage_control_comparison.png): native and VeraGrid RMS voltage and reactive-power trajectories overlay. The lower panels show pointwise differences.
- [P phase-shifter manual tap sweep](p_phase_manual_comparison.png): native and VeraGrid load-flow active power for taps -2 through +2. This tests the physical phase-shifting model; it does not establish automatic P-control parity.
- [Q control RMS comparison](q_control_comparison.png): native and VeraGrid HV voltage, active power, and reactive power trajectories agree. Maximum errors are 2.53e-8 pu, 1.80e-7 MW, and 2.32e-5 MVAr respectively. The right panels show pointwise differences.
- [Q tap-step comparison](q_control_tap_steps.png): an off-target initial Q condition causes six tap moves in both engines. Their directions and counts agree, with sampled transition times within 1.2 ms. Excluding 6 ms around each discrete transition, maximum differences are 0.015 MW, 0.008 MVAr, and 2e-5 pu. The procedural timer interpolates smooth deadband crossings and starts an immediate opposite-direction pickup at the preceding tap boundary.

The native Q case is in `src/tests/data/grids/DGS/native_elmtr2_pq_pf2024_20261120`. Its exported load flow solved `c:nntap=1` from stored `nntap=0`. The original Q failure came from seeding both connected transformer terminal inputs from the from bus; the corrected initialization resolves each terminal by its connected variable UID. The P manual sweep was performed on a copied transformer in a meshed branch; PowerFactory's automatic P-control condition did not move the tap in the available runs, so a P-control trajectory reference has not been established.
