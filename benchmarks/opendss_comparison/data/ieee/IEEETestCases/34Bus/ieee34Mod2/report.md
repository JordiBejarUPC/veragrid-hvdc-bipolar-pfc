# data/ieee/IEEETestCases/34Bus/ieee34Mod2.dss

[DSS entry file](../ieee34Mod2.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 135; imported buses: 57; lines: 52; loads: 38.

Import warnings: 95; errors: 0. Compared phases: 138/138.

Maximum absolute voltage error: 0.008117935281011346 pu. Summary fault bus: 890.

Time (seconds): reference 0.032, import 0.181, power flow 3.308, short circuit 1.076.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 95 import warnings; 79 unsupported/skipped findings. 13:30:02 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS subxf | 13:30:03 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS xfm1 | 13:30:03 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS reg1a
