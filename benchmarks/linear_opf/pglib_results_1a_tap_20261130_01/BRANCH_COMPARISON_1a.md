# Branch loading and angle-difference comparison

Scope: 114 base/API AC grids with fewer than 10,000 buses; SAD and AC/DC grids excluded. Saved results only; no simulations were run for this report. MATPOWER uses MIPS step control with 500 maximum iterations. Failed or non-finite results are excluded independently for each tool pair.

Loading is 100 × max(|P_from|, |P_to|) / source RATE_A. Loading differences are percentage points (pp), not relative percentages. Unrated branches are excluded from loading statistics. Branch angle is theta_from minus theta_to in degrees; comparisons use the saved angles directly, without wrapping differences modulo 360 degrees. Parallel branches retain separate canonical rows.

Each grid's statistics are the maximum, 99th percentile, 90th percentile and mean absolute difference across corresponding components. Percentiles use linear interpolation. The overview below takes the median of each per-grid statistic, giving every grid equal weight; its final column is the largest individual difference across all grids.

## Overview

| First | Second | Quantity | Units | Grids | Median largest | Median P99 | Median P90 | Median average | Largest overall |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| matpower | pypsa | branch_angle_difference | degrees | 97 | 0.31249776 | 0.023008301 | 0.00058906337 | 0.0013826218 | 33.159044 |
| matpower | pypsa | branch_loading | percentage_points | 97 | 1.0264699e-08 | 1.6027543e-09 | 2.785896e-10 | 1.6313694e-10 | 79.679517 |
| matpower | veragrid | branch_angle_difference | degrees | 99 | 1.5433801e-09 | 2.1946014e-10 | 4.0122683e-11 | 3.34701e-11 | 22.328093 |
| matpower | veragrid | branch_loading | percentage_points | 99 | 2.1852202e-08 | 3.1807611e-09 | 5.0906721e-10 | 4.6682088e-10 | 76.828621 |
| veragrid | pypsa | branch_angle_difference | degrees | 109 | 0.31249776 | 0.024210063 | 0.0021484093 | 0.0015854132 | 33.162327 |
| veragrid | pypsa | branch_loading | percentage_points | 109 | 3.2930796e-09 | 2.5544574e-10 | 3.8089354e-11 | 2.077761e-11 | 100 |

## Largest individual component discrepancies

The ten largest discrepancies for each quantity and tool pair are listed below. Names and bus numbers use the canonical imported model. Source branch ratings and angle limits are included in [the outlier CSV](branch_difference_outliers_1a.csv). A difference between tools is not itself a source-limit violation.

| Case | Component | Location | First | Second | Quantity | First value | Second value | Absolute difference | Units |
|---|---|---|---|---|---|---:|---:|---:|---|
| pglib_opf_case1803_snem | branch_2165 | 1361 to 1356 | veragrid | pypsa | branch_loading | 6.1679057e-14 | 100 | 100 | pp |
| pglib_opf_case2383wp_k__api | branch_423 | 351 to 198 | veragrid | pypsa | branch_loading | 3.6921676 | 100 | 96.307832 | pp |
| pglib_opf_case200_activ__api | branch_140 | 94 to 93 | veragrid | pypsa | branch_loading | 4.3478261 | 100 | 95.652174 | pp |
| pglib_opf_case200_activ__api | branch_106 | 70 to 66 | veragrid | pypsa | branch_loading | 5.9432624 | 100 | 94.056738 | pp |
| pglib_opf_case200_activ__api | branch_109 | 73 to 66 | veragrid | pypsa | branch_loading | 6.4461538 | 100 | 93.553846 | pp |
| pglib_opf_case60_c | branch_65 | 26 to 46 | veragrid | pypsa | branch_loading | 90 | 1 | 89 | pp |
| pglib_opf_case60_c | branch_57 | 2 to 38 | veragrid | pypsa | branch_loading | 1.25 | 90 | 88.75 | pp |
| pglib_opf_case200_activ__api | branch_185 | 125 to 123 | veragrid | pypsa | branch_loading | 100 | 11.476471 | 88.523529 | pp |
| pglib_opf_case1803_snem | branch_1083 | 1424 to 1435 | matpower | pypsa | branch_loading | 20.320483 | 100 | 79.679517 | pp |
| pglib_opf_case1803_snem | branch_1082 | 1424 to 1431 | matpower | pypsa | branch_loading | 20.25596 | 99.935477 | 79.679517 | pp |
| pglib_opf_case2383wp_k__api | branch_644 | 361 to 328 | veragrid | pypsa | branch_loading | 22.4 | 100 | 77.6 | pp |
| pglib_opf_case2383wp_k__api | branch_645 | 375 to 329 | veragrid | pypsa | branch_loading | 22.4 | 100 | 77.6 | pp |
| pglib_opf_case2383wp_k__api | branch_423 | 351 to 198 | matpower | veragrid | branch_loading | 80.520789 | 3.6921676 | 76.828621 | pp |
| pglib_opf_case2383wp_k__api | branch_2489 | 1995 to 1921 | matpower | pypsa | branch_loading | 6.6157947 | 82.279859 | 75.664065 | pp |
| pglib_opf_case60_c | branch_2 | 2 to 24 | matpower | veragrid | branch_loading | 25.634071 | 95.932426 | 70.298355 | pp |
| pglib_opf_case60_c | branch_3 | 2 to 24 | matpower | veragrid | branch_loading | 25.634071 | 95.932426 | 70.298355 | pp |
| pglib_opf_case60_c | branch_65 | 26 to 46 | matpower | pypsa | branch_loading | 70.984695 | 1 | 69.984695 | pp |
| pglib_opf_case3375wp_k__api | branch_273 | 236 to 244 | matpower | veragrid | branch_loading | 0.99371878 | 70 | 69.006281 | pp |
| pglib_opf_case3375wp_k__api | branch_273 | 236 to 244 | matpower | pypsa | branch_loading | 0.99371878 | 70 | 69.006281 | pp |
| pglib_opf_case2383wp_k__api | branch_651 | 347 to 336 | matpower | pypsa | branch_loading | 95.124388 | 26.199162 | 68.925226 | pp |
| pglib_opf_case2383wp_k__api | branch_763 | 515 to 464 | matpower | pypsa | branch_loading | 34.450786 | 100 | 65.549214 | pp |
| pglib_opf_case2383wp_k__api | branch_136 | 181 to 55 | matpower | pypsa | branch_loading | 87.476087 | 22.081218 | 65.394869 | pp |
| pglib_opf_case2383wp_k__api | branch_1465 | 994 to 1289 | matpower | veragrid | branch_loading | 21.45867 | 83.292319 | 61.833649 | pp |
| pglib_opf_case60_c | branch_66 | 23 to 47 | matpower | veragrid | branch_loading | 61.892848 | 1.25 | 60.642848 | pp |
| pglib_opf_case4837_goc__api | branch_2528 | 2410 to 4463 | matpower | pypsa | branch_loading | 0.64672565 | 59.837058 | 59.190332 | pp |
| pglib_opf_case4837_goc__api | branch_2528 | 2410 to 4463 | matpower | veragrid | branch_loading | 0.64672565 | 59.837058 | 59.190332 | pp |
| pglib_opf_case2383wp_k__api | branch_2 | 17 to 2 | matpower | veragrid | branch_loading | 10.965073 | 69.066257 | 58.101184 | pp |
| pglib_opf_case2383wp_k__api | branch_3 | 354 to 2 | matpower | veragrid | branch_loading | 10.965073 | 69.066257 | 58.101184 | pp |
| pglib_opf_case2383wp_k__api | branch_2685 | 2282 to 2166 | matpower | pypsa | branch_loading | 32.818127 | 90.698884 | 57.880757 | pp |
| pglib_opf_case60_c | branch_57 | 2 to 38 | matpower | veragrid | branch_loading | 58.599253 | 1.25 | 57.349253 | pp |
| pglib_opf_case8387_pegase__api | branch_13802 | 679 to 3936 | veragrid | pypsa | branch_angle_difference | -24.737406 | 8.4249213 | 33.162327 | degrees |
| pglib_opf_case8387_pegase | branch_13802 | 679 to 3936 | veragrid | pypsa | branch_angle_difference | -28.920964 | 4.2384454 | 33.159409 | degrees |
| pglib_opf_case8387_pegase | branch_13802 | 679 to 3936 | matpower | pypsa | branch_angle_difference | -28.920599 | 4.2384454 | 33.159044 | degrees |
| pglib_opf_case2742_goc__api | branch_3149 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3151 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3150 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3151 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3150 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3149 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3151 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3150 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3149 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3150 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3149 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3151 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case4837_goc__api | branch_4392 | 4383 to 3066 | matpower | pypsa | branch_angle_difference | -30 | -52.386545 | 22.386545 | degrees |
| pglib_opf_case4837_goc__api | branch_4392 | 4383 to 3066 | matpower | veragrid | branch_angle_difference | -30 | -52.328093 | 22.328093 | degrees |
| pglib_opf_case6468_rte__api | branch_8759 | 6028 to 6225 | matpower | pypsa | branch_angle_difference | -21.36585 | 0.67498369 | 22.040834 | degrees |
| pglib_opf_case6468_rte | branch_8759 | 6028 to 6225 | matpower | pypsa | branch_angle_difference | -21.203962 | 0.83687158 | 22.040834 | degrees |
| pglib_opf_case6468_rte__api | branch_8759 | 6028 to 6225 | veragrid | pypsa | branch_angle_difference | -21.36585 | 0.67498369 | 22.040834 | degrees |
| pglib_opf_case6468_rte | branch_8759 | 6028 to 6225 | veragrid | pypsa | branch_angle_difference | -21.203962 | 0.83687158 | 22.040834 | degrees |
| pglib_opf_case4837_goc__api | branch_4444 | 4443 to 4517 | matpower | veragrid | branch_angle_difference | 12.598447 | 0.019080993 | 12.579366 | degrees |
| pglib_opf_case8387_pegase | branch_14212 | 5545 to 2069 | matpower | veragrid | branch_angle_difference | -30 | -41.100789 | 11.100789 | degrees |
| pglib_opf_case1803_snem | branch_1056 | 1397 to 1372 | matpower | veragrid | branch_angle_difference | 13.40465 | 23.967976 | 10.563326 | degrees |
| pglib_opf_case1803_snem | branch_1057 | 1398 to 1372 | matpower | veragrid | branch_angle_difference | 12.915818 | 23.093928 | 10.178109 | degrees |
| pglib_opf_case197_snem__api | branch_196 | 87 to 27 | matpower | veragrid | branch_angle_difference | -3.938727 | -13.788494 | 9.8497675 | degrees |
| pglib_opf_case1803_snem | branch_2165 | 1361 to 1356 | matpower | veragrid | branch_angle_difference | 9.2928605 | -9.541664e-15 | 9.2928605 | degrees |
| pglib_opf_case1803_snem | branch_1285 | 1398 to 1405 | matpower | veragrid | branch_angle_difference | -11.182522 | -19.994735 | 8.8122128 | degrees |
| pglib_opf_case1803_snem | branch_1111 | 1454 to 1455 | matpower | veragrid | branch_angle_difference | 7.3993705 | 16.145671 | 8.7463002 | degrees |
| pglib_opf_case1803_snem | branch_1256 | 1563 to 1307 | matpower | veragrid | branch_angle_difference | -8.4893001 | -17.026988 | 8.5376879 | degrees |

## Source-limit audit

Only accepted finite optimal results are audited. Angle violations use source ANGMIN/ANGMAX; overloads use source RATE_A. Numerical flag thresholds are 0.0001 degrees and 0.0001 percentage points.

| Tool | Accepted grids | Grids with overload | Grids with angle violations | Largest angle violation (degrees) |
|---|---:|---:|---:|---:|
| matpower | 99 | 0 | 0 | 0 |
| pypsa | 109 | 0 | 5 | 22.386545 |
| veragrid | 114 | 0 | 6 | 22.328093 |

Interpretation: the model adapters do not impose source branch angle limits equivalently across the tools. Transformer/phase-shift modeling, result mapping, and alternative optimal dispatches also require investigation before attributing an outlier to a solver. VeraGrid permits penalized thermal violations. Agreement in loading does not imply agreement in reported angle differences. This report identifies discrepancies; it does not establish their causes.

## Per-grid statistics

All three tool pairs are included, even when the third tool failed. Blank statistics mean no accepted comparison. Counts show compared / total components; excluded unrated branches reduce loading coverage.

[Download all component statistics](branch_difference_statistics_1a.csv). Raw per-grid arrays and inputs are retained; detailed aligned CSVs are regenerated on demand.

