# data/ieee/IEEETestCases/123Bus/IEEE123Master.dss

[DSS entry file](../IEEE123Master.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 266; imported buses: 133; lines: 127; loads: 91.

Import warnings: 152; errors: 0. Compared phases: 278/278.

Maximum absolute voltage error: 0.0020440715542212606 pu. Summary fault bus: 610.

Time (seconds): reference 0.028, import 0.102, power flow 1.731, short circuit 1.690.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 152 import warnings; 93 unsupported/skipped findings. 11:34:50 Warning: Transformer reg1a: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:34:50 Warning: Unsupported OpenDSS object regcontrol.creg1a | 11:34:50 Warning: Transformer xfm1: phase shift, grounding details and regulator controls may differ from OpenDSS
