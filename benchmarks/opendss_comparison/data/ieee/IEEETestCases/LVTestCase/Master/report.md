# data/ieee/IEEETestCases/LVTestCase/Master.dss

[DSS entry file](../Master.dss) · [Run this case](run.py)

Status: **phase_fault_size_limit**

Parsed objects: 1030; imported buses: 908; lines: 906; loads: 55.

Import warnings: 177; errors: 0. Compared phases: 2721/2721.

Maximum absolute voltage error: 0.04967463099153924 pu. Summary fault bus: 906.

Time (seconds): reference 0.733, import 0.600, power flow 4.755, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 177 import warnings; 172 unsupported/skipped findings. 11:35:48 Warning: Unsupported property syntax at data/ieee/IEEETestCases/LVTestCase/Monitors.txt:1116: Line.LINE558 2 Mode=0 | 11:35:48 Warning: Unsupported property syntax at data/ieee/IEEETestCases/LVTestCase/Monitors.txt:1650: Line.LINE825 2 Mode=0 | 11:35:48 Warning: Unsupported property syntax at data/ieee/IEEETestCases/LVTestCase/Master.dss:16: LINE.LINE1 1 Phase-domain faults skipped above 300 buses (dense fault matrix).