| Case | First | Second | Quantity | Units | Compared/total | Largest | P99 | P90 | Average |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| pglib_opf_case118_ieee | matpower | veragrid | branch_angle_difference | degrees | 186/186 | 3.4395775e-10 | 3.438849e-10 | 1.4322588e-10 | 5.4145412e-11 |
| pglib_opf_case118_ieee | matpower | veragrid | branch_loading | percentage_points | 186/186 | 4.7198374e-09 | 2.481432e-09 | 1.2067431e-09 | 5.1131264e-10 |
| pglib_opf_case118_ieee | matpower | pypsa | branch_angle_difference | degrees | 186/186 | 3.4396486e-10 | 3.4393466e-10 | 1.4324897e-10 | 5.415146e-11 |
| pglib_opf_case118_ieee | matpower | pypsa | branch_loading | percentage_points | 186/186 | 4.7193613e-09 | 2.4810427e-09 | 1.20653e-09 | 5.1126986e-10 |
| pglib_opf_case118_ieee | veragrid | pypsa | branch_angle_difference | degrees | 186/186 | 1.9895197e-13 | 1.3288959e-13 | 6.5281114e-14 | 2.9708846e-14 |
| pglib_opf_case118_ieee | veragrid | pypsa | branch_loading | percentage_points | 186/186 | 6.6080474e-13 | 5.5742078e-13 | 2.8776981e-13 | 1.2016162e-13 |
| pglib_opf_case118_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 186/186 | 6.2190253e-11 | 4.6150372e-11 | 1.7307461e-11 | 6.3261956e-12 |
| pglib_opf_case118_ieee__api | matpower | veragrid | branch_loading | percentage_points | 186/186 | 5.2388316e-10 | 4.6556638e-10 | 1.5801938e-10 | 6.3103859e-11 |
| pglib_opf_case118_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 186/186 | 6.2174266e-11 | 4.6023985e-11 | 1.7322588e-11 | 6.3068614e-12 |
| pglib_opf_case118_ieee__api | matpower | pypsa | branch_loading | percentage_points | 186/186 | 5.2438054e-10 | 4.5702637e-10 | 1.5609114e-10 | 6.2776738e-11 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 186/186 | 6.297185e-13 | 5.6932237e-13 | 1.8285373e-13 | 7.2172424e-14 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 186/186 | 1.0047074e-11 | 4.1438852e-12 | 1.8223201e-12 | 6.4769128e-13 |
| pglib_opf_case1354_pegase | matpower | veragrid | branch_angle_difference | degrees | 1991/1991 | 1.1871659e-10 | 2.3063201e-11 | 4.5137227e-12 | 1.8599725e-12 |
| pglib_opf_case1354_pegase | matpower | veragrid | branch_loading | percentage_points | 1991/1991 | 2.965062e-09 | 3.58507e-10 | 5.5017324e-11 | 3.1289604e-11 |
| pglib_opf_case1354_pegase | matpower | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906332 | 0.00055799217 |
| pglib_opf_case1354_pegase | matpower | pypsa | branch_loading | percentage_points | 1991/1991 | 2.965062e-09 | 3.5931702e-10 | 5.5152327e-11 | 3.1251702e-11 |
| pglib_opf_case1354_pegase | veragrid | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906334 | 0.00055799217 |
| pglib_opf_case1354_pegase | veragrid | pypsa | branch_loading | percentage_points | 1991/1991 | 5.5926819e-11 | 1.4529711e-11 | 2.6911806e-12 | 1.1233026e-12 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 1991/1991 | 6.0684407e-09 | 1.5994437e-10 | 2.5455194e-11 | 1.3813898e-11 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | branch_loading | percentage_points | 1991/1991 | 8.9787543e-08 | 2.8416365e-09 | 3.1562308e-10 | 2.5013075e-10 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906337 | 0.00055799217 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | branch_loading | percentage_points | 1991/1991 | 8.978753e-08 | 2.842016e-09 | 3.1586467e-10 | 2.5010516e-10 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906334 | 0.00055799217 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 1991/1991 | 1.0802026e-11 | 3.126388e-12 | 7.8159701e-13 | 3.0400829e-13 |
| pglib_opf_case14_ieee | matpower | veragrid | branch_angle_difference | degrees | 20/20 | 1.6603607e-11 | 1.5746675e-11 | 5.2676974e-12 | 2.1521493e-12 |
| pglib_opf_case14_ieee | matpower | veragrid | branch_loading | percentage_points | 20/20 | 1.0376056e-10 | 9.8093125e-11 | 3.2710545e-11 | 1.337801e-11 |
| pglib_opf_case14_ieee | matpower | pypsa | branch_angle_difference | degrees | 20/20 | 1.6606272e-11 | 1.5748833e-11 | 5.2704952e-12 | 2.1515553e-12 |
| pglib_opf_case14_ieee | matpower | pypsa | branch_loading | percentage_points | 20/20 | 1.0377477e-10 | 9.8108686e-11 | 3.2706282e-11 | 1.3378587e-11 |
| pglib_opf_case14_ieee | veragrid | pypsa | branch_angle_difference | degrees | 20/20 | 3.5527137e-14 | 3.1603609e-14 | 1.1479706e-14 | 6.3948358e-15 |
| pglib_opf_case14_ieee | veragrid | pypsa | branch_loading | percentage_points | 20/20 | 7.0166095e-14 | 6.864731e-14 | 5.7376326e-14 | 1.9806379e-14 |
| pglib_opf_case14_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 20/20 | 2.8915537e-11 | 2.7421052e-11 | 9.1857189e-12 | 3.7507775e-12 |
| pglib_opf_case14_ieee__api | matpower | veragrid | branch_loading | percentage_points | 20/20 | 1.8071233e-10 | 1.7082606e-10 | 5.7011817e-11 | 2.3308289e-11 |
| pglib_opf_case14_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 20/20 | 2.8919089e-11 | 2.742528e-11 | 9.1840313e-12 | 3.7487684e-12 |
| pglib_opf_case14_ieee__api | matpower | pypsa | branch_loading | percentage_points | 20/20 | 1.8071233e-10 | 1.7083146e-10 | 5.698908e-11 | 2.3305247e-11 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 20/20 | 4.7961635e-14 | 4.3067772e-14 | 2.160494e-14 | 1.2090759e-14 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 20/20 | 1.6342483e-13 | 1.5532464e-13 | 1.1439738e-13 | 4.1056047e-14 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | branch_angle_difference | degrees | 284/284 | 6.3843775e-10 | 2.3688985e-10 | 8.426024e-11 | 3.0400876e-11 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | branch_loading | percentage_points | 284/284 | 1.0273538e-08 | 2.7399189e-09 | 6.8456156e-10 | 3.2027671e-10 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | branch_angle_difference | degrees | 284/284 | 6.3784089e-10 | 2.3657173e-10 | 8.4255165e-11 | 3.0336629e-11 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | branch_loading | percentage_points | 284/284 | 1.0264699e-08 | 2.7368324e-09 | 6.8148598e-10 | 3.1933049e-10 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | branch_angle_difference | degrees | 284/284 | 1.3420376e-12 | 1.1488499e-12 | 5.072387e-13 | 1.6543546e-13 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | branch_loading | percentage_points | 284/284 | 2.0612845e-11 | 1.5615864e-11 | 5.357137e-12 | 2.2538865e-12 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | branch_angle_difference | degrees | 284/284 | 5.049472e-11 | 2.4820223e-11 | 8.8785646e-12 | 3.7939186e-12 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | branch_loading | percentage_points | 284/284 | 7.3573858e-10 | 3.7796008e-10 | 1.0238324e-10 | 4.7706781e-11 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | branch_angle_difference | degrees | 284/284 | 5.1184834e-11 | 2.4671475e-11 | 8.9301899e-12 | 3.7367764e-12 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | branch_loading | percentage_points | 284/284 | 7.3573858e-10 | 3.5048065e-10 | 1.0774117e-10 | 4.6519765e-11 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | branch_angle_difference | degrees | 284/284 | 1.8776092e-12 | 1.386331e-12 | 5.5973004e-13 | 2.0331082e-13 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | branch_loading | percentage_points | 284/284 | 3.3107739e-11 | 2.1467308e-11 | 6.7487349e-12 | 2.4309468e-12 |
| pglib_opf_case179_goc | matpower | veragrid | branch_angle_difference | degrees | 263/263 | 1.6074004e-09 | 5.8821154e-10 | 2.2415847e-10 | 8.1804108e-11 |
| pglib_opf_case179_goc | matpower | veragrid | branch_loading | percentage_points | 263/263 | 8.7353129e-09 | 3.2038463e-09 | 1.226033e-09 | 4.5424549e-10 |
| pglib_opf_case179_goc | matpower | pypsa | branch_angle_difference | degrees | 263/263 | 1.607102e-09 | 5.8553486e-10 | 2.2413147e-10 | 8.1804804e-11 |
| pglib_opf_case179_goc | matpower | pypsa | branch_loading | percentage_points | 263/263 | 8.7353129e-09 | 3.2007898e-09 | 1.224862e-09 | 4.539624e-10 |
| pglib_opf_case179_goc | veragrid | pypsa | branch_angle_difference | degrees | 263/263 | 4.057199e-12 | 2.5564617e-12 | 7.3114848e-13 | 3.0868441e-13 |
| pglib_opf_case179_goc | veragrid | pypsa | branch_loading | percentage_points | 263/263 | 2.2694735e-11 | 7.6556717e-12 | 1.5901946e-12 | 8.6585397e-13 |
| pglib_opf_case179_goc__api | matpower | veragrid | branch_angle_difference | degrees | 263/263 | 1.245435e-08 | 1.9111014e-09 | 1.099418e-10 | 1.129598e-10 |
| pglib_opf_case179_goc__api | matpower | veragrid | branch_loading | percentage_points | 263/263 | 6.7800826e-08 | 9.908346e-09 | 6.3217414e-10 | 6.9205233e-10 |
| pglib_opf_case179_goc__api | matpower | pypsa | branch_angle_difference | degrees | 263/263 | 1.2453704e-08 | 1.910703e-09 | 1.0981834e-10 | 1.1282613e-10 |
| pglib_opf_case179_goc__api | matpower | pypsa | branch_loading | percentage_points | 263/263 | 6.7800826e-08 | 9.9077337e-09 | 6.3217573e-10 | 6.920225e-10 |
| pglib_opf_case179_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 263/263 | 3.8156145e-12 | 3.0998848e-12 | 8.9173113e-13 | 4.2287525e-13 |
| pglib_opf_case179_goc__api | veragrid | pypsa | branch_loading | percentage_points | 263/263 | 1.6200374e-12 | 6.5902839e-13 | 2.1422863e-13 | 9.1379639e-14 |
| pglib_opf_case1803_snem | matpower | veragrid | branch_angle_difference | degrees | 2795/2795 | 10.563326 | 4.5481207 | 0.017220429 | 0.15370249 |
| pglib_opf_case1803_snem | matpower | veragrid | branch_loading | percentage_points | 2795/2795 | 55.345246 | 27.398063 | 0.89118388 | 1.1766748 |
| pglib_opf_case1803_snem | matpower | pypsa | branch_angle_difference | degrees | 2795/2795 | 9.064964 | 4.0486618 | 0.017302854 | 0.13395686 |
| pglib_opf_case1803_snem | matpower | pypsa | branch_loading | percentage_points | 2795/2795 | 79.679517 | 25.439051 | 0.6126952 | 1.0212861 |
| pglib_opf_case1803_snem | veragrid | pypsa | branch_angle_difference | degrees | 2795/2795 | 18.357824 | 6.2574251 | 2.4196423e-11 | 0.17807795 |
| pglib_opf_case1803_snem | veragrid | pypsa | branch_loading | percentage_points | 2795/2795 | 100 | 35.941488 | 1.5837145e-10 | 1.1935305 |
| pglib_opf_case1803_snem__api | matpower | veragrid | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | veragrid | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1888_rte | matpower | veragrid | branch_angle_difference | degrees | 2531/2531 | 3.4992622e-09 | 2.1421225e-10 | 3.11281e-11 | 1.6522911e-11 |
| pglib_opf_case1888_rte | matpower | veragrid | branch_loading | percentage_points | 2531/2531 | 1.846697e-08 | 1.8743229e-09 | 3.3355008e-10 | 1.6135219e-10 |
| pglib_opf_case1888_rte | matpower | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte | matpower | pypsa | branch_loading | percentage_points | 2531/2531 | 1.8193212e-08 | 1.8559243e-09 | 3.2810732e-10 | 1.6037834e-10 |
| pglib_opf_case1888_rte | veragrid | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte | veragrid | pypsa | branch_loading | percentage_points | 2531/2531 | 2.7375791e-10 | 5.3872107e-11 | 1.412559e-11 | 5.0629317e-12 |
| pglib_opf_case1888_rte__api | matpower | veragrid | branch_angle_difference | degrees | 2531/2531 | 1.6855916e-08 | 3.4866638e-10 | 2.7535307e-11 | 2.7140336e-11 |
| pglib_opf_case1888_rte__api | matpower | veragrid | branch_loading | percentage_points | 2531/2531 | 8.9105185e-08 | 3.4390192e-09 | 2.8603608e-10 | 2.4596858e-10 |
| pglib_opf_case1888_rte__api | matpower | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte__api | matpower | pypsa | branch_loading | percentage_points | 2531/2531 | 8.9368999e-08 | 3.4474032e-09 | 2.8595437e-10 | 2.4597014e-10 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | branch_loading | percentage_points | 2531/2531 | 2.6381386e-10 | 2.8497027e-11 | 6.0911276e-12 | 2.3922496e-12 |
| pglib_opf_case1951_rte | matpower | veragrid | branch_angle_difference | degrees | 2596/2596 | 2.3540014e-10 | 3.6897008e-11 | 3.4769965e-12 | 2.0620479e-12 |
| pglib_opf_case1951_rte | matpower | veragrid | branch_loading | percentage_points | 2596/2596 | 1.2660522e-09 | 2.1208439e-10 | 3.9980019e-11 | 1.7617893e-11 |
| pglib_opf_case1951_rte | matpower | pypsa | branch_angle_difference | degrees | 2596/2596 | 9.95 | 0.33247641 | 0.019402237 | 0.022911238 |
| pglib_opf_case1951_rte | matpower | pypsa | branch_loading | percentage_points | 2596/2596 | 1.2660522e-09 | 2.166511e-10 | 3.9380055e-11 | 1.752416e-11 |
| pglib_opf_case1951_rte | veragrid | pypsa | branch_angle_difference | degrees | 2596/2596 | 9.95 | 0.33247641 | 0.019402237 | 0.022911238 |
| pglib_opf_case1951_rte | veragrid | pypsa | branch_loading | percentage_points | 2596/2596 | 1.8441426e-10 | 1.4376056e-11 | 3.0581648e-12 | 1.4789066e-12 |
| pglib_opf_case1951_rte__api | matpower | veragrid | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | veragrid | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case197_snem | matpower | veragrid | branch_angle_difference | degrees | 286/286 | 7.3692936 | 5.3150539 | 2.3855456 | 0.58303332 |
| pglib_opf_case197_snem | matpower | veragrid | branch_loading | percentage_points | 286/286 | 37.25209 | 29.10471 | 15.709972 | 4.2180715 |
| pglib_opf_case197_snem | matpower | pypsa | branch_angle_difference | degrees | 286/286 | 8.0038679 | 5.7030654 | 2.830367 | 0.73788671 |
| pglib_opf_case197_snem | matpower | pypsa | branch_loading | percentage_points | 286/286 | 38.981699 | 36.949869 | 19.265101 | 5.3321232 |
| pglib_opf_case197_snem | veragrid | pypsa | branch_angle_difference | degrees | 286/286 | 9.7931825 | 6.4409053 | 0.9799557 | 0.3718675 |
| pglib_opf_case197_snem | veragrid | pypsa | branch_loading | percentage_points | 286/286 | 49.50495 | 40.263427 | 9.2487532 | 2.7756658 |
| pglib_opf_case197_snem__api | matpower | veragrid | branch_angle_difference | degrees | 286/286 | 9.8497675 | 1.8636217 | 0.054817246 | 0.097088396 |
| pglib_opf_case197_snem__api | matpower | veragrid | branch_loading | percentage_points | 286/286 | 54.864147 | 17.626925 | 0.68955565 | 0.83353365 |
| pglib_opf_case197_snem__api | matpower | pypsa | branch_angle_difference | degrees | 286/286 | 3.938727 | 0.74685783 | 0.02403725 | 0.039691474 |
| pglib_opf_case197_snem__api | matpower | pypsa | branch_loading | percentage_points | 286/286 | 21.939086 | 7.1356529 | 0.34259846 | 0.3582715 |
| pglib_opf_case197_snem__api | veragrid | pypsa | branch_angle_difference | degrees | 286/286 | 13.788494 | 2.6104795 | 0.080719905 | 0.13677987 |
| pglib_opf_case197_snem__api | veragrid | pypsa | branch_loading | percentage_points | 286/286 | 76.803233 | 24.762578 | 1.0088925 | 1.1191205 |
| pglib_opf_case2000_goc | matpower | veragrid | branch_angle_difference | degrees | 3633/3633 | 9.1095886e-10 | 4.2721382e-11 | 1.0476731e-11 | 5.3435747e-12 |
| pglib_opf_case2000_goc | matpower | veragrid | branch_loading | percentage_points | 3633/3633 | 9.3116874e-09 | 9.2598668e-10 | 2.6150389e-10 | 1.1397645e-10 |
| pglib_opf_case2000_goc | matpower | pypsa | branch_angle_difference | degrees | 3633/3633 | 9.0985663e-10 | 4.0534343e-11 | 1.0418355e-11 | 5.112071e-12 |
| pglib_opf_case2000_goc | matpower | pypsa | branch_loading | percentage_points | 3633/3633 | 9.3146717e-09 | 8.9591197e-10 | 2.479255e-10 | 1.0596122e-10 |
| pglib_opf_case2000_goc | veragrid | pypsa | branch_angle_difference | degrees | 3633/3633 | 7.5752293e-11 | 1.5130857e-11 | 2.9079406e-12 | 1.381419e-12 |
| pglib_opf_case2000_goc | veragrid | pypsa | branch_loading | percentage_points | 3633/3633 | 1.2644747e-09 | 3.0942545e-10 | 4.041496e-11 | 2.077761e-11 |
| pglib_opf_case2000_goc__api | matpower | veragrid | branch_angle_difference | degrees | 3633/3633 | 2.0576105 | 1.5685536e-10 | 2.0275781e-11 | 0.0015049506 |
| pglib_opf_case2000_goc__api | matpower | veragrid | branch_loading | percentage_points | 3633/3633 | 35.142911 | 4.4227738e-09 | 3.9625547e-10 | 0.026573978 |
| pglib_opf_case2000_goc__api | matpower | pypsa | branch_angle_difference | degrees | 3633/3633 | 1.7567578 | 1.5145808e-10 | 2.0471669e-11 | 0.001295188 |
| pglib_opf_case2000_goc__api | matpower | pypsa | branch_loading | percentage_points | 3633/3633 | 30.004504 | 4.4290505e-09 | 3.9456722e-10 | 0.022839902 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 3633/3633 | 3.8143682 | 9.8449315e-12 | 2.2188473e-12 | 0.0028001386 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | branch_loading | percentage_points | 3633/3633 | 65.147415 | 1.3168375e-10 | 3.3547565e-11 | 0.049413879 |
| pglib_opf_case200_activ | matpower | veragrid | branch_angle_difference | degrees | 245/245 | 2.9031377e-10 | 1.0559844e-10 | 3.6993342e-11 | 1.4914894e-11 |
| pglib_opf_case200_activ | matpower | veragrid | branch_loading | percentage_points | 245/245 | 3.0043648e-09 | 1.3708602e-09 | 4.414531e-10 | 1.9011473e-10 |
| pglib_opf_case200_activ | matpower | pypsa | branch_angle_difference | degrees | 245/245 | 2.8879432e-10 | 1.0513846e-10 | 3.6973447e-11 | 1.4894233e-11 |
| pglib_opf_case200_activ | matpower | pypsa | branch_loading | percentage_points | 245/245 | 3.0043612e-09 | 1.3708582e-09 | 4.4142752e-10 | 1.9014154e-10 |
| pglib_opf_case200_activ | veragrid | pypsa | branch_angle_difference | degrees | 245/245 | 1.6759927e-12 | 8.891643e-13 | 8.4354745e-14 | 5.0570696e-14 |
| pglib_opf_case200_activ | veragrid | pypsa | branch_loading | percentage_points | 245/245 | 8.9928065e-13 | 5.9785066e-13 | 2.5721647e-13 | 9.4990569e-14 |
| pglib_opf_case200_activ__api | matpower | veragrid | branch_angle_difference | degrees | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | veragrid | branch_loading | percentage_points | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | branch_angle_difference | degrees | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | branch_loading | percentage_points | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | veragrid | pypsa | branch_angle_difference | degrees | 245/245 | 9.5499223 | 7.2371051 | 1.1803836 | 0.57678253 |
| pglib_opf_case200_activ__api | veragrid | pypsa | branch_loading | percentage_points | 245/245 | 95.652174 | 91.340507 | 15.796536 | 6.5576298 |
| pglib_opf_case2312_goc | matpower | veragrid | branch_angle_difference | degrees | 3013/3013 | 3.6703263e-10 | 9.5589852e-11 | 1.4862112e-11 | 6.3268738e-12 |
| pglib_opf_case2312_goc | matpower | veragrid | branch_loading | percentage_points | 3013/3013 | 8.253636e-09 | 2.3761157e-09 | 4.9772098e-10 | 1.972953e-10 |
| pglib_opf_case2312_goc | matpower | pypsa | branch_angle_difference | degrees | 3013/3013 | 4.5073367e-10 | 1.0244442e-10 | 1.1257306e-11 | 5.7353672e-12 |
| pglib_opf_case2312_goc | matpower | pypsa | branch_loading | percentage_points | 3013/3013 | 8.257885e-09 | 2.1755e-09 | 3.8941437e-10 | 1.6313694e-10 |
| pglib_opf_case2312_goc | veragrid | pypsa | branch_angle_difference | degrees | 3013/3013 | 1.941034e-10 | 3.1601977e-11 | 5.6733285e-12 | 2.4918067e-12 |
| pglib_opf_case2312_goc | veragrid | pypsa | branch_loading | percentage_points | 3013/3013 | 2.7505145e-09 | 1.4922016e-09 | 1.9909958e-10 | 8.3079456e-11 |
| pglib_opf_case2312_goc__api | matpower | veragrid | branch_angle_difference | degrees | 3013/3013 | 4.0792614e-10 | 2.3406477e-11 | 4.2493564e-12 | 2.1227392e-12 |
| pglib_opf_case2312_goc__api | matpower | veragrid | branch_loading | percentage_points | 3013/3013 | 5.2371618e-09 | 7.8517672e-10 | 1.5795401e-10 | 6.6747232e-11 |
| pglib_opf_case2312_goc__api | matpower | pypsa | branch_angle_difference | degrees | 3013/3013 | 4.1498671e-10 | 2.532607e-11 | 4.114252e-12 | 2.1230866e-12 |
| pglib_opf_case2312_goc__api | matpower | pypsa | branch_loading | percentage_points | 3013/3013 | 5.2371618e-09 | 7.245724e-10 | 1.4923813e-10 | 6.4112574e-11 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 3013/3013 | 5.8447469e-11 | 7.7760998e-12 | 1.7893242e-12 | 7.3518573e-13 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | branch_loading | percentage_points | 3013/3013 | 7.8352969e-10 | 1.317818e-10 | 1.8333424e-11 | 8.3578158e-12 |
| pglib_opf_case2383wp_k | matpower | veragrid | branch_angle_difference | degrees | 2896/2896 | 1.1031818e-09 | 3.2818392e-11 | 4.480194e-12 | 3.0668109e-12 |
| pglib_opf_case2383wp_k | matpower | veragrid | branch_loading | percentage_points | 2896/2896 | 1.1046525e-08 | 4.515247e-10 | 1.1289858e-10 | 5.1112329e-11 |
| pglib_opf_case2383wp_k | matpower | pypsa | branch_angle_difference | degrees | 2896/2896 | 2.2243983 | 0.32547192 | 0.041884149 | 0.021567205 |
| pglib_opf_case2383wp_k | matpower | pypsa | branch_loading | percentage_points | 2896/2896 | 9.6797521e-09 | 4.2737049e-10 | 9.7267971e-11 | 4.4219336e-11 |
| pglib_opf_case2383wp_k | veragrid | pypsa | branch_angle_difference | degrees | 2896/2896 | 2.2243983 | 0.32547192 | 0.041884149 | 0.021567205 |
| pglib_opf_case2383wp_k | veragrid | pypsa | branch_loading | percentage_points | 2896/2896 | 1.3667734e-09 | 1.0794479e-10 | 3.0278446e-11 | 1.2072674e-11 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 2896/2896 | 7.085575 | 2.2322802 | 0.55356715 | 0.21370186 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | branch_loading | percentage_points | 2896/2896 | 76.828621 | 39.022032 | 13.358656 | 5.1192436 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 2896/2896 | 12.331191 | 2.4166115 | 0.67134921 | 0.24831166 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | branch_loading | percentage_points | 2896/2896 | 75.664065 | 42.91645 | 14.96821 | 5.6667329 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 2896/2896 | 13.721309 | 3.9685673 | 0.92475472 | 0.33771626 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 2896/2896 | 96.307832 | 52.542297 | 19.272641 | 6.6076728 |
| pglib_opf_case240_pserc | matpower | veragrid | branch_angle_difference | degrees | 448/448 | 8.7716501e-11 | 7.4351254e-11 | 3.1792435e-11 | 1.0926315e-11 |
| pglib_opf_case240_pserc | matpower | veragrid | branch_loading | percentage_points | 448/448 | 4.8470383e-10 | 4.1096904e-10 | 1.7628743e-10 | 6.0579206e-11 |
| pglib_opf_case240_pserc | matpower | pypsa | branch_angle_difference | degrees | 448/448 | 8.7652552e-11 | 7.4217041e-11 | 3.2210412e-11 | 1.1015373e-11 |
| pglib_opf_case240_pserc | matpower | pypsa | branch_loading | percentage_points | 448/448 | 4.8301274e-10 | 4.1129478e-10 | 1.7792168e-10 | 6.0877595e-11 |
| pglib_opf_case240_pserc | veragrid | pypsa | branch_angle_difference | degrees | 448/448 | 2.0996538e-12 | 1.9404744e-12 | 9.0327745e-13 | 3.6083878e-13 |
| pglib_opf_case240_pserc | veragrid | pypsa | branch_loading | percentage_points | 448/448 | 8.363088e-12 | 4.6895465e-12 | 1.8175683e-12 | 6.789809e-13 |
| pglib_opf_case240_pserc__api | matpower | veragrid | branch_angle_difference | degrees | 448/448 | 1.2608359e-10 | 1.0173059e-10 | 3.5588243e-11 | 1.1167182e-11 |
| pglib_opf_case240_pserc__api | matpower | veragrid | branch_loading | percentage_points | 448/448 | 6.9836048e-10 | 5.6265826e-10 | 1.976332e-10 | 6.1909562e-11 |
| pglib_opf_case240_pserc__api | matpower | pypsa | branch_angle_difference | degrees | 448/448 | 1.2640156e-10 | 1.009397e-10 | 3.5415981e-11 | 1.1115813e-11 |
| pglib_opf_case240_pserc__api | matpower | pypsa | branch_loading | percentage_points | 448/448 | 7.0163964e-10 | 5.6138539e-10 | 1.974616e-10 | 6.1695227e-11 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | branch_angle_difference | degrees | 448/448 | 2.1334046e-12 | 1.9845103e-12 | 8.198775e-13 | 3.215537e-13 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | branch_loading | percentage_points | 448/448 | 4.4764192e-12 | 3.6915004e-12 | 1.1645795e-12 | 3.7124908e-13 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | branch_angle_difference | degrees | 38/38 | 1.0141665e-10 | 1.0009985e-10 | 2.8210945e-11 | 1.5755331e-11 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | branch_loading | percentage_points | 38/38 | 1.2037589e-09 | 9.8504117e-10 | 1.9045121e-10 | 1.1807055e-10 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | branch_angle_difference | degrees | 38/38 | 1.0141488e-10 | 1.0008871e-10 | 2.8224445e-11 | 1.5752578e-11 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | branch_loading | percentage_points | 38/38 | 1.2032118e-09 | 9.8459395e-10 | 1.9045121e-10 | 1.1804212e-10 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | branch_angle_difference | degrees | 38/38 | 3.4194869e-14 | 3.3373304e-14 | 2.5712765e-14 | 1.1389281e-14 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | branch_loading | percentage_points | 38/38 | 5.4711791e-13 | 4.472156e-13 | 1.0658141e-13 | 6.8705275e-14 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | branch_angle_difference | degrees | 38/38 | 9.212453e-11 | 8.5191507e-11 | 5.4871574e-11 | 2.058861e-11 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | branch_loading | percentage_points | 38/38 | 8.0906659e-10 | 7.9163627e-10 | 4.0387391e-10 | 1.6699283e-10 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | branch_angle_difference | degrees | 38/38 | 9.2107655e-11 | 8.517989e-11 | 5.4917848e-11 | 2.0584829e-11 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | branch_loading | percentage_points | 38/38 | 8.0906659e-10 | 7.9164153e-10 | 4.0389523e-10 | 1.6699792e-10 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | branch_angle_difference | degrees | 38/38 | 9.4146912e-14 | 8.4288132e-14 | 4.0656367e-14 | 1.8774456e-14 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | branch_loading | percentage_points | 38/38 | 1.030287e-13 | 1.0171419e-13 | 8.5265128e-14 | 3.2021169e-14 |
| pglib_opf_case2736sp_k | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.45639819 | 0.031367983 | 0.0019702541 | 0.0018056722 |
| pglib_opf_case2736sp_k | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 6.323978 | 0.61447785 | 0.057549036 | 0.039256181 |
| pglib_opf_case2736sp_k | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0073264 | 0.16369511 | 0.014779217 | 0.010649797 |
| pglib_opf_case2736sp_k | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 21.175569 | 0.86687636 | 0.0060176998 | 0.048378086 |
| pglib_opf_case2736sp_k | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0061768 | 0.19409907 | 0.015019574 | 0.011636378 |
| pglib_opf_case2736sp_k | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 24.823104 | 0.98307525 | 0.054574511 | 0.075636786 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.17065954 | 5.3551005e-11 | 5.2224447e-12 | 5.220543e-05 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 4.1979029 | 1.3344983e-09 | 1.6665922e-10 | 0.0012841553 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0074615 | 0.14215742 | 0.012051895 | 0.0081074736 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 2.7126662 | 1.3791109e-09 | 1.258968e-10 | 0.00082981552 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0074615 | 0.14979524 | 0.012051895 | 0.0081596791 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 6.9105691 | 3.5199619e-10 | 4.9806914e-11 | 0.0021139704 |
| pglib_opf_case2737sop_k | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.0002355866 | 2.4727646e-05 | 2.5327618e-06 | 1.525987e-06 |
| pglib_opf_case2737sop_k | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 0.01884058 | 0.00053270302 | 6.8629614e-05 | 4.5158383e-05 |
| pglib_opf_case2737sop_k | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743058 | 0.14127357 | 0.011873123 | 0.0079531563 |
| pglib_opf_case2737sop_k | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 2.0306258e-08 | 3.3400386e-09 | 1.9038993e-10 | 1.5832173e-10 |
| pglib_opf_case2737sop_k | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743084 | 0.14127626 | 0.011873268 | 0.0079534147 |
| pglib_opf_case2737sop_k | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 0.01884058 | 0.00053270331 | 6.8629603e-05 | 4.515837e-05 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.00023446341 | 3.4282616e-05 | 3.9943977e-06 | 1.9934419e-06 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 0.01884058 | 0.00062101475 | 0.0001145699 | 5.7905224e-05 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743058 | 0.14127357 | 0.011873123 | 0.0079531563 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 4.5991158e-09 | 2.3460757e-10 | 2.8363445e-11 | 2.724962e-11 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743086 | 0.14127723 | 0.011873223 | 0.0079533367 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 0.01884058 | 0.00062101483 | 0.0001145699 | 5.7905214e-05 |
| pglib_opf_case2742_goc | matpower | veragrid | branch_angle_difference | degrees | 4673/4673 | 5.8017738e-09 | 6.0477414e-10 | 7.8556939e-11 | 4.3334427e-11 |
| pglib_opf_case2742_goc | matpower | veragrid | branch_loading | percentage_points | 4673/4673 | 1.5910472e-07 | 1.4640199e-08 | 1.6486389e-09 | 1.023436e-09 |
| pglib_opf_case2742_goc | matpower | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc | matpower | pypsa | branch_loading | percentage_points | 4673/4673 | 2.0173445e-09 | 4.6560331e-10 | 1.4101786e-10 | 5.37564e-11 |
| pglib_opf_case2742_goc | veragrid | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc | veragrid | pypsa | branch_loading | percentage_points | 4673/4673 | 1.5910695e-07 | 1.4659391e-08 | 1.7426167e-09 | 1.0332288e-09 |
| pglib_opf_case2742_goc__api | matpower | veragrid | branch_angle_difference | degrees | 4673/4673 | 1.1622796e-09 | 1.7569466e-10 | 2.4006974e-11 | 1.1648523e-11 |
| pglib_opf_case2742_goc__api | matpower | veragrid | branch_loading | percentage_points | 4673/4673 | 2.0570326e-08 | 4.5900362e-09 | 5.0906721e-10 | 2.7190052e-10 |
| pglib_opf_case2742_goc__api | matpower | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc__api | matpower | pypsa | branch_loading | percentage_points | 4673/4673 | 1.3437145e-09 | 2.4898071e-10 | 3.128946e-11 | 1.6027154e-11 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | branch_loading | percentage_points | 4673/4673 | 2.191404e-08 | 4.8568384e-09 | 5.2760534e-10 | 2.8462285e-10 |
| pglib_opf_case2746wop_k | matpower | veragrid | branch_angle_difference | degrees | 3307/3307 | 0.70295169 | 0.095363041 | 0.0082337669 | 0.005723467 |
| pglib_opf_case2746wop_k | matpower | veragrid | branch_loading | percentage_points | 3307/3307 | 11.777373 | 3.0102165 | 0.43539496 | 0.2016123 |
| pglib_opf_case2746wop_k | matpower | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.54751852 | 0.13124187 | 0.01125189 | 0.006804812 |
| pglib_opf_case2746wop_k | matpower | pypsa | branch_loading | percentage_points | 3307/3307 | 14.895868 | 3.871998 | 0.33547509 | 0.21147559 |
| pglib_opf_case2746wop_k | veragrid | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.95077243 | 0.1439457 | 0.0077245828 | 0.0073203439 |
| pglib_opf_case2746wop_k | veragrid | pypsa | branch_loading | percentage_points | 3307/3307 | 26.326437 | 5.4482099 | 0.20179817 | 0.23096367 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | branch_angle_difference | degrees | 3307/3307 | 0.029038524 | 0.0041567815 | 0.00048553076 | 0.00027090374 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | branch_loading | percentage_points | 3307/3307 | 1.5137076 | 0.095210099 | 0.015948206 | 0.0088550884 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.34279871 | 0.022917884 | 0.0021231692 | 0.0013774272 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | branch_loading | percentage_points | 3307/3307 | 3.104077e-09 | 2.0187498e-10 | 1.8824053e-11 | 1.6844427e-11 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.34335842 | 0.024210063 | 0.0027358874 | 0.0015709938 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | branch_loading | percentage_points | 3307/3307 | 1.5137076 | 0.095210099 | 0.015948206 | 0.0088550884 |
| pglib_opf_case2746wp_k | matpower | veragrid | branch_angle_difference | degrees | 3279/3279 | 0.00047218099 | 5.4768605e-05 | 2.3187148e-06 | 2.9997498e-06 |
| pglib_opf_case2746wp_k | matpower | veragrid | branch_loading | percentage_points | 3279/3279 | 0.011115104 | 0.001963875 | 0.00018379742 | 0.00010276885 |
| pglib_opf_case2746wp_k | matpower | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34340977 | 0.023008301 | 0.0021484021 | 0.0013826218 |
| pglib_opf_case2746wp_k | matpower | pypsa | branch_loading | percentage_points | 3279/3279 | 0.024551379 | 0.004930535 | 0.00048234904 | 0.00025903494 |
| pglib_opf_case2746wp_k | veragrid | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34340949 | 0.023008299 | 0.0021484093 | 0.0013847389 |
| pglib_opf_case2746wp_k | veragrid | pypsa | branch_loading | percentage_points | 3279/3279 | 0.035666483 | 0.00689441 | 0.00065599849 | 0.00035922619 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3279/3279 | 0.1339313 | 1.5719436e-08 | 1.7490112e-09 | 4.5864135e-05 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | branch_loading | percentage_points | 3279/3279 | 4.2666686 | 8.6909403e-07 | 4.4295643e-08 | 0.0019763971 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34341064 | 0.023304859 | 0.0021577426 | 0.001426156 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | branch_loading | percentage_points | 3279/3279 | 4.2666686 | 8.690976e-07 | 4.4303118e-08 | 0.0019763971 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34341064 | 0.023008304 | 0.0021483456 | 0.0013802929 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3279/3279 | 1.2797976e-09 | 1.4932391e-10 | 1.6816415e-11 | 9.4721909e-12 |
| pglib_opf_case2848_rte | matpower | veragrid | branch_angle_difference | degrees | 3776/3776 | 5.2718563e-10 | 1.8444912e-11 | 2.4710234e-12 | 1.3708049e-12 |
| pglib_opf_case2848_rte | matpower | veragrid | branch_loading | percentage_points | 3776/3776 | 2.5746116e-09 | 1.28659e-10 | 2.332845e-11 | 1.0984025e-11 |
| pglib_opf_case2848_rte | matpower | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte | matpower | pypsa | branch_loading | percentage_points | 3776/3776 | 2.5746134e-09 | 1.2248291e-10 | 2.2631674e-11 | 1.0504812e-11 |
| pglib_opf_case2848_rte | veragrid | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte | veragrid | pypsa | branch_loading | percentage_points | 3776/3776 | 1.7946711e-10 | 2.3006486e-11 | 2.7302605e-12 | 1.595857e-12 |
| pglib_opf_case2848_rte__api | matpower | veragrid | branch_angle_difference | degrees | 3776/3776 | 4.4553872e-10 | 1.6985358e-11 | 3.6654568e-12 | 1.5597953e-12 |
| pglib_opf_case2848_rte__api | matpower | veragrid | branch_loading | percentage_points | 3776/3776 | 2.0999948e-09 | 1.3580076e-10 | 3.520384e-11 | 1.4345085e-11 |
| pglib_opf_case2848_rte__api | matpower | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte__api | matpower | pypsa | branch_loading | percentage_points | 3776/3776 | 2.0999948e-09 | 1.3545964e-10 | 3.5049297e-11 | 1.4231399e-11 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | branch_loading | percentage_points | 3776/3776 | 9.9106501e-11 | 1.168815e-11 | 2.8563818e-12 | 1.1001455e-12 |
| pglib_opf_case2853_sdet | matpower | veragrid | branch_angle_difference | degrees | 3921/3921 | 4.0779691e-10 | 3.6669379e-11 | 6.2230221e-12 | 3.0273529e-12 |
| pglib_opf_case2853_sdet | matpower | veragrid | branch_loading | percentage_points | 3921/3921 | 1.2957987e-08 | 1.3927561e-09 | 2.7954883e-10 | 1.2901569e-10 |
| pglib_opf_case2853_sdet | matpower | pypsa | branch_angle_difference | degrees | 3921/3921 | 0.23843886 | 0.048284779 | 0.0025713929 | 0.0019132314 |
| pglib_opf_case2853_sdet | matpower | pypsa | branch_loading | percentage_points | 3921/3921 | 1.2958019e-08 | 1.4374962e-09 | 2.785896e-10 | 1.2823239e-10 |
| pglib_opf_case2853_sdet | veragrid | pypsa | branch_angle_difference | degrees | 3921/3921 | 0.23843886 | 0.048284779 | 0.0025713929 | 0.0019132314 |
| pglib_opf_case2853_sdet | veragrid | pypsa | branch_loading | percentage_points | 3921/3921 | 3.7755754e-10 | 8.7971852e-11 | 1.5504042e-11 | 6.403315e-12 |
| pglib_opf_case2853_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | veragrid | branch_loading | percentage_points | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | branch_loading | percentage_points | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 3921/3921 | 0.23843886 | 0.048284779 | 0.0025713929 | 0.0019132314 |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 3921/3921 | 3.3608956e-09 | 2.4408973e-10 | 4.1026738e-11 | 1.8414836e-11 |
| pglib_opf_case2868_rte | matpower | veragrid | branch_angle_difference | degrees | 3808/3808 | 9.3867802e-11 | 7.842359e-12 | 1.2859935e-12 | 6.3368479e-13 |
| pglib_opf_case2868_rte | matpower | veragrid | branch_loading | percentage_points | 3808/3808 | 9.4065911e-10 | 7.0966726e-11 | 1.1943158e-11 | 5.8600193e-12 |
| pglib_opf_case2868_rte | matpower | pypsa | branch_angle_difference | degrees | 3808/3808 | 5.9019299 | 0.28278795 | 0.021189235 | 0.018890451 |
| pglib_opf_case2868_rte | matpower | pypsa | branch_loading | percentage_points | 3808/3808 | 9.642207e-10 | 7.5538082e-11 | 1.117888e-11 | 5.8592578e-12 |
| pglib_opf_case2868_rte | veragrid | pypsa | branch_angle_difference | degrees | 3808/3808 | 5.9019299 | 0.28278795 | 0.021189235 | 0.018890451 |
| pglib_opf_case2868_rte | veragrid | pypsa | branch_loading | percentage_points | 3808/3808 | 5.0225601e-11 | 9.4540376e-12 | 2.5724312e-12 | 9.4359862e-13 |
| pglib_opf_case2868_rte__api | matpower | veragrid | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | veragrid | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2869_pegase | matpower | veragrid | branch_angle_difference | degrees | 4582/4582 | 0.053933361 | 0.0040178757 | 0.00080313136 | 0.00032544013 |
| pglib_opf_case2869_pegase | matpower | veragrid | branch_loading | percentage_points | 4582/4582 | 0.31854918 | 0.057926474 | 0.0088438665 | 0.0037649192 |
| pglib_opf_case2869_pegase | matpower | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.27340222 | 0.027399017 | 0.0015148051 | 0.0014122379 |
| pglib_opf_case2869_pegase | matpower | pypsa | branch_loading | percentage_points | 4582/4582 | 3.6234784e-09 | 7.8697688e-10 | 2.4962166e-10 | 8.5506448e-11 |
| pglib_opf_case2869_pegase | veragrid | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.26221171 | 0.030611595 | 0.002253523 | 0.0015854132 |
| pglib_opf_case2869_pegase | veragrid | pypsa | branch_loading | percentage_points | 4582/4582 | 0.31854918 | 0.057926474 | 0.0088438669 | 0.0037649192 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 4582/4582 | 0.097935942 | 0.0044913772 | 0.00092527434 | 0.00036825689 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | branch_loading | percentage_points | 4582/4582 | 0.66720542 | 0.050444904 | 0.010902499 | 0.0041171131 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.27340222 | 0.027399017 | 0.0015148051 | 0.0014122379 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | branch_loading | percentage_points | 4582/4582 | 1.8221868e-10 | 1.3123773e-11 | 2.5224267e-12 | 1.1385026e-12 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.26725788 | 0.03064035 | 0.0023889792 | 0.0016271192 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 4582/4582 | 0.66720542 | 0.050444904 | 0.010902499 | 0.0041171131 |
| pglib_opf_case300_ieee | matpower | veragrid | branch_angle_difference | degrees | 411/411 | 0.2753406 | 0.19414365 | 0.0080069075 | 0.0082674072 |
| pglib_opf_case300_ieee | matpower | veragrid | branch_loading | percentage_points | 411/411 | 1.4852941 | 1.15 | 0.048606336 | 0.048340827 |
| pglib_opf_case300_ieee | matpower | pypsa | branch_angle_difference | degrees | 411/411 | 10.835041 | 1.2607501 | 0.067662267 | 0.092212033 |
| pglib_opf_case300_ieee | matpower | pypsa | branch_loading | percentage_points | 411/411 | 1.7985911e-08 | 1.0278497e-08 | 1.7313937e-09 | 7.6095502e-10 |
| pglib_opf_case300_ieee | veragrid | pypsa | branch_angle_difference | degrees | 411/411 | 10.835017 | 1.2597621 | 0.12903926 | 0.09988498 |
| pglib_opf_case300_ieee | veragrid | pypsa | branch_loading | percentage_points | 411/411 | 1.4852941 | 1.15 | 0.048606326 | 0.048340826 |
| pglib_opf_case300_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 411/411 | 0.2753406 | 0.19414365 | 0.0084243659 | 0.0078928223 |
| pglib_opf_case300_ieee__api | matpower | veragrid | branch_loading | percentage_points | 411/411 | 1.4852941 | 1.15 | 0.052211374 | 0.046025744 |
| pglib_opf_case300_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 411/411 | 10.835041 | 1.2607501 | 0.067662267 | 0.092212033 |
| pglib_opf_case300_ieee__api | matpower | pypsa | branch_loading | percentage_points | 411/411 | 1.0968357e-08 | 4.8131227e-09 | 9.2363805e-10 | 3.6093548e-10 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 411/411 | 10.835278 | 1.2536581 | 0.12498731 | 0.099328335 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 411/411 | 1.4852941 | 1.15 | 0.052211372 | 0.046025744 |
| pglib_opf_case3012wp_k | matpower | veragrid | branch_angle_difference | degrees | 3572/3572 | 8.1498364e-11 | 1.2644765e-11 | 2.1516122e-12 | 9.1260596e-13 |
| pglib_opf_case3012wp_k | matpower | veragrid | branch_loading | percentage_points | 3572/3572 | 3.6708521e-09 | 3.024082e-10 | 6.6159522e-11 | 2.8497595e-11 |
| pglib_opf_case3012wp_k | matpower | pypsa | branch_angle_difference | degrees | 3572/3572 | 3.6664005e-11 | 1.5865895e-11 | 4.1162802e-12 | 1.5108616e-12 |
| pglib_opf_case3012wp_k | matpower | pypsa | branch_loading | percentage_points | 3572/3572 | 3.4812153e-09 | 5.2284186e-11 | 1.4088641e-11 | 7.2334816e-12 |
| pglib_opf_case3012wp_k | veragrid | pypsa | branch_angle_difference | degrees | 3572/3572 | 7.6336271e-11 | 2.0252333e-11 | 5.0106974e-12 | 1.859601e-12 |
| pglib_opf_case3012wp_k | veragrid | pypsa | branch_loading | percentage_points | 3572/3572 | 1.2132091e-09 | 3.109313e-10 | 6.5523587e-11 | 2.7588638e-11 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3572/3572 | 4.9215903e-10 | 9.2352749e-11 | 1.0879792e-11 | 5.3347749e-12 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | branch_loading | percentage_points | 3572/3572 | 4.9756574e-07 | 2.6118629e-09 | 2.9754109e-10 | 2.8529962e-10 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3572/3572 | 4.9296689e-10 | 2.0091218e-11 | 4.1933776e-12 | 2.0494462e-12 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | branch_loading | percentage_points | 3572/3572 | 4.9838511e-07 | 4.6276632e-10 | 2.7355213e-11 | 1.7925603e-10 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3572/3572 | 4.4311488e-10 | 8.1357943e-11 | 1.1129736e-11 | 5.1969809e-12 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3572/3572 | 6.0146945e-09 | 1.6305025e-09 | 2.8803155e-10 | 1.2017625e-10 |
| pglib_opf_case3022_goc | matpower | veragrid | branch_angle_difference | degrees | 4135/4135 | 4.098418 | 2.1765796e-09 | 3.2020553e-10 | 0.0019823063 |
| pglib_opf_case3022_goc | matpower | veragrid | branch_loading | percentage_points | 4135/4135 | 33.543145 | 5.5399711e-08 | 1.2094952e-08 | 0.0161433 |
| pglib_opf_case3022_goc | matpower | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.4635363 | 0.056576285 | 0.035094177 |
| pglib_opf_case3022_goc | matpower | pypsa | branch_loading | percentage_points | 4135/4135 | 33.543145 | 4.5055901e-08 | 7.4865035e-09 | 0.016143299 |
| pglib_opf_case3022_goc | veragrid | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.46161467 | 0.056442152 | 0.033111871 |
| pglib_opf_case3022_goc | veragrid | pypsa | branch_loading | percentage_points | 4135/4135 | 1.2117222e-07 | 2.7534484e-08 | 3.8339725e-09 | 1.6692333e-09 |
| pglib_opf_case3022_goc__api | matpower | veragrid | branch_angle_difference | degrees | 4135/4135 | 8.8418854e-09 | 5.8228014e-11 | 1.0985646e-11 | 6.8878733e-12 |
| pglib_opf_case3022_goc__api | matpower | veragrid | branch_loading | percentage_points | 4135/4135 | 7.2708559e-08 | 2.596083e-09 | 4.0655657e-10 | 2.2804738e-10 |
| pglib_opf_case3022_goc__api | matpower | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.46161467 | 0.056442152 | 0.033111871 |
| pglib_opf_case3022_goc__api | matpower | pypsa | branch_loading | percentage_points | 4135/4135 | 8.1037541e-08 | 2.7853409e-09 | 4.1096335e-10 | 2.382408e-10 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.46161467 | 0.056442152 | 0.033111871 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | branch_loading | percentage_points | 4135/4135 | 8.3289819e-09 | 2.0675643e-10 | 2.5425884e-11 | 1.8310119e-11 |
| pglib_opf_case30_as | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 2.385272e-10 | 2.3476425e-10 | 1.756848e-10 | 5.3100989e-11 |
| pglib_opf_case30_as | matpower | veragrid | branch_loading | percentage_points | 41/41 | 4.4737902e-09 | 4.097879e-09 | 2.8178988e-09 | 1.1154648e-09 |
| pglib_opf_case30_as | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 2.3852142e-10 | 2.3477535e-10 | 1.7569057e-10 | 5.3103971e-11 |
| pglib_opf_case30_as | matpower | pypsa | branch_loading | percentage_points | 41/41 | 4.4738755e-09 | 4.0978279e-09 | 2.818112e-09 | 1.1155073e-09 |
| pglib_opf_case30_as | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 3.6415315e-14 | 3.3928416e-14 | 1.2878587e-14 | 6.9802734e-15 |
| pglib_opf_case30_as | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 8.1001872e-13 | 6.4801498e-13 | 2.9665159e-13 | 1.5326493e-13 |
| pglib_opf_case30_as__api | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 4.5173034e-09 | 4.5048258e-09 | 3.3811212e-09 | 9.1151319e-10 |
| pglib_opf_case30_as__api | matpower | veragrid | branch_loading | percentage_points | 41/41 | 1.3783514e-07 | 1.1930593e-07 | 4.8721326e-08 | 2.0861578e-08 |
| pglib_opf_case30_as__api | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 4.5173785e-09 | 4.5048793e-09 | 3.3811673e-09 | 9.1151979e-10 |
| pglib_opf_case30_as__api | matpower | pypsa | branch_loading | percentage_points | 41/41 | 1.3783938e-07 | 1.1930845e-07 | 4.8722256e-08 | 2.0861809e-08 |
| pglib_opf_case30_as__api | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 7.5051076e-14 | 6.6702199e-14 | 2.4424907e-14 | 1.3783013e-14 |
| pglib_opf_case30_as__api | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 4.2348347e-12 | 2.9245939e-12 | 7.1054274e-13 | 3.564195e-13 |
| pglib_opf_case30_ieee | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 1.5738522e-12 | 1.3010037e-12 | 2.0050628e-13 | 1.0497822e-13 |
| pglib_opf_case30_ieee | matpower | veragrid | branch_loading | percentage_points | 41/41 | 3.4631853e-11 | 2.3553071e-11 | 2.9132252e-12 | 1.6382099e-12 |
| pglib_opf_case30_ieee | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 1.5862867e-12 | 1.3166357e-12 | 2.0761171e-13 | 1.0597702e-13 |
| pglib_opf_case30_ieee | matpower | pypsa | branch_loading | percentage_points | 41/41 | 3.4631853e-11 | 2.3598545e-11 | 3.0908609e-12 | 1.6167352e-12 |
| pglib_opf_case30_ieee | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 3.1086245e-14 | 2.8355096e-14 | 2.0428104e-14 | 1.0044134e-14 |
| pglib_opf_case30_ieee | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 1.0560441e-12 | 9.547918e-13 | 3.6592951e-13 | 1.6665937e-13 |
| pglib_opf_case30_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 4.6682658e-12 | 3.866063e-12 | 6.0751404e-13 | 3.0798298e-13 |
| pglib_opf_case30_ieee__api | matpower | veragrid | branch_loading | percentage_points | 41/41 | 1.0267343e-10 | 6.9920247e-11 | 9.0665253e-12 | 4.7438165e-12 |
| pglib_opf_case30_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 4.6789239e-12 | 3.8852477e-12 | 6.1373129e-13 | 3.0947709e-13 |
| pglib_opf_case30_ieee__api | matpower | pypsa | branch_loading | percentage_points | 41/41 | 1.0267343e-10 | 6.9999828e-11 | 9.3507424e-12 | 4.7872627e-12 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 4.9737992e-14 | 4.2632564e-14 | 2.6645353e-14 | 1.3075634e-14 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 8.1712415e-13 | 7.4038553e-13 | 3.2684966e-13 | 1.7201281e-13 |
| pglib_opf_case3120sp_k | matpower | veragrid | branch_angle_difference | degrees | 3693/3693 | 1.8859581e-11 | 5.2015769e-12 | 9.2236774e-13 | 3.7718791e-13 |
| pglib_opf_case3120sp_k | matpower | veragrid | branch_loading | percentage_points | 3693/3693 | 5.9099392e-09 | 1.3147883e-10 | 3.689351e-11 | 1.6138072e-11 |
| pglib_opf_case3120sp_k | matpower | pypsa | branch_angle_difference | degrees | 3693/3693 | 3.1444541e-11 | 1.1990622e-11 | 3.6697562e-12 | 1.2884601e-12 |
| pglib_opf_case3120sp_k | matpower | pypsa | branch_loading | percentage_points | 3693/3693 | 5.6040008e-09 | 9.8294777e-11 | 1.7863755e-11 | 1.0176054e-11 |
| pglib_opf_case3120sp_k | veragrid | pypsa | branch_angle_difference | degrees | 3693/3693 | 3.0748015e-11 | 1.0928778e-11 | 3.491607e-12 | 1.2226129e-12 |
| pglib_opf_case3120sp_k | veragrid | pypsa | branch_loading | percentage_points | 3693/3693 | 4.5602633e-10 | 9.8835571e-11 | 3.0186165e-11 | 1.1730743e-11 |
| pglib_opf_case3120sp_k__api | matpower | veragrid | branch_angle_difference | degrees | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | veragrid | branch_loading | percentage_points | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | branch_angle_difference | degrees | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | branch_loading | percentage_points | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3693/3693 | 1.2742252e-10 | 1.8293181e-11 | 3.4483694e-12 | 1.4238494e-12 |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3693/3693 | 1.5195916e-09 | 4.1378755e-10 | 7.5836226e-11 | 3.3162394e-11 |
| pglib_opf_case3375wp_k | matpower | veragrid | branch_angle_difference | degrees | 4161/4161 | 1.0943253 | 3.6918024e-11 | 6.3007377e-12 | 0.00039808424 |
| pglib_opf_case3375wp_k | matpower | veragrid | branch_loading | percentage_points | 4161/4161 | 6.1655691 | 1.1076255e-09 | 1.8856738e-10 | 0.0034618082 |
| pglib_opf_case3375wp_k | matpower | pypsa | branch_angle_difference | degrees | 4161/4161 | 2.5267814 | 0.09814848 | 0.01231935 | 0.008478768 |
| pglib_opf_case3375wp_k | matpower | pypsa | branch_loading | percentage_points | 4161/4161 | 10.639655 | 1.0889138e-10 | 2.0762059e-11 | 0.007499213 |
| pglib_opf_case3375wp_k | veragrid | pypsa | branch_angle_difference | degrees | 4161/4161 | 2.5267814 | 0.097370363 | 0.012276123 | 0.0086298205 |
| pglib_opf_case3375wp_k | veragrid | pypsa | branch_loading | percentage_points | 4161/4161 | 12.956381 | 9.2329699e-10 | 1.7389823e-10 | 0.0073466417 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 4161/4161 | 4.4458712 | 6.2600947e-10 | 3.3519854e-12 | 0.0076130537 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | branch_loading | percentage_points | 4161/4161 | 69.006281 | 7.8318784e-09 | 9.6402886e-11 | 0.092634161 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 4161/4161 | 4.4458712 | 0.15202498 | 0.013788419 | 0.015162513 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | branch_loading | percentage_points | 4161/4161 | 69.006281 | 7.8413763e-09 | 3.7253756e-11 | 0.089713049 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 4161/4161 | 5.8087037 | 0.11387115 | 0.012829102 | 0.012456184 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 4161/4161 | 36.39485 | 2.6123743e-10 | 5.2651217e-11 | 0.062813399 |
| pglib_opf_case3970_goc | matpower | veragrid | branch_angle_difference | degrees | 6641/6641 | 1.5696311e-10 | 1.9316282e-11 | 3.6530778e-12 | 1.7774198e-12 |
| pglib_opf_case3970_goc | matpower | veragrid | branch_loading | percentage_points | 6641/6641 | 8.7271825e-09 | 6.1738632e-10 | 1.5813839e-10 | 7.2571443e-11 |
| pglib_opf_case3970_goc | matpower | pypsa | branch_angle_difference | degrees | 6641/6641 | 5.4232396e-11 | 1.0293055e-11 | 2.7107205e-12 | 1.1657884e-12 |
| pglib_opf_case3970_goc | matpower | pypsa | branch_loading | percentage_points | 6641/6641 | 1.5229421e-08 | 8.0149221e-10 | 1.7531576e-10 | 8.4454914e-11 |
| pglib_opf_case3970_goc | veragrid | pypsa | branch_angle_difference | degrees | 6641/6641 | 1.5584156e-10 | 1.7194265e-11 | 3.2090997e-12 | 1.52977e-12 |
| pglib_opf_case3970_goc | veragrid | pypsa | branch_loading | percentage_points | 6641/6641 | 2.3956604e-08 | 1.0970767e-09 | 2.8883207e-10 | 1.3629164e-10 |
| pglib_opf_case3970_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6641/6641 | 4.7330397e-09 | 2.5560398e-10 | 3.0567326e-11 | 1.851918e-11 |
| pglib_opf_case3970_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6641/6641 | 6.7039842e-08 | 5.3896812e-09 | 1.0490426e-09 | 4.6663854e-10 |
| pglib_opf_case39_epri | matpower | veragrid | branch_angle_difference | degrees | 46/46 | 2.5247243e-10 | 2.3584925e-10 | 5.5353055e-11 | 3.3093518e-11 |
| pglib_opf_case39_epri | matpower | veragrid | branch_loading | percentage_points | 46/46 | 3.7662611e-09 | 3.3093526e-09 | 9.1102237e-10 | 5.0538402e-10 |
| pglib_opf_case39_epri | matpower | pypsa | branch_angle_difference | degrees | 46/46 | 2.5237379e-10 | 2.3576442e-10 | 5.5324634e-11 | 3.3082516e-11 |
| pglib_opf_case39_epri | matpower | pypsa | branch_loading | percentage_points | 46/46 | 3.7650834e-09 | 3.3083803e-09 | 9.1081809e-10 | 5.0524585e-10 |
| pglib_opf_case39_epri | veragrid | pypsa | branch_angle_difference | degrees | 46/46 | 9.8643316e-14 | 8.4829366e-14 | 3.2918113e-14 | 1.6016098e-14 |
| pglib_opf_case39_epri | veragrid | pypsa | branch_loading | percentage_points | 46/46 | 1.1777246e-12 | 1.0290435e-12 | 5.3468341e-13 | 1.7673725e-13 |
| pglib_opf_case39_epri__api | matpower | veragrid | branch_angle_difference | degrees | 46/46 | 2.3390179e-10 | 2.1946014e-10 | 1.0508927e-10 | 4.3399923e-11 |
| pglib_opf_case39_epri__api | matpower | veragrid | branch_loading | percentage_points | 46/46 | 3.4892906e-09 | 3.0781635e-09 | 1.0087815e-09 | 6.0941479e-10 |
| pglib_opf_case39_epri__api | matpower | pypsa | branch_angle_difference | degrees | 46/46 | 2.3336888e-10 | 2.1898878e-10 | 1.05147e-10 | 4.3378802e-11 |
| pglib_opf_case39_epri__api | matpower | pypsa | branch_loading | percentage_points | 46/46 | 3.4814747e-09 | 3.0715498e-09 | 1.0068097e-09 | 6.0905564e-10 |
| pglib_opf_case39_epri__api | veragrid | pypsa | branch_angle_difference | degrees | 46/46 | 5.3290705e-13 | 4.7135629e-13 | 1.4677148e-13 | 6.676023e-14 |
| pglib_opf_case39_epri__api | veragrid | pypsa | branch_loading | percentage_points | 46/46 | 7.8159701e-12 | 6.6137318e-12 | 2.9096725e-12 | 1.092988e-12 |
| pglib_opf_case3_lmbd | matpower | veragrid | branch_angle_difference | degrees | 3/3 | 1.0358527e-08 | 1.0264771e-08 | 9.4209668e-09 | 6.9056846e-09 |
| pglib_opf_case3_lmbd | matpower | veragrid | branch_loading | percentage_points | 3/3 | 2.6392755e-08 | 2.5869364e-08 | 2.1158843e-08 | 8.9208597e-09 |
| pglib_opf_case3_lmbd | matpower | pypsa | branch_angle_difference | degrees | 3/3 | 1.0358525e-08 | 1.0264769e-08 | 9.4209661e-09 | 6.9056825e-09 |
| pglib_opf_case3_lmbd | matpower | pypsa | branch_loading | percentage_points | 3/3 | 2.6392755e-08 | 2.5869364e-08 | 2.1158843e-08 | 8.9208596e-09 |
| pglib_opf_case3_lmbd | veragrid | pypsa | branch_angle_difference | degrees | 3/3 | 1.0658141e-14 | 1.0587087e-14 | 9.9475983e-15 | 6.8093679e-15 |
| pglib_opf_case3_lmbd | veragrid | pypsa | branch_loading | percentage_points | 3/3 | 1.2490009e-16 | 1.2462253e-16 | 1.2212453e-16 | 7.8640798e-17 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | branch_angle_difference | degrees | 3/3 | 1.233985e-08 | 1.2228161e-08 | 1.1222958e-08 | 8.2265667e-09 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | branch_loading | percentage_points | 3/3 | 3.1441019e-08 | 3.0817516e-08 | 2.5205993e-08 | 1.0627194e-08 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | branch_angle_difference | degrees | 3/3 | 1.2339843e-08 | 1.2228154e-08 | 1.1222954e-08 | 8.226562e-09 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | branch_loading | percentage_points | 3/3 | 3.1441019e-08 | 3.0817516e-08 | 2.5205993e-08 | 1.0627194e-08 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | branch_angle_difference | degrees | 3/3 | 1.4210855e-14 | 1.4068746e-14 | 1.2789769e-14 | 9.4739031e-15 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | branch_loading | percentage_points | 3/3 | 1.3877788e-16 | 1.3822277e-16 | 1.3322676e-16 | 8.3266727e-17 |
| pglib_opf_case4020_goc | matpower | veragrid | branch_angle_difference | degrees | 6988/6988 | 7.4876616e-10 | 6.7786918e-11 | 1.4376128e-11 | 6.3759362e-12 |
| pglib_opf_case4020_goc | matpower | veragrid | branch_loading | percentage_points | 6988/6988 | 2.1852202e-08 | 1.7335544e-09 | 3.5707757e-10 | 1.6516212e-10 |
| pglib_opf_case4020_goc | matpower | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.92992 | 0.79906616 | 0.098768621 | 0.055851125 |
| pglib_opf_case4020_goc | matpower | pypsa | branch_loading | percentage_points | 6988/6988 | 1.9981407e-08 | 1.6027543e-09 | 2.3470341e-10 | 1.2717045e-10 |
| pglib_opf_case4020_goc | veragrid | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.92992 | 0.79906616 | 0.098768621 | 0.055851125 |
| pglib_opf_case4020_goc | veragrid | pypsa | branch_loading | percentage_points | 6988/6988 | 2.1843505e-08 | 2.8591415e-09 | 4.6731019e-10 | 2.4192433e-10 |
| pglib_opf_case4020_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.8753523 | 1.323013 | 0.25605762 | 0.10705882 |
| pglib_opf_case4020_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6988/6988 | 39.630263 | 14.202028 | 3.3203563 | 1.2626732 |
| pglib_opf_case4601_goc | matpower | veragrid | branch_angle_difference | degrees | 7199/7199 | 5.403713e-10 | 4.1444852e-11 | 5.1289417e-12 | 2.919125e-12 |
| pglib_opf_case4601_goc | matpower | veragrid | branch_loading | percentage_points | 7199/7199 | 1.0326275e-08 | 9.2145008e-10 | 1.6512089e-10 | 7.893624e-11 |
| pglib_opf_case4601_goc | matpower | pypsa | branch_angle_difference | degrees | 7199/7199 | 1.0520296e-10 | 2.099835e-11 | 5.3896221e-12 | 2.2334e-12 |
| pglib_opf_case4601_goc | matpower | pypsa | branch_loading | percentage_points | 7199/7199 | 2.8570637e-08 | 1.2124725e-09 | 1.5960673e-10 | 9.5674762e-11 |
| pglib_opf_case4601_goc | veragrid | pypsa | branch_angle_difference | degrees | 7199/7199 | 5.4031712e-10 | 4.6541812e-11 | 9.7640562e-12 | 4.4780124e-12 |
| pglib_opf_case4601_goc | veragrid | pypsa | branch_loading | percentage_points | 7199/7199 | 3.4016677e-08 | 1.6446722e-09 | 2.859156e-10 | 1.5306149e-10 |
| pglib_opf_case4601_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 7199/7199 | 1.2468782e-09 | 3.319697e-10 | 6.2887584e-11 | 2.5813691e-11 |
| pglib_opf_case4601_goc__api | veragrid | pypsa | branch_loading | percentage_points | 7199/7199 | 4.5003998e-07 | 1.3051513e-08 | 3.1053936e-09 | 1.2450374e-09 |
| pglib_opf_case4619_goc | matpower | veragrid | branch_angle_difference | degrees | 8150/8150 | 6.1351679e-09 | 5.6549219e-10 | 5.3796584e-11 | 3.5140446e-11 |
| pglib_opf_case4619_goc | matpower | veragrid | branch_loading | percentage_points | 8150/8150 | 1.5846819e-07 | 8.1564898e-09 | 1.1685568e-09 | 5.9164589e-10 |
| pglib_opf_case4619_goc | matpower | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2331153 | 1.4447466 | 0.17804657 | 0.08813975 |
| pglib_opf_case4619_goc | matpower | pypsa | branch_loading | percentage_points | 8150/8150 | 8.8775427e-07 | 6.7930515e-08 | 8.0154816e-09 | 4.8803191e-09 |
| pglib_opf_case4619_goc | veragrid | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2331153 | 1.4447466 | 0.17804657 | 0.08813975 |
| pglib_opf_case4619_goc | veragrid | pypsa | branch_loading | percentage_points | 8150/8150 | 9.2180528e-07 | 6.9918535e-08 | 8.1352658e-09 | 5.1529253e-09 |
| pglib_opf_case4619_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2331153 | 1.4447466 | 0.17804657 | 0.08813975 |
| pglib_opf_case4619_goc__api | veragrid | pypsa | branch_loading | percentage_points | 8150/8150 | 2.5964952e-07 | 8.1723386e-09 | 8.7027487e-10 | 6.8413415e-10 |
| pglib_opf_case4661_sdet | matpower | veragrid | branch_angle_difference | degrees | 5997/5997 | 3.4402153e-10 | 2.9865034e-11 | 2.931233e-12 | 1.7953026e-12 |
| pglib_opf_case4661_sdet | matpower | veragrid | branch_loading | percentage_points | 5997/5997 | 1.2476349e-08 | 8.5906578e-10 | 1.1231265e-10 | 6.2281265e-11 |
| pglib_opf_case4661_sdet | matpower | pypsa | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | matpower | pypsa | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | veragrid | pypsa | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | veragrid | pypsa | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 5997/5997 | 4.1313264e-10 | 5.0064983e-11 | 9.7684305e-12 | 4.0266825e-12 |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 5997/5997 | 4.0990606e-09 | 1.2711604e-09 | 2.6038016e-10 | 1.052283e-10 |
| pglib_opf_case4837_goc | matpower | veragrid | branch_angle_difference | degrees | 7765/7765 | 5.311847e-09 | 4.0262215e-10 | 5.4368399e-11 | 2.7687755e-11 |
| pglib_opf_case4837_goc | matpower | veragrid | branch_loading | percentage_points | 7765/7765 | 5.5963405e-08 | 5.5165529e-09 | 1.0563348e-09 | 4.6682088e-10 |
| pglib_opf_case4837_goc | matpower | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939655 | 0.32880025 | 0.019948159 | 0.017321155 |
| pglib_opf_case4837_goc | matpower | pypsa | branch_loading | percentage_points | 7765/7765 | 1.2038782e-08 | 2.2842698e-09 | 4.7644093e-10 | 1.918754e-10 |
| pglib_opf_case4837_goc | veragrid | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939655 | 0.32880025 | 0.019948159 | 0.017321155 |
| pglib_opf_case4837_goc | veragrid | pypsa | branch_loading | percentage_points | 7765/7765 | 6.8002187e-08 | 7.0399376e-09 | 1.3787437e-09 | 5.8942781e-10 |
| pglib_opf_case4837_goc__api | matpower | veragrid | branch_angle_difference | degrees | 7765/7765 | 22.328093 | 1.1602761 | 0.13593721 | 0.07489435 |
| pglib_opf_case4837_goc__api | matpower | veragrid | branch_loading | percentage_points | 7765/7765 | 59.190332 | 13.719402 | 2.5992664 | 1.0786569 |
| pglib_opf_case4837_goc__api | matpower | pypsa | branch_angle_difference | degrees | 7765/7765 | 22.386545 | 1.4091154 | 0.16611557 | 0.086550085 |
| pglib_opf_case4837_goc__api | matpower | pypsa | branch_loading | percentage_points | 7765/7765 | 59.190332 | 13.719402 | 2.5992664 | 1.0786569 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939655 | 0.32880025 | 0.019948159 | 0.017321155 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | branch_loading | percentage_points | 7765/7765 | 7.4303399e-07 | 3.7387773e-08 | 2.8621347e-09 | 2.1083106e-09 |
| pglib_opf_case4917_goc | matpower | veragrid | branch_angle_difference | degrees | 6726/6726 | 0.51431322 | 3.899281e-10 | 4.0122683e-11 | 0.00015293289 |
| pglib_opf_case4917_goc | matpower | veragrid | branch_loading | percentage_points | 6726/6726 | 11.982512 | 9.2465529e-09 | 1.2636949e-09 | 0.0035630431 |
| pglib_opf_case4917_goc | matpower | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.390788 | 0.43561925 | 0.047776075 | 0.026544855 |
| pglib_opf_case4917_goc | matpower | pypsa | branch_loading | percentage_points | 6726/6726 | 11.982512 | 9.1321954e-09 | 1.1940289e-09 | 0.0035630431 |
| pglib_opf_case4917_goc | veragrid | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.390788 | 0.43561925 | 0.047776075 | 0.026697788 |
| pglib_opf_case4917_goc | veragrid | pypsa | branch_loading | percentage_points | 6726/6726 | 23.965024 | 2.7529765e-09 | 2.1861291e-10 | 0.0071260851 |
| pglib_opf_case4917_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.390788 | 0.43561925 | 0.047776075 | 0.026750242 |
| pglib_opf_case4917_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6726/6726 | 56.432144 | 3.6238923e-10 | 3.4447112e-11 | 0.016780298 |
| pglib_opf_case500_goc | matpower | veragrid | branch_angle_difference | degrees | 728/728 | 3.290778e-08 | 4.8736012e-10 | 1.4193664e-10 | 1.0299e-10 |
| pglib_opf_case500_goc | matpower | veragrid | branch_loading | percentage_points | 728/728 | 3.9109042e-07 | 7.6289606e-09 | 2.2892769e-09 | 1.4618193e-09 |
| pglib_opf_case500_goc | matpower | pypsa | branch_angle_difference | degrees | 728/728 | 3.2963928e-08 | 4.8769468e-10 | 1.4197772e-10 | 1.0308339e-10 |
| pglib_opf_case500_goc | matpower | pypsa | branch_loading | percentage_points | 728/728 | 3.9109042e-07 | 7.6289139e-09 | 2.2891141e-09 | 1.4621533e-09 |
| pglib_opf_case500_goc | veragrid | pypsa | branch_angle_difference | degrees | 728/728 | 5.6147975e-11 | 1.2266832e-12 | 2.3954172e-13 | 1.8764812e-13 |
| pglib_opf_case500_goc | veragrid | pypsa | branch_loading | percentage_points | 728/728 | 3.1718628e-11 | 1.0038725e-11 | 2.3895552e-12 | 9.5340139e-13 |
| pglib_opf_case500_goc__api | matpower | veragrid | branch_angle_difference | degrees | 728/728 | 4.3239373e-08 | 1.2068355e-08 | 1.3348857e-09 | 7.6731791e-10 |
| pglib_opf_case500_goc__api | matpower | veragrid | branch_loading | percentage_points | 728/728 | 1.3267638e-06 | 4.0246213e-07 | 2.0173869e-08 | 1.6202178e-08 |
| pglib_opf_case500_goc__api | matpower | pypsa | branch_angle_difference | degrees | 728/728 | 4.3346299e-08 | 1.2067466e-08 | 1.3346416e-09 | 7.6742836e-10 |
| pglib_opf_case500_goc__api | matpower | pypsa | branch_loading | percentage_points | 728/728 | 1.3266677e-06 | 4.0246059e-07 | 2.01727e-08 | 1.6201419e-08 |
| pglib_opf_case500_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 728/728 | 1.0692602e-10 | 1.6787671e-12 | 4.2299497e-13 | 3.2608295e-13 |
| pglib_opf_case500_goc__api | veragrid | pypsa | branch_loading | percentage_points | 728/728 | 9.6129327e-11 | 1.7098998e-11 | 2.5970337e-12 | 1.262945e-12 |
| pglib_opf_case5658_epigrids | matpower | veragrid | branch_angle_difference | degrees | 9072/9072 | 3.8624975e-10 | 5.0014494e-11 | 8.0293328e-12 | 3.6616511e-12 |
| pglib_opf_case5658_epigrids | matpower | veragrid | branch_loading | percentage_points | 9072/9072 | 2.8001892e-08 | 2.4302744e-09 | 3.7578545e-10 | 1.8626733e-10 |
| pglib_opf_case5658_epigrids | matpower | pypsa | branch_angle_difference | degrees | 9072/9072 | 7.1382011e-11 | 3.5668846e-12 | 7.2851031e-13 | 3.5099613e-13 |
| pglib_opf_case5658_epigrids | matpower | pypsa | branch_loading | percentage_points | 9072/9072 | 2.5977727e-09 | 3.1627894e-10 | 5.8817973e-11 | 2.6496288e-11 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | branch_angle_difference | degrees | 9072/9072 | 3.8673598e-10 | 5.0288068e-11 | 8.2378049e-12 | 3.7736372e-12 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | branch_loading | percentage_points | 9072/9072 | 2.8081871e-08 | 2.4467798e-09 | 4.0038941e-10 | 1.9510317e-10 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | branch_angle_difference | degrees | 9072/9072 | 1.6132407e-10 | 2.3124169e-11 | 2.6782687e-12 | 1.4039241e-12 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | branch_loading | percentage_points | 9072/9072 | 6.4061498e-09 | 5.5710585e-10 | 1.1155841e-10 | 5.5071881e-11 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | branch_angle_difference | degrees | 9072/9072 | 4.1648462e-11 | 3.5062361e-12 | 6.5155381e-13 | 3.1670774e-13 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | branch_loading | percentage_points | 9072/9072 | 1.2199664e-09 | 2.0765714e-10 | 4.3214143e-11 | 1.9114325e-11 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | branch_angle_difference | degrees | 9072/9072 | 1.6078605e-10 | 2.2170941e-11 | 2.6094682e-12 | 1.4428986e-12 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | branch_loading | percentage_points | 9072/9072 | 6.4212871e-09 | 5.9506807e-10 | 1.1702204e-10 | 5.7611111e-11 |
| pglib_opf_case57_ieee | matpower | veragrid | branch_angle_difference | degrees | 80/80 | 3.4988901e-11 | 3.3415777e-11 | 1.6056223e-11 | 5.8566446e-12 |
| pglib_opf_case57_ieee | matpower | veragrid | branch_loading | percentage_points | 80/80 | 2.1124436e-10 | 2.0183649e-10 | 9.7184127e-11 | 3.6884037e-11 |
| pglib_opf_case57_ieee | matpower | pypsa | branch_angle_difference | degrees | 80/80 | 3.4983572e-11 | 3.3395011e-11 | 1.6033042e-11 | 5.8519662e-12 |
| pglib_opf_case57_ieee | matpower | pypsa | branch_loading | percentage_points | 80/80 | 2.111733e-10 | 2.0182156e-10 | 9.7123376e-11 | 3.6880508e-11 |
| pglib_opf_case57_ieee | veragrid | pypsa | branch_angle_difference | degrees | 80/80 | 1.3145041e-13 | 1.3145041e-13 | 4.3343107e-14 | 2.2280312e-14 |
| pglib_opf_case57_ieee | veragrid | pypsa | branch_loading | percentage_points | 80/80 | 2.9487524e-13 | 2.8770514e-13 | 9.2070795e-14 | 4.4083999e-14 |
| pglib_opf_case57_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 80/80 | 5.0346927e-10 | 3.8765153e-10 | 1.980816e-10 | 6.4805537e-11 |
| pglib_opf_case57_ieee__api | matpower | veragrid | branch_loading | percentage_points | 80/80 | 3.0395029e-09 | 2.347689e-09 | 1.2432624e-09 | 4.0839596e-10 |
| pglib_opf_case57_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 80/80 | 5.0347282e-10 | 3.8766701e-10 | 1.980716e-10 | 6.4806532e-11 |
| pglib_opf_case57_ieee__api | matpower | pypsa | branch_loading | percentage_points | 80/80 | 3.0393892e-09 | 2.3477157e-09 | 1.243264e-09 | 4.0838436e-10 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 80/80 | 9.015011e-14 | 8.1203932e-14 | 3.5088599e-14 | 1.539862e-14 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 80/80 | 7.6383344e-13 | 6.908607e-13 | 1.334044e-13 | 7.5101037e-14 |
| pglib_opf_case588_sdet | matpower | veragrid | branch_angle_difference | degrees | 686/686 | 1.0056684e-09 | 5.1684577e-10 | 8.0054574e-11 | 3.34701e-11 |
| pglib_opf_case588_sdet | matpower | veragrid | branch_loading | percentage_points | 686/686 | 1.003859e-08 | 5.8037394e-09 | 2.1525484e-09 | 7.6174044e-10 |
| pglib_opf_case588_sdet | matpower | pypsa | branch_angle_difference | degrees | 686/686 | 1.0055152e-09 | 5.2301843e-10 | 7.9952406e-11 | 3.3571896e-11 |
| pglib_opf_case588_sdet | matpower | pypsa | branch_loading | percentage_points | 686/686 | 9.9435482e-09 | 5.7975662e-09 | 2.1452435e-09 | 7.5978678e-10 |
| pglib_opf_case588_sdet | veragrid | pypsa | branch_angle_difference | degrees | 686/686 | 1.1901591e-11 | 5.8545835e-12 | 1.5225599e-12 | 5.5732693e-13 |
| pglib_opf_case588_sdet | veragrid | pypsa | branch_loading | percentage_points | 686/686 | 9.5042196e-11 | 4.5541526e-11 | 1.0352608e-11 | 3.6681487e-12 |
| pglib_opf_case588_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 686/686 | 3.8239101e-10 | 3.1146019e-11 | 9.2650332e-12 | 3.557959e-12 |
| pglib_opf_case588_sdet__api | matpower | veragrid | branch_loading | percentage_points | 686/686 | 6.6548935e-09 | 6.8477988e-10 | 2.3324631e-10 | 9.9063659e-11 |
| pglib_opf_case588_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 686/686 | 3.7801318e-10 | 3.2349534e-11 | 9.4138031e-12 | 3.6126339e-12 |
| pglib_opf_case588_sdet__api | matpower | pypsa | branch_loading | percentage_points | 686/686 | 6.6044095e-09 | 6.9400343e-10 | 2.3660363e-10 | 9.9128467e-11 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 686/686 | 4.3778314e-12 | 2.4841462e-12 | 8.4843244e-13 | 2.9599641e-13 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 686/686 | 5.0484061e-11 | 2.8241587e-11 | 6.9100281e-12 | 2.5758844e-12 |
| pglib_opf_case5_pjm | matpower | veragrid | branch_angle_difference | degrees | 6/6 | 1.0595879e-08 | 1.0399453e-08 | 8.6316252e-09 | 3.7596196e-09 |
| pglib_opf_case5_pjm | matpower | veragrid | branch_loading | percentage_points | 6/6 | 1.4616665e-07 | 1.4403482e-07 | 1.2484827e-07 | 7.5387696e-08 |
| pglib_opf_case5_pjm | matpower | pypsa | branch_angle_difference | degrees | 6/6 | 1.0595866e-08 | 1.0399441e-08 | 8.6316141e-09 | 3.7596152e-09 |
| pglib_opf_case5_pjm | matpower | pypsa | branch_loading | percentage_points | 6/6 | 1.4616665e-07 | 1.4403481e-07 | 1.2484827e-07 | 7.5387696e-08 |
| pglib_opf_case5_pjm | veragrid | pypsa | branch_angle_difference | degrees | 6/6 | 1.2434498e-14 | 1.2301271e-14 | 1.110223e-14 | 4.5981737e-15 |
| pglib_opf_case5_pjm | veragrid | pypsa | branch_loading | percentage_points | 6/6 | 7.1054274e-15 | 7.0166095e-15 | 6.2172489e-15 | 2.0724163e-15 |
| pglib_opf_case5_pjm__api | matpower | veragrid | branch_angle_difference | degrees | 6/6 | 1.9371837e-10 | 1.912426e-10 | 1.6896062e-10 | 8.8606585e-11 |
| pglib_opf_case5_pjm__api | matpower | veragrid | branch_loading | percentage_points | 6/6 | 4.7432991e-09 | 4.6646242e-09 | 3.9565506e-09 | 2.0280823e-09 |
| pglib_opf_case5_pjm__api | matpower | pypsa | branch_angle_difference | degrees | 6/6 | 1.9371349e-10 | 1.9123765e-10 | 1.6895507e-10 | 8.8603939e-11 |
| pglib_opf_case5_pjm__api | matpower | pypsa | branch_loading | percentage_points | 6/6 | 4.7432422e-09 | 4.664571e-09 | 3.9565293e-09 | 2.0280622e-09 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | branch_angle_difference | degrees | 6/6 | 6.2172489e-15 | 6.1617378e-15 | 5.6621374e-15 | 3.4972025e-15 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | branch_loading | percentage_points | 6/6 | 5.6843419e-14 | 5.5777605e-14 | 4.6185278e-14 | 2.4868996e-14 |
| pglib_opf_case60_c | matpower | veragrid | branch_angle_difference | degrees | 88/88 | 6.5078357 | 6.3651103 | 2.9039269 | 0.91577428 |
| pglib_opf_case60_c | matpower | veragrid | branch_loading | percentage_points | 88/88 | 70.298355 | 70.298355 | 26.648529 | 8.7300934 |
| pglib_opf_case60_c | matpower | pypsa | branch_angle_difference | degrees | 88/88 | 9.3566064 | 8.5095744 | 3.0533915 | 1.0245317 |
| pglib_opf_case60_c | matpower | pypsa | branch_loading | percentage_points | 88/88 | 69.984695 | 54.200906 | 42.01937 | 9.6350075 |
| pglib_opf_case60_c | veragrid | pypsa | branch_angle_difference | degrees | 88/88 | 7.6489866 | 7.6302938 | 2.3334343 | 0.86296133 |
| pglib_opf_case60_c | veragrid | pypsa | branch_loading | percentage_points | 88/88 | 89 | 88.7825 | 20.168409 | 8.1107553 |
| pglib_opf_case60_c__api | matpower | veragrid | branch_angle_difference | degrees | 88/88 | 2.7215388 | 2.597254 | 0.6836764 | 0.24001902 |
| pglib_opf_case60_c__api | matpower | veragrid | branch_loading | percentage_points | 88/88 | 31.666542 | 30.220423 | 5.996007 | 2.4035176 |
| pglib_opf_case60_c__api | matpower | pypsa | branch_angle_difference | degrees | 88/88 | 2.7215388 | 2.597254 | 0.6836764 | 0.24001902 |
| pglib_opf_case60_c__api | matpower | pypsa | branch_loading | percentage_points | 88/88 | 31.666542 | 30.220423 | 5.996007 | 2.4035176 |
| pglib_opf_case60_c__api | veragrid | pypsa | branch_angle_difference | degrees | 88/88 | 2.449152e-13 | 2.449152e-13 | 1.1044499e-13 | 4.3536462e-14 |
| pglib_opf_case60_c__api | veragrid | pypsa | branch_loading | percentage_points | 88/88 | 8.8817842e-13 | 8.8817842e-13 | 3.7321257e-13 | 1.1301944e-13 |
| pglib_opf_case6468_rte | matpower | veragrid | branch_angle_difference | degrees | 9000/9000 | 1.4140174e-09 | 3.12509e-11 | 3.9470649e-12 | 2.6616158e-12 |
| pglib_opf_case6468_rte | matpower | veragrid | branch_loading | percentage_points | 9000/9000 | 7.7469391e-09 | 2.259025e-10 | 2.9310776e-11 | 1.8661082e-11 |
| pglib_opf_case6468_rte | matpower | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte | matpower | pypsa | branch_loading | percentage_points | 9000/9000 | 7.7437097e-09 | 2.2343215e-10 | 3.0083847e-11 | 1.8686417e-11 |
| pglib_opf_case6468_rte | veragrid | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte | veragrid | pypsa | branch_loading | percentage_points | 9000/9000 | 1.8438406e-10 | 2.8355182e-11 | 3.7342573e-12 | 1.7624974e-12 |
| pglib_opf_case6468_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9000/9000 | 1.7414079e-07 | 4.1864043e-09 | 4.5627132e-10 | 2.7081425e-10 |
| pglib_opf_case6468_rte__api | matpower | veragrid | branch_loading | percentage_points | 9000/9000 | 8.1845173e-07 | 3.9554192e-08 | 3.7577994e-09 | 2.470896e-09 |
| pglib_opf_case6468_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte__api | matpower | pypsa | branch_loading | percentage_points | 9000/9000 | 8.1845173e-07 | 3.9447052e-08 | 3.7451828e-09 | 2.4666394e-09 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9000/9000 | 2.0199877e-09 | 2.2234421e-10 | 2.2873081e-11 | 1.2720865e-11 |
| pglib_opf_case6470_rte | matpower | veragrid | branch_angle_difference | degrees | 9005/9005 | 1.5433801e-09 | 5.8940977e-11 | 6.7355455e-12 | 4.0082108e-12 |
| pglib_opf_case6470_rte | matpower | veragrid | branch_loading | percentage_points | 9005/9005 | 9.3456183e-09 | 4.5840608e-10 | 5.5364691e-11 | 3.021741e-11 |
| pglib_opf_case6470_rte | matpower | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte | matpower | pypsa | branch_loading | percentage_points | 9005/9005 | 9.3456183e-09 | 4.409414e-10 | 4.8050453e-11 | 3.065509e-11 |
| pglib_opf_case6470_rte | veragrid | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte | veragrid | pypsa | branch_loading | percentage_points | 9005/9005 | 5.5638942e-09 | 2.5544574e-10 | 2.3452884e-11 | 1.6950736e-11 |
| pglib_opf_case6470_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9005/9005 | 6.0619465e-10 | 3.283672e-11 | 4.6340709e-12 | 2.4404595e-12 |
| pglib_opf_case6470_rte__api | matpower | veragrid | branch_loading | percentage_points | 9005/9005 | 3.4549315e-09 | 2.0623621e-10 | 3.8854253e-11 | 1.7940059e-11 |
| pglib_opf_case6470_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte__api | matpower | pypsa | branch_loading | percentage_points | 9005/9005 | 3.4549359e-09 | 1.9805128e-10 | 3.7035619e-11 | 1.7264323e-11 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9005/9005 | 5.9686478e-10 | 5.9125256e-11 | 7.3267614e-12 | 3.8823409e-12 |
| pglib_opf_case6495_rte | matpower | veragrid | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | veragrid | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | veragrid | pypsa | branch_angle_difference | degrees | 9019/9019 | 15.367439 | 0.56722517 | 0.052102237 | 0.03850972 |
| pglib_opf_case6495_rte | veragrid | pypsa | branch_loading | percentage_points | 9019/9019 | 3.2930796e-09 | 1.3486259e-10 | 1.716387e-11 | 8.6250534e-12 |
| pglib_opf_case6495_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9019/9019 | 1.0288522e-09 | 4.1918389e-11 | 4.4346333e-12 | 3.030619e-12 |
| pglib_opf_case6495_rte__api | matpower | veragrid | branch_loading | percentage_points | 9019/9019 | 5.6801444e-09 | 4.0849159e-10 | 4.250218e-11 | 2.5639557e-11 |
| pglib_opf_case6495_rte__api | matpower | pypsa | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | matpower | pypsa | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | veragrid | pypsa | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6515_rte | matpower | veragrid | branch_angle_difference | degrees | 9037/9037 | 6.2410521e-10 | 2.8348577e-11 | 2.8968827e-12 | 1.9483245e-12 |
| pglib_opf_case6515_rte | matpower | veragrid | branch_loading | percentage_points | 9037/9037 | 4.938812e-09 | 3.3910707e-10 | 2.7077007e-11 | 2.3052758e-11 |
| pglib_opf_case6515_rte | matpower | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte | matpower | pypsa | branch_loading | percentage_points | 9037/9037 | 3.69734e-08 | 2.0395206e-09 | 3.4597107e-10 | 1.4960971e-10 |
| pglib_opf_case6515_rte | veragrid | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte | veragrid | pypsa | branch_loading | percentage_points | 9037/9037 | 3.5757726e-08 | 2.2436814e-09 | 3.3072789e-10 | 1.4944964e-10 |
| pglib_opf_case6515_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9037/9037 | 1.2667911e-10 | 1.1943717e-11 | 2.0813573e-12 | 9.3369793e-13 |
| pglib_opf_case6515_rte__api | matpower | veragrid | branch_loading | percentage_points | 9037/9037 | 6.1436367e-10 | 9.8426414e-11 | 1.8440005e-11 | 7.7588953e-12 |
| pglib_opf_case6515_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte__api | matpower | pypsa | branch_loading | percentage_points | 9037/9037 | 6.1436367e-10 | 9.307854e-11 | 1.2930101e-11 | 6.2714597e-12 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9037/9037 | 5.8872018e-10 | 1.0255462e-10 | 1.3919532e-11 | 6.5193853e-12 |
| pglib_opf_case7336_epigrids | matpower | veragrid | branch_angle_difference | degrees | 11519/11519 | 3.9368331e-10 | 4.218224e-11 | 6.8699935e-12 | 3.1129614e-12 |
| pglib_opf_case7336_epigrids | matpower | veragrid | branch_loading | percentage_points | 11519/11519 | 1.3606261e-08 | 1.0563788e-09 | 2.2616007e-10 | 9.8991098e-11 |
| pglib_opf_case7336_epigrids | matpower | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids | matpower | pypsa | branch_loading | percentage_points | 11519/11519 | 4.2311865e-08 | 1.1828033e-09 | 2.3931781e-10 | 1.1966578e-10 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | branch_loading | percentage_points | 11519/11519 | 4.2291511e-08 | 1.5733469e-09 | 2.5315501e-10 | 1.2755412e-10 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | branch_angle_difference | degrees | 11519/11519 | 6.8302575e-10 | 4.6556736e-11 | 6.6394112e-12 | 3.4835692e-12 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | branch_loading | percentage_points | 11519/11519 | 8.5870823e-08 | 3.1807611e-09 | 2.6888145e-10 | 2.2579305e-10 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | branch_loading | percentage_points | 11519/11519 | 2.1995533e-08 | 2.0666031e-09 | 2.2754421e-10 | 1.3502293e-10 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | branch_loading | percentage_points | 11519/11519 | 8.7586723e-08 | 4.162059e-09 | 4.6053898e-10 | 2.935264e-10 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | branch_angle_difference | degrees | 120/120 | 4.9091771 | 4.6833712 | 1.2197371 | 0.58152606 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | branch_loading | percentage_points | 120/120 | 36.084399 | 28.308311 | 6.3890552 | 3.7372217 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | branch_angle_difference | degrees | 120/120 | 7.2547171 | 6.5788591 | 1.4337467 | 0.58427078 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | branch_loading | percentage_points | 120/120 | 43.850632 | 38.07891 | 7.0230277 | 3.8730884 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | branch_angle_difference | degrees | 120/120 | 6.2323705 | 6.1697421 | 1.4629014 | 0.75641658 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | branch_loading | percentage_points | 120/120 | 37.671129 | 37.292576 | 7.7153566 | 4.6433226 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | branch_angle_difference | degrees | 120/120 | 2.5849515e-08 | 2.3632354e-08 | 5.0532863e-09 | 2.1990467e-09 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | branch_loading | percentage_points | 120/120 | 9.1979508e-08 | 8.2379278e-08 | 3.6954403e-08 | 1.5167819e-08 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | branch_angle_difference | degrees | 120/120 | 2.5848902e-08 | 2.3631529e-08 | 5.0531144e-09 | 2.1989701e-09 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | branch_loading | percentage_points | 120/120 | 9.1976094e-08 | 8.2377071e-08 | 3.695444e-08 | 1.5167467e-08 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | branch_angle_difference | degrees | 120/120 | 8.6064489e-13 | 6.6176398e-13 | 1.9548807e-13 | 9.1678517e-14 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | branch_loading | percentage_points | 120/120 | 3.4141578e-12 | 2.8228264e-12 | 1.2227552e-12 | 4.8897923e-13 |
| pglib_opf_case793_goc | matpower | veragrid | branch_angle_difference | degrees | 913/913 | 1.8360256e-09 | 6.8367016e-10 | 9.8084474e-11 | 4.136314e-11 |
| pglib_opf_case793_goc | matpower | veragrid | branch_loading | percentage_points | 913/913 | 2.1103645e-08 | 9.1719358e-09 | 2.967775e-09 | 9.55755e-10 |
| pglib_opf_case793_goc | matpower | pypsa | branch_angle_difference | degrees | 913/913 | 1.8393713e-09 | 6.8297632e-10 | 9.7124087e-11 | 4.1429558e-11 |
| pglib_opf_case793_goc | matpower | pypsa | branch_loading | percentage_points | 913/913 | 2.1022075e-08 | 9.1585191e-09 | 2.9583504e-09 | 9.543215e-10 |
| pglib_opf_case793_goc | veragrid | pypsa | branch_angle_difference | degrees | 913/913 | 1.8504531e-11 | 8.3579721e-12 | 1.692313e-12 | 6.9807469e-13 |
| pglib_opf_case793_goc | veragrid | pypsa | branch_loading | percentage_points | 913/913 | 1.6852653e-10 | 1.0866756e-10 | 3.8089354e-11 | 1.2663333e-11 |
| pglib_opf_case793_goc__api | matpower | veragrid | branch_angle_difference | degrees | 913/913 | 8.047607e-11 | 3.7929836e-11 | 1.1643708e-11 | 4.0167697e-12 |
| pglib_opf_case793_goc__api | matpower | veragrid | branch_loading | percentage_points | 913/913 | 1.5302959e-09 | 1.0717685e-09 | 3.9745487e-10 | 1.323316e-10 |
| pglib_opf_case793_goc__api | matpower | pypsa | branch_angle_difference | degrees | 913/913 | 7.7454487e-11 | 3.7348986e-11 | 1.1963852e-11 | 4.0132909e-12 |
| pglib_opf_case793_goc__api | matpower | pypsa | branch_loading | percentage_points | 913/913 | 1.5219541e-09 | 1.0701264e-09 | 3.9305803e-10 | 1.3125815e-10 |
| pglib_opf_case793_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 913/913 | 7.1183059e-12 | 2.3210234e-12 | 6.9748651e-13 | 2.7154437e-13 |
| pglib_opf_case793_goc__api | veragrid | pypsa | branch_loading | percentage_points | 913/913 | 3.707612e-11 | 2.0045121e-11 | 7.1928241e-12 | 2.3596572e-12 |
| pglib_opf_case8387_pegase | matpower | veragrid | branch_angle_difference | degrees | 14561/14561 | 11.100789 | 0.13545471 | 0.0047746807 | 0.011589637 |
| pglib_opf_case8387_pegase | matpower | veragrid | branch_loading | percentage_points | 14561/14561 | 20.960679 | 0.6723901 | 0.035744938 | 0.042793408 |
| pglib_opf_case8387_pegase | matpower | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.159044 | 2.2581887 | 0.19260647 | 0.12957838 |
| pglib_opf_case8387_pegase | matpower | pypsa | branch_loading | percentage_points | 14561/14561 | 20.995835 | 0.65503948 | 0.013255183 | 0.03678754 |
| pglib_opf_case8387_pegase | veragrid | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.159409 | 1.9518491 | 0.18304279 | 0.12246743 |
| pglib_opf_case8387_pegase | veragrid | pypsa | branch_loading | percentage_points | 14561/14561 | 1.1935501 | 0.13585858 | 0.023258594 | 0.0099250722 |
| pglib_opf_case8387_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | veragrid | branch_loading | percentage_points | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | branch_loading | percentage_points | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.162327 | 1.9664282 | 0.18384332 | 0.12339044 |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 14561/14561 | 6.7583929 | 0.42121236 | 0.10424678 | 0.04146431 |
| pglib_opf_case89_pegase | matpower | veragrid | branch_angle_difference | degrees | 210/210 | 0.02266122 | 0.021644053 | 0.012077713 | 0.0036310604 |
| pglib_opf_case89_pegase | matpower | veragrid | branch_loading | percentage_points | 210/210 | 0.37948806 | 0.12120014 | 0.082825385 | 0.027613345 |
| pglib_opf_case89_pegase | matpower | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13939198 | 1.9498397e-11 | 0.0036188 |
| pglib_opf_case89_pegase | matpower | pypsa | branch_loading | percentage_points | 210/210 | 3.7607961e-10 | 2.5002459e-10 | 1.4532233e-10 | 4.3583243e-11 |
| pglib_opf_case89_pegase | veragrid | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13993442 | 0.013939399 | 0.0072341925 |
| pglib_opf_case89_pegase | veragrid | pypsa | branch_loading | percentage_points | 210/210 | 0.37948806 | 0.12120014 | 0.082825385 | 0.027613345 |
| pglib_opf_case89_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 210/210 | 0.012018156 | 0.0092417076 | 0.0059184721 | 0.0020582137 |
| pglib_opf_case89_pegase__api | matpower | veragrid | branch_loading | percentage_points | 210/210 | 0.28147793 | 0.17517459 | 0.041019649 | 0.017653284 |
| pglib_opf_case89_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13939198 | 5.7837735e-12 | 0.0036188 |
| pglib_opf_case89_pegase__api | matpower | pypsa | branch_loading | percentage_points | 210/210 | 1.2387069e-10 | 8.5118046e-11 | 3.611369e-11 | 1.3921399e-11 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13897655 | 0.0062608493 | 0.0056613458 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 210/210 | 0.28147793 | 0.17517459 | 0.041019649 | 0.017653284 |
| pglib_opf_case9241_pegase | matpower | veragrid | branch_angle_difference | degrees | 16049/16049 | 0.14207019 | 0.010386155 | 0.002323564 | 0.00087096043 |
| pglib_opf_case9241_pegase | matpower | veragrid | branch_loading | percentage_points | 16049/16049 | 1.3246728 | 0.078532386 | 0.018367562 | 0.0072398262 |
| pglib_opf_case9241_pegase | matpower | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.32255398 | 0.031215356 | 0.0031772365 | 0.0016812745 |
| pglib_opf_case9241_pegase | matpower | pypsa | branch_loading | percentage_points | 16049/16049 | 5.3270952e-09 | 3.8145117e-10 | 8.1553964e-11 | 3.3969533e-11 |
| pglib_opf_case9241_pegase | veragrid | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.31975751 | 0.032235088 | 0.0046660729 | 0.0021788567 |
| pglib_opf_case9241_pegase | veragrid | pypsa | branch_loading | percentage_points | 16049/16049 | 1.3246728 | 0.078532386 | 0.018367562 | 0.0072398262 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 16049/16049 | 0.63066109 | 0.020084764 | 0.0039414089 | 0.0017403282 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | branch_loading | percentage_points | 16049/16049 | 3.562025 | 0.14828931 | 0.031062322 | 0.014086855 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.32255398 | 0.031215356 | 0.0031772365 | 0.0016812745 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | branch_loading | percentage_points | 16049/16049 | 1.0609725e-08 | 8.6868305e-10 | 1.780383e-10 | 7.3954802e-11 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.63066109 | 0.041055473 | 0.0065168313 | 0.0029162541 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 16049/16049 | 3.562025 | 0.14828931 | 0.031062322 | 0.014086855 |
| pglib_opf_case9591_goc | matpower | veragrid | branch_angle_difference | degrees | 15915/15915 | 1.7849832e-07 | 2.9132251e-08 | 4.4223986e-09 | 2.0263637e-09 |
| pglib_opf_case9591_goc | matpower | veragrid | branch_loading | percentage_points | 15915/15915 | 2.9364243e-06 | 3.9221974e-07 | 8.3382969e-08 | 3.5045841e-08 |
| pglib_opf_case9591_goc | matpower | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.0762565 | 0.19038092 | 0.010923474 | 0.010089528 |
| pglib_opf_case9591_goc | matpower | pypsa | branch_loading | percentage_points | 15915/15915 | 1.983733e-08 | 9.3042365e-10 | 1.2065104e-10 | 6.6344521e-11 |
| pglib_opf_case9591_goc | veragrid | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.0762565 | 0.19038092 | 0.010923469 | 0.010089528 |
| pglib_opf_case9591_goc | veragrid | pypsa | branch_loading | percentage_points | 15915/15915 | 2.9365617e-06 | 3.9204567e-07 | 8.3389221e-08 | 3.5057316e-08 |
| pglib_opf_case9591_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.0762565 | 0.19038092 | 0.010923474 | 0.010089528 |
| pglib_opf_case9591_goc__api | veragrid | pypsa | branch_loading | percentage_points | 15915/15915 | 4.2198371e-07 | 3.8056899e-08 | 5.2481063e-09 | 2.6397533e-09 |
