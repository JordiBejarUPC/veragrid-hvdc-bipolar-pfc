# data/epri/EPRITestCircuits/ckt7/Master_ckt7.dss

[DSS entry file](../Master_ckt7.dss) · [Run this case](run.py)

Status: **phase_fault_size_limit**

Parsed objects: 2449; imported buses: 1256; lines: 868; loads: 906.

Import warnings: 3023; errors: 0. Compared phases: 2452/2452.

Maximum absolute voltage error: 0.96714 pu. Summary fault bus: x_1000256.

Time (seconds): reference 11.229, import 1.561, power flow 1.980, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 3023 import warnings; 2473 unsupported/skipped findings. 12:26:13 Warning: Unsupported property syntax linecode.217 nphase=3 r1=6.988163E-04 x1=1.870072E-04 r0=1.525585E-03 x0=4.363501E-04 c1=0 c0=0 NormAmps = 213  234 units=m baseFreq=60 (data/epri/EPRITestCircuits/ckt7/LineCodes_ckt7.dss:1) | 12:26:13 Warning: Unsupported property syntax linecode.188 nphase=1 r1=6.489452E-04 x1=5.068879E-04 r0=1.109578E-03 x0=1.646975E-03 c1=0 c0=0 NormAmps = 214  235 units=m baseFreq=60 (data/epri/EPRITestCircuits/ckt7/LineCodes_ckt7.dss:2) | 12:26:13 Warning: Unsupported property syntax linecode.192 nphase=3 r1=6.489452E-04 x1=5.068879E-04 r0=1.109578E-03 x0=1.646975E-03 c1=0 c0=0 NormAmps = 214  235 units=m baseFreq=60 (data/epri/EPRITestCircuits/ckt7/LineCodes_ckt7.dss:3) Phase-domain faults skipped above 300 buses (dense fault matrix).
