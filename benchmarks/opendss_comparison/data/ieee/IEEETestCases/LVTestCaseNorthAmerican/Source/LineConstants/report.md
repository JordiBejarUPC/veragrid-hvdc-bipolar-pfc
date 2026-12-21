# data/ieee/IEEETestCases/LVTestCaseNorthAmerican/Source/LineConstants.dss

[DSS entry file](../LineConstants.dss) · [Run this case](run.py)

Status: **partial_import**

Parsed objects: 10; imported buses: 2; lines: 1; loads: 0.

Import warnings: 7; errors: 0. Compared phases: 3/3.

Maximum absolute voltage error: 1.05 pu. Summary fault bus: p1.

Time (seconds): reference 0.024, import 0.040, power flow 0.145, short circuit 0.146.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 7 import warnings; 1 unsupported/skipped findings. 13:31:35 Warning: Unsupported OpenDSS object cndata.1000aa
