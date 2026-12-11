# data/ieee/IEEETestCases/34Bus/ieee34Mod1.dss

[DSS entry file](../ieee34Mod1.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 146; imported buses: 38; lines: 33; loads: 68.

Import warnings: 143; errors: 0. Compared phases: 95/95.

Maximum absolute voltage error: 0.00906646452175186 pu. Summary fault bus: 890.

Time (seconds): reference 0.016, import 0.057, power flow 1.565, short circuit 0.625.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 143 import warnings; 134 unsupported/skipped findings. 11:34:59 Warning: Transformer subxf: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:34:59 Warning: Transformer xfm1: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:34:59 Warning: Capacitor c844: switching controls are not preserved
