# data/ieee/IEEETestCases/DG_Protection/DG_Prot_Fdr.dss

[DSS entry file](../DG_Prot_Fdr.dss) · [Run this case](run.py)

Status: **partial_import_and_faults**

Parsed objects: 43; imported buses: 11; lines: 1; loads: 0.

Import warnings: 41; errors: 0. Compared phases: 26/26.

Maximum absolute voltage error: 1.0 pu. Summary fault bus: bg.

Time (seconds): reference 0.011, import 0.023, power flow 0.078, short circuit 0.255.

[Summary](summary.csv) · [Power-flow table](power_flow.csv) · [Short-circuit table](short_circuit.csv) · [Power-flow plot](power_flow.png) · [Short-circuit plot](short_circuit.png)

Fault comparisons sample up to three common three-phase buses. VeraGrid uses its three-phase prefault solution and phase-domain faults; OpenDSS fault-study uses an admittance-load solution. Single-phase and line-line currents are maxima over phase choices. Fault resistances are 0.0001 ohm for those faults and 1e-8 ohm for the three-phase approximation.

Reference controls may change taps; native controls are not applied. OpenDSS fault study uses an admittance load solution; VeraGrid uses the three-phase power-flow solution and phase-domain faults. 41 import warnings; 36 unsupported/skipped findings. 11:35:47 Warning: Unsupported OpenDSS object linespacing.500 | 11:35:47 Warning: Unsupported OpenDSS object linespacing.510 | 11:35:47 Warning: Unsupported OpenDSS object tcc_curve.klink b2 LLLG abc: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0092 
 b2 LG a: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0093 
 b2 LG b: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0092 
 b2 LG c: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0091 
 b2 LL ab: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0092 
 b2 LL bc: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0092 
 b2 LL ca: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0092 
 bg LLLG abc: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0113 
 bg LG a: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0112 
 bg LG b: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0115 
 bg LG c: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0113 
 bg LL ab: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0113 
 bg LL bc: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0113 
 bg LL ca: 11:35:47 Information: Elapsed total (s)   
11:35:47 Information: Elapsed total (s)  0.0113 

