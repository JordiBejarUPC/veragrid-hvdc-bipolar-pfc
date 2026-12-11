# data/ieee/IEEETestCases/LineCodes/IEEELineGeometry.dss

[DSS entry file](../IEEELineGeometry.dss) · [Run this case](run.py)

Status: **compared**

Parsed objects: 40; imported buses: 2; lines: 1; loads: 0.

Import warnings: 11; errors: 0. Compared phases: 3/3.

Maximum absolute voltage error: 1.0 pu. Summary fault bus: sourcebus.

Time (seconds): reference 0.018, import 0.034, power flow 0.073, short circuit 0.072.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 11 import warnings; 0 unsupported/skipped findings.
