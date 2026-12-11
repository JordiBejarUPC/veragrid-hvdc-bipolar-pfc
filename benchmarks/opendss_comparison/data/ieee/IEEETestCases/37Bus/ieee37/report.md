# data/ieee/IEEETestCases/37Bus/ieee37.dss

[DSS entry file](../ieee37.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 102; imported buses: 40; lines: 37; loads: 30.

Import warnings: 32; errors: 0. Compared phases: 117/117.

Maximum absolute voltage error: 0.08894459277340094 pu. Summary fault bus: 799r.

Time (seconds): reference 0.015, import 0.047, power flow 1.649, short circuit 0.549.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 32 import warnings; 29 unsupported/skipped findings. 11:35:05 Warning: Transformer subxf: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:35:05 Warning: Transformer xfm1: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:35:05 Warning: Transformer reg1a: phase shift, grounding details and regulator controls may differ from OpenDSS
