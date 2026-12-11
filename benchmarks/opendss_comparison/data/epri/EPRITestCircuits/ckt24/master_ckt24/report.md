# data/epri/EPRITestCircuits/ckt24/master_ckt24.dss

[DSS entry file](../master_ckt24.dss) · [Run this case](run.py)

Status: **phase_fault_size_limit**

Parsed objects: 10050; imported buses: 6059; lines: 1862; loads: 3891.

Import warnings: 12816; errors: 0. Compared phases: 7522/7522.

Maximum absolute voltage error: 1.0256 pu. Summary fault bus: feeders.

Time (seconds): reference 3.501, import 3.141, power flow 11.007, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 12816 import warnings; 12011 unsupported/skipped findings. 11:34:02 Warning: Unsupported property syntax at data/epri/EPRITestCircuits/ckt24/TriplexLineCodes_ckt24.dss:1: nphases=1 r1=0.5333 x1=0.1399 r0=0.5333 x0=0.1399 units=mi normamps=299 {299 1.25 *} | 11:34:02 Warning: Unsupported property syntax at data/epri/EPRITestCircuits/ckt24/TriplexLineCodes_ckt24.dss:8: Normamps=202  {202 1.25 *} | 11:34:02 Warning: Unsupported property syntax at data/epri/EPRITestCircuits/ckt24/TriplexLineCodes_ckt24.dss:15: Normamps=202  {202 1.25 *} Phase-domain faults skipped above 300 buses (dense fault matrix).
