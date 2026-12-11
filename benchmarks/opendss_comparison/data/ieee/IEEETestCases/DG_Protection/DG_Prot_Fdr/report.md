# data/ieee/IEEETestCases/DG_Protection/DG_Prot_Fdr.dss

[DSS entry file](../DG_Prot_Fdr.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 43; imported buses: 11; lines: 8; loads: 0.

Import warnings: 37; errors: 0. Compared phases: 26/26.

Maximum absolute voltage error: 1.0489033365329323 pu. Summary fault bus: bg.

Time (seconds): reference 0.010, import 0.217, power flow 1.590, short circuit 0.217.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 37 import warnings; 21 unsupported/skipped findings. 12:37:45 Warning: Unsupported OpenDSS object tcc_curve.klink | 12:37:45 Warning: Unsupported OpenDSS object tcc_curve.uv1547 | 12:37:45 Warning: Unsupported OpenDSS object tcc_curve.ov1547
