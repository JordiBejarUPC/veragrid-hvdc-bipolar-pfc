# data/epri/EPRITestCircuits/ckt7/Substation_ckt7.dss

[DSS entry file](../Substation_ckt7.dss) · [Run this case](run.py)

Status: **partial_import_and_faults**

Parsed objects: 46; imported buses: 6; lines: 1; loads: 39.

Import warnings: 84; errors: 0. Compared phases: 15/15.

Maximum absolute voltage error: 1.0496713282259593 pu. Summary fault bus: 318414.

Time (seconds): reference 0.009, import 0.030, power flow 1.551, short circuit 0.242.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 84 import warnings; 84 unsupported/skipped findings. 11:34:26 Warning: Transformer sub1: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:34:26 Warning: Transformer sub2: phase shift, grounding details and regulator controls may differ from OpenDSS | 11:34:26 Warning: Transformer sub3: phase shift, grounding details and regulator controls may differ from OpenDSS 318405 LLLG abc: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0092 
 318405 LG a: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0091 
 318405 LG b: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0091 
 318405 LG c: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0092 
 318405 LL ab: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0092 
 318405 LL bc: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0091 
 318405 LL ca: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0092 
 318414 LLLG abc: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0092 
 318414 LG a: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0091 
 318414 LG b: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0091 
 318414 LG c: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0091 
 318414 LL ab: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0091 
 318414 LL bc: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0091 
 318414 LL ca: 11:34:28 Information: Elapsed total (s)   
11:34:28 Information: Elapsed total (s)  0.0091 

