# data/ieee/IEEETestCases/NEVTestCase/NEVMASTER.DSS

[DSS entry file](../NEVMASTER.DSS) · [Run this case](run.py)

Status: **partial_import_and_faults**

Parsed objects: 236; imported buses: 95; lines: 5; loads: 24.

Import warnings: 254; errors: 0. Compared phases: 189/192.

Maximum absolute voltage error: 1.3726 pu. Summary fault bus: ckt4-load.

Time (seconds): reference 0.060, import 0.055, power flow 0.158, short circuit 1.761.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 254 import warnings; 241 unsupported/skipped findings. 11:36:04 Warning: Unsupported OpenDSS object spectrum.1pct3rd | 11:36:04 Warning: Unsupported OpenDSS object spectrum.2pct3rd | 11:36:04 Warning: Unsupported OpenDSS object spectrum.5pct3rd ckt3-12 LLLG abc: 11:36:05 Information: Elapsed total (s)   
11:36:05 Information: Elapsed total (s)  0.0638 
 ckt3-12 LG a: 11:36:05 Information: Elapsed total (s)   
11:36:05 Information: Elapsed total (s)  0.0638 
 ckt3-12 LG b: 11:36:05 Information: Elapsed total (s)   
11:36:05 Information: Elapsed total (s)  0.0622 
 ckt3-12 LG c: 11:36:05 Information: Elapsed total (s)   
11:36:06 Information: Elapsed total (s)  0.0623 
 ckt3-12 LL ab: 11:36:06 Information: Elapsed total (s)   
11:36:06 Information: Elapsed total (s)  0.0621 
 ckt3-12 LL bc: 11:36:06 Information: Elapsed total (s)   
11:36:06 Information: Elapsed total (s)  0.0620 
 ckt3-12 LL ca: 11:36:06 Information: Elapsed total (s)   
11:36:06 Information: Elapsed total (s)  0.0615 
 ckt4-load LLLG abc: complex division by zero ckt4-load LG a: complex division by zero ckt4-load LG b: complex division by zero ckt4-load LG c: complex division by zero ckt4-load LL ab: complex division by zero ckt4-load LL bc: complex division by zero ckt4-load LL ca: complex division by zero
