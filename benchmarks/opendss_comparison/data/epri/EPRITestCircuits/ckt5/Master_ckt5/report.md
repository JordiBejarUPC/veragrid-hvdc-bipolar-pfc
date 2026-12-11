# data/epri/EPRITestCircuits/ckt5/Master_ckt5.dss

[DSS entry file](../Master_ckt5.dss) · [Run this case](run.py)

Status: **phase_fault_size_limit**

Parsed objects: 4460; imported buses: 3011; lines: 1479; loads: 1379.

Import warnings: 5744; errors: 0. Compared phases: 3437/3437.

Maximum absolute voltage error: 1.0465 pu. Summary fault bus: x_1011952_1.

Time (seconds): reference 6.241, import 2.825, power flow 1.876, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 5744 import warnings; 4247 unsupported/skipped findings. 13:28:42 Warning: Unsupported property syntax wiredata.al_556_19str Rac=0.116196  Runits=km  GMRac=0.822957  GMRUnits=cm  Radius=1.087115  Radunits=cm normamps=619 743 (data/epri/EPRITestCircuits/ckt5/WireData_ckt5.dss:3) | 13:28:42 Warning: Unsupported property syntax wiredata.al_336_19str Rac=0.190761  Runits=km  GMRac=0.64008  GMRUnits=cm  Radius=0.84582  Radunits=cm normamps=453 544 (data/epri/EPRITestCircuits/ckt5/WireData_ckt5.dss:4) | 13:28:42 Warning: Unsupported property syntax wiredata.none Rac=1e-9  Runits=km  GMRac=1e-9  GMRUnits=cm  Radius=1e-9  Radunits=cm normamps=0 0 (data/epri/EPRITestCircuits/ckt5/WireData_ckt5.dss:5) Phase-domain faults skipped above 300 buses (dense fault matrix).
