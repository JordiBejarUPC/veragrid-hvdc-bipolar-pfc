# data/ieee/IEEETestCases/LVTestCaseNorthAmerican/Master.dss

[DSS entry file](../Master.dss) · [Run this case](run.py)

Status: **phase_fault_size_limit**

Parsed objects: 1950; imported buses: 391; lines: 1; loads: 624.

Import warnings: 2028; errors: 0. Compared phases: 1170/1170.

Maximum absolute voltage error: 1.0498 pu. Summary fault bus: s240.

Time (seconds): reference 0.379, import 0.614, power flow 0.382, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 2028 import warnings; 1860 unsupported/skipped findings. 13:31:22 Warning: Unsupported OpenDSS object cndata.1000aa | 13:31:22 Warning: Line skipped: unsupported geometry or units 1 | 13:31:22 Warning: Line skipped: unsupported geometry or units 2 Phase-domain faults skipped above 300 buses (dense fault matrix).
