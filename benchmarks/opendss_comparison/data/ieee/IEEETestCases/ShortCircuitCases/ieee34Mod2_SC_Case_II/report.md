# data/ieee/IEEETestCases/ShortCircuitCases/ieee34Mod2_SC_Case_II.dss

[DSS entry file](../ieee34Mod2_SC_Case_II.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 83; imported buses: 55; lines: 52; loads: 0.

Import warnings: 20; errors: 0. Compared phases: 132/132.

Maximum absolute voltage error: 7.525347694326001e-05 pu. Summary fault bus: 890.

Time (seconds): reference 0.022, import 0.048, power flow 1.871, short circuit 0.546.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls are disabled; imported taps remain fixed. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 20 import warnings; 2 unsupported/skipped findings. 11:36:14 Warning: Transformer subxf: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:36:14 Warning: Transformer xfm1: phase shift, grounding details and regulator controls may differ from OpenDSS
