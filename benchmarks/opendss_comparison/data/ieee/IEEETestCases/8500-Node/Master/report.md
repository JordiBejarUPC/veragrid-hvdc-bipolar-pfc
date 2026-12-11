# data/ieee/IEEETestCases/8500-Node/Master.dss

[DSS entry file](../Master.dss) · [Run this case](run.py)

Status: **phase_fault_size_limit**

Parsed objects: 6183; imported buses: 4877; lines: 2484; loads: 1177.

Import warnings: 6564; errors: 0. Compared phases: 8531/8531.

Maximum absolute voltage error: 1.0489 pu. Summary fault bus: regxfmr_hvmv_sub_lsb.

Time (seconds): reference 7.011, import 2.627, power flow 4.367, short circuit 0.000.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 6564 import warnings; 3577 unsupported/skipped findings. 13:30:53 Warning: Unsupported property syntax linecode.750_triplex NormAmps=580 {580 1.25 *} (data/ieee/IEEETestCases/8500-Node/Triplex_Linecodes.dss:9) | 13:30:53 Warning: Unsupported property syntax linecode.4/0triplex Normamps=156  {156 1.25 *} (data/ieee/IEEETestCases/8500-Node/Triplex_Linecodes.dss:16) | 13:30:56 Warning: Unsupported OpenDSS object reactor.hvmv_sub_hsb Phase-domain faults skipped above 300 buses (dense fault matrix).
