# data/ieee/IEEETestCases/LVTestCaseNorthAmerican/SecPar.dss

[DSS entry file](../SecPar.dss) · [Run this case](run.py)

Status: **power_flow_not_converged**

Parsed objects: 1091; imported buses: 391; lines: 311; loads: 624.

Import warnings: 857; errors: 0. Compared phases: 0/1170.

Maximum absolute voltage error: None pu. Summary fault bus: unavailable.

Time (seconds): reference 0.318, import 0.668, power flow 10.527, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.


