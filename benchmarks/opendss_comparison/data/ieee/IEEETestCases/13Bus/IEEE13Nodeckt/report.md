# data/ieee/IEEETestCases/13Bus/IEEE13Nodeckt.dss

[DSS entry file](../IEEE13Nodeckt.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 74; imported buses: 17; lines: 12; loads: 15.

Import warnings: 30; errors: 0. Compared phases: 41/41.

Maximum absolute voltage error: 0.06441100210687545 pu. Summary fault bus: 680.

Time (seconds): reference 0.013, import 0.036, power flow 1.662, short circuit 0.334.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 30 import warnings; 21 unsupported/skipped findings. 13:29:55 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS sub | 13:29:55 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS reg1 | 13:29:55 Warning: Unsupported OpenDSS object regcontrol.reg1
