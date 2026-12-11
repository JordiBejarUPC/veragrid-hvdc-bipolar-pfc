# data/ieee/IEEETestCases/123Bus/IEEE123Switches.dss

[DSS entry file](../IEEE123Switches.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 266; imported buses: 131; lines: 119; loads: 91.

Import warnings: 162; errors: 0. Compared phases: 274/274.

Maximum absolute voltage error: 0.016660575032230396 pu. Summary fault bus: 610.

Time (seconds): reference 0.030, import 0.104, power flow 1.703, short circuit 1.413.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 162 import warnings; 93 unsupported/skipped findings. 11:34:54 Warning: Transformer reg1a: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:34:54 Warning: Unsupported OpenDSS object regcontrol.creg1a | 11:34:54 Warning: Transformer xfm1: phase shift, grounding details and regulator controls may differ from OpenDSS
