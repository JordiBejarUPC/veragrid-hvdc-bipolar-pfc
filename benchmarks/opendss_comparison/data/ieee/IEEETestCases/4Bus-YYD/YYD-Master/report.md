# data/ieee/IEEETestCases/4Bus-YYD/YYD-Master.DSS

[DSS entry file](../YYD-Master.DSS) · [Run this case](run.py)

Status: **exception**

Parsed objects: 18; imported buses: 7; lines: 1; loads: 4.

Import warnings: 31; errors: 0. Compared phases: 18/18.

Maximum absolute voltage error: 1.24 pu. Summary fault bus: b6.

Time (seconds): reference 0.028, import 0.025, power flow 0.084, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

ZeroDivisionError: division by zero
