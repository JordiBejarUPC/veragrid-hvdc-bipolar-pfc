# data/ieee/IEEETestCases/ShortCircuitCases/ieee37_SC_Currents.dss

[DSS entry file](../ieee37_SC_Currents.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 67; imported buses: 39; lines: 36; loads: 0.

Import warnings: 6; errors: 0. Compared phases: 114/114.

Maximum absolute voltage error: 4.9728529837755886e-05 pu. Summary fault bus: 729.

Time (seconds): reference 0.021, import 0.045, power flow 2.034, short circuit 0.480.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls are disabled; imported taps remain fixed. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 6 import warnings; 2 unsupported/skipped findings. 13:31:54 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS subxf | 13:31:54 Warning: Transformer phase shift, grounding details and regulator controls may differ from OpenDSS xfm1
