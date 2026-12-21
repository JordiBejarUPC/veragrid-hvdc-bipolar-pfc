# data/ieee/IEEETestCases/ShortCircuitCases/IEEE123Master-SC.dss

[DSS entry file](../IEEE123Master-SC.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 172; imported buses: 134; lines: 127; loads: 0.

Import warnings: 78; errors: 0. Compared phases: 281/281.

Maximum absolute voltage error: 26.64399969723817 pu. Summary fault bus: 610.

Time (seconds): reference 0.036, import 0.088, power flow 3.714, short circuit 3.224.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls are disabled; imported taps remain fixed. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 78 import warnings; 16 unsupported/skipped findings. 13:31:43 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS sub | 13:31:43 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS reg1a | 13:31:43 Warning: Unsupported OpenDSS object regcontrol.creg1a
