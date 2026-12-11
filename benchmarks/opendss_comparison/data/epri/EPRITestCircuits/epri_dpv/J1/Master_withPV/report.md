# data/epri/EPRITestCircuits/epri_dpv/J1/Master_withPV.dss

[DSS entry file](../Master_withPV.dss) · [Run this case](run.py)

Status: **phase_fault_size_limit**

Parsed objects: 4945; imported buses: 3441; lines: 2608; loads: 1385.

Import warnings: 3687; errors: 0. Compared phases: 4245/4245.

Maximum absolute voltage error: 1.0414 pu. Summary fault bus: b51854_sec2.

Time (seconds): reference 1.674, import 2.132, power flow 2.596, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 3687 import warnings; 3679 unsupported/skipped findings. 13:29:14 Warning: Unsupported property syntax linecode.1/0a Normamps=202  {202 1.25 *} (data/epri/EPRITestCircuits/epri_dpv/J1/LineCodes.dss:45) | 13:29:14 Warning: Unsupported property syntax linecode.1/0a3 Normamps=202  {202 1.25 *} (data/epri/EPRITestCircuits/epri_dpv/J1/LineCodes.dss:52) | 13:29:14 Warning: Unsupported property syntax linecode.3/0 Normamps=263  {263 1.25 *} (data/epri/EPRITestCircuits/epri_dpv/J1/LineCodes.dss:57) Phase-domain faults skipped above 300 buses (dense fault matrix).
