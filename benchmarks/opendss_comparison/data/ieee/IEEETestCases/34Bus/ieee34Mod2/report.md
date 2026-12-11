# data/ieee/IEEETestCases/34Bus/ieee34Mod2.dss

[DSS entry file](../ieee34Mod2.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 135; imported buses: 57; lines: 52; loads: 38.

Import warnings: 97; errors: 0. Compared phases: 138/138.

Maximum absolute voltage error: 0.008117935281011346 pu. Summary fault bus: 890.

Time (seconds): reference 0.018, import 0.062, power flow 1.623, short circuit 0.765.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 97 import warnings; 81 unsupported/skipped findings. 11:35:02 Warning: Transformer subxf: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:35:02 Warning: Transformer xfm1: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:35:02 Warning: Capacitor c844: switching controls are not preserved
