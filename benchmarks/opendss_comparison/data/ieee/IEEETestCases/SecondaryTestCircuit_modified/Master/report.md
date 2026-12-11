# data/ieee/IEEETestCases/SecondaryTestCircuit_modified/Master.DSS

[DSS entry file](../Master.DSS) · [Run this case](run.py)

Status: **power_flow_not_converged**

Parsed objects: 179; imported buses: 89; lines: 75; loads: 46.

Import warnings: 212; errors: 0. Compared phases: 0/118.

Maximum absolute voltage error: None pu. Summary fault bus: unavailable.

Time (seconds): reference 1.179, import 0.070, power flow 2.009, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.


