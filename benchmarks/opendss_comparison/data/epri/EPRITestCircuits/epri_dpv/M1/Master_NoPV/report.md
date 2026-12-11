# data/epri/EPRITestCircuits/epri_dpv/M1/Master_NoPV.dss

[DSS entry file](../Master_NoPV.dss) · [Run this case](run.py)

Status: **phase_fault_size_limit**

Parsed objects: 4165; imported buses: 2612; lines: 2393; loads: 1470.

Import warnings: 5183; errors: 0. Compared phases: 3153/3153.

Maximum absolute voltage error: 1.0127 pu. Summary fault bus: 0x008d3070_s.

Time (seconds): reference 0.834, import 1.939, power flow 0.837, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 5183 import warnings; 3145 unsupported/skipped findings. 13:29:43 Warning: Unsupported property syntax linecode.6 Normamps=65  {65 1.25 *} (data/epri/EPRITestCircuits/epri_dpv/M1/LineCodes.dss:4) | 13:29:43 Warning: Unsupported property syntax linecode.4 Normamps=90  {90 1.25 *} (data/epri/EPRITestCircuits/epri_dpv/M1/LineCodes.dss:10) | 13:29:43 Warning: Unsupported property syntax linecode.2 Normamps=156  {156 1.25 *} (data/epri/EPRITestCircuits/epri_dpv/M1/LineCodes.dss:16) Phase-domain faults skipped above 300 buses (dense fault matrix).
