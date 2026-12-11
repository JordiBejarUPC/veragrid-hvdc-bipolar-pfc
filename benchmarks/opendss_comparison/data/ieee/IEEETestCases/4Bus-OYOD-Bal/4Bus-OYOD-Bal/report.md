# data/ieee/IEEETestCases/4Bus-OYOD-Bal/4Bus-OYOD-Bal.DSS

[DSS entry file](../4Bus-OYOD-Bal.DSS) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 10; imported buses: 5; lines: 3; loads: 1.

Import warnings: 13; errors: 0. Compared phases: 12/12.

Maximum absolute voltage error: 0.6960106709259944 pu. Summary fault bus: n4.

Time (seconds): reference 0.011, import 0.023, power flow 1.545, short circuit 0.190.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 13 import warnings; 5 unsupported/skipped findings. 11:35:14 Warning: Transformer t1: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:35:14 Warning: Transformer t2: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:35:14 Warning: Load load1: OpenDSS voltage-limit fallback is not modeled
