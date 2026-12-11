# data/ieee/IEEETestCases/4Bus-YY-Bal/4Bus-YY-Bal.DSS

[DSS entry file](../4Bus-YY-Bal.DSS) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 8; imported buses: 5; lines: 3; loads: 1.

Import warnings: 7; errors: 0. Compared phases: 12/12.

Maximum absolute voltage error: 0.00010208413932777383 pu. Summary fault bus: n4.

Time (seconds): reference 0.009, import 0.024, power flow 1.754, short circuit 0.180.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 7 import warnings; 3 unsupported/skipped findings. 11:36:33 Warning: Transformer t1: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:36:33 Warning: Load load1: OpenDSS voltage-limit fallback is not modeled | 11:36:33 Warning: Load load1: properties not mapped ['vminpu']
