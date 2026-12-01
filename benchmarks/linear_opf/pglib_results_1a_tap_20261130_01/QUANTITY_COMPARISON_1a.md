# Loading, generation, load, angle and generation-cost comparison

Scope: 114 base/API AC grids with fewer than 10,000 buses; SAD and AC/DC grids excluded. Saved results only; no simulations were run for this report. MATPOWER uses MIPS step control with 500 maximum iterations. Failed or non-finite results are excluded independently for each tool pair.

Loading is 100 × max(|P_from|, |P_to|) / source RATE_A. Loading differences are percentage points (pp), not relative percentages. Unrated branches are excluded from loading statistics. Branch angle is theta_from minus theta_to in degrees; comparisons use the saved angles directly, without wrapping differences modulo 360 degrees. Parallel branches retain separate canonical rows.

Generator power is compared per canonical generator and as total generation per bus (including buses with no generators). Bus aggregation distinguishes different allocations among colocated generators from different network injections. Equal marginal costs and matching generation cost support an alternative-optimum interpretation; bus agreement alone does not prove equal costs or network agreement. Served load is input PD minus shedding; GS remains separate. Generation cost is source linear plus constant costs.

Each grid's statistics are the maximum, 99th percentile, 90th percentile and mean absolute difference across corresponding components. Percentiles use linear interpolation. The overview below takes the median of each per-grid statistic, giving every grid equal weight; its final column is the largest individual difference across all grids.

## Overview

| First | Second | Quantity | Units | Grids | Median largest | Median P99 | Median P90 | Median average | Largest overall |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| matpower | pypsa | branch_angle_difference | degrees | 97 | 0.31249776 | 0.023008301 | 0.00058906337 | 0.0013826218 | 33.159044 |
| matpower | pypsa | branch_loading | percentage_points | 97 | 1.0264699e-08 | 1.6027543e-09 | 2.785896e-10 | 1.6313694e-10 | 79.679517 |
| matpower | pypsa | bus_generation | MW | 97 | 3.0373195e-08 | 1.4532034e-09 | 1.6073898e-11 | 2.5516518e-10 | 699.84695 |
| matpower | pypsa | generator_power | MW | 97 | 5.354039e-08 | 1.9592876e-08 | 1.0179519e-09 | 2.7736884e-09 | 719.29874 |
| matpower | pypsa | served_load | MW | 97 | 0 | 0 | 0 | 0 | 0 |
| matpower | veragrid | branch_angle_difference | degrees | 99 | 1.5433801e-09 | 2.1946014e-10 | 4.0122683e-11 | 3.34701e-11 | 22.328093 |
| matpower | veragrid | branch_loading | percentage_points | 99 | 2.1852202e-08 | 3.1807611e-09 | 5.0906721e-10 | 4.6682088e-10 | 76.828621 |
| matpower | veragrid | bus_generation | MW | 99 | 5.3777626e-08 | 1.3958061e-09 | 1.3265744e-11 | 6.9814689e-10 | 485.14279 |
| matpower | veragrid | generator_power | MW | 99 | 2.0092034e-07 | 2.4354694e-08 | 1.0180372e-09 | 1.0564631e-08 | 719.29874 |
| matpower | veragrid | served_load | MW | 99 | 0 | 0 | 0 | 0 | 0 |
| veragrid | pypsa | branch_angle_difference | degrees | 109 | 0.31249776 | 0.024210063 | 0.0021484093 | 0.0015854132 | 33.162327 |
| veragrid | pypsa | branch_loading | percentage_points | 109 | 3.2930796e-09 | 2.5544574e-10 | 3.8089354e-11 | 2.077761e-11 | 100 |
| veragrid | pypsa | bus_generation | MW | 109 | 8.5276497e-09 | 3.6607162e-13 | 0 | 3.5528912e-12 | 1023.5872 |
| veragrid | pypsa | generator_power | MW | 109 | 8.9767127e-09 | 2.5288198e-10 | 9.094947e-14 | 4.7277042e-11 | 1023.5872 |
| veragrid | pypsa | served_load | MW | 109 | 0 | 0 | 0 | 0 | 1.015933 |

## Largest individual component discrepancies

The ten largest discrepancies for each quantity and tool pair are listed below. Names and bus numbers use the canonical imported model. Source branch ratings and angle limits are included in [the outlier CSV](quantity_difference_outliers_1a.csv). A difference between tools is not itself a source-limit violation.

| Case | Component | Location | First | Second | Quantity | First value | Second value | Absolute difference | Units |
|---|---|---|---|---|---|---:|---:|---:|---|
| pglib_opf_case4020_goc__api | gen_129 | bus 2696 | veragrid | pypsa | generator_power | 1972.8589 | 949.27173 | 1023.5872 | MW |
| pglib_opf_case4020_goc__api | 2696 | bus 2696 | veragrid | pypsa | bus_generation | 4118.8589 | 3095.2717 | 1023.5872 | MW |
| pglib_opf_case4020_goc__api | 2775 | bus 2775 | veragrid | pypsa | bus_generation | 2684 | 3600.5 | 916.5 | MW |
| pglib_opf_case60_c | gen_8 | bus 46 | veragrid | pypsa | generator_power | 900 | 10 | 890 | MW |
| pglib_opf_case60_c | 46 | bus 46 | veragrid | pypsa | bus_generation | 900 | 10 | 890 | MW |
| pglib_opf_case1803_snem | 75 | bus 75 | veragrid | pypsa | bus_generation | 0 | 770.40828 | 770.40828 | MW |
| pglib_opf_case1803_snem | gen_38 | bus 75 | veragrid | pypsa | generator_power | 0 | 770.40828 | 770.40828 | MW |
| pglib_opf_case1803_snem | gen_39 | bus 76 | veragrid | pypsa | generator_power | 770.40828 | -0 | 770.40828 | MW |
| pglib_opf_case1803_snem | 76 | bus 76 | veragrid | pypsa | bus_generation | 770.40828 | 0 | 770.40828 | MW |
| pglib_opf_case500_goc__api | gen_80 | bus 395 | matpower | veragrid | generator_power | 785.50999 | 66.211246 | 719.29874 | MW |
| pglib_opf_case500_goc__api | gen_80 | bus 395 | matpower | pypsa | generator_power | 785.50999 | 66.211246 | 719.29874 | MW |
| pglib_opf_case500_goc__api | gen_81 | bus 395 | matpower | veragrid | generator_power | 790.70126 | 1510 | 719.29874 | MW |
| pglib_opf_case500_goc__api | gen_81 | bus 395 | matpower | pypsa | generator_power | 790.70126 | 1510 | 719.29874 | MW |
| pglib_opf_case60_c | 38 | bus 38 | veragrid | pypsa | bus_generation | 10 | 720 | 710 | MW |
| pglib_opf_case60_c | gen_0 | bus 38 | veragrid | pypsa | generator_power | 10 | 720 | 710 | MW |
| pglib_opf_case60_c | gen_8 | bus 46 | matpower | pypsa | generator_power | 709.84695 | 10 | 699.84695 | MW |
| pglib_opf_case60_c | 46 | bus 46 | matpower | pypsa | bus_generation | 709.84695 | 10 | 699.84695 | MW |
| pglib_opf_case60_c | gen_22 | bus 60 | matpower | pypsa | generator_power | 2744.481 | 3400 | 655.51899 | MW |
| pglib_opf_case60_c | 60 | bus 60 | matpower | pypsa | bus_generation | 2744.481 | 3400 | 655.51899 | MW |
| pglib_opf_case4020_goc__api | gen_11 | bus 16 | veragrid | pypsa | generator_power | 1046.4567 | 425.58532 | 620.87136 | MW |
| pglib_opf_case4020_goc__api | 16 | bus 16 | veragrid | pypsa | bus_generation | 1708.4567 | 1087.5853 | 620.87136 | MW |
| pglib_opf_case3012wp_k__api | gen_349 | bus 2810 | veragrid | pypsa | generator_power | 575.0099 | -0 | 575.0099 | MW |
| pglib_opf_case3012wp_k__api | gen_348 | bus 2810 | veragrid | pypsa | generator_power | 0 | 575.0099 | 575.0099 | MW |
| pglib_opf_case60_c | 47 | bus 47 | matpower | veragrid | bus_generation | 495.14279 | 10 | 485.14279 | MW |
| pglib_opf_case60_c | gen_9 | bus 47 | matpower | veragrid | generator_power | 495.14279 | 10 | 485.14279 | MW |
| pglib_opf_case60_c | gen_0 | bus 38 | matpower | veragrid | generator_power | 468.79403 | 10 | 458.79403 | MW |
| pglib_opf_case60_c | 38 | bus 38 | matpower | veragrid | bus_generation | 468.79403 | 10 | 458.79403 | MW |
| pglib_opf_case4020_goc__api | 48 | bus 48 | veragrid | pypsa | bus_generation | 159 | 575.59317 | 416.59317 | MW |
| pglib_opf_case4020_goc__api | gen_59 | bus 48 | veragrid | pypsa | generator_power | 42 | 458.59317 | 416.59317 | MW |
| pglib_opf_case60_c | 60 | bus 60 | matpower | veragrid | bus_generation | 2744.481 | 3150.6464 | 406.16543 | MW |
| pglib_opf_case60_c | gen_22 | bus 60 | matpower | veragrid | generator_power | 2744.481 | 3150.6464 | 406.16543 | MW |
| pglib_opf_case2736sp_k__api | gen_5 | bus 28 | matpower | veragrid | generator_power | 1436.5598 | 1031.1196 | 405.44022 | MW |
| pglib_opf_case2736sp_k__api | gen_5 | bus 28 | matpower | pypsa | generator_power | 1436.5598 | 1031.1196 | 405.44022 | MW |
| pglib_opf_case2736sp_k__api | gen_6 | bus 28 | matpower | veragrid | generator_power | 1436.5598 | 1842 | 405.44021 | MW |
| pglib_opf_case2736sp_k__api | gen_6 | bus 28 | matpower | pypsa | generator_power | 1436.5598 | 1842 | 405.44021 | MW |
| pglib_opf_case60_c | gen_9 | bus 47 | matpower | pypsa | generator_power | 495.14279 | 95.611918 | 399.53087 | MW |
| pglib_opf_case60_c | 47 | bus 47 | matpower | pypsa | bus_generation | 495.14279 | 95.611918 | 399.53087 | MW |
| pglib_opf_case4837_goc__api | 3066 | bus 3066 | matpower | pypsa | bus_generation | 1119.5 | 1517 | 397.5 | MW |
| pglib_opf_case4837_goc__api | 3066 | bus 3066 | matpower | veragrid | bus_generation | 1119.5 | 1517 | 397.5 | MW |
| pglib_opf_case4837_goc__api | gen_123 | bus 3066 | matpower | pypsa | generator_power | 23.5 | 421 | 397.5 | MW |
| pglib_opf_case4837_goc__api | gen_123 | bus 3066 | matpower | veragrid | generator_power | 23.5 | 421 | 397.5 | MW |
| pglib_opf_case1803_snem | 75 | bus 75 | matpower | pypsa | bus_generation | 379.99114 | 770.40828 | 390.41714 | MW |
| pglib_opf_case1803_snem | gen_38 | bus 75 | matpower | pypsa | generator_power | 379.99114 | 770.40828 | 390.41714 | MW |
| pglib_opf_case1803_snem | gen_39 | bus 76 | matpower | pypsa | generator_power | 390.41714 | -0 | 390.41714 | MW |
| pglib_opf_case1803_snem | 76 | bus 76 | matpower | pypsa | bus_generation | 390.41714 | 0 | 390.41714 | MW |
| pglib_opf_case1803_snem | 75 | bus 75 | matpower | veragrid | bus_generation | 379.99114 | 0 | 379.99114 | MW |
| pglib_opf_case1803_snem | gen_38 | bus 75 | matpower | veragrid | generator_power | 379.99114 | 0 | 379.99114 | MW |
| pglib_opf_case1803_snem | gen_39 | bus 76 | matpower | veragrid | generator_power | 390.41714 | 770.40828 | 379.99114 | MW |
| pglib_opf_case1803_snem | 76 | bus 76 | matpower | veragrid | bus_generation | 390.41714 | 770.40828 | 379.99114 | MW |
| pglib_opf_case24_ieee_rts__api | gen_8 | bus 7 | veragrid | pypsa | generator_power | 12.5 | 389.93 | 377.43 | MW |
| pglib_opf_case2000_goc__api | 537 | bus 537 | veragrid | pypsa | bus_generation | 522.6 | 182.13961 | 340.46039 | MW |
| pglib_opf_case2000_goc__api | 536 | bus 536 | veragrid | pypsa | bus_generation | 182.13961 | 522.6 | 340.46039 | MW |
| pglib_opf_case60_c | 40 | bus 40 | matpower | veragrid | bus_generation | 290.88574 | 630 | 339.11426 | MW |
| pglib_opf_case3022_goc | 2273 | bus 2273 | matpower | veragrid | bus_generation | 530.94828 | 864.70258 | 333.75429 | MW |
| pglib_opf_case3022_goc | 2273 | bus 2273 | matpower | pypsa | bus_generation | 530.94828 | 864.70258 | 333.75429 | MW |
| pglib_opf_case3022_goc | 2286 | bus 2286 | matpower | pypsa | bus_generation | 533.75429 | 200 | 333.75429 | MW |
| pglib_opf_case3022_goc | 2286 | bus 2286 | matpower | veragrid | bus_generation | 533.75429 | 200 | 333.75429 | MW |
| pglib_opf_case2383wp_k__api | 1712 | bus 1712 | matpower | veragrid | bus_generation | 384.2221 | 91.642168 | 292.57993 | MW |
| pglib_opf_case60_c | 40 | bus 40 | matpower | pypsa | bus_generation | 290.88574 | 564.36759 | 273.48185 | MW |
| pglib_opf_case4837_goc__api | 3161 | bus 3161 | matpower | pypsa | bus_generation | 1267.5304 | 995 | 272.53036 | MW |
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
| pglib_opf_case60_c | branch_3 | 2 to 24 | matpower | veragrid | branch_loading | 25.634071 | 95.932426 | 70.298355 | pp |
| pglib_opf_case60_c | branch_2 | 2 to 24 | matpower | veragrid | branch_loading | 25.634071 | 95.932426 | 70.298355 | pp |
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
| pglib_opf_case2742_goc__api | branch_3151 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3149 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3150 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3149 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3151 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3150 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3149 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3151 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3150 | 58 to 1984 | matpower | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3149 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3150 | 58 to 1984 | veragrid | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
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
| pglib_opf_case4020_goc__api | load_3109 | bus 3110 | veragrid | pypsa | served_load | 13.494067 | 14.51 | 1.015933 | MW |
| pglib_opf_case57_ieee | load_0 | bus 1 | veragrid | pypsa | served_load | 55 | 55 | 0 | MW |
| pglib_opf_case57_ieee | load_1 | bus 2 | veragrid | pypsa | served_load | 3 | 3 | 0 | MW |
| pglib_opf_case57_ieee | load_2 | bus 3 | veragrid | pypsa | served_load | 41 | 41 | 0 | MW |
| pglib_opf_case57_ieee | load_4 | bus 5 | veragrid | pypsa | served_load | 13 | 13 | 0 | MW |
| pglib_opf_case57_ieee | load_5 | bus 6 | veragrid | pypsa | served_load | 75 | 75 | 0 | MW |
| pglib_opf_case57_ieee | load_7 | bus 8 | veragrid | pypsa | served_load | 150 | 150 | 0 | MW |
| pglib_opf_case57_ieee | load_8 | bus 9 | veragrid | pypsa | served_load | 121 | 121 | 0 | MW |
| pglib_opf_case57_ieee | load_9 | bus 10 | veragrid | pypsa | served_load | 5 | 5 | 0 | MW |
| pglib_opf_case57_ieee | load_11 | bus 12 | veragrid | pypsa | served_load | 377 | 377 | 0 | MW |
| pglib_opf_case588_sdet | load_0 | bus 1 | matpower | pypsa | served_load | 89.79 | 89.79 | 0 | MW |
| pglib_opf_case588_sdet | load_4 | bus 5 | matpower | pypsa | served_load | 32.47 | 32.47 | 0 | MW |
| pglib_opf_case588_sdet | load_14 | bus 15 | matpower | pypsa | served_load | 11 | 11 | 0 | MW |
| pglib_opf_case588_sdet | load_15 | bus 16 | matpower | pypsa | served_load | 5 | 5 | 0 | MW |
| pglib_opf_case588_sdet | load_16 | bus 17 | matpower | pypsa | served_load | 52.71 | 52.71 | 0 | MW |
| pglib_opf_case588_sdet | load_17 | bus 18 | matpower | pypsa | served_load | 6.93 | 6.93 | 0 | MW |
| pglib_opf_case588_sdet | load_18 | bus 19 | matpower | pypsa | served_load | 14.65 | 14.65 | 0 | MW |
| pglib_opf_case588_sdet | load_19 | bus 20 | matpower | pypsa | served_load | 8.14 | 8.14 | 0 | MW |
| pglib_opf_case588_sdet | load_20 | bus 21 | matpower | pypsa | served_load | 14.17 | 14.17 | 0 | MW |
| pglib_opf_case588_sdet | load_21 | bus 22 | matpower | pypsa | served_load | 4.22 | 4.22 | 0 | MW |
| pglib_opf_case57_ieee | load_0 | bus 1 | matpower | veragrid | served_load | 55 | 55 | 0 | MW |
| pglib_opf_case57_ieee | load_1 | bus 2 | matpower | veragrid | served_load | 3 | 3 | 0 | MW |
| pglib_opf_case57_ieee | load_2 | bus 3 | matpower | veragrid | served_load | 41 | 41 | 0 | MW |
| pglib_opf_case57_ieee | load_4 | bus 5 | matpower | veragrid | served_load | 13 | 13 | 0 | MW |
| pglib_opf_case57_ieee | load_5 | bus 6 | matpower | veragrid | served_load | 75 | 75 | 0 | MW |
| pglib_opf_case57_ieee | load_7 | bus 8 | matpower | veragrid | served_load | 150 | 150 | 0 | MW |
| pglib_opf_case57_ieee | load_8 | bus 9 | matpower | veragrid | served_load | 121 | 121 | 0 | MW |
| pglib_opf_case57_ieee | load_9 | bus 10 | matpower | veragrid | served_load | 5 | 5 | 0 | MW |
| pglib_opf_case57_ieee | load_11 | bus 12 | matpower | veragrid | served_load | 377 | 377 | 0 | MW |
| pglib_opf_case57_ieee | load_12 | bus 13 | matpower | veragrid | served_load | 18 | 18 | 0 | MW |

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

[Download all component statistics](quantity_difference_statistics_1a.csv). Raw per-grid arrays and inputs are retained; detailed aligned CSVs are regenerated on demand.

| Case | First | Second | Quantity | Units | Compared/total | Largest | P99 | P90 | Average |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| pglib_opf_case118_ieee | matpower | veragrid | generator_power | MW | 54/54 | 1.5626949e-08 | 1.2280659e-08 | 3.1985792e-09 | 1.0312594e-09 |
| pglib_opf_case118_ieee | matpower | veragrid | bus_generation | MW | 118/118 | 1.5626949e-08 | 8.5535028e-09 | 9.00286e-10 | 4.7193226e-10 |
| pglib_opf_case118_ieee | matpower | veragrid | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee | matpower | veragrid | branch_angle_difference | degrees | 186/186 | 3.4395775e-10 | 3.438849e-10 | 1.4322588e-10 | 5.4145412e-11 |
| pglib_opf_case118_ieee | matpower | veragrid | branch_loading | percentage_points | 186/186 | 4.7198374e-09 | 2.481432e-09 | 1.2067431e-09 | 5.1131264e-10 |
| pglib_opf_case118_ieee | matpower | pypsa | generator_power | MW | 54/54 | 1.5625393e-08 | 1.2279927e-08 | 3.1985792e-09 | 1.0312182e-09 |
| pglib_opf_case118_ieee | matpower | pypsa | bus_generation | MW | 118/118 | 1.5625393e-08 | 8.5533675e-09 | 9.00286e-10 | 4.7191341e-10 |
| pglib_opf_case118_ieee | matpower | pypsa | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee | matpower | pypsa | branch_angle_difference | degrees | 186/186 | 3.4396486e-10 | 3.4393466e-10 | 1.4324897e-10 | 5.415146e-11 |
| pglib_opf_case118_ieee | matpower | pypsa | branch_loading | percentage_points | 186/186 | 4.7193613e-09 | 2.4810427e-09 | 1.20653e-09 | 5.1126986e-10 |
| pglib_opf_case118_ieee | veragrid | pypsa | generator_power | MW | 54/54 | 1.5560886e-12 | 1.1531398e-12 | 0 | 4.5922114e-14 |
| pglib_opf_case118_ieee | veragrid | pypsa | bus_generation | MW | 118/118 | 1.5560886e-12 | 6.7259975e-13 | 0 | 2.1015205e-14 |
| pglib_opf_case118_ieee | veragrid | pypsa | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee | veragrid | pypsa | branch_angle_difference | degrees | 186/186 | 1.9895197e-13 | 1.3288959e-13 | 6.5281114e-14 | 2.9708846e-14 |
| pglib_opf_case118_ieee | veragrid | pypsa | branch_loading | percentage_points | 186/186 | 6.6080474e-13 | 5.5742078e-13 | 2.8776981e-13 | 1.2016162e-13 |
| pglib_opf_case118_ieee__api | matpower | veragrid | generator_power | MW | 54/54 | 1.9583504e-09 | 1.9307943e-09 | 6.8889676e-10 | 2.0383578e-10 |
| pglib_opf_case118_ieee__api | matpower | veragrid | bus_generation | MW | 118/118 | 1.9583504e-09 | 1.8478266e-09 | 2.528493e-10 | 9.3280783e-11 |
| pglib_opf_case118_ieee__api | matpower | veragrid | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 186/186 | 6.2190253e-11 | 4.6150372e-11 | 1.7307461e-11 | 6.3261956e-12 |
| pglib_opf_case118_ieee__api | matpower | veragrid | branch_loading | percentage_points | 186/186 | 5.2388316e-10 | 4.6556638e-10 | 1.5801938e-10 | 6.3103859e-11 |
| pglib_opf_case118_ieee__api | matpower | pypsa | generator_power | MW | 54/54 | 1.9583504e-09 | 1.9311558e-09 | 6.8891381e-10 | 2.0385092e-10 |
| pglib_opf_case118_ieee__api | matpower | pypsa | bus_generation | MW | 118/118 | 1.9583504e-09 | 1.8428267e-09 | 2.507468e-10 | 9.3287707e-11 |
| pglib_opf_case118_ieee__api | matpower | pypsa | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 186/186 | 6.2174266e-11 | 4.6023985e-11 | 1.7322588e-11 | 6.3068614e-12 |
| pglib_opf_case118_ieee__api | matpower | pypsa | branch_loading | percentage_points | 186/186 | 5.2438054e-10 | 4.5702637e-10 | 1.5609114e-10 | 6.2776738e-11 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | generator_power | MW | 54/54 | 4.1836756e-11 | 3.7016434e-11 | 5.4569682e-13 | 1.6635911e-12 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | bus_generation | MW | 118/118 | 4.1836756e-11 | 2.8489922e-11 | 0 | 7.6130439e-13 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 186/186 | 6.297185e-13 | 5.6932237e-13 | 1.8285373e-13 | 7.2172424e-14 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 186/186 | 1.0047074e-11 | 4.1438852e-12 | 1.8223201e-12 | 6.4769128e-13 |
| pglib_opf_case1354_pegase | matpower | veragrid | generator_power | MW | 260/260 | 1.536543e-08 | 4.0522752e-09 | 4.3222111e-10 | 3.0722601e-10 |
| pglib_opf_case1354_pegase | matpower | veragrid | bus_generation | MW | 1354/1354 | 1.536543e-08 | 7.1838683e-10 | 8.0729594e-11 | 5.8994655e-11 |
| pglib_opf_case1354_pegase | matpower | veragrid | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase | matpower | veragrid | branch_angle_difference | degrees | 1991/1991 | 1.1871659e-10 | 2.3063201e-11 | 4.5137227e-12 | 1.8599725e-12 |
| pglib_opf_case1354_pegase | matpower | veragrid | branch_loading | percentage_points | 1991/1991 | 2.965062e-09 | 3.58507e-10 | 5.5017324e-11 | 3.1289604e-11 |
| pglib_opf_case1354_pegase | matpower | pypsa | generator_power | MW | 260/260 | 1.542297e-08 | 3.8227051e-09 | 4.2850946e-10 | 3.0454309e-10 |
| pglib_opf_case1354_pegase | matpower | pypsa | bus_generation | MW | 1354/1354 | 1.542297e-08 | 7.1838683e-10 | 8.0729594e-11 | 5.847947e-11 |
| pglib_opf_case1354_pegase | matpower | pypsa | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase | matpower | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906332 | 0.00055799217 |
| pglib_opf_case1354_pegase | matpower | pypsa | branch_loading | percentage_points | 1991/1991 | 2.965062e-09 | 3.5931702e-10 | 5.5152327e-11 | 3.1251702e-11 |
| pglib_opf_case1354_pegase | veragrid | pypsa | generator_power | MW | 260/260 | 3.3367087e-10 | 9.8412301e-11 | 0 | 3.3627289e-12 |
| pglib_opf_case1354_pegase | veragrid | pypsa | bus_generation | MW | 1354/1354 | 3.3367087e-10 | 1.1368684e-13 | 0 | 6.4572342e-13 |
| pglib_opf_case1354_pegase | veragrid | pypsa | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase | veragrid | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906334 | 0.00055799217 |
| pglib_opf_case1354_pegase | veragrid | pypsa | branch_loading | percentage_points | 1991/1991 | 5.5926819e-11 | 1.4529711e-11 | 2.6911806e-12 | 1.1233026e-12 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | generator_power | MW | 260/260 | 2.5311965e-07 | 6.4818432e-08 | 4.1428479e-09 | 4.1099146e-09 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | bus_generation | MW | 1354/1354 | 2.5311965e-07 | 1.0017363e-08 | 5.1022003e-10 | 7.8920073e-10 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 1991/1991 | 6.0684407e-09 | 1.5994437e-10 | 2.5455194e-11 | 1.3813898e-11 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | branch_loading | percentage_points | 1991/1991 | 8.9787543e-08 | 2.8416365e-09 | 3.1562308e-10 | 2.5013075e-10 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | generator_power | MW | 260/260 | 2.5311783e-07 | 6.4814959e-08 | 4.1428479e-09 | 4.1093056e-09 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | bus_generation | MW | 1354/1354 | 2.5311783e-07 | 1.0017378e-08 | 5.1022003e-10 | 7.890838e-10 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906337 | 0.00055799217 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | branch_loading | percentage_points | 1991/1991 | 8.978753e-08 | 2.842016e-09 | 3.1586467e-10 | 2.5010516e-10 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | generator_power | MW | 260/260 | 1.1453949e-10 | 1.1312977e-11 | 2.8421709e-14 | 7.7558131e-13 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | bus_generation | MW | 1354/1354 | 1.1453949e-10 | 1.8189894e-12 | 0 | 1.4892994e-13 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906334 | 0.00055799217 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 1991/1991 | 1.0802026e-11 | 3.126388e-12 | 7.8159701e-13 | 3.0400829e-13 |
| pglib_opf_case14_ieee | matpower | veragrid | generator_power | MW | 5/5 | 5.8456439e-10 | 5.8455583e-10 | 5.8447877e-10 | 2.3378295e-10 |
| pglib_opf_case14_ieee | matpower | veragrid | bus_generation | MW | 14/14 | 5.8456439e-10 | 5.8453656e-10 | 4.0904524e-10 | 8.349391e-11 |
| pglib_opf_case14_ieee | matpower | veragrid | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee | matpower | veragrid | branch_angle_difference | degrees | 20/20 | 1.6603607e-11 | 1.5746675e-11 | 5.2676974e-12 | 2.1521493e-12 |
| pglib_opf_case14_ieee | matpower | veragrid | branch_loading | percentage_points | 20/20 | 1.0376056e-10 | 9.8093125e-11 | 3.2710545e-11 | 1.337801e-11 |
| pglib_opf_case14_ieee | matpower | pypsa | generator_power | MW | 5/5 | 5.8456439e-10 | 5.8456037e-10 | 5.8452425e-10 | 2.3380568e-10 |
| pglib_opf_case14_ieee | matpower | pypsa | bus_generation | MW | 14/14 | 5.8456439e-10 | 5.8455134e-10 | 4.0912482e-10 | 8.350203e-11 |
| pglib_opf_case14_ieee | matpower | pypsa | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee | matpower | pypsa | branch_angle_difference | degrees | 20/20 | 1.6606272e-11 | 1.5748833e-11 | 5.2704952e-12 | 2.1515553e-12 |
| pglib_opf_case14_ieee | matpower | pypsa | branch_loading | percentage_points | 20/20 | 1.0377477e-10 | 9.8108686e-11 | 3.2706282e-11 | 1.3378587e-11 |
| pglib_opf_case14_ieee | veragrid | pypsa | generator_power | MW | 5/5 | 1.1368684e-13 | 1.0913936e-13 | 6.8212103e-14 | 2.2737368e-14 |
| pglib_opf_case14_ieee | veragrid | pypsa | bus_generation | MW | 14/14 | 1.1368684e-13 | 9.8907549e-14 | 0 | 8.1204884e-15 |
| pglib_opf_case14_ieee | veragrid | pypsa | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee | veragrid | pypsa | branch_angle_difference | degrees | 20/20 | 3.5527137e-14 | 3.1603609e-14 | 1.1479706e-14 | 6.3948358e-15 |
| pglib_opf_case14_ieee | veragrid | pypsa | branch_loading | percentage_points | 20/20 | 7.0166095e-14 | 6.864731e-14 | 5.7376326e-14 | 1.9806379e-14 |
| pglib_opf_case14_ieee__api | matpower | veragrid | generator_power | MW | 5/5 | 1.0183214e-09 | 1.018293e-09 | 1.0180372e-09 | 4.0718646e-10 |
| pglib_opf_case14_ieee__api | matpower | veragrid | bus_generation | MW | 14/14 | 1.0183214e-09 | 1.0182291e-09 | 7.1232762e-10 | 1.4542374e-10 |
| pglib_opf_case14_ieee__api | matpower | veragrid | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 20/20 | 2.8915537e-11 | 2.7421052e-11 | 9.1857189e-12 | 3.7507775e-12 |
| pglib_opf_case14_ieee__api | matpower | veragrid | branch_loading | percentage_points | 20/20 | 1.8071233e-10 | 1.7082606e-10 | 5.7011817e-11 | 2.3308289e-11 |
| pglib_opf_case14_ieee__api | matpower | pypsa | generator_power | MW | 5/5 | 1.0181793e-09 | 1.0181566e-09 | 1.0179519e-09 | 4.0715804e-10 |
| pglib_opf_case14_ieee__api | matpower | pypsa | bus_generation | MW | 14/14 | 1.0181793e-09 | 1.0181054e-09 | 7.1232762e-10 | 1.4541359e-10 |
| pglib_opf_case14_ieee__api | matpower | pypsa | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 20/20 | 2.8919089e-11 | 2.742528e-11 | 9.1840313e-12 | 3.7487684e-12 |
| pglib_opf_case14_ieee__api | matpower | pypsa | branch_loading | percentage_points | 20/20 | 1.8071233e-10 | 1.7083146e-10 | 5.698908e-11 | 2.3305247e-11 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | generator_power | MW | 5/5 | 1.4210855e-13 | 1.3642421e-13 | 8.5265128e-14 | 2.8421709e-14 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | bus_generation | MW | 14/14 | 1.4210855e-13 | 1.2363444e-13 | 0 | 1.0150611e-14 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 20/20 | 4.7961635e-14 | 4.3067772e-14 | 2.160494e-14 | 1.2090759e-14 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 20/20 | 1.6342483e-13 | 1.5532464e-13 | 1.1439738e-13 | 4.1056047e-14 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | generator_power | MW | 12/12 | 2.0547049e-08 | 1.9590089e-08 | 1.1426499e-08 | 5.1638377e-09 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | bus_generation | MW | 162/162 | 2.0547049e-08 | 9.2798081e-09 | 0 | 3.825065e-10 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | branch_angle_difference | degrees | 284/284 | 6.3843775e-10 | 2.3688985e-10 | 8.426024e-11 | 3.0400876e-11 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | branch_loading | percentage_points | 284/284 | 1.0273538e-08 | 2.7399189e-09 | 6.8456156e-10 | 3.2027671e-10 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | generator_power | MW | 12/12 | 2.052937e-08 | 1.9592876e-08 | 1.1578032e-08 | 5.1750501e-09 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | bus_generation | MW | 162/162 | 2.052937e-08 | 9.3454724e-09 | 0 | 3.8333704e-10 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | branch_angle_difference | degrees | 284/284 | 6.3784089e-10 | 2.3657173e-10 | 8.4255165e-11 | 3.0336629e-11 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | branch_loading | percentage_points | 284/284 | 1.0264699e-08 | 2.7368324e-09 | 6.8148598e-10 | 3.1933049e-10 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | generator_power | MW | 12/12 | 1.6837021e-10 | 1.517941e-10 | 1.7547563e-11 | 1.6887232e-11 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | bus_generation | MW | 162/162 | 1.6837021e-10 | 1.688079e-11 | 0 | 1.2509061e-12 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | branch_angle_difference | degrees | 284/284 | 1.3420376e-12 | 1.1488499e-12 | 5.072387e-13 | 1.6543546e-13 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | branch_loading | percentage_points | 284/284 | 2.0612845e-11 | 1.5615864e-11 | 5.357137e-12 | 2.2538865e-12 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | generator_power | MW | 12/12 | 2.7234819e-09 | 2.6251976e-09 | 1.7839596e-09 | 8.2593376e-10 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | bus_generation | MW | 162/162 | 2.7234819e-09 | 1.549212e-09 | 0 | 6.1180278e-11 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | branch_angle_difference | degrees | 284/284 | 5.049472e-11 | 2.4820223e-11 | 8.8785646e-12 | 3.7939186e-12 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | branch_loading | percentage_points | 284/284 | 7.3573858e-10 | 3.7796008e-10 | 1.0238324e-10 | 4.7706781e-11 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | generator_power | MW | 12/12 | 2.9046987e-09 | 2.7684538e-09 | 1.636468e-09 | 8.2830697e-10 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | bus_generation | MW | 162/162 | 2.9046987e-09 | 1.4852989e-09 | 0 | 6.1356072e-11 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | branch_angle_difference | degrees | 284/284 | 5.1184834e-11 | 2.4671475e-11 | 8.9301899e-12 | 3.7367764e-12 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | branch_loading | percentage_points | 284/284 | 7.3573858e-10 | 3.5048065e-10 | 1.0774117e-10 | 4.6519765e-11 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | generator_power | MW | 12/12 | 1.8121682e-10 | 1.7930972e-10 | 1.4858301e-10 | 2.9705423e-11 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | bus_generation | MW | 162/162 | 1.8121682e-10 | 7.0570536e-11 | 0 | 2.2004017e-12 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | branch_angle_difference | degrees | 284/284 | 1.8776092e-12 | 1.386331e-12 | 5.5973004e-13 | 2.0331082e-13 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | branch_loading | percentage_points | 284/284 | 3.3107739e-11 | 2.1467308e-11 | 6.7487349e-12 | 2.4309468e-12 |
| pglib_opf_case179_goc | matpower | veragrid | generator_power | MW | 29/29 | 1.139324e-07 | 1.0314397e-07 | 3.0364345e-08 | 1.0564631e-08 |
| pglib_opf_case179_goc | matpower | veragrid | bus_generation | MW | 179/179 | 1.139324e-07 | 4.6159202e-08 | 1.4597049e-09 | 1.7115882e-09 |
| pglib_opf_case179_goc | matpower | veragrid | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc | matpower | veragrid | branch_angle_difference | degrees | 263/263 | 1.6074004e-09 | 5.8821154e-10 | 2.2415847e-10 | 8.1804108e-11 |
| pglib_opf_case179_goc | matpower | veragrid | branch_loading | percentage_points | 263/263 | 8.7353129e-09 | 3.2038463e-09 | 1.226033e-09 | 4.5424549e-10 |
| pglib_opf_case179_goc | matpower | pypsa | generator_power | MW | 29/29 | 1.1388602e-07 | 1.0311058e-07 | 3.0371996e-08 | 1.0561202e-08 |
| pglib_opf_case179_goc | matpower | pypsa | bus_generation | MW | 179/179 | 1.1388602e-07 | 4.615925e-08 | 1.4597049e-09 | 1.7110328e-09 |
| pglib_opf_case179_goc | matpower | pypsa | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc | matpower | pypsa | branch_angle_difference | degrees | 263/263 | 1.607102e-09 | 5.8553486e-10 | 2.2413147e-10 | 8.1804804e-11 |
| pglib_opf_case179_goc | matpower | pypsa | branch_loading | percentage_points | 263/263 | 8.7353129e-09 | 3.2007898e-09 | 1.224862e-09 | 4.539624e-10 |
| pglib_opf_case179_goc | veragrid | pypsa | generator_power | MW | 29/29 | 1.0845724e-10 | 9.2413757e-11 | 1.6916601e-11 | 7.6954228e-12 |
| pglib_opf_case179_goc | veragrid | pypsa | bus_generation | MW | 179/179 | 1.0845724e-10 | 4.7434696e-11 | 0 | 1.2467445e-12 |
| pglib_opf_case179_goc | veragrid | pypsa | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc | veragrid | pypsa | branch_angle_difference | degrees | 263/263 | 4.057199e-12 | 2.5564617e-12 | 7.3114848e-13 | 3.0868441e-13 |
| pglib_opf_case179_goc | veragrid | pypsa | branch_loading | percentage_points | 263/263 | 2.2694735e-11 | 7.6556717e-12 | 1.5901946e-12 | 8.6585397e-13 |
| pglib_opf_case179_goc__api | matpower | veragrid | generator_power | MW | 29/29 | 3.175137e-07 | 3.155569e-07 | 4.2071906e-08 | 3.0338064e-08 |
| pglib_opf_case179_goc__api | matpower | veragrid | bus_generation | MW | 179/179 | 3.175137e-07 | 1.3546984e-07 | 3.4845215e-09 | 4.9151053e-09 |
| pglib_opf_case179_goc__api | matpower | veragrid | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc__api | matpower | veragrid | branch_angle_difference | degrees | 263/263 | 1.245435e-08 | 1.9111014e-09 | 1.099418e-10 | 1.129598e-10 |
| pglib_opf_case179_goc__api | matpower | veragrid | branch_loading | percentage_points | 263/263 | 6.7800826e-08 | 9.908346e-09 | 6.3217414e-10 | 6.9205233e-10 |
| pglib_opf_case179_goc__api | matpower | pypsa | generator_power | MW | 29/29 | 3.1751733e-07 | 3.1555977e-07 | 4.2064357e-08 | 3.0337452e-08 |
| pglib_opf_case179_goc__api | matpower | pypsa | bus_generation | MW | 179/179 | 3.1751733e-07 | 1.3546117e-07 | 3.4845215e-09 | 4.9150061e-09 |
| pglib_opf_case179_goc__api | matpower | pypsa | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc__api | matpower | pypsa | branch_angle_difference | degrees | 263/263 | 1.2453704e-08 | 1.910703e-09 | 1.0981834e-10 | 1.1282613e-10 |
| pglib_opf_case179_goc__api | matpower | pypsa | branch_loading | percentage_points | 263/263 | 6.7800826e-08 | 9.9077337e-09 | 6.3217573e-10 | 6.920225e-10 |
| pglib_opf_case179_goc__api | veragrid | pypsa | generator_power | MW | 29/29 | 1.1368684e-11 | 1.0031727e-11 | 3.8006931e-12 | 1.1806035e-12 |
| pglib_opf_case179_goc__api | veragrid | pypsa | bus_generation | MW | 179/179 | 1.1368684e-11 | 4.9228532e-12 | 0 | 1.9127096e-13 |
| pglib_opf_case179_goc__api | veragrid | pypsa | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 263/263 | 3.8156145e-12 | 3.0998848e-12 | 8.9173113e-13 | 4.2287525e-13 |
| pglib_opf_case179_goc__api | veragrid | pypsa | branch_loading | percentage_points | 263/263 | 1.6200374e-12 | 6.5902839e-13 | 2.1422863e-13 | 9.1379639e-14 |
| pglib_opf_case1803_snem | matpower | veragrid | generator_power | MW | 230/230 | 379.99114 | 235.81368 | 36.962343 | 14.76635 |
| pglib_opf_case1803_snem | matpower | veragrid | bus_generation | MW | 1803/1803 | 379.99114 | 49.641968 | 2.9343017e-11 | 1.883672 |
| pglib_opf_case1803_snem | matpower | veragrid | served_load | MW | 849/849 | 0 | 0 | 0 | 0 |
| pglib_opf_case1803_snem | matpower | veragrid | branch_angle_difference | degrees | 2795/2795 | 10.563326 | 4.5481207 | 0.017220429 | 0.15370249 |
| pglib_opf_case1803_snem | matpower | veragrid | branch_loading | percentage_points | 2795/2795 | 55.345246 | 27.398063 | 0.89118388 | 1.1766748 |
| pglib_opf_case1803_snem | matpower | pypsa | generator_power | MW | 230/230 | 390.41714 | 235.42384 | 34.865159 | 14.782664 |
| pglib_opf_case1803_snem | matpower | pypsa | bus_generation | MW | 1803/1803 | 390.41714 | 49.650291 | 2.9343017e-11 | 1.885753 |
| pglib_opf_case1803_snem | matpower | pypsa | served_load | MW | 849/849 | 0 | 0 | 0 | 0 |
| pglib_opf_case1803_snem | matpower | pypsa | branch_angle_difference | degrees | 2795/2795 | 9.064964 | 4.0486618 | 0.017302854 | 0.13395686 |
| pglib_opf_case1803_snem | matpower | pypsa | branch_loading | percentage_points | 2795/2795 | 79.679517 | 25.439051 | 0.6126952 | 1.0212861 |
| pglib_opf_case1803_snem | veragrid | pypsa | generator_power | MW | 230/230 | 770.40828 | 271.36882 | 39.864713 | 16.978829 |
| pglib_opf_case1803_snem | veragrid | pypsa | bus_generation | MW | 1803/1803 | 770.40828 | 40 | 0 | 2.1659072 |
| pglib_opf_case1803_snem | veragrid | pypsa | served_load | MW | 849/849 | 0 | 0 | 0 | 0 |
| pglib_opf_case1803_snem | veragrid | pypsa | branch_angle_difference | degrees | 2795/2795 | 18.357824 | 6.2574251 | 2.4196423e-11 | 0.17807795 |
| pglib_opf_case1803_snem | veragrid | pypsa | branch_loading | percentage_points | 2795/2795 | 100 | 35.941488 | 1.5837145e-10 | 1.1935305 |
| pglib_opf_case1803_snem__api | matpower | veragrid | generator_power | MW | 0/230 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | veragrid | bus_generation | MW | 0/1803 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | veragrid | served_load | MW | 0/849 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | veragrid | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | veragrid | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | generator_power | MW | 0/230 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | bus_generation | MW | 0/1803 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | served_load | MW | 0/849 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | generator_power | MW | 0/230 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | bus_generation | MW | 0/1803 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | served_load | MW | 0/849 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1888_rte | matpower | veragrid | generator_power | MW | 290/290 | 2.0092034e-07 | 2.141682e-08 | 7.4136395e-10 | 1.8812934e-09 |
| pglib_opf_case1888_rte | matpower | veragrid | bus_generation | MW | 1888/1888 | 2.0092034e-07 | 1.4532034e-09 | 7.07713e-11 | 2.8877949e-10 |
| pglib_opf_case1888_rte | matpower | veragrid | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte | matpower | veragrid | branch_angle_difference | degrees | 2531/2531 | 3.4992622e-09 | 2.1421225e-10 | 3.11281e-11 | 1.6522911e-11 |
| pglib_opf_case1888_rte | matpower | veragrid | branch_loading | percentage_points | 2531/2531 | 1.846697e-08 | 1.8743229e-09 | 3.3355008e-10 | 1.6135219e-10 |
| pglib_opf_case1888_rte | matpower | pypsa | generator_power | MW | 290/290 | 1.9794197e-07 | 2.141682e-08 | 7.4136395e-10 | 1.8710221e-09 |
| pglib_opf_case1888_rte | matpower | pypsa | bus_generation | MW | 1888/1888 | 1.9794197e-07 | 1.4532034e-09 | 7.07713e-11 | 2.872018e-10 |
| pglib_opf_case1888_rte | matpower | pypsa | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte | matpower | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte | matpower | pypsa | branch_loading | percentage_points | 2531/2531 | 1.8193212e-08 | 1.8559243e-09 | 3.2810732e-10 | 1.6037834e-10 |
| pglib_opf_case1888_rte | veragrid | pypsa | generator_power | MW | 290/290 | 2.9783678e-09 | 2.2737368e-13 | 7.1054274e-15 | 1.0279457e-11 |
| pglib_opf_case1888_rte | veragrid | pypsa | bus_generation | MW | 1888/1888 | 2.9783678e-09 | 3.2116532e-14 | 0 | 1.5789421e-12 |
| pglib_opf_case1888_rte | veragrid | pypsa | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte | veragrid | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte | veragrid | pypsa | branch_loading | percentage_points | 2531/2531 | 2.7375791e-10 | 5.3872107e-11 | 1.412559e-11 | 5.0629317e-12 |
| pglib_opf_case1888_rte__api | matpower | veragrid | generator_power | MW | 290/290 | 2.2764507e-07 | 8.2577446e-09 | 7.3093673e-10 | 1.8370967e-09 |
| pglib_opf_case1888_rte__api | matpower | veragrid | bus_generation | MW | 1888/1888 | 2.2764507e-07 | 1.3958061e-09 | 9.068799e-11 | 2.8176159e-10 |
| pglib_opf_case1888_rte__api | matpower | veragrid | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte__api | matpower | veragrid | branch_angle_difference | degrees | 2531/2531 | 1.6855916e-08 | 3.4866638e-10 | 2.7535307e-11 | 2.7140336e-11 |
| pglib_opf_case1888_rte__api | matpower | veragrid | branch_loading | percentage_points | 2531/2531 | 8.9105185e-08 | 3.4390192e-09 | 2.8603608e-10 | 2.4596858e-10 |
| pglib_opf_case1888_rte__api | matpower | pypsa | generator_power | MW | 290/290 | 2.2764507e-07 | 8.2591328e-09 | 7.3093673e-10 | 1.83887e-09 |
| pglib_opf_case1888_rte__api | matpower | pypsa | bus_generation | MW | 1888/1888 | 2.2764507e-07 | 1.3957765e-09 | 9.06482e-11 | 2.8203396e-10 |
| pglib_opf_case1888_rte__api | matpower | pypsa | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte__api | matpower | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte__api | matpower | pypsa | branch_loading | percentage_points | 2531/2531 | 8.9368999e-08 | 3.4474032e-09 | 2.8595437e-10 | 2.4597014e-10 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | generator_power | MW | 290/290 | 5.5136695e-10 | 2.7280294e-11 | 1.1937118e-13 | 2.4019438e-12 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | bus_generation | MW | 1888/1888 | 5.5136695e-10 | 2.2737368e-13 | 0 | 3.6894264e-13 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | branch_loading | percentage_points | 2531/2531 | 2.6381386e-10 | 2.8497027e-11 | 6.0911276e-12 | 2.3922496e-12 |
| pglib_opf_case1951_rte | matpower | veragrid | generator_power | MW | 366/366 | 2.8080507e-09 | 1.1681392e-09 | 2.5586466e-10 | 1.1942244e-10 |
| pglib_opf_case1951_rte | matpower | veragrid | bus_generation | MW | 1951/1951 | 2.8080507e-09 | 4.1913895e-10 | 4.62137e-11 | 2.2219484e-11 |
| pglib_opf_case1951_rte | matpower | veragrid | served_load | MW | 1015/1015 | 0 | 0 | 0 | 0 |
| pglib_opf_case1951_rte | matpower | veragrid | branch_angle_difference | degrees | 2596/2596 | 2.3540014e-10 | 3.6897008e-11 | 3.4769965e-12 | 2.0620479e-12 |
| pglib_opf_case1951_rte | matpower | veragrid | branch_loading | percentage_points | 2596/2596 | 1.2660522e-09 | 2.1208439e-10 | 3.9980019e-11 | 1.7617893e-11 |
| pglib_opf_case1951_rte | matpower | pypsa | generator_power | MW | 366/366 | 2.8080507e-09 | 1.1681392e-09 | 2.6240343e-10 | 1.199195e-10 |
| pglib_opf_case1951_rte | matpower | pypsa | bus_generation | MW | 1951/1951 | 2.8080507e-09 | 4.1913895e-10 | 4.62137e-11 | 2.231273e-11 |
| pglib_opf_case1951_rte | matpower | pypsa | served_load | MW | 1015/1015 | 0 | 0 | 0 | 0 |
| pglib_opf_case1951_rte | matpower | pypsa | branch_angle_difference | degrees | 2596/2596 | 9.95 | 0.33247641 | 0.019402237 | 0.022911238 |
| pglib_opf_case1951_rte | matpower | pypsa | branch_loading | percentage_points | 2596/2596 | 1.2660522e-09 | 2.166511e-10 | 3.9380055e-11 | 1.752416e-11 |
| pglib_opf_case1951_rte | veragrid | pypsa | generator_power | MW | 366/366 | 1.825704e-10 | 1.1368684e-13 | 8.8817842e-16 | 5.0424055e-13 |
| pglib_opf_case1951_rte | veragrid | pypsa | bus_generation | MW | 1951/1951 | 1.825704e-10 | 4.2632564e-14 | 0 | 9.4593562e-14 |
| pglib_opf_case1951_rte | veragrid | pypsa | served_load | MW | 1015/1015 | 0 | 0 | 0 | 0 |
| pglib_opf_case1951_rte | veragrid | pypsa | branch_angle_difference | degrees | 2596/2596 | 9.95 | 0.33247641 | 0.019402237 | 0.022911238 |
| pglib_opf_case1951_rte | veragrid | pypsa | branch_loading | percentage_points | 2596/2596 | 1.8441426e-10 | 1.4376056e-11 | 3.0581648e-12 | 1.4789066e-12 |
| pglib_opf_case1951_rte__api | matpower | veragrid | generator_power | MW | 0/366 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | veragrid | bus_generation | MW | 0/1951 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | veragrid | served_load | MW | 0/1015 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | veragrid | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | veragrid | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | generator_power | MW | 0/366 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | bus_generation | MW | 0/1951 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | served_load | MW | 0/1015 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | generator_power | MW | 0/366 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | bus_generation | MW | 0/1951 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | served_load | MW | 0/1015 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case197_snem | matpower | veragrid | generator_power | MW | 35/35 | 112.87383 | 110.26388 | 63.273079 | 28.56833 |
| pglib_opf_case197_snem | matpower | veragrid | bus_generation | MW | 197/197 | 112.87383 | 99.700086 | 19.65424 | 5.0755916 |
| pglib_opf_case197_snem | matpower | veragrid | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem | matpower | veragrid | branch_angle_difference | degrees | 286/286 | 7.3692936 | 5.3150539 | 2.3855456 | 0.58303332 |
| pglib_opf_case197_snem | matpower | veragrid | branch_loading | percentage_points | 286/286 | 37.25209 | 29.10471 | 15.709972 | 4.2180715 |
| pglib_opf_case197_snem | matpower | pypsa | generator_power | MW | 35/35 | 105.1975 | 103.61844 | 47.257967 | 27.341463 |
| pglib_opf_case197_snem | matpower | pypsa | bus_generation | MW | 197/197 | 105.1975 | 99.514314 | 19.757897 | 4.8576203 |
| pglib_opf_case197_snem | matpower | pypsa | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem | matpower | pypsa | branch_angle_difference | degrees | 286/286 | 8.0038679 | 5.7030654 | 2.830367 | 0.73788671 |
| pglib_opf_case197_snem | matpower | pypsa | branch_loading | percentage_points | 286/286 | 38.981699 | 36.949869 | 19.265101 | 5.3321232 |
| pglib_opf_case197_snem | veragrid | pypsa | generator_power | MW | 35/35 | 170 | 163.2 | 46 | 15.428571 |
| pglib_opf_case197_snem | veragrid | pypsa | bus_generation | MW | 197/197 | 170 | 73.2 | 0 | 2.7411168 |
| pglib_opf_case197_snem | veragrid | pypsa | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem | veragrid | pypsa | branch_angle_difference | degrees | 286/286 | 9.7931825 | 6.4409053 | 0.9799557 | 0.3718675 |
| pglib_opf_case197_snem | veragrid | pypsa | branch_loading | percentage_points | 286/286 | 49.50495 | 40.263427 | 9.2487532 | 2.7756658 |
| pglib_opf_case197_snem__api | matpower | veragrid | generator_power | MW | 35/35 | 100.18752 | 99.887161 | 5.4376414e-10 | 5.7250013 |
| pglib_opf_case197_snem__api | matpower | veragrid | bus_generation | MW | 197/197 | 100.18752 | 4.8202448 | 1.4181145e-10 | 1.0171322 |
| pglib_opf_case197_snem__api | matpower | veragrid | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem__api | matpower | veragrid | branch_angle_difference | degrees | 286/286 | 9.8497675 | 1.8636217 | 0.054817246 | 0.097088396 |
| pglib_opf_case197_snem__api | matpower | veragrid | branch_loading | percentage_points | 286/286 | 54.864147 | 17.626925 | 0.68955565 | 0.83353365 |
| pglib_opf_case197_snem__api | matpower | pypsa | generator_power | MW | 35/35 | 40.826329 | 40.446691 | 5.4376917e-10 | 2.3329331 |
| pglib_opf_case197_snem__api | matpower | pypsa | bus_generation | MW | 197/197 | 40.826329 | 2.6603093 | 1.4181145e-10 | 0.4144805 |
| pglib_opf_case197_snem__api | matpower | pypsa | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem__api | matpower | pypsa | branch_angle_difference | degrees | 286/286 | 3.938727 | 0.74685783 | 0.02403725 | 0.039691474 |
| pglib_opf_case197_snem__api | matpower | pypsa | branch_loading | percentage_points | 286/286 | 21.939086 | 7.1356529 | 0.34259846 | 0.3582715 |
| pglib_opf_case197_snem__api | veragrid | pypsa | generator_power | MW | 35/35 | 141.01385 | 140.33385 | 8.3344442e-14 | 8.0579344 |
| pglib_opf_case197_snem__api | veragrid | pypsa | bus_generation | MW | 197/197 | 141.01385 | 7.4805541 | 0 | 1.4316127 |
| pglib_opf_case197_snem__api | veragrid | pypsa | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem__api | veragrid | pypsa | branch_angle_difference | degrees | 286/286 | 13.788494 | 2.6104795 | 0.080719905 | 0.13677987 |
| pglib_opf_case197_snem__api | veragrid | pypsa | branch_loading | percentage_points | 286/286 | 76.803233 | 24.762578 | 1.0088925 | 1.1191205 |
| pglib_opf_case2000_goc | matpower | veragrid | generator_power | MW | 238/238 | 1.5044463e-08 | 9.8586412e-09 | 8.2680884e-10 | 4.9050037e-10 |
| pglib_opf_case2000_goc | matpower | veragrid | bus_generation | MW | 2000/2000 | 1.5044463e-08 | 1.3643842e-09 | 0 | 5.8079823e-11 |
| pglib_opf_case2000_goc | matpower | veragrid | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc | matpower | veragrid | branch_angle_difference | degrees | 3633/3633 | 9.1095886e-10 | 4.2721382e-11 | 1.0476731e-11 | 5.3435747e-12 |
| pglib_opf_case2000_goc | matpower | veragrid | branch_loading | percentage_points | 3633/3633 | 9.3116874e-09 | 9.2598668e-10 | 2.6150389e-10 | 1.1397645e-10 |
| pglib_opf_case2000_goc | matpower | pypsa | generator_power | MW | 238/238 | 1.6408848e-08 | 8.887294e-09 | 8.267989e-10 | 4.8203208e-10 |
| pglib_opf_case2000_goc | matpower | pypsa | bus_generation | MW | 2000/2000 | 1.6408848e-08 | 1.3643842e-09 | 0 | 5.7072093e-11 |
| pglib_opf_case2000_goc | matpower | pypsa | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc | matpower | pypsa | branch_angle_difference | degrees | 3633/3633 | 9.0985663e-10 | 4.0534343e-11 | 1.0418355e-11 | 5.112071e-12 |
| pglib_opf_case2000_goc | matpower | pypsa | branch_loading | percentage_points | 3633/3633 | 9.3146717e-09 | 8.9591197e-10 | 2.479255e-10 | 1.0596122e-10 |
| pglib_opf_case2000_goc | veragrid | pypsa | generator_power | MW | 238/238 | 3.3800802e-09 | 4.6327386e-14 | 1.7763568e-15 | 1.9936518e-11 |
| pglib_opf_case2000_goc | veragrid | pypsa | bus_generation | MW | 2000/2000 | 3.3800802e-09 | 3.5882408e-15 | 0 | 2.3724462e-12 |
| pglib_opf_case2000_goc | veragrid | pypsa | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc | veragrid | pypsa | branch_angle_difference | degrees | 3633/3633 | 7.5752293e-11 | 1.5130857e-11 | 2.9079406e-12 | 1.381419e-12 |
| pglib_opf_case2000_goc | veragrid | pypsa | branch_loading | percentage_points | 3633/3633 | 1.2644747e-09 | 3.0942545e-10 | 4.041496e-11 | 2.077761e-11 |
| pglib_opf_case2000_goc__api | matpower | veragrid | generator_power | MW | 238/238 | 183.65685 | 159.49425 | 1.3046451e-08 | 7.0435136 |
| pglib_opf_case2000_goc__api | matpower | veragrid | bus_generation | MW | 2000/2000 | 183.65685 | 4.259513e-09 | 0 | 0.34315111 |
| pglib_opf_case2000_goc__api | matpower | veragrid | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc__api | matpower | veragrid | branch_angle_difference | degrees | 3633/3633 | 2.0576105 | 1.5685536e-10 | 2.0275781e-11 | 0.0015049506 |
| pglib_opf_case2000_goc__api | matpower | veragrid | branch_loading | percentage_points | 3633/3633 | 35.142911 | 4.4227738e-09 | 3.9625547e-10 | 0.026573978 |
| pglib_opf_case2000_goc__api | matpower | pypsa | generator_power | MW | 238/238 | 156.80354 | 144.34399 | 1.3046451e-08 | 6.649967 |
| pglib_opf_case2000_goc__api | matpower | pypsa | bus_generation | MW | 2000/2000 | 156.80354 | 4.2594135e-09 | 0 | 0.29631906 |
| pglib_opf_case2000_goc__api | matpower | pypsa | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc__api | matpower | pypsa | branch_angle_difference | degrees | 3633/3633 | 1.7567578 | 1.5145808e-10 | 2.0471669e-11 | 0.001295188 |
| pglib_opf_case2000_goc__api | matpower | pypsa | branch_loading | percentage_points | 3633/3633 | 30.004504 | 4.4290505e-09 | 3.9456722e-10 | 0.022839902 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | generator_power | MW | 238/238 | 340.46039 | 299.00977 | 1.1368684e-13 | 5.3736989 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | bus_generation | MW | 2000/2000 | 340.46039 | 2.2879476e-13 | 0 | 0.63947017 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 3633/3633 | 3.8143682 | 9.8449315e-12 | 2.2188473e-12 | 0.0028001386 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | branch_loading | percentage_points | 3633/3633 | 65.147415 | 1.3168375e-10 | 3.3547565e-11 | 0.049413879 |
| pglib_opf_case200_activ | matpower | veragrid | generator_power | MW | 38/38 | 8.7616172e-09 | 5.6298297e-09 | 2.9732412e-10 | 4.6123306e-10 |
| pglib_opf_case200_activ | matpower | veragrid | bus_generation | MW | 200/200 | 8.7616172e-09 | 2.9732661e-10 | 2.9732219e-10 | 8.7634282e-11 |
| pglib_opf_case200_activ | matpower | veragrid | served_load | MW | 108/108 | 0 | 0 | 0 | 0 |
| pglib_opf_case200_activ | matpower | veragrid | branch_angle_difference | degrees | 245/245 | 2.9031377e-10 | 1.0559844e-10 | 3.6993342e-11 | 1.4914894e-11 |
| pglib_opf_case200_activ | matpower | veragrid | branch_loading | percentage_points | 245/245 | 3.0043648e-09 | 1.3708602e-09 | 4.414531e-10 | 1.9011473e-10 |
| pglib_opf_case200_activ | matpower | pypsa | generator_power | MW | 38/38 | 8.7616741e-09 | 5.6298655e-09 | 2.9732412e-10 | 4.6123462e-10 |
| pglib_opf_case200_activ | matpower | pypsa | bus_generation | MW | 200/200 | 8.7616741e-09 | 2.9732661e-10 | 2.9732241e-10 | 8.7634578e-11 |
| pglib_opf_case200_activ | matpower | pypsa | served_load | MW | 108/108 | 0 | 0 | 0 | 0 |
| pglib_opf_case200_activ | matpower | pypsa | branch_angle_difference | degrees | 245/245 | 2.8879432e-10 | 1.0513846e-10 | 3.6973447e-11 | 1.4894233e-11 |
| pglib_opf_case200_activ | matpower | pypsa | branch_loading | percentage_points | 245/245 | 3.0043612e-09 | 1.3708582e-09 | 4.4142752e-10 | 1.9014154e-10 |
| pglib_opf_case200_activ | veragrid | pypsa | generator_power | MW | 38/38 | 5.6843419e-14 | 3.613998e-14 | 2.220446e-16 | 1.5601555e-15 |
| pglib_opf_case200_activ | veragrid | pypsa | bus_generation | MW | 200/200 | 5.6843419e-14 | 4.485301e-16 | 0 | 2.9642955e-16 |
| pglib_opf_case200_activ | veragrid | pypsa | served_load | MW | 108/108 | 0 | 0 | 0 | 0 |
| pglib_opf_case200_activ | veragrid | pypsa | branch_angle_difference | degrees | 245/245 | 1.6759927e-12 | 8.891643e-13 | 8.4354745e-14 | 5.0570696e-14 |
| pglib_opf_case200_activ | veragrid | pypsa | branch_loading | percentage_points | 245/245 | 8.9928065e-13 | 5.9785066e-13 | 2.5721647e-13 | 9.4990569e-14 |
| pglib_opf_case200_activ__api | matpower | veragrid | generator_power | MW | 0/38 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | veragrid | bus_generation | MW | 0/200 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | veragrid | served_load | MW | 0/108 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | veragrid | branch_angle_difference | degrees | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | veragrid | branch_loading | percentage_points | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | generator_power | MW | 0/38 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | bus_generation | MW | 0/200 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | served_load | MW | 0/108 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | branch_angle_difference | degrees | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | branch_loading | percentage_points | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | veragrid | pypsa | generator_power | MW | 38/38 | 150.49 | 119.3434 | 44.546 | 12.016316 |
| pglib_opf_case200_activ__api | veragrid | pypsa | bus_generation | MW | 200/200 | 150.49 | 60.865 | 0 | 2.2831 |
| pglib_opf_case200_activ__api | veragrid | pypsa | served_load | MW | 108/108 | 0 | 0 | 0 | 0 |
| pglib_opf_case200_activ__api | veragrid | pypsa | branch_angle_difference | degrees | 245/245 | 9.5499223 | 7.2371051 | 1.1803836 | 0.57678253 |
| pglib_opf_case200_activ__api | veragrid | pypsa | branch_loading | percentage_points | 245/245 | 95.652174 | 91.340507 | 15.796536 | 6.5576298 |
| pglib_opf_case2312_goc | matpower | veragrid | generator_power | MW | 226/226 | 1.7887203e-08 | 1.259991e-08 | 2.8480738e-09 | 1.0165998e-09 |
| pglib_opf_case2312_goc | matpower | veragrid | bus_generation | MW | 2312/2312 | 1.7887203e-08 | 2.2337048e-09 | 0 | 8.8085125e-11 |
| pglib_opf_case2312_goc | matpower | veragrid | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc | matpower | veragrid | branch_angle_difference | degrees | 3013/3013 | 3.6703263e-10 | 9.5589852e-11 | 1.4862112e-11 | 6.3268738e-12 |
| pglib_opf_case2312_goc | matpower | veragrid | branch_loading | percentage_points | 3013/3013 | 8.253636e-09 | 2.3761157e-09 | 4.9772098e-10 | 1.972953e-10 |
| pglib_opf_case2312_goc | matpower | pypsa | generator_power | MW | 226/226 | 2.1877156e-08 | 1.3597981e-08 | 2.4955966e-09 | 9.7274127e-10 |
| pglib_opf_case2312_goc | matpower | pypsa | bus_generation | MW | 2312/2312 | 2.1877156e-08 | 2.2668704e-09 | 0 | 8.3798013e-11 |
| pglib_opf_case2312_goc | matpower | pypsa | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc | matpower | pypsa | branch_angle_difference | degrees | 3013/3013 | 4.5073367e-10 | 1.0244442e-10 | 1.1257306e-11 | 5.7353672e-12 |
| pglib_opf_case2312_goc | matpower | pypsa | branch_loading | percentage_points | 3013/3013 | 8.257885e-09 | 2.1755e-09 | 3.8941437e-10 | 1.6313694e-10 |
| pglib_opf_case2312_goc | veragrid | pypsa | generator_power | MW | 226/226 | 8.9767127e-09 | 3.6660026e-09 | 2.8762415e-10 | 1.8198463e-10 |
| pglib_opf_case2312_goc | veragrid | pypsa | bus_generation | MW | 2312/2312 | 8.9767127e-09 | 2.3664899e-10 | 0 | 1.7789253e-11 |
| pglib_opf_case2312_goc | veragrid | pypsa | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc | veragrid | pypsa | branch_angle_difference | degrees | 3013/3013 | 1.941034e-10 | 3.1601977e-11 | 5.6733285e-12 | 2.4918067e-12 |
| pglib_opf_case2312_goc | veragrid | pypsa | branch_loading | percentage_points | 3013/3013 | 2.7505145e-09 | 1.4922016e-09 | 1.9909958e-10 | 8.3079456e-11 |
| pglib_opf_case2312_goc__api | matpower | veragrid | generator_power | MW | 226/226 | 8.0125346e-09 | 3.9767656e-09 | 5.6953875e-10 | 2.6861985e-10 |
| pglib_opf_case2312_goc__api | matpower | veragrid | bus_generation | MW | 2312/2312 | 8.0125346e-09 | 4.3837105e-10 | 0 | 2.4814757e-11 |
| pglib_opf_case2312_goc__api | matpower | veragrid | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc__api | matpower | veragrid | branch_angle_difference | degrees | 3013/3013 | 4.0792614e-10 | 2.3406477e-11 | 4.2493564e-12 | 2.1227392e-12 |
| pglib_opf_case2312_goc__api | matpower | veragrid | branch_loading | percentage_points | 3013/3013 | 5.2371618e-09 | 7.8517672e-10 | 1.5795401e-10 | 6.6747232e-11 |
| pglib_opf_case2312_goc__api | matpower | pypsa | generator_power | MW | 226/226 | 8.9816865e-09 | 3.5944581e-09 | 5.4035354e-10 | 2.6501792e-10 |
| pglib_opf_case2312_goc__api | matpower | pypsa | bus_generation | MW | 2312/2312 | 8.9816865e-09 | 3.9201709e-10 | 0 | 2.4461645e-11 |
| pglib_opf_case2312_goc__api | matpower | pypsa | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc__api | matpower | pypsa | branch_angle_difference | degrees | 3013/3013 | 4.1498671e-10 | 2.532607e-11 | 4.114252e-12 | 2.1230866e-12 |
| pglib_opf_case2312_goc__api | matpower | pypsa | branch_loading | percentage_points | 3013/3013 | 5.2371618e-09 | 7.245724e-10 | 1.4923813e-10 | 6.4112574e-11 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | generator_power | MW | 226/226 | 9.6915187e-10 | 4.5888982e-10 | 1.3926638e-11 | 1.649961e-11 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | bus_generation | MW | 2312/2312 | 9.6915187e-10 | 1.2253167e-11 | 0 | 1.6128627e-12 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 3013/3013 | 5.8447469e-11 | 7.7760998e-12 | 1.7893242e-12 | 7.3518573e-13 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | branch_loading | percentage_points | 3013/3013 | 7.8352969e-10 | 1.317818e-10 | 1.8333424e-11 | 8.3578158e-12 |
| pglib_opf_case2383wp_k | matpower | veragrid | generator_power | MW | 327/327 | 1.2737427e-08 | 4.1781959e-09 | 3.3350034e-11 | 1.3774069e-10 |
| pglib_opf_case2383wp_k | matpower | veragrid | bus_generation | MW | 2383/2383 | 1.2737427e-08 | 5.7357425e-11 | 6.1523675e-12 | 1.8901051e-11 |
| pglib_opf_case2383wp_k | matpower | veragrid | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k | matpower | veragrid | branch_angle_difference | degrees | 2896/2896 | 1.1031818e-09 | 3.2818392e-11 | 4.480194e-12 | 3.0668109e-12 |
| pglib_opf_case2383wp_k | matpower | veragrid | branch_loading | percentage_points | 2896/2896 | 1.1046525e-08 | 4.515247e-10 | 1.1289858e-10 | 5.1112329e-11 |
| pglib_opf_case2383wp_k | matpower | pypsa | generator_power | MW | 327/327 | 1.158412e-08 | 5.3785956e-09 | 3.3367087e-11 | 1.344159e-10 |
| pglib_opf_case2383wp_k | matpower | pypsa | bus_generation | MW | 2383/2383 | 1.158412e-08 | 5.7357425e-11 | 6.1523675e-12 | 1.8444817e-11 |
| pglib_opf_case2383wp_k | matpower | pypsa | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k | matpower | pypsa | branch_angle_difference | degrees | 2896/2896 | 2.2243983 | 0.32547192 | 0.041884149 | 0.021567205 |
| pglib_opf_case2383wp_k | matpower | pypsa | branch_loading | percentage_points | 2896/2896 | 9.6797521e-09 | 4.2737049e-10 | 9.7267971e-11 | 4.4219336e-11 |
| pglib_opf_case2383wp_k | veragrid | pypsa | generator_power | MW | 327/327 | 2.1045707e-09 | 5.1494396e-10 | 3.1086245e-16 | 1.6205895e-11 |
| pglib_opf_case2383wp_k | veragrid | pypsa | bus_generation | MW | 2383/2383 | 2.1045707e-09 | 2.0961011e-15 | 0 | 2.2238052e-12 |
| pglib_opf_case2383wp_k | veragrid | pypsa | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k | veragrid | pypsa | branch_angle_difference | degrees | 2896/2896 | 2.2243983 | 0.32547192 | 0.041884149 | 0.021567205 |
| pglib_opf_case2383wp_k | veragrid | pypsa | branch_loading | percentage_points | 2896/2896 | 1.3667734e-09 | 1.0794479e-10 | 3.0278446e-11 | 1.2072674e-11 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | generator_power | MW | 327/327 | 292.57993 | 106.63685 | 35.947565 | 16.711789 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | bus_generation | MW | 2383/2383 | 292.57993 | 54.900625 | 4.828479 | 2.2932249 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 2896/2896 | 7.085575 | 2.2322802 | 0.55356715 | 0.21370186 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | branch_loading | percentage_points | 2896/2896 | 76.828621 | 39.022032 | 13.358656 | 5.1192436 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | generator_power | MW | 327/327 | 257.65578 | 138.01156 | 34.096282 | 16.936841 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | bus_generation | MW | 2383/2383 | 257.65578 | 47.501757 | 5.2315339 | 2.3241071 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 2896/2896 | 12.331191 | 2.4166115 | 0.67134921 | 0.24831166 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | branch_loading | percentage_points | 2896/2896 | 75.664065 | 42.91645 | 14.96821 | 5.6667329 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | generator_power | MW | 327/327 | 326.35783 | 212.5493 | 68.583 | 17.989939 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | bus_generation | MW | 2383/2383 | 326.35783 | 83.045336 | 0 | 2.4686152 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 2896/2896 | 13.721309 | 3.9685673 | 0.92475472 | 0.33771626 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 2896/2896 | 96.307832 | 52.542297 | 19.272641 | 6.6076728 |
| pglib_opf_case240_pserc | matpower | veragrid | generator_power | MW | 143/143 | 3.3480774e-08 | 2.4354694e-08 | 5.8209293e-09 | 2.2414044e-09 |
| pglib_opf_case240_pserc | matpower | veragrid | bus_generation | MW | 240/240 | 3.3828258e-08 | 1.4505576e-08 | 1.5928435e-09 | 9.6492791e-10 |
| pglib_opf_case240_pserc | matpower | veragrid | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc | matpower | veragrid | branch_angle_difference | degrees | 448/448 | 8.7716501e-11 | 7.4351254e-11 | 3.1792435e-11 | 1.0926315e-11 |
| pglib_opf_case240_pserc | matpower | veragrid | branch_loading | percentage_points | 448/448 | 4.8470383e-10 | 4.1096904e-10 | 1.7628743e-10 | 6.0579206e-11 |
| pglib_opf_case240_pserc | matpower | pypsa | generator_power | MW | 143/143 | 3.3486515e-08 | 2.4314346e-08 | 5.929341e-09 | 2.2438668e-09 |
| pglib_opf_case240_pserc | matpower | pypsa | bus_generation | MW | 240/240 | 3.3833999e-08 | 1.4543602e-08 | 1.5928435e-09 | 9.6652154e-10 |
| pglib_opf_case240_pserc | matpower | pypsa | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc | matpower | pypsa | branch_angle_difference | degrees | 448/448 | 8.7652552e-11 | 7.4217041e-11 | 3.2210412e-11 | 1.1015373e-11 |
| pglib_opf_case240_pserc | matpower | pypsa | branch_loading | percentage_points | 448/448 | 4.8301274e-10 | 4.1129478e-10 | 1.7792168e-10 | 6.0877595e-11 |
| pglib_opf_case240_pserc | veragrid | pypsa | generator_power | MW | 143/143 | 2.4783731e-10 | 1.3709723e-10 | 1.1368684e-13 | 5.5000977e-12 |
| pglib_opf_case240_pserc | veragrid | pypsa | bus_generation | MW | 240/240 | 2.4829205e-10 | 1.216813e-10 | 0 | 3.2799837e-12 |
| pglib_opf_case240_pserc | veragrid | pypsa | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc | veragrid | pypsa | branch_angle_difference | degrees | 448/448 | 2.0996538e-12 | 1.9404744e-12 | 9.0327745e-13 | 3.6083878e-13 |
| pglib_opf_case240_pserc | veragrid | pypsa | branch_loading | percentage_points | 448/448 | 8.363088e-12 | 4.6895465e-12 | 1.8175683e-12 | 6.789809e-13 |
| pglib_opf_case240_pserc__api | matpower | veragrid | generator_power | MW | 143/143 | 1.5193791e-08 | 1.1424904e-08 | 2.2356739e-09 | 1.0506095e-09 |
| pglib_opf_case240_pserc__api | matpower | veragrid | bus_generation | MW | 240/240 | 1.3276804e-08 | 9.0657659e-09 | 1.0184067e-09 | 4.8415953e-10 |
| pglib_opf_case240_pserc__api | matpower | veragrid | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc__api | matpower | veragrid | branch_angle_difference | degrees | 448/448 | 1.2608359e-10 | 1.0173059e-10 | 3.5588243e-11 | 1.1167182e-11 |
| pglib_opf_case240_pserc__api | matpower | veragrid | branch_loading | percentage_points | 448/448 | 6.9836048e-10 | 5.6265826e-10 | 1.976332e-10 | 6.1909562e-11 |
| pglib_opf_case240_pserc__api | matpower | pypsa | generator_power | MW | 143/143 | 1.5127625e-08 | 1.1361158e-08 | 2.2356739e-09 | 1.0474684e-09 |
| pglib_opf_case240_pserc__api | matpower | pypsa | bus_generation | MW | 240/240 | 1.3210411e-08 | 8.9753985e-09 | 1.0114945e-09 | 4.8228844e-10 |
| pglib_opf_case240_pserc__api | matpower | pypsa | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc__api | matpower | pypsa | branch_angle_difference | degrees | 448/448 | 1.2640156e-10 | 1.009397e-10 | 3.5415981e-11 | 1.1115813e-11 |
| pglib_opf_case240_pserc__api | matpower | pypsa | branch_loading | percentage_points | 448/448 | 7.0163964e-10 | 5.6138539e-10 | 1.974616e-10 | 6.1695227e-11 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | generator_power | MW | 143/143 | 1.5268142e-10 | 7.386916e-11 | 1.1368684e-13 | 3.4734111e-12 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | bus_generation | MW | 240/240 | 1.5279511e-10 | 6.8057489e-11 | 0 | 2.0643635e-12 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | branch_angle_difference | degrees | 448/448 | 2.1334046e-12 | 1.9845103e-12 | 8.198775e-13 | 3.215537e-13 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | branch_loading | percentage_points | 448/448 | 4.4764192e-12 | 3.6915004e-12 | 1.1645795e-12 | 3.7124908e-13 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | generator_power | MW | 33/33 | 39.333333 | 38.16 | 7.7689322e-10 | 2.3838384 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | bus_generation | MW | 24/24 | 2.3306939e-09 | 2.2791562e-09 | 1.1086627e-09 | 3.0749092e-10 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | branch_angle_difference | degrees | 38/38 | 1.0141665e-10 | 1.0009985e-10 | 2.8210945e-11 | 1.5755331e-11 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | branch_loading | percentage_points | 38/38 | 1.2037589e-09 | 9.8504117e-10 | 1.9045121e-10 | 1.1807055e-10 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | generator_power | MW | 33/33 | 39.333333 | 38.16 | 7.7689322e-10 | 2.3838384 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | bus_generation | MW | 24/24 | 2.3306939e-09 | 2.2789339e-09 | 1.1086627e-09 | 3.0745066e-10 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | branch_angle_difference | degrees | 38/38 | 1.0141488e-10 | 1.0008871e-10 | 2.8224445e-11 | 1.5752578e-11 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | branch_loading | percentage_points | 38/38 | 1.2032118e-09 | 9.8459395e-10 | 1.9045121e-10 | 1.1804212e-10 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | generator_power | MW | 33/33 | 9.6633812e-13 | 6.5710992e-13 | 0 | 2.9282973e-14 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | bus_generation | MW | 24/24 | 9.6633812e-13 | 7.4408035e-13 | 0 | 4.0264088e-14 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | branch_angle_difference | degrees | 38/38 | 3.4194869e-14 | 3.3373304e-14 | 2.5712765e-14 | 1.1389281e-14 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | branch_loading | percentage_points | 38/38 | 5.4711791e-13 | 4.472156e-13 | 1.0658141e-13 | 6.8705275e-14 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | generator_power | MW | 33/33 | 288.65558 | 275.89984 | 123.18318 | 33.553163 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | bus_generation | MW | 24/24 | 7.1006525e-09 | 6.2532033e-09 | 2.6323619e-09 | 8.3448863e-10 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | branch_angle_difference | degrees | 38/38 | 9.212453e-11 | 8.5191507e-11 | 5.4871574e-11 | 2.058861e-11 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | branch_loading | percentage_points | 38/38 | 8.0906659e-10 | 7.9163627e-10 | 4.0387391e-10 | 1.6699283e-10 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | generator_power | MW | 33/33 | 288.65558 | 275.89984 | 154.78859 | 35.947512 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | bus_generation | MW | 24/24 | 7.1006525e-09 | 6.2532033e-09 | 2.6316457e-09 | 8.3444599e-10 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | branch_angle_difference | degrees | 38/38 | 9.2107655e-11 | 8.517989e-11 | 5.4917848e-11 | 2.0584829e-11 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | branch_loading | percentage_points | 38/38 | 8.0906659e-10 | 7.9164153e-10 | 4.0389523e-10 | 1.6699792e-10 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | generator_power | MW | 33/33 | 377.43 | 377.43 | 2.2737368e-14 | 22.874545 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | bus_generation | MW | 24/24 | 1.0231815e-12 | 7.8784979e-13 | 0 | 4.2632564e-14 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | branch_angle_difference | degrees | 38/38 | 9.4146912e-14 | 8.4288132e-14 | 4.0656367e-14 | 1.8774456e-14 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | branch_loading | percentage_points | 38/38 | 1.030287e-13 | 1.0171419e-13 | 8.5265128e-14 | 3.2021169e-14 |
| pglib_opf_case2736sp_k | matpower | veragrid | generator_power | MW | 270/270 | 75.052912 | 15.314977 | 9.6591179e-12 | 0.5559475 |
| pglib_opf_case2736sp_k | matpower | veragrid | bus_generation | MW | 2736/2736 | 75.052912 | 7.3228534e-12 | 0 | 0.05486324 |
| pglib_opf_case2736sp_k | matpower | veragrid | served_load | MW | 2048/2048 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.45639819 | 0.031367983 | 0.0019702541 | 0.0018056722 |
| pglib_opf_case2736sp_k | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 6.323978 | 0.61447785 | 0.057549036 | 0.039256181 |
| pglib_opf_case2736sp_k | matpower | pypsa | generator_power | MW | 270/270 | 79.189033 | 18.690772 | 9.6591179e-12 | 0.58658543 |
| pglib_opf_case2736sp_k | matpower | pypsa | bus_generation | MW | 2736/2736 | 79.189033 | 7.332801e-12 | 0 | 0.05788672 |
| pglib_opf_case2736sp_k | matpower | pypsa | served_load | MW | 2048/2048 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0073264 | 0.16369511 | 0.014779217 | 0.010649797 |
| pglib_opf_case2736sp_k | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 21.175569 | 0.86687636 | 0.0060176998 | 0.048378086 |
| pglib_opf_case2736sp_k | veragrid | pypsa | generator_power | MW | 270/270 | 93.188 | 2.22828 | 0 | 0.69028148 |
| pglib_opf_case2736sp_k | veragrid | pypsa | bus_generation | MW | 2736/2736 | 93.188 | 0 | 0 | 0.068119883 |
| pglib_opf_case2736sp_k | veragrid | pypsa | served_load | MW | 2048/2048 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0061768 | 0.19409907 | 0.015019574 | 0.011636378 |
| pglib_opf_case2736sp_k | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 24.823104 | 0.98307525 | 0.054574511 | 0.075636786 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | generator_power | MW | 270/270 | 405.44022 | 107.81624 | 0.51634213 | 7.0017285 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | bus_generation | MW | 2736/2736 | 5.1634206 | 2.5508058e-10 | 0 | 0.0037744361 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | served_load | MW | 2047/2047 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.17065954 | 5.3551005e-11 | 5.2224447e-12 | 5.220543e-05 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 4.1979029 | 1.3344983e-09 | 1.6665922e-10 | 0.0012841553 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | generator_power | MW | 270/270 | 405.44022 | 107.81624 | 0.33365801 | 6.9970783 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | bus_generation | MW | 2736/2736 | 3.3365794 | 1.798746e-10 | 0 | 0.0024390253 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | served_load | MW | 2047/2047 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0074615 | 0.14215742 | 0.012051895 | 0.0081074736 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 2.7126662 | 1.3791109e-09 | 1.258968e-10 | 0.00082981552 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | generator_power | MW | 270/270 | 74.99 | 15.7819 | 1.119389e-11 | 0.61844445 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | bus_generation | MW | 2736/2736 | 8.5 | 8.6615159e-13 | 0 | 0.0062134508 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | served_load | MW | 2047/2047 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0074615 | 0.14979524 | 0.012051895 | 0.0081596791 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 6.9105691 | 3.5199619e-10 | 4.9806914e-11 | 0.0021139704 |
| pglib_opf_case2737sop_k | matpower | veragrid | generator_power | MW | 219/219 | 0.012956103 | 8.8557631e-08 | 1.4009061e-11 | 5.9361725e-05 |
| pglib_opf_case2737sop_k | matpower | veragrid | bus_generation | MW | 2737/2737 | 0.012956103 | 1.014655e-11 | 0 | 4.7498055e-06 |
| pglib_opf_case2737sop_k | matpower | veragrid | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.0002355866 | 2.4727646e-05 | 2.5327618e-06 | 1.525987e-06 |
| pglib_opf_case2737sop_k | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 0.01884058 | 0.00053270302 | 6.8629614e-05 | 4.5158383e-05 |
| pglib_opf_case2737sop_k | matpower | pypsa | generator_power | MW | 219/219 | 1.0890898e-07 | 1.739204e-10 | 1.4009061e-11 | 9.9658552e-10 |
| pglib_opf_case2737sop_k | matpower | pypsa | bus_generation | MW | 2737/2737 | 1.0890898e-07 | 1.0155645e-11 | 0 | 7.9741401e-11 |
| pglib_opf_case2737sop_k | matpower | pypsa | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743058 | 0.14127357 | 0.011873123 | 0.0079531563 |
| pglib_opf_case2737sop_k | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 2.0306258e-08 | 3.3400386e-09 | 1.9038993e-10 | 1.5832173e-10 |
| pglib_opf_case2737sop_k | veragrid | pypsa | generator_power | MW | 219/219 | 0.012955994 | 2.8421709e-14 | 0 | 5.9360728e-05 |
| pglib_opf_case2737sop_k | veragrid | pypsa | bus_generation | MW | 2737/2737 | 0.012955994 | 0 | 0 | 4.7497258e-06 |
| pglib_opf_case2737sop_k | veragrid | pypsa | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743084 | 0.14127626 | 0.011873268 | 0.0079534147 |
| pglib_opf_case2737sop_k | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 0.01884058 | 0.00053270331 | 6.8629603e-05 | 4.515837e-05 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | generator_power | MW | 219/219 | 43.401904 | 23.270486 | 3.7548104e-06 | 0.90728044 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | bus_generation | MW | 2737/2737 | 0.0085492531 | 3.0823912e-11 | 0 | 4.9953971e-06 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.00023446341 | 3.4282616e-05 | 3.9943977e-06 | 1.9934419e-06 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 0.01884058 | 0.00062101475 | 0.0001145699 | 5.7905224e-05 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | generator_power | MW | 219/219 | 43.401904 | 23.270486 | 1.5533033e-10 | 0.90722029 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | bus_generation | MW | 2737/2737 | 6.1385094e-08 | 2.3190978e-11 | 0 | 4.6285041e-11 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743058 | 0.14127357 | 0.011873123 | 0.0079531563 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 4.5991158e-09 | 2.3460757e-10 | 2.8363445e-11 | 2.724962e-11 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | generator_power | MW | 219/219 | 0.0085492035 | 0.0015419624 | 1.4210855e-14 | 6.2430481e-05 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | bus_generation | MW | 2737/2737 | 0.0085492035 | 3.5527137e-15 | 0 | 4.9953509e-06 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743086 | 0.14127723 | 0.011873223 | 0.0079533367 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 0.01884058 | 0.00062101483 | 0.0001145699 | 5.7905214e-05 |
| pglib_opf_case2742_goc | matpower | veragrid | generator_power | MW | 182/182 | 1.9762248e-07 | 1.4824235e-08 | 3.180439e-10 | 1.5636775e-09 |
| pglib_opf_case2742_goc | matpower | veragrid | bus_generation | MW | 2742/2742 | 1.9738354e-07 | 1.1585456e-10 | 0 | 1.0203437e-10 |
| pglib_opf_case2742_goc | matpower | veragrid | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc | matpower | veragrid | branch_angle_difference | degrees | 4673/4673 | 5.8017738e-09 | 6.0477414e-10 | 7.8556939e-11 | 4.3334427e-11 |
| pglib_opf_case2742_goc | matpower | veragrid | branch_loading | percentage_points | 4673/4673 | 1.5910472e-07 | 1.4640199e-08 | 1.6486389e-09 | 1.023436e-09 |
| pglib_opf_case2742_goc | matpower | pypsa | generator_power | MW | 182/182 | 1.8053164e-08 | 3.779088e-09 | 3.180439e-10 | 3.0770578e-10 |
| pglib_opf_case2742_goc | matpower | pypsa | bus_generation | MW | 2742/2742 | 1.8053164e-08 | 1.1585456e-10 | 0 | 1.8843635e-11 |
| pglib_opf_case2742_goc | matpower | pypsa | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc | matpower | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc | matpower | pypsa | branch_loading | percentage_points | 4673/4673 | 2.0173445e-09 | 4.6560331e-10 | 1.4101786e-10 | 5.37564e-11 |
| pglib_opf_case2742_goc | veragrid | pypsa | generator_power | MW | 182/182 | 1.9971131e-07 | 1.3140443e-08 | 3.5527137e-15 | 1.4773154e-09 |
| pglib_opf_case2742_goc | veragrid | pypsa | bus_generation | MW | 2742/2742 | 1.9971128e-07 | 0 | 0 | 9.8056635e-11 |
| pglib_opf_case2742_goc | veragrid | pypsa | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc | veragrid | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc | veragrid | pypsa | branch_loading | percentage_points | 4673/4673 | 1.5910695e-07 | 1.4659391e-08 | 1.7426167e-09 | 1.0332288e-09 |
| pglib_opf_case2742_goc__api | matpower | veragrid | generator_power | MW | 182/182 | 191.72299 | 165.70377 | 22.403961 | 7.2524467 |
| pglib_opf_case2742_goc__api | matpower | veragrid | bus_generation | MW | 2742/2742 | 6.2202616e-08 | 2.507889e-10 | 0 | 8.778103e-11 |
| pglib_opf_case2742_goc__api | matpower | veragrid | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc__api | matpower | veragrid | branch_angle_difference | degrees | 4673/4673 | 1.1622796e-09 | 1.7569466e-10 | 2.4006974e-11 | 1.1648523e-11 |
| pglib_opf_case2742_goc__api | matpower | veragrid | branch_loading | percentage_points | 4673/4673 | 2.0570326e-08 | 4.5900362e-09 | 5.0906721e-10 | 2.7190052e-10 |
| pglib_opf_case2742_goc__api | matpower | pypsa | generator_power | MW | 182/182 | 191.72299 | 165.70377 | 22.403961 | 7.2524467 |
| pglib_opf_case2742_goc__api | matpower | pypsa | bus_generation | MW | 2742/2742 | 3.9429722e-09 | 4.833737e-11 | 0 | 7.2445617e-12 |
| pglib_opf_case2742_goc__api | matpower | pypsa | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc__api | matpower | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc__api | matpower | pypsa | branch_loading | percentage_points | 4673/4673 | 1.3437145e-09 | 2.4898071e-10 | 3.128946e-11 | 1.6027154e-11 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | generator_power | MW | 182/182 | 6.6049893e-08 | 3.3068966e-08 | 1.0863587e-09 | 1.3647991e-09 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | bus_generation | MW | 2742/2742 | 6.6050234e-08 | 1.6952612e-10 | 0 | 9.0588457e-11 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | branch_loading | percentage_points | 4673/4673 | 2.191404e-08 | 4.8568384e-09 | 5.2760534e-10 | 2.8462285e-10 |
| pglib_opf_case2746wop_k | matpower | veragrid | generator_power | MW | 431/431 | 57.47352 | 19.62392 | 6.5654149e-12 | 0.4782126 |
| pglib_opf_case2746wop_k | matpower | veragrid | bus_generation | MW | 2746/2746 | 65.215195 | 1.4954793e-11 | 0 | 0.075058133 |
| pglib_opf_case2746wop_k | matpower | veragrid | served_load | MW | 1997/1997 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k | matpower | veragrid | branch_angle_difference | degrees | 3307/3307 | 0.70295169 | 0.095363041 | 0.0082337669 | 0.005723467 |
| pglib_opf_case2746wop_k | matpower | veragrid | branch_loading | percentage_points | 3307/3307 | 11.777373 | 3.0102165 | 0.43539496 | 0.2016123 |
| pglib_opf_case2746wop_k | matpower | pypsa | generator_power | MW | 431/431 | 57.47352 | 20.28122 | 6.5796257e-12 | 0.50117808 |
| pglib_opf_case2746wop_k | matpower | pypsa | bus_generation | MW | 2746/2746 | 67.406195 | 1.4954793e-11 | 0 | 0.078662692 |
| pglib_opf_case2746wop_k | matpower | pypsa | served_load | MW | 1997/1997 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k | matpower | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.54751852 | 0.13124187 | 0.01125189 | 0.006804812 |
| pglib_opf_case2746wop_k | matpower | pypsa | branch_loading | percentage_points | 3307/3307 | 14.895868 | 3.871998 | 0.33547509 | 0.21147559 |
| pglib_opf_case2746wop_k | veragrid | pypsa | generator_power | MW | 431/431 | 85 | 1.4210855e-14 | 0 | 0.39951508 |
| pglib_opf_case2746wop_k | veragrid | pypsa | bus_generation | MW | 2746/2746 | 85 | 1.110223e-16 | 0 | 0.062706118 |
| pglib_opf_case2746wop_k | veragrid | pypsa | served_load | MW | 1997/1997 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k | veragrid | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.95077243 | 0.1439457 | 0.0077245828 | 0.0073203439 |
| pglib_opf_case2746wop_k | veragrid | pypsa | branch_loading | percentage_points | 3307/3307 | 26.326437 | 5.4482099 | 0.20179817 | 0.23096367 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | generator_power | MW | 431/431 | 112.39673 | 32.862198 | 1.9298341e-11 | 1.5408448 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | bus_generation | MW | 2746/2746 | 1.8669011 | 1.737952e-11 | 2.1185276e-12 | 0.00090373237 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | served_load | MW | 1996/1996 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | branch_angle_difference | degrees | 3307/3307 | 0.029038524 | 0.0041567815 | 0.00048553076 | 0.00027090374 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | branch_loading | percentage_points | 3307/3307 | 1.5137076 | 0.095210099 | 0.015948206 | 0.0088550884 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | generator_power | MW | 431/431 | 112.32401 | 32.858619 | 1.7422508e-11 | 1.5352903 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | bus_generation | MW | 2746/2746 | 3.9454818e-08 | 1.3243806e-11 | 2.1183055e-12 | 2.9719316e-11 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | served_load | MW | 1996/1996 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.34279871 | 0.022917884 | 0.0021231692 | 0.0013774272 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | branch_loading | percentage_points | 3307/3307 | 3.104077e-09 | 2.0187498e-10 | 1.8824053e-11 | 1.6844427e-11 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | generator_power | MW | 431/431 | 1.866901 | 0.041806392 | 8.8817842e-16 | 0.0057578863 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | bus_generation | MW | 2746/2746 | 1.866901 | 1.7763568e-15 | 0 | 0.00090373234 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | served_load | MW | 1996/1996 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.34335842 | 0.024210063 | 0.0027358874 | 0.0015709938 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | branch_loading | percentage_points | 3307/3307 | 1.5137076 | 0.095210099 | 0.015948206 | 0.0088550884 |
| pglib_opf_case2746wp_k | matpower | veragrid | generator_power | MW | 456/456 | 0.10249944 | 1.3091039e-10 | 1.3201884e-11 | 0.00044955897 |
| pglib_opf_case2746wp_k | matpower | veragrid | bus_generation | MW | 2746/2746 | 0.041111287 | 1.809326e-11 | 0 | 2.9942672e-05 |
| pglib_opf_case2746wp_k | matpower | veragrid | served_load | MW | 2024/2024 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k | matpower | veragrid | branch_angle_difference | degrees | 3279/3279 | 0.00047218099 | 5.4768605e-05 | 2.3187148e-06 | 2.9997498e-06 |
| pglib_opf_case2746wp_k | matpower | veragrid | branch_loading | percentage_points | 3279/3279 | 0.011115104 | 0.001963875 | 0.00018379742 | 0.00010276885 |
| pglib_opf_case2746wp_k | matpower | pypsa | generator_power | MW | 456/456 | 0.10629902 | 1.3092318e-10 | 1.3216095e-11 | 0.00046622377 |
| pglib_opf_case2746wp_k | matpower | pypsa | bus_generation | MW | 2746/2746 | 0.10629902 | 1.809326e-11 | 0 | 7.7420989e-05 |
| pglib_opf_case2746wp_k | matpower | pypsa | served_load | MW | 2024/2024 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k | matpower | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34340977 | 0.023008301 | 0.0021484021 | 0.0013826218 |
| pglib_opf_case2746wp_k | matpower | pypsa | branch_loading | percentage_points | 3279/3279 | 0.024551379 | 0.004930535 | 0.00048234904 | 0.00025903494 |
| pglib_opf_case2746wp_k | veragrid | pypsa | generator_power | MW | 456/456 | 0.138 | 2.0605739e-14 | 0 | 0.00060526316 |
| pglib_opf_case2746wp_k | veragrid | pypsa | bus_generation | MW | 2746/2746 | 0.138 | 3.4416914e-16 | 0 | 0.00010050983 |
| pglib_opf_case2746wp_k | veragrid | pypsa | served_load | MW | 2024/2024 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k | veragrid | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34340949 | 0.023008299 | 0.0021484093 | 0.0013847389 |
| pglib_opf_case2746wp_k | veragrid | pypsa | branch_loading | percentage_points | 3279/3279 | 0.035666483 | 0.00689441 | 0.00065599849 | 0.00035922619 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | generator_power | MW | 456/456 | 69.205883 | 53.603743 | 4.6711558e-07 | 1.7147613 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | bus_generation | MW | 2746/2746 | 3.5348555 | 1.1539658e-07 | 7.0981976e-09 | 0.0025747857 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | served_load | MW | 2023/2023 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3279/3279 | 0.1339313 | 1.5719436e-08 | 1.7490112e-09 | 4.5864135e-05 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | branch_loading | percentage_points | 3279/3279 | 4.2666686 | 8.6909403e-07 | 4.4295643e-08 | 0.0019763971 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | generator_power | MW | 456/456 | 69.205883 | 53.603743 | 4.6711558e-07 | 1.7147613 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | bus_generation | MW | 2746/2746 | 3.5348555 | 1.1539658e-07 | 7.0981976e-09 | 0.0025747857 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | served_load | MW | 2023/2023 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34341064 | 0.023304859 | 0.0021577426 | 0.001426156 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | branch_loading | percentage_points | 3279/3279 | 4.2666686 | 8.690976e-07 | 4.4303118e-08 | 0.0019763971 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | generator_power | MW | 456/456 | 1.154973e-09 | 1.3321255e-11 | 1.7763568e-15 | 2.8593541e-12 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | bus_generation | MW | 2746/2746 | 1.154973e-09 | 7.1054274e-15 | 0 | 4.748064e-13 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | served_load | MW | 2023/2023 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34341064 | 0.023008304 | 0.0021483456 | 0.0013802929 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3279/3279 | 1.2797976e-09 | 1.4932391e-10 | 1.6816415e-11 | 9.4721909e-12 |
| pglib_opf_case2848_rte | matpower | veragrid | generator_power | MW | 511/511 | 3.2468961e-09 | 6.5577117e-10 | 1.1682744e-10 | 6.5186481e-11 |
| pglib_opf_case2848_rte | matpower | veragrid | bus_generation | MW | 2848/2848 | 3.2468961e-09 | 2.2583071e-10 | 1.3265744e-11 | 1.1326166e-11 |
| pglib_opf_case2848_rte | matpower | veragrid | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte | matpower | veragrid | branch_angle_difference | degrees | 3776/3776 | 5.2718563e-10 | 1.8444912e-11 | 2.4710234e-12 | 1.3708049e-12 |
| pglib_opf_case2848_rte | matpower | veragrid | branch_loading | percentage_points | 3776/3776 | 2.5746116e-09 | 1.28659e-10 | 2.332845e-11 | 1.0984025e-11 |
| pglib_opf_case2848_rte | matpower | pypsa | generator_power | MW | 511/511 | 3.5801122e-09 | 6.5579675e-10 | 1.1682744e-10 | 6.5837518e-11 |
| pglib_opf_case2848_rte | matpower | pypsa | bus_generation | MW | 2848/2848 | 3.5801122e-09 | 2.2583071e-10 | 1.3266988e-11 | 1.1442975e-11 |
| pglib_opf_case2848_rte | matpower | pypsa | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte | matpower | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte | matpower | pypsa | branch_loading | percentage_points | 3776/3776 | 2.5746134e-09 | 1.2248291e-10 | 2.2631674e-11 | 1.0504812e-11 |
| pglib_opf_case2848_rte | veragrid | pypsa | generator_power | MW | 511/511 | 3.3321612e-10 | 2.2737368e-13 | 8.8817842e-16 | 6.5938731e-13 |
| pglib_opf_case2848_rte | veragrid | pypsa | bus_generation | MW | 2848/2848 | 3.3321612e-10 | 1.0871304e-14 | 0 | 1.1830931e-13 |
| pglib_opf_case2848_rte | veragrid | pypsa | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte | veragrid | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte | veragrid | pypsa | branch_loading | percentage_points | 3776/3776 | 1.7946711e-10 | 2.3006486e-11 | 2.7302605e-12 | 1.595857e-12 |
| pglib_opf_case2848_rte__api | matpower | veragrid | generator_power | MW | 511/511 | 9.7320481e-09 | 9.2223953e-10 | 9.7543307e-11 | 7.5341348e-11 |
| pglib_opf_case2848_rte__api | matpower | veragrid | bus_generation | MW | 2848/2848 | 9.7320481e-09 | 1.820862e-10 | 9.1091579e-12 | 1.3269571e-11 |
| pglib_opf_case2848_rte__api | matpower | veragrid | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte__api | matpower | veragrid | branch_angle_difference | degrees | 3776/3776 | 4.4553872e-10 | 1.6985358e-11 | 3.6654568e-12 | 1.5597953e-12 |
| pglib_opf_case2848_rte__api | matpower | veragrid | branch_loading | percentage_points | 3776/3776 | 2.0999948e-09 | 1.3580076e-10 | 3.520384e-11 | 1.4345085e-11 |
| pglib_opf_case2848_rte__api | matpower | pypsa | generator_power | MW | 511/511 | 8.9679588e-09 | 9.2223953e-10 | 9.7543307e-11 | 7.3837767e-11 |
| pglib_opf_case2848_rte__api | matpower | pypsa | bus_generation | MW | 2848/2848 | 8.9679588e-09 | 1.8208997e-10 | 9.1091579e-12 | 1.2999802e-11 |
| pglib_opf_case2848_rte__api | matpower | pypsa | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte__api | matpower | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte__api | matpower | pypsa | branch_loading | percentage_points | 3776/3776 | 2.0999948e-09 | 1.3545964e-10 | 3.5049297e-11 | 1.4231399e-11 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | generator_power | MW | 511/511 | 7.6408924e-10 | 9.094947e-13 | 4.4408921e-16 | 1.5222374e-12 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | bus_generation | MW | 2848/2848 | 7.6408924e-10 | 1.4210855e-14 | 0 | 2.731151e-13 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | branch_loading | percentage_points | 3776/3776 | 9.9106501e-11 | 1.168815e-11 | 2.8563818e-12 | 1.1001455e-12 |
| pglib_opf_case2853_sdet | matpower | veragrid | generator_power | MW | 819/819 | 1.0110004e-08 | 1.9763664e-09 | 2.2708093e-10 | 1.5870574e-10 |
| pglib_opf_case2853_sdet | matpower | veragrid | bus_generation | MW | 2853/2853 | 1.0110004e-08 | 9.6322907e-10 | 5.8976468e-11 | 4.5402507e-11 |
| pglib_opf_case2853_sdet | matpower | veragrid | served_load | MW | 1614/1614 | 0 | 0 | 0 | 0 |
| pglib_opf_case2853_sdet | matpower | veragrid | branch_angle_difference | degrees | 3921/3921 | 4.0779691e-10 | 3.6669379e-11 | 6.2230221e-12 | 3.0273529e-12 |
| pglib_opf_case2853_sdet | matpower | veragrid | branch_loading | percentage_points | 3921/3921 | 1.2957987e-08 | 1.3927561e-09 | 2.7954883e-10 | 1.2901569e-10 |
| pglib_opf_case2853_sdet | matpower | pypsa | generator_power | MW | 819/819 | 9.21343e-09 | 2.0441961e-09 | 2.3078357e-10 | 1.5978395e-10 |
| pglib_opf_case2853_sdet | matpower | pypsa | bus_generation | MW | 2853/2853 | 9.21343e-09 | 9.4315212e-10 | 5.8976468e-11 | 4.5712035e-11 |
| pglib_opf_case2853_sdet | matpower | pypsa | served_load | MW | 1614/1614 | 0 | 0 | 0 | 0 |
| pglib_opf_case2853_sdet | matpower | pypsa | branch_angle_difference | degrees | 3921/3921 | 0.23843886 | 0.048284779 | 0.0025713929 | 0.0019132314 |
| pglib_opf_case2853_sdet | matpower | pypsa | branch_loading | percentage_points | 3921/3921 | 1.2958019e-08 | 1.4374962e-09 | 2.785896e-10 | 1.2823239e-10 |
| pglib_opf_case2853_sdet | veragrid | pypsa | generator_power | MW | 819/819 | 1.8115429e-09 | 1.4478019e-10 | 1.4210855e-14 | 7.2381892e-12 |
| pglib_opf_case2853_sdet | veragrid | pypsa | bus_generation | MW | 2853/2853 | 1.8115429e-09 | 6.3778316e-12 | 0 | 2.0778498e-12 |
| pglib_opf_case2853_sdet | veragrid | pypsa | served_load | MW | 1614/1614 | 0 | 0 | 0 | 0 |
| pglib_opf_case2853_sdet | veragrid | pypsa | branch_angle_difference | degrees | 3921/3921 | 0.23843886 | 0.048284779 | 0.0025713929 | 0.0019132314 |
| pglib_opf_case2853_sdet | veragrid | pypsa | branch_loading | percentage_points | 3921/3921 | 3.7755754e-10 | 8.7971852e-11 | 1.5504042e-11 | 6.403315e-12 |
| pglib_opf_case2853_sdet__api | matpower | veragrid | generator_power | MW | 0/819 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | veragrid | bus_generation | MW | 0/2853 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | veragrid | served_load | MW | 0/1614 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | veragrid | branch_loading | percentage_points | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | generator_power | MW | 0/819 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | bus_generation | MW | 0/2853 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | served_load | MW | 0/1614 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | branch_loading | percentage_points | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | generator_power | MW | 819/819 | 4.2539341e-09 | 7.3759111e-10 | 2.5011104e-13 | 2.4596868e-11 |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | bus_generation | MW | 2853/2853 | 4.2539341e-09 | 1.0354768e-10 | 0 | 7.0608933e-12 |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | served_load | MW | 1614/1614 | 0 | 0 | 0 | 0 |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 3921/3921 | 0.23843886 | 0.048284779 | 0.0025713929 | 0.0019132314 |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 3921/3921 | 3.3608956e-09 | 2.4408973e-10 | 4.1026738e-11 | 1.8414836e-11 |
| pglib_opf_case2868_rte | matpower | veragrid | generator_power | MW | 561/561 | 3.7013592e-09 | 1.8008954e-10 | 4.2206239e-11 | 2.902804e-11 |
| pglib_opf_case2868_rte | matpower | veragrid | bus_generation | MW | 2868/2868 | 3.7013592e-09 | 8.2598434e-11 | 7.3463013e-12 | 5.4272479e-12 |
| pglib_opf_case2868_rte | matpower | veragrid | served_load | MW | 1551/1551 | 0 | 0 | 0 | 0 |
| pglib_opf_case2868_rte | matpower | veragrid | branch_angle_difference | degrees | 3808/3808 | 9.3867802e-11 | 7.842359e-12 | 1.2859935e-12 | 6.3368479e-13 |
| pglib_opf_case2868_rte | matpower | veragrid | branch_loading | percentage_points | 3808/3808 | 9.4065911e-10 | 7.0966726e-11 | 1.1943158e-11 | 5.8600193e-12 |
| pglib_opf_case2868_rte | matpower | pypsa | generator_power | MW | 561/561 | 3.7941845e-09 | 1.8008954e-10 | 4.2206239e-11 | 2.9194362e-11 |
| pglib_opf_case2868_rte | matpower | pypsa | bus_generation | MW | 2868/2868 | 3.7941845e-09 | 8.2598434e-11 | 7.3612227e-12 | 5.4597808e-12 |
| pglib_opf_case2868_rte | matpower | pypsa | served_load | MW | 1551/1551 | 0 | 0 | 0 | 0 |
| pglib_opf_case2868_rte | matpower | pypsa | branch_angle_difference | degrees | 3808/3808 | 5.9019299 | 0.28278795 | 0.021189235 | 0.018890451 |
| pglib_opf_case2868_rte | matpower | pypsa | branch_loading | percentage_points | 3808/3808 | 9.642207e-10 | 7.5538082e-11 | 1.117888e-11 | 5.8592578e-12 |
| pglib_opf_case2868_rte | veragrid | pypsa | generator_power | MW | 561/561 | 9.2825303e-11 | 1.1368684e-13 | 8.8817842e-16 | 1.7015939e-13 |
| pglib_opf_case2868_rte | veragrid | pypsa | bus_generation | MW | 2868/2868 | 9.2825303e-11 | 7.1054274e-15 | 0 | 3.3283619e-14 |
| pglib_opf_case2868_rte | veragrid | pypsa | served_load | MW | 1551/1551 | 0 | 0 | 0 | 0 |
| pglib_opf_case2868_rte | veragrid | pypsa | branch_angle_difference | degrees | 3808/3808 | 5.9019299 | 0.28278795 | 0.021189235 | 0.018890451 |
| pglib_opf_case2868_rte | veragrid | pypsa | branch_loading | percentage_points | 3808/3808 | 5.0225601e-11 | 9.4540376e-12 | 2.5724312e-12 | 9.4359862e-13 |
| pglib_opf_case2868_rte__api | matpower | veragrid | generator_power | MW | 0/561 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | veragrid | bus_generation | MW | 0/2868 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | veragrid | served_load | MW | 0/1551 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | veragrid | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | veragrid | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | generator_power | MW | 0/561 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | bus_generation | MW | 0/2868 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | served_load | MW | 0/1551 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | generator_power | MW | 0/561 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | bus_generation | MW | 0/2868 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | served_load | MW | 0/1551 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2869_pegase | matpower | veragrid | generator_power | MW | 510/510 | 4.3226872 | 0.50846596 | 8.0608373e-10 | 0.026780534 |
| pglib_opf_case2869_pegase | matpower | veragrid | bus_generation | MW | 2869/2869 | 4.3226872 | 2.21047e-09 | 8.7561602e-11 | 0.0047605689 |
| pglib_opf_case2869_pegase | matpower | veragrid | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase | matpower | veragrid | branch_angle_difference | degrees | 4582/4582 | 0.053933361 | 0.0040178757 | 0.00080313136 | 0.00032544013 |
| pglib_opf_case2869_pegase | matpower | veragrid | branch_loading | percentage_points | 4582/4582 | 0.31854918 | 0.057926474 | 0.0088438665 | 0.0037649192 |
| pglib_opf_case2869_pegase | matpower | pypsa | generator_power | MW | 510/510 | 8.3105796e-08 | 2.9304898e-08 | 7.8034077e-10 | 1.1066707e-09 |
| pglib_opf_case2869_pegase | matpower | pypsa | bus_generation | MW | 2869/2869 | 8.3105796e-08 | 1.7622915e-09 | 8.7561602e-11 | 1.9672432e-10 |
| pglib_opf_case2869_pegase | matpower | pypsa | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase | matpower | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.27340222 | 0.027399017 | 0.0015148051 | 0.0014122379 |
| pglib_opf_case2869_pegase | matpower | pypsa | branch_loading | percentage_points | 4582/4582 | 3.6234784e-09 | 7.8697688e-10 | 2.4962166e-10 | 8.5506448e-11 |
| pglib_opf_case2869_pegase | veragrid | pypsa | generator_power | MW | 510/510 | 4.3226873 | 0.50846593 | 0 | 0.026780533 |
| pglib_opf_case2869_pegase | veragrid | pypsa | bus_generation | MW | 2869/2869 | 4.3226873 | 0 | 0 | 0.0047605688 |
| pglib_opf_case2869_pegase | veragrid | pypsa | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase | veragrid | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.26221171 | 0.030611595 | 0.002253523 | 0.0015854132 |
| pglib_opf_case2869_pegase | veragrid | pypsa | branch_loading | percentage_points | 4582/4582 | 0.31854918 | 0.057926474 | 0.0088438669 | 0.0037649192 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | generator_power | MW | 510/510 | 4.3973107 | 0.30479125 | 5.0519589e-13 | 0.023565056 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | bus_generation | MW | 2869/2869 | 4.3973107 | 9.2449106e-13 | 5.6843419e-14 | 0.0041889782 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 4582/4582 | 0.097935942 | 0.0044913772 | 0.00092527434 | 0.00036825689 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | branch_loading | percentage_points | 4582/4582 | 0.66720542 | 0.050444904 | 0.010902499 | 0.0041171131 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | generator_power | MW | 510/510 | 1.3731096e-09 | 8.5658485e-11 | 4.5644958e-13 | 8.1891732e-12 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | bus_generation | MW | 2869/2869 | 1.3731096e-09 | 8.3848737e-13 | 5.6843419e-14 | 1.4557262e-12 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.27340222 | 0.027399017 | 0.0015148051 | 0.0014122379 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | branch_loading | percentage_points | 4582/4582 | 1.8221868e-10 | 1.3123773e-11 | 2.5224267e-12 | 1.1385026e-12 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | generator_power | MW | 510/510 | 4.3973107 | 0.30479125 | 7.1054274e-15 | 0.023565056 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | bus_generation | MW | 2869/2869 | 4.3973107 | 5.6843419e-14 | 0 | 0.0041889783 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.26725788 | 0.03064035 | 0.0023889792 | 0.0016271192 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 4582/4582 | 0.66720542 | 0.050444904 | 0.010902499 | 0.0041171131 |
| pglib_opf_case300_ieee | matpower | veragrid | generator_power | MW | 69/69 | 1.5628881 | 0.73498378 | 0.0009230647 | 0.037370537 |
| pglib_opf_case300_ieee | matpower | veragrid | bus_generation | MW | 300/300 | 1.5628881 | 0.23160577 | 7.2742239e-10 | 0.0085952236 |
| pglib_opf_case300_ieee | matpower | veragrid | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee | matpower | veragrid | branch_angle_difference | degrees | 411/411 | 0.2753406 | 0.19414365 | 0.0080069075 | 0.0082674072 |
| pglib_opf_case300_ieee | matpower | veragrid | branch_loading | percentage_points | 411/411 | 1.4852941 | 1.15 | 0.048606336 | 0.048340827 |
| pglib_opf_case300_ieee | matpower | pypsa | generator_power | MW | 69/69 | 1.2220636e-07 | 8.6081915e-08 | 6.511127e-09 | 5.5958281e-09 |
| pglib_opf_case300_ieee | matpower | pypsa | bus_generation | MW | 300/300 | 1.2220636e-07 | 4.7129666e-08 | 7.108838e-10 | 1.2870405e-09 |
| pglib_opf_case300_ieee | matpower | pypsa | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee | matpower | pypsa | branch_angle_difference | degrees | 411/411 | 10.835041 | 1.2607501 | 0.067662267 | 0.092212033 |
| pglib_opf_case300_ieee | matpower | pypsa | branch_loading | percentage_points | 411/411 | 1.7985911e-08 | 1.0278497e-08 | 1.7313937e-09 | 7.6095502e-10 |
| pglib_opf_case300_ieee | veragrid | pypsa | generator_power | MW | 69/69 | 1.562888 | 0.73498369 | 0.00092306674 | 0.037370533 |
| pglib_opf_case300_ieee | veragrid | pypsa | bus_generation | MW | 300/300 | 1.562888 | 0.23160577 | 0 | 0.0085952226 |
| pglib_opf_case300_ieee | veragrid | pypsa | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee | veragrid | pypsa | branch_angle_difference | degrees | 411/411 | 10.835017 | 1.2597621 | 0.12903926 | 0.09988498 |
| pglib_opf_case300_ieee | veragrid | pypsa | branch_loading | percentage_points | 411/411 | 1.4852941 | 1.15 | 0.048606326 | 0.048340826 |
| pglib_opf_case300_ieee__api | matpower | veragrid | generator_power | MW | 69/69 | 1.2533228 | 0.58128218 | 3.8054735e-09 | 0.025169582 |
| pglib_opf_case300_ieee__api | matpower | veragrid | bus_generation | MW | 300/300 | 1.2533228 | 0.0021835359 | 2.9739524e-10 | 0.005789004 |
| pglib_opf_case300_ieee__api | matpower | veragrid | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 411/411 | 0.2753406 | 0.19414365 | 0.0084243659 | 0.0078928223 |
| pglib_opf_case300_ieee__api | matpower | veragrid | branch_loading | percentage_points | 411/411 | 1.4852941 | 1.15 | 0.052211374 | 0.046025744 |
| pglib_opf_case300_ieee__api | matpower | pypsa | generator_power | MW | 69/69 | 3.1062086e-08 | 3.1052404e-08 | 3.8053826e-09 | 2.2360421e-09 |
| pglib_opf_case300_ieee__api | matpower | pypsa | bus_generation | MW | 300/300 | 3.1062086e-08 | 2.0383793e-08 | 2.9739524e-10 | 5.1428969e-10 |
| pglib_opf_case300_ieee__api | matpower | pypsa | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 411/411 | 10.835041 | 1.2607501 | 0.067662267 | 0.092212033 |
| pglib_opf_case300_ieee__api | matpower | pypsa | branch_loading | percentage_points | 411/411 | 1.0968357e-08 | 4.8131227e-09 | 9.2363805e-10 | 3.6093548e-10 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | generator_power | MW | 69/69 | 1.2533228 | 0.58128217 | 1.3642421e-13 | 0.025169581 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | bus_generation | MW | 300/300 | 1.2533228 | 0.0021835055 | 0 | 0.0057890037 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 411/411 | 10.835278 | 1.2536581 | 0.12498731 | 0.099328335 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 411/411 | 1.4852941 | 1.15 | 0.052211372 | 0.046025744 |
| pglib_opf_case3012wp_k | matpower | veragrid | generator_power | MW | 385/385 | 38.472487 | 10.365298 | 1.7061552e-11 | 0.45666213 |
| pglib_opf_case3012wp_k | matpower | veragrid | bus_generation | MW | 3012/3012 | 2.219798e-08 | 1.4426575e-11 | 0 | 1.6430688e-11 |
| pglib_opf_case3012wp_k | matpower | veragrid | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k | matpower | veragrid | branch_angle_difference | degrees | 3572/3572 | 8.1498364e-11 | 1.2644765e-11 | 2.1516122e-12 | 9.1260596e-13 |
| pglib_opf_case3012wp_k | matpower | veragrid | branch_loading | percentage_points | 3572/3572 | 3.6708521e-09 | 3.024082e-10 | 6.6159522e-11 | 2.8497595e-11 |
| pglib_opf_case3012wp_k | matpower | pypsa | generator_power | MW | 385/385 | 38.472487 | 10.365298 | 1.7067237e-11 | 0.45666213 |
| pglib_opf_case3012wp_k | matpower | pypsa | bus_generation | MW | 3012/3012 | 2.0364268e-08 | 1.4426575e-11 | 0 | 1.4514311e-11 |
| pglib_opf_case3012wp_k | matpower | pypsa | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k | matpower | pypsa | branch_angle_difference | degrees | 3572/3572 | 3.6664005e-11 | 1.5865895e-11 | 4.1162802e-12 | 1.5108616e-12 |
| pglib_opf_case3012wp_k | matpower | pypsa | branch_loading | percentage_points | 3572/3572 | 3.4812153e-09 | 5.2284186e-11 | 1.4088641e-11 | 7.2334816e-12 |
| pglib_opf_case3012wp_k | veragrid | pypsa | generator_power | MW | 385/385 | 2.2725715e-09 | 3.5327048e-10 | 7.1054274e-15 | 1.8815209e-11 |
| pglib_opf_case3012wp_k | veragrid | pypsa | bus_generation | MW | 3012/3012 | 2.2725715e-09 | 7.1054274e-15 | 0 | 2.4049795e-12 |
| pglib_opf_case3012wp_k | veragrid | pypsa | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k | veragrid | pypsa | branch_angle_difference | degrees | 3572/3572 | 7.6336271e-11 | 2.0252333e-11 | 5.0106974e-12 | 1.859601e-12 |
| pglib_opf_case3012wp_k | veragrid | pypsa | branch_loading | percentage_points | 3572/3572 | 1.2132091e-09 | 3.109313e-10 | 6.5523587e-11 | 2.7588638e-11 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | generator_power | MW | 385/385 | 306.06737 | 138.06608 | 32.899103 | 8.9893741 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | bus_generation | MW | 3012/3012 | 1.0529821e-06 | 2.4591372e-10 | 0 | 7.613907e-10 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3572/3572 | 4.9215903e-10 | 9.2352749e-11 | 1.0879792e-11 | 5.3347749e-12 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | branch_loading | percentage_points | 3572/3572 | 4.9756574e-07 | 2.6118629e-09 | 2.9754109e-10 | 2.8529962e-10 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | generator_power | MW | 385/385 | 268.94253 | 138.06608 | 32.899103 | 8.6258797 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | bus_generation | MW | 3012/3012 | 1.0529821e-06 | 4.7174353e-11 | 0 | 7.4046638e-10 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3572/3572 | 4.9296689e-10 | 2.0091218e-11 | 4.1933776e-12 | 2.0494462e-12 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | branch_loading | percentage_points | 3572/3572 | 4.9838511e-07 | 4.6276632e-10 | 2.7355213e-11 | 1.7925603e-10 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | generator_power | MW | 385/385 | 575.0099 | 122.64753 | 9.554384e-11 | 4.3805638 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | bus_generation | MW | 3012/3012 | 2.0890525e-08 | 1.6539602e-10 | 0 | 2.3622102e-11 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3572/3572 | 4.4311488e-10 | 8.1357943e-11 | 1.1129736e-11 | 5.1969809e-12 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3572/3572 | 6.0146945e-09 | 1.6305025e-09 | 2.8803155e-10 | 1.2017625e-10 |
| pglib_opf_case3022_goc | matpower | veragrid | generator_power | MW | 327/327 | 333.75429 | 8.4715976e-07 | 6.1572689e-08 | 2.0413107 |
| pglib_opf_case3022_goc | matpower | veragrid | bus_generation | MW | 3022/3022 | 333.75429 | 7.1510493e-08 | 2.1259794e-11 | 0.22088306 |
| pglib_opf_case3022_goc | matpower | veragrid | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc | matpower | veragrid | branch_angle_difference | degrees | 4135/4135 | 4.098418 | 2.1765796e-09 | 3.2020553e-10 | 0.0019823063 |
| pglib_opf_case3022_goc | matpower | veragrid | branch_loading | percentage_points | 4135/4135 | 33.543145 | 5.5399711e-08 | 1.2094952e-08 | 0.0161433 |
| pglib_opf_case3022_goc | matpower | pypsa | generator_power | MW | 327/327 | 333.75429 | 4.9245099e-07 | 3.8427561e-08 | 2.0413107 |
| pglib_opf_case3022_goc | matpower | pypsa | bus_generation | MW | 3022/3022 | 333.75429 | 4.1748132e-08 | 2.1259794e-11 | 0.22088306 |
| pglib_opf_case3022_goc | matpower | pypsa | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc | matpower | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.4635363 | 0.056576285 | 0.035094177 |
| pglib_opf_case3022_goc | matpower | pypsa | branch_loading | percentage_points | 4135/4135 | 33.543145 | 4.5055901e-08 | 7.4865035e-09 | 0.016143299 |
| pglib_opf_case3022_goc | veragrid | pypsa | generator_power | MW | 327/327 | 1.6592209e-06 | 3.3247066e-07 | 1.6938063e-08 | 1.8249314e-08 |
| pglib_opf_case3022_goc | veragrid | pypsa | bus_generation | MW | 3022/3022 | 1.6592209e-06 | 1.8552183e-08 | 0 | 1.9746941e-09 |
| pglib_opf_case3022_goc | veragrid | pypsa | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc | veragrid | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.46161467 | 0.056442152 | 0.033111871 |
| pglib_opf_case3022_goc | veragrid | pypsa | branch_loading | percentage_points | 4135/4135 | 1.2117222e-07 | 2.7534484e-08 | 3.8339725e-09 | 1.6692333e-09 |
| pglib_opf_case3022_goc__api | matpower | veragrid | generator_power | MW | 327/327 | 1.7457015e-08 | 1.2241072e-08 | 2.0843686e-09 | 9.6448856e-10 |
| pglib_opf_case3022_goc__api | matpower | veragrid | bus_generation | MW | 3022/3022 | 1.7457015e-08 | 2.321143e-09 | 2.6293634e-11 | 1.0428112e-10 |
| pglib_opf_case3022_goc__api | matpower | veragrid | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc__api | matpower | veragrid | branch_angle_difference | degrees | 4135/4135 | 8.8418854e-09 | 5.8228014e-11 | 1.0985646e-11 | 6.8878733e-12 |
| pglib_opf_case3022_goc__api | matpower | veragrid | branch_loading | percentage_points | 4135/4135 | 7.2708559e-08 | 2.596083e-09 | 4.0655657e-10 | 2.2804738e-10 |
| pglib_opf_case3022_goc__api | matpower | pypsa | generator_power | MW | 327/327 | 1.9456849e-08 | 1.2896157e-08 | 2.0400279e-09 | 9.7232437e-10 |
| pglib_opf_case3022_goc__api | matpower | pypsa | bus_generation | MW | 3022/3022 | 1.9456849e-08 | 2.3399772e-09 | 2.7694558e-11 | 1.0512901e-10 |
| pglib_opf_case3022_goc__api | matpower | pypsa | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc__api | matpower | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.46161467 | 0.056442152 | 0.033111871 |
| pglib_opf_case3022_goc__api | matpower | pypsa | branch_loading | percentage_points | 4135/4135 | 8.1037541e-08 | 2.7853409e-09 | 4.1096335e-10 | 2.382408e-10 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | generator_power | MW | 327/327 | 1.9998332e-09 | 5.1153819e-10 | 6.288019e-11 | 3.2834365e-11 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | bus_generation | MW | 3022/3022 | 1.9998332e-09 | 6.6040684e-11 | 0 | 3.5528912e-12 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.46161467 | 0.056442152 | 0.033111871 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | branch_loading | percentage_points | 4135/4135 | 8.3289819e-09 | 2.0675643e-10 | 2.5425884e-11 | 1.8310119e-11 |
| pglib_opf_case30_as | matpower | veragrid | generator_power | MW | 6/6 | 8.0059692e-09 | 7.8258658e-09 | 6.2049352e-09 | 3.3359241e-09 |
| pglib_opf_case30_as | matpower | veragrid | bus_generation | MW | 30/30 | 8.0059692e-09 | 6.9613695e-09 | 2.0014925e-09 | 6.6718483e-10 |
| pglib_opf_case30_as | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 2.385272e-10 | 2.3476425e-10 | 1.756848e-10 | 5.3100989e-11 |
| pglib_opf_case30_as | matpower | veragrid | branch_loading | percentage_points | 41/41 | 4.4737902e-09 | 4.097879e-09 | 2.8178988e-09 | 1.1154648e-09 |
| pglib_opf_case30_as | matpower | pypsa | generator_power | MW | 6/6 | 8.0059692e-09 | 7.825841e-09 | 6.2046865e-09 | 3.3358412e-09 |
| pglib_opf_case30_as | matpower | pypsa | bus_generation | MW | 30/30 | 8.0059692e-09 | 6.9612253e-09 | 2.0014925e-09 | 6.6716825e-10 |
| pglib_opf_case30_as | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 2.3852142e-10 | 2.3477535e-10 | 1.7569057e-10 | 5.3103971e-11 |
| pglib_opf_case30_as | matpower | pypsa | branch_loading | percentage_points | 41/41 | 4.4738755e-09 | 4.0978279e-09 | 2.818112e-09 | 1.1155073e-09 |
| pglib_opf_case30_as | veragrid | pypsa | generator_power | MW | 6/6 | 4.9737992e-13 | 4.7251092e-13 | 2.4868996e-13 | 8.2896653e-14 |
| pglib_opf_case30_as | veragrid | pypsa | bus_generation | MW | 30/30 | 4.9737992e-13 | 3.5313974e-13 | 0 | 1.6579331e-14 |
| pglib_opf_case30_as | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 3.6415315e-14 | 3.3928416e-14 | 1.2878587e-14 | 6.9802734e-15 |
| pglib_opf_case30_as | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 8.1001872e-13 | 6.4801498e-13 | 2.9665159e-13 | 1.5326493e-13 |
| pglib_opf_case30_as__api | matpower | veragrid | generator_power | MW | 6/6 | 1.4883835e-07 | 1.4746626e-07 | 1.3511751e-07 | 6.7149456e-08 |
| pglib_opf_case30_as__api | matpower | veragrid | bus_generation | MW | 30/30 | 1.4883835e-07 | 1.4088026e-07 | 4.2095814e-08 | 1.3429891e-08 |
| pglib_opf_case30_as__api | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as__api | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 4.5173034e-09 | 4.5048258e-09 | 3.3811212e-09 | 9.1151319e-10 |
| pglib_opf_case30_as__api | matpower | veragrid | branch_loading | percentage_points | 41/41 | 1.3783514e-07 | 1.1930593e-07 | 4.8721326e-08 | 2.0861578e-08 |
| pglib_opf_case30_as__api | matpower | pypsa | generator_power | MW | 6/6 | 1.4883835e-07 | 1.4746626e-07 | 1.3511744e-07 | 6.7149876e-08 |
| pglib_opf_case30_as__api | matpower | pypsa | bus_generation | MW | 30/30 | 1.4883835e-07 | 1.4088022e-07 | 4.209631e-08 | 1.3429975e-08 |
| pglib_opf_case30_as__api | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as__api | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 4.5173785e-09 | 4.5048793e-09 | 3.3811673e-09 | 9.1151979e-10 |
| pglib_opf_case30_as__api | matpower | pypsa | branch_loading | percentage_points | 41/41 | 1.3783938e-07 | 1.1930845e-07 | 4.8722256e-08 | 2.0861809e-08 |
| pglib_opf_case30_as__api | veragrid | pypsa | generator_power | MW | 6/6 | 1.6342483e-12 | 1.5837998e-12 | 1.1297629e-12 | 4.6658973e-13 |
| pglib_opf_case30_as__api | veragrid | pypsa | bus_generation | MW | 30/30 | 1.6342483e-12 | 1.3416468e-12 | 1.6484591e-13 | 9.3317946e-14 |
| pglib_opf_case30_as__api | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as__api | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 7.5051076e-14 | 6.6702199e-14 | 2.4424907e-14 | 1.3783013e-14 |
| pglib_opf_case30_as__api | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 4.2348347e-12 | 2.9245939e-12 | 7.1054274e-13 | 3.564195e-13 |
| pglib_opf_case30_ieee | matpower | veragrid | generator_power | MW | 6/6 | 5.7937655e-11 | 5.7898575e-11 | 5.7546856e-11 | 1.9182285e-11 |
| pglib_opf_case30_ieee | matpower | veragrid | bus_generation | MW | 30/30 | 5.7937655e-11 | 5.7710992e-11 | 0 | 3.8364571e-12 |
| pglib_opf_case30_ieee | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 1.5738522e-12 | 1.3010037e-12 | 2.0050628e-13 | 1.0497822e-13 |
| pglib_opf_case30_ieee | matpower | veragrid | branch_loading | percentage_points | 41/41 | 3.4631853e-11 | 2.3553071e-11 | 2.9132252e-12 | 1.6382099e-12 |
| pglib_opf_case30_ieee | matpower | pypsa | generator_power | MW | 6/6 | 5.7411853e-11 | 5.740759e-11 | 5.736922e-11 | 1.9123073e-11 |
| pglib_opf_case30_ieee | matpower | pypsa | bus_generation | MW | 30/30 | 5.7411853e-11 | 5.7387126e-11 | 0 | 3.8246147e-12 |
| pglib_opf_case30_ieee | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 1.5862867e-12 | 1.3166357e-12 | 2.0761171e-13 | 1.0597702e-13 |
| pglib_opf_case30_ieee | matpower | pypsa | branch_loading | percentage_points | 41/41 | 3.4631853e-11 | 2.3598545e-11 | 3.0908609e-12 | 1.6167352e-12 |
| pglib_opf_case30_ieee | veragrid | pypsa | generator_power | MW | 6/6 | 5.2580162e-13 | 5.0803806e-13 | 3.4816594e-13 | 1.1605531e-13 |
| pglib_opf_case30_ieee | veragrid | pypsa | bus_generation | MW | 30/30 | 5.2580162e-13 | 4.2277293e-13 | 0 | 2.3211063e-14 |
| pglib_opf_case30_ieee | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 3.1086245e-14 | 2.8355096e-14 | 2.0428104e-14 | 1.0044134e-14 |
| pglib_opf_case30_ieee | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 1.0560441e-12 | 9.547918e-13 | 3.6592951e-13 | 1.6665937e-13 |
| pglib_opf_case30_ieee__api | matpower | veragrid | generator_power | MW | 6/6 | 1.7121238e-10 | 1.711399e-10 | 1.7048762e-10 | 5.6829208e-11 |
| pglib_opf_case30_ieee__api | matpower | veragrid | bus_generation | MW | 30/30 | 1.7121238e-10 | 1.7079202e-10 | 0 | 1.1365842e-11 |
| pglib_opf_case30_ieee__api | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 4.6682658e-12 | 3.866063e-12 | 6.0751404e-13 | 3.0798298e-13 |
| pglib_opf_case30_ieee__api | matpower | veragrid | branch_loading | percentage_points | 41/41 | 1.0267343e-10 | 6.9920247e-11 | 9.0665253e-12 | 4.7438165e-12 |
| pglib_opf_case30_ieee__api | matpower | pypsa | generator_power | MW | 6/6 | 1.7021762e-10 | 1.7020909e-10 | 1.7013235e-10 | 5.6710784e-11 |
| pglib_opf_case30_ieee__api | matpower | pypsa | bus_generation | MW | 30/30 | 1.7021762e-10 | 1.7016816e-10 | 0 | 1.1342157e-11 |
| pglib_opf_case30_ieee__api | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 4.6789239e-12 | 3.8852477e-12 | 6.1373129e-13 | 3.0947709e-13 |
| pglib_opf_case30_ieee__api | matpower | pypsa | branch_loading | percentage_points | 41/41 | 1.0267343e-10 | 6.9999828e-11 | 9.3507424e-12 | 4.7872627e-12 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | generator_power | MW | 6/6 | 9.9475983e-13 | 9.5923269e-13 | 6.3948846e-13 | 2.1316282e-13 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | bus_generation | MW | 30/30 | 9.9475983e-13 | 7.8870244e-13 | 0 | 4.2632564e-14 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 4.9737992e-14 | 4.2632564e-14 | 2.6645353e-14 | 1.3075634e-14 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 8.1712415e-13 | 7.4038553e-13 | 3.2684966e-13 | 1.7201281e-13 |
| pglib_opf_case3120sp_k | matpower | veragrid | generator_power | MW | 298/298 | 79.033091 | 28.411191 | 3.5460346e-11 | 1.1283608 |
| pglib_opf_case3120sp_k | matpower | veragrid | bus_generation | MW | 3120/3120 | 2.5765189e-08 | 2.3495801e-11 | 0 | 2.0350347e-11 |
| pglib_opf_case3120sp_k | matpower | veragrid | served_load | MW | 2314/2314 | 0 | 0 | 0 | 0 |
| pglib_opf_case3120sp_k | matpower | veragrid | branch_angle_difference | degrees | 3693/3693 | 1.8859581e-11 | 5.2015769e-12 | 9.2236774e-13 | 3.7718791e-13 |
| pglib_opf_case3120sp_k | matpower | veragrid | branch_loading | percentage_points | 3693/3693 | 5.9099392e-09 | 1.3147883e-10 | 3.689351e-11 | 1.6138072e-11 |
| pglib_opf_case3120sp_k | matpower | pypsa | generator_power | MW | 298/298 | 79.033091 | 28.411191 | 3.3338665e-11 | 1.1283608 |
| pglib_opf_case3120sp_k | matpower | pypsa | bus_generation | MW | 3120/3120 | 2.3911753e-08 | 2.1245938e-11 | 0 | 1.9154746e-11 |
| pglib_opf_case3120sp_k | matpower | pypsa | served_load | MW | 2314/2314 | 0 | 0 | 0 | 0 |
| pglib_opf_case3120sp_k | matpower | pypsa | branch_angle_difference | degrees | 3693/3693 | 3.1444541e-11 | 1.1990622e-11 | 3.6697562e-12 | 1.2884601e-12 |
| pglib_opf_case3120sp_k | matpower | pypsa | branch_loading | percentage_points | 3693/3693 | 5.6040008e-09 | 9.8294777e-11 | 1.7863755e-11 | 1.0176054e-11 |
| pglib_opf_case3120sp_k | veragrid | pypsa | generator_power | MW | 298/298 | 2.4344899e-09 | 2.6543773e-10 | 7.1054274e-15 | 1.4672809e-11 |
| pglib_opf_case3120sp_k | veragrid | pypsa | bus_generation | MW | 3120/3120 | 2.4344899e-09 | 7.1054274e-15 | 0 | 1.4014146e-12 |
| pglib_opf_case3120sp_k | veragrid | pypsa | served_load | MW | 2314/2314 | 0 | 0 | 0 | 0 |
| pglib_opf_case3120sp_k | veragrid | pypsa | branch_angle_difference | degrees | 3693/3693 | 3.0748015e-11 | 1.0928778e-11 | 3.491607e-12 | 1.2226129e-12 |
| pglib_opf_case3120sp_k | veragrid | pypsa | branch_loading | percentage_points | 3693/3693 | 4.5602633e-10 | 9.8835571e-11 | 3.0186165e-11 | 1.1730743e-11 |
| pglib_opf_case3120sp_k__api | matpower | veragrid | generator_power | MW | 0/298 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | veragrid | bus_generation | MW | 0/3120 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | veragrid | served_load | MW | 0/2314 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | veragrid | branch_angle_difference | degrees | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | veragrid | branch_loading | percentage_points | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | generator_power | MW | 0/298 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | bus_generation | MW | 0/3120 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | served_load | MW | 0/2314 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | branch_angle_difference | degrees | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | branch_loading | percentage_points | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | generator_power | MW | 298/298 | 8.8875254e-09 | 1.9185404e-09 | 2.9780267e-11 | 6.5624428e-11 |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | bus_generation | MW | 3120/3120 | 8.8875254e-09 | 2.0409416e-11 | 0 | 6.2678572e-12 |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | served_load | MW | 2314/2314 | 0 | 0 | 0 | 0 |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3693/3693 | 1.2742252e-10 | 1.8293181e-11 | 3.4483694e-12 | 1.4238494e-12 |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3693/3693 | 1.5195916e-09 | 4.1378755e-10 | 7.5836226e-11 | 3.3162394e-11 |
| pglib_opf_case3375wp_k | matpower | veragrid | generator_power | MW | 479/479 | 71.924418 | 33.804383 | 3.7977088e-11 | 0.90635602 |
| pglib_opf_case3375wp_k | matpower | veragrid | bus_generation | MW | 3374/3374 | 38.164873 | 4.7112962e-11 | 8.0291329e-13 | 0.022622924 |
| pglib_opf_case3375wp_k | matpower | veragrid | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k | matpower | veragrid | branch_angle_difference | degrees | 4161/4161 | 1.0943253 | 3.6918024e-11 | 6.3007377e-12 | 0.00039808424 |
| pglib_opf_case3375wp_k | matpower | veragrid | branch_loading | percentage_points | 4161/4161 | 6.1655691 | 1.1076255e-09 | 1.8856738e-10 | 0.0034618082 |
| pglib_opf_case3375wp_k | matpower | pypsa | generator_power | MW | 479/479 | 76.924708 | 34.043126 | 3.7988457e-11 | 1.0681925 |
| pglib_opf_case3375wp_k | matpower | pypsa | bus_generation | MW | 3374/3374 | 76.924708 | 4.7112962e-11 | 8.024359e-13 | 0.045598523 |
| pglib_opf_case3375wp_k | matpower | pypsa | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k | matpower | pypsa | branch_angle_difference | degrees | 4161/4161 | 2.5267814 | 0.09814848 | 0.01231935 | 0.008478768 |
| pglib_opf_case3375wp_k | matpower | pypsa | branch_loading | percentage_points | 4161/4161 | 10.639655 | 1.0889138e-10 | 2.0762059e-11 | 0.007499213 |
| pglib_opf_case3375wp_k | veragrid | pypsa | generator_power | MW | 479/479 | 80.2 | 1.4451581e-09 | 7.1054274e-15 | 0.3348643 |
| pglib_opf_case3375wp_k | veragrid | pypsa | bus_generation | MW | 3374/3374 | 80.2 | 1.4210855e-14 | 0 | 0.047540012 |
| pglib_opf_case3375wp_k | veragrid | pypsa | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k | veragrid | pypsa | branch_angle_difference | degrees | 4161/4161 | 2.5267814 | 0.097370363 | 0.012276123 | 0.0086298205 |
| pglib_opf_case3375wp_k | veragrid | pypsa | branch_loading | percentage_points | 4161/4161 | 12.956381 | 9.2329699e-10 | 1.7389823e-10 | 0.0073466417 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | generator_power | MW | 479/479 | 161.15087 | 119.60915 | 36.173066 | 8.8968826 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | bus_generation | MW | 3374/3374 | 159.56612 | 8.4420989e-09 | 5.9740879e-12 | 0.35398943 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 4161/4161 | 4.4458712 | 6.2600947e-10 | 3.3519854e-12 | 0.0076130537 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | branch_loading | percentage_points | 4161/4161 | 69.006281 | 7.8318784e-09 | 9.6402886e-11 | 0.092634161 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | generator_power | MW | 479/479 | 161.15087 | 119.60915 | 36.135234 | 8.9050787 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | bus_generation | MW | 3374/3374 | 159.56612 | 8.4420989e-09 | 5.4871663e-12 | 0.35515302 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 4161/4161 | 4.4458712 | 0.15202498 | 0.013788419 | 0.015162513 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | branch_loading | percentage_points | 4161/4161 | 69.006281 | 7.8413763e-09 | 3.7253756e-11 | 0.089713049 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | generator_power | MW | 479/479 | 206.59854 | 62.102 | 4.7862159e-12 | 1.5965755 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | bus_generation | MW | 3374/3374 | 206.59854 | 2.8232705e-11 | 0 | 0.22666262 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 4161/4161 | 5.8087037 | 0.11387115 | 0.012829102 | 0.012456184 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 4161/4161 | 36.39485 | 2.6123743e-10 | 5.2651217e-11 | 0.062813399 |
| pglib_opf_case3970_goc | matpower | veragrid | generator_power | MW | 383/383 | 1.9980973e-08 | 1.1974095e-10 | 7.5459639e-12 | 6.0171819e-11 |
| pglib_opf_case3970_goc | matpower | veragrid | bus_generation | MW | 3970/3970 | 1.9974664e-08 | 1.0184635e-11 | 0 | 5.7204632e-12 |
| pglib_opf_case3970_goc | matpower | veragrid | served_load | MW | 2744/2744 | 0 | 0 | 0 | 0 |
| pglib_opf_case3970_goc | matpower | veragrid | branch_angle_difference | degrees | 6641/6641 | 1.5696311e-10 | 1.9316282e-11 | 3.6530778e-12 | 1.7774198e-12 |
| pglib_opf_case3970_goc | matpower | veragrid | branch_loading | percentage_points | 6641/6641 | 8.7271825e-09 | 6.1738632e-10 | 1.5813839e-10 | 7.2571443e-11 |
| pglib_opf_case3970_goc | matpower | pypsa | generator_power | MW | 383/383 | 1.1453267e-08 | 1.197526e-10 | 7.5459639e-12 | 3.7906273e-11 |
| pglib_opf_case3970_goc | matpower | pypsa | bus_generation | MW | 3970/3970 | 1.1447014e-08 | 1.0184635e-11 | 0 | 3.5724299e-12 |
| pglib_opf_case3970_goc | matpower | pypsa | served_load | MW | 2744/2744 | 0 | 0 | 0 | 0 |
| pglib_opf_case3970_goc | matpower | pypsa | branch_angle_difference | degrees | 6641/6641 | 5.4232396e-11 | 1.0293055e-11 | 2.7107205e-12 | 1.1657884e-12 |
| pglib_opf_case3970_goc | matpower | pypsa | branch_loading | percentage_points | 6641/6641 | 1.5229421e-08 | 8.0149221e-10 | 1.7531576e-10 | 8.4454914e-11 |
| pglib_opf_case3970_goc | veragrid | pypsa | generator_power | MW | 383/383 | 8.5277065e-09 | 8.3844043e-15 | 2.220446e-16 | 2.2265948e-11 |
| pglib_opf_case3970_goc | veragrid | pypsa | bus_generation | MW | 3970/3970 | 8.5276497e-09 | 0 | 0 | 2.1480405e-12 |
| pglib_opf_case3970_goc | veragrid | pypsa | served_load | MW | 2744/2744 | 0 | 0 | 0 | 0 |
| pglib_opf_case3970_goc | veragrid | pypsa | branch_angle_difference | degrees | 6641/6641 | 1.5584156e-10 | 1.7194265e-11 | 3.2090997e-12 | 1.52977e-12 |
| pglib_opf_case3970_goc | veragrid | pypsa | branch_loading | percentage_points | 6641/6641 | 2.3956604e-08 | 1.0970767e-09 | 2.8883207e-10 | 1.3629164e-10 |
| pglib_opf_case3970_goc__api | matpower | veragrid | generator_power | MW | 0/383 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | veragrid | bus_generation | MW | 0/3970 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | veragrid | served_load | MW | 0/2744 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | generator_power | MW | 0/383 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | bus_generation | MW | 0/3970 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | served_load | MW | 0/2744 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | veragrid | pypsa | generator_power | MW | 383/383 | 7.7279651e-08 | 1.9261372e-08 | 9.5340624e-10 | 9.878709e-10 |
| pglib_opf_case3970_goc__api | veragrid | pypsa | bus_generation | MW | 3970/3970 | 7.7279651e-08 | 8.9049763e-10 | 0 | 9.5303437e-11 |
| pglib_opf_case3970_goc__api | veragrid | pypsa | served_load | MW | 2744/2744 | 0 | 0 | 0 | 0 |
| pglib_opf_case3970_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6641/6641 | 4.7330397e-09 | 2.5560398e-10 | 3.0567326e-11 | 1.851918e-11 |
| pglib_opf_case3970_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6641/6641 | 6.7039842e-08 | 5.3896812e-09 | 1.0490426e-09 | 4.6663854e-10 |
| pglib_opf_case39_epri | matpower | veragrid | generator_power | MW | 10/10 | 2.4758208e-08 | 2.3310964e-08 | 1.0285765e-08 | 4.950935e-09 |
| pglib_opf_case39_epri | matpower | veragrid | bus_generation | MW | 39/39 | 2.4758208e-08 | 1.8647621e-08 | 2.2179357e-09 | 1.2694705e-09 |
| pglib_opf_case39_epri | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri | matpower | veragrid | branch_angle_difference | degrees | 46/46 | 2.5247243e-10 | 2.3584925e-10 | 5.5353055e-11 | 3.3093518e-11 |
| pglib_opf_case39_epri | matpower | veragrid | branch_loading | percentage_points | 46/46 | 3.7662611e-09 | 3.3093526e-09 | 9.1102237e-10 | 5.0538402e-10 |
| pglib_opf_case39_epri | matpower | pypsa | generator_power | MW | 10/10 | 2.4751728e-08 | 2.3305067e-08 | 1.0285117e-08 | 4.9503033e-09 |
| pglib_opf_case39_epri | matpower | pypsa | bus_generation | MW | 39/39 | 2.4751728e-08 | 1.8643603e-08 | 2.2179684e-09 | 1.2693085e-09 |
| pglib_opf_case39_epri | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri | matpower | pypsa | branch_angle_difference | degrees | 46/46 | 2.5237379e-10 | 2.3576442e-10 | 5.5324634e-11 | 3.3082516e-11 |
| pglib_opf_case39_epri | matpower | pypsa | branch_loading | percentage_points | 46/46 | 3.7650834e-09 | 3.3083803e-09 | 9.1081809e-10 | 5.0524585e-10 |
| pglib_opf_case39_epri | veragrid | pypsa | generator_power | MW | 10/10 | 6.4801498e-12 | 5.9116445e-12 | 7.9509732e-13 | 6.6435746e-13 |
| pglib_opf_case39_epri | veragrid | pypsa | bus_generation | MW | 39/39 | 6.4801498e-12 | 4.0797943e-12 | 0 | 1.7034807e-13 |
| pglib_opf_case39_epri | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri | veragrid | pypsa | branch_angle_difference | degrees | 46/46 | 9.8643316e-14 | 8.4829366e-14 | 3.2918113e-14 | 1.6016098e-14 |
| pglib_opf_case39_epri | veragrid | pypsa | branch_loading | percentage_points | 46/46 | 1.1777246e-12 | 1.0290435e-12 | 5.3468341e-13 | 1.7673725e-13 |
| pglib_opf_case39_epri__api | matpower | veragrid | generator_power | MW | 10/10 | 2.3181315e-08 | 2.2183784e-08 | 1.3206011e-08 | 7.0506493e-09 |
| pglib_opf_case39_epri__api | matpower | veragrid | bus_generation | MW | 39/39 | 2.3181315e-08 | 1.896952e-08 | 7.9902293e-09 | 1.8078588e-09 |
| pglib_opf_case39_epri__api | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri__api | matpower | veragrid | branch_angle_difference | degrees | 46/46 | 2.3390179e-10 | 2.1946014e-10 | 1.0508927e-10 | 4.3399923e-11 |
| pglib_opf_case39_epri__api | matpower | veragrid | branch_loading | percentage_points | 46/46 | 3.4892906e-09 | 3.0781635e-09 | 1.0087815e-09 | 6.0941479e-10 |
| pglib_opf_case39_epri__api | matpower | pypsa | generator_power | MW | 10/10 | 2.3135044e-08 | 2.214307e-08 | 1.3215299e-08 | 7.0486257e-09 |
| pglib_opf_case39_epri__api | matpower | pypsa | bus_generation | MW | 39/39 | 2.3135044e-08 | 1.8946707e-08 | 7.9986876e-09 | 1.8073399e-09 |
| pglib_opf_case39_epri__api | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri__api | matpower | pypsa | branch_angle_difference | degrees | 46/46 | 2.3336888e-10 | 2.1898878e-10 | 1.05147e-10 | 4.3378802e-11 |
| pglib_opf_case39_epri__api | matpower | pypsa | branch_loading | percentage_points | 46/46 | 3.4814747e-09 | 3.0715498e-09 | 1.0068097e-09 | 6.0905564e-10 |
| pglib_opf_case39_epri__api | veragrid | pypsa | generator_power | MW | 10/10 | 4.6270543e-11 | 4.3497721e-11 | 1.8542323e-11 | 7.2304829e-12 |
| pglib_opf_case39_epri__api | veragrid | pypsa | bus_generation | MW | 39/39 | 4.6270543e-11 | 3.4563072e-11 | 0 | 1.85397e-12 |
| pglib_opf_case39_epri__api | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri__api | veragrid | pypsa | branch_angle_difference | degrees | 46/46 | 5.3290705e-13 | 4.7135629e-13 | 1.4677148e-13 | 6.676023e-14 |
| pglib_opf_case39_epri__api | veragrid | pypsa | branch_loading | percentage_points | 46/46 | 7.8159701e-12 | 6.6137318e-12 | 2.9096725e-12 | 1.092988e-12 |
| pglib_opf_case3_lmbd | matpower | veragrid | generator_power | MW | 3/3 | 3.3284209e-08 | 3.3284209e-08 | 3.3284209e-08 | 2.2189473e-08 |
| pglib_opf_case3_lmbd | matpower | veragrid | bus_generation | MW | 3/3 | 3.3284209e-08 | 3.3284209e-08 | 3.3284209e-08 | 2.2189473e-08 |
| pglib_opf_case3_lmbd | matpower | veragrid | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd | matpower | veragrid | branch_angle_difference | degrees | 3/3 | 1.0358527e-08 | 1.0264771e-08 | 9.4209668e-09 | 6.9056846e-09 |
| pglib_opf_case3_lmbd | matpower | veragrid | branch_loading | percentage_points | 3/3 | 2.6392755e-08 | 2.5869364e-08 | 2.1158843e-08 | 8.9208597e-09 |
| pglib_opf_case3_lmbd | matpower | pypsa | generator_power | MW | 3/3 | 3.3284209e-08 | 3.3284209e-08 | 3.3284203e-08 | 2.2189463e-08 |
| pglib_opf_case3_lmbd | matpower | pypsa | bus_generation | MW | 3/3 | 3.3284209e-08 | 3.3284209e-08 | 3.3284203e-08 | 2.2189463e-08 |
| pglib_opf_case3_lmbd | matpower | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd | matpower | pypsa | branch_angle_difference | degrees | 3/3 | 1.0358525e-08 | 1.0264769e-08 | 9.4209661e-09 | 6.9056825e-09 |
| pglib_opf_case3_lmbd | matpower | pypsa | branch_loading | percentage_points | 3/3 | 2.6392755e-08 | 2.5869364e-08 | 2.1158843e-08 | 8.9208596e-09 |
| pglib_opf_case3_lmbd | veragrid | pypsa | generator_power | MW | 3/3 | 2.8421709e-14 | 2.7853275e-14 | 2.2737368e-14 | 9.4739031e-15 |
| pglib_opf_case3_lmbd | veragrid | pypsa | bus_generation | MW | 3/3 | 2.8421709e-14 | 2.7853275e-14 | 2.2737368e-14 | 9.4739031e-15 |
| pglib_opf_case3_lmbd | veragrid | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd | veragrid | pypsa | branch_angle_difference | degrees | 3/3 | 1.0658141e-14 | 1.0587087e-14 | 9.9475983e-15 | 6.8093679e-15 |
| pglib_opf_case3_lmbd | veragrid | pypsa | branch_loading | percentage_points | 3/3 | 1.2490009e-16 | 1.2462253e-16 | 1.2212453e-16 | 7.8640798e-17 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | generator_power | MW | 3/3 | 3.9650615e-08 | 3.9650615e-08 | 3.9650615e-08 | 2.6433743e-08 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | bus_generation | MW | 3/3 | 3.9650615e-08 | 3.9650615e-08 | 3.9650615e-08 | 2.6433743e-08 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | branch_angle_difference | degrees | 3/3 | 1.233985e-08 | 1.2228161e-08 | 1.1222958e-08 | 8.2265667e-09 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | branch_loading | percentage_points | 3/3 | 3.1441019e-08 | 3.0817516e-08 | 2.5205993e-08 | 1.0627194e-08 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | generator_power | MW | 3/3 | 3.9650615e-08 | 3.9650615e-08 | 3.965061e-08 | 2.6433734e-08 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | bus_generation | MW | 3/3 | 3.9650615e-08 | 3.9650615e-08 | 3.965061e-08 | 2.6433734e-08 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | branch_angle_difference | degrees | 3/3 | 1.2339843e-08 | 1.2228154e-08 | 1.1222954e-08 | 8.226562e-09 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | branch_loading | percentage_points | 3/3 | 3.1441019e-08 | 3.0817516e-08 | 2.5205993e-08 | 1.0627194e-08 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | generator_power | MW | 3/3 | 2.8421709e-14 | 2.7853275e-14 | 2.2737368e-14 | 9.4739031e-15 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | bus_generation | MW | 3/3 | 2.8421709e-14 | 2.7853275e-14 | 2.2737368e-14 | 9.4739031e-15 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | branch_angle_difference | degrees | 3/3 | 1.4210855e-14 | 1.4068746e-14 | 1.2789769e-14 | 9.4739031e-15 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | branch_loading | percentage_points | 3/3 | 1.3877788e-16 | 1.3822277e-16 | 1.3322676e-16 | 8.3266727e-17 |
| pglib_opf_case4020_goc | matpower | veragrid | generator_power | MW | 352/352 | 7.8555001 | 3.0980758e-09 | 1.1952039e-10 | 0.044633523 |
| pglib_opf_case4020_goc | matpower | veragrid | bus_generation | MW | 4020/4020 | 5.3777626e-08 | 7.526296e-11 | 0 | 1.880606e-11 |
| pglib_opf_case4020_goc | matpower | veragrid | served_load | MW | 2606/2606 | 0 | 0 | 0 | 0 |
| pglib_opf_case4020_goc | matpower | veragrid | branch_angle_difference | degrees | 6988/6988 | 7.4876616e-10 | 6.7786918e-11 | 1.4376128e-11 | 6.3759362e-12 |
| pglib_opf_case4020_goc | matpower | veragrid | branch_loading | percentage_points | 6988/6988 | 2.1852202e-08 | 1.7335544e-09 | 3.5707757e-10 | 1.6516212e-10 |
| pglib_opf_case4020_goc | matpower | pypsa | generator_power | MW | 352/352 | 7.8555 | 3.0980758e-09 | 1.1952039e-10 | 0.044633523 |
| pglib_opf_case4020_goc | matpower | pypsa | bus_generation | MW | 4020/4020 | 5.7211764e-09 | 7.526296e-11 | 0 | 5.8216174e-12 |
| pglib_opf_case4020_goc | matpower | pypsa | served_load | MW | 2606/2606 | 0 | 0 | 0 | 0 |
| pglib_opf_case4020_goc | matpower | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.92992 | 0.79906616 | 0.098768621 | 0.055851125 |
| pglib_opf_case4020_goc | matpower | pypsa | branch_loading | percentage_points | 6988/6988 | 1.9981407e-08 | 1.6027543e-09 | 2.3470341e-10 | 1.2717045e-10 |
| pglib_opf_case4020_goc | veragrid | pypsa | generator_power | MW | 352/352 | 5.2197421e-08 | 4.2348347e-14 | 0 | 1.4828938e-10 |
| pglib_opf_case4020_goc | veragrid | pypsa | bus_generation | MW | 4020/4020 | 5.2197436e-08 | 0 | 0 | 1.2984502e-11 |
| pglib_opf_case4020_goc | veragrid | pypsa | served_load | MW | 2606/2606 | 0 | 0 | 0 | 0 |
| pglib_opf_case4020_goc | veragrid | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.92992 | 0.79906616 | 0.098768621 | 0.055851125 |
| pglib_opf_case4020_goc | veragrid | pypsa | branch_loading | percentage_points | 6988/6988 | 2.1843505e-08 | 2.8591415e-09 | 4.6731019e-10 | 2.4192433e-10 |
| pglib_opf_case4020_goc__api | matpower | veragrid | generator_power | MW | 0/352 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | veragrid | bus_generation | MW | 0/4020 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | veragrid | served_load | MW | 0/2606 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | generator_power | MW | 0/352 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | bus_generation | MW | 0/4020 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | served_load | MW | 0/2606 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | veragrid | pypsa | generator_power | MW | 352/352 | 1023.5872 | 283.32076 | 11.052909 | 12.452025 |
| pglib_opf_case4020_goc__api | veragrid | pypsa | bus_generation | MW | 4020/4020 | 1023.5872 | 0.75977266 | 0 | 1.0903266 |
| pglib_opf_case4020_goc__api | veragrid | pypsa | served_load | MW | 2606/2606 | 1.015933 | 0 | 0 | 0.00038984383 |
| pglib_opf_case4020_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.8753523 | 1.323013 | 0.25605762 | 0.10705882 |
| pglib_opf_case4020_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6988/6988 | 39.630263 | 14.202028 | 3.3203563 | 1.2626732 |
| pglib_opf_case4601_goc | matpower | veragrid | generator_power | MW | 408/408 | 1.2464767e-08 | 4.6369122e-10 | 1.3824675e-11 | 8.0408947e-11 |
| pglib_opf_case4601_goc | matpower | veragrid | bus_generation | MW | 4601/4601 | 1.2454393e-08 | 1.6029844e-11 | 0 | 6.122492e-12 |
| pglib_opf_case4601_goc | matpower | veragrid | served_load | MW | 3370/3370 | 0 | 0 | 0 | 0 |
| pglib_opf_case4601_goc | matpower | veragrid | branch_angle_difference | degrees | 7199/7199 | 5.403713e-10 | 4.1444852e-11 | 5.1289417e-12 | 2.919125e-12 |
| pglib_opf_case4601_goc | matpower | veragrid | branch_loading | percentage_points | 7199/7199 | 1.0326275e-08 | 9.2145008e-10 | 1.6512089e-10 | 7.893624e-11 |
| pglib_opf_case4601_goc | matpower | pypsa | generator_power | MW | 408/408 | 2.0041199e-08 | 4.6370443e-10 | 1.3824675e-11 | 7.7592637e-11 |
| pglib_opf_case4601_goc | matpower | pypsa | bus_generation | MW | 4601/4601 | 2.0051573e-08 | 1.6029844e-11 | 0 | 5.852536e-12 |
| pglib_opf_case4601_goc | matpower | pypsa | served_load | MW | 3370/3370 | 0 | 0 | 0 | 0 |
| pglib_opf_case4601_goc | matpower | pypsa | branch_angle_difference | degrees | 7199/7199 | 1.0520296e-10 | 2.099835e-11 | 5.3896221e-12 | 2.2334e-12 |
| pglib_opf_case4601_goc | matpower | pypsa | branch_loading | percentage_points | 7199/7199 | 2.8570637e-08 | 1.2124725e-09 | 1.5960673e-10 | 9.5674762e-11 |
| pglib_opf_case4601_goc | veragrid | pypsa | generator_power | MW | 408/408 | 3.2505966e-08 | 2.8421709e-14 | 8.8817842e-16 | 1.078288e-10 |
| pglib_opf_case4601_goc | veragrid | pypsa | bus_generation | MW | 4601/4601 | 3.2505966e-08 | 0 | 0 | 9.5618428e-12 |
| pglib_opf_case4601_goc | veragrid | pypsa | served_load | MW | 3370/3370 | 0 | 0 | 0 | 0 |
| pglib_opf_case4601_goc | veragrid | pypsa | branch_angle_difference | degrees | 7199/7199 | 5.4031712e-10 | 4.6541812e-11 | 9.7640562e-12 | 4.4780124e-12 |
| pglib_opf_case4601_goc | veragrid | pypsa | branch_loading | percentage_points | 7199/7199 | 3.4016677e-08 | 1.6446722e-09 | 2.859156e-10 | 1.5306149e-10 |
| pglib_opf_case4601_goc__api | matpower | veragrid | generator_power | MW | 0/408 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | veragrid | bus_generation | MW | 0/4601 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | veragrid | served_load | MW | 0/3370 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | generator_power | MW | 0/408 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | bus_generation | MW | 0/4601 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | served_load | MW | 0/3370 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | veragrid | pypsa | generator_power | MW | 408/408 | 8.7216429e-07 | 1.0561774e-07 | 1.1360441e-09 | 5.4475446e-09 |
| pglib_opf_case4601_goc__api | veragrid | pypsa | bus_generation | MW | 4601/4601 | 8.7216426e-07 | 4.5481841e-10 | 0 | 4.830685e-10 |
| pglib_opf_case4601_goc__api | veragrid | pypsa | served_load | MW | 3370/3370 | 0 | 0 | 0 | 0 |
| pglib_opf_case4601_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 7199/7199 | 1.2468782e-09 | 3.319697e-10 | 6.2887584e-11 | 2.5813691e-11 |
| pglib_opf_case4601_goc__api | veragrid | pypsa | branch_loading | percentage_points | 7199/7199 | 4.5003998e-07 | 1.3051513e-08 | 3.1053936e-09 | 1.2450374e-09 |
| pglib_opf_case4619_goc | matpower | veragrid | generator_power | MW | 347/347 | 8.926143e-08 | 1.7708649e-09 | 1.8758612e-10 | 3.7655094e-10 |
| pglib_opf_case4619_goc | matpower | veragrid | bus_generation | MW | 4619/4619 | 8.9329632e-08 | 9.7053316e-11 | 0 | 2.6341151e-11 |
| pglib_opf_case4619_goc | matpower | veragrid | served_load | MW | 3129/3129 | 0 | 0 | 0 | 0 |
| pglib_opf_case4619_goc | matpower | veragrid | branch_angle_difference | degrees | 8150/8150 | 6.1351679e-09 | 5.6549219e-10 | 5.3796584e-11 | 3.5140446e-11 |
| pglib_opf_case4619_goc | matpower | veragrid | branch_loading | percentage_points | 8150/8150 | 1.5846819e-07 | 8.1564898e-09 | 1.1685568e-09 | 5.9164589e-10 |
| pglib_opf_case4619_goc | matpower | pypsa | generator_power | MW | 347/347 | 9.2106835e-07 | 1.7708649e-09 | 1.8758897e-10 | 2.7736884e-09 |
| pglib_opf_case4619_goc | matpower | pypsa | bus_generation | MW | 4619/4619 | 9.2100015e-07 | 9.7053316e-11 | 0 | 2.0639534e-10 |
| pglib_opf_case4619_goc | matpower | pypsa | served_load | MW | 3129/3129 | 0 | 0 | 0 | 0 |
| pglib_opf_case4619_goc | matpower | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2331153 | 1.4447466 | 0.17804657 | 0.08813975 |
| pglib_opf_case4619_goc | matpower | pypsa | branch_loading | percentage_points | 8150/8150 | 8.8775427e-07 | 6.7930515e-08 | 8.0154816e-09 | 4.8803191e-09 |
| pglib_opf_case4619_goc | veragrid | pypsa | generator_power | MW | 347/347 | 1.0103298e-06 | 4.3769433e-14 | 0 | 2.9116144e-09 |
| pglib_opf_case4619_goc | veragrid | pypsa | bus_generation | MW | 4619/4619 | 1.0103298e-06 | 0 | 0 | 2.1873356e-10 |
| pglib_opf_case4619_goc | veragrid | pypsa | served_load | MW | 3129/3129 | 0 | 0 | 0 | 0 |
| pglib_opf_case4619_goc | veragrid | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2331153 | 1.4447466 | 0.17804657 | 0.08813975 |
| pglib_opf_case4619_goc | veragrid | pypsa | branch_loading | percentage_points | 8150/8150 | 9.2180528e-07 | 6.9918535e-08 | 8.1352658e-09 | 5.1529253e-09 |
| pglib_opf_case4619_goc__api | matpower | veragrid | generator_power | MW | 0/347 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | veragrid | bus_generation | MW | 0/4619 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | veragrid | served_load | MW | 0/3129 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | generator_power | MW | 0/347 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | bus_generation | MW | 0/4619 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | served_load | MW | 0/3129 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | veragrid | pypsa | generator_power | MW | 347/347 | 9.7919178e-07 | 6.3431614e-08 | 6.1148171e-10 | 7.1036686e-09 |
| pglib_opf_case4619_goc__api | veragrid | pypsa | bus_generation | MW | 4619/4619 | 9.7919178e-07 | 2.2116637e-10 | 0 | 5.3365937e-10 |
| pglib_opf_case4619_goc__api | veragrid | pypsa | served_load | MW | 3129/3129 | 0 | 0 | 0 | 0 |
| pglib_opf_case4619_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2331153 | 1.4447466 | 0.17804657 | 0.08813975 |
| pglib_opf_case4619_goc__api | veragrid | pypsa | branch_loading | percentage_points | 8150/8150 | 2.5964952e-07 | 8.1723386e-09 | 8.7027487e-10 | 6.8413415e-10 |
| pglib_opf_case4661_sdet | matpower | veragrid | generator_power | MW | 724/724 | 1.744769e-08 | 2.3605007e-09 | 1.5083401e-10 | 1.4425016e-10 |
| pglib_opf_case4661_sdet | matpower | veragrid | bus_generation | MW | 4661/4661 | 1.744769e-08 | 2.2674271e-10 | 9.9788081e-12 | 2.213023e-11 |
| pglib_opf_case4661_sdet | matpower | veragrid | served_load | MW | 2683/2683 | 0 | 0 | 0 | 0 |
| pglib_opf_case4661_sdet | matpower | veragrid | branch_angle_difference | degrees | 5997/5997 | 3.4402153e-10 | 2.9865034e-11 | 2.931233e-12 | 1.7953026e-12 |
| pglib_opf_case4661_sdet | matpower | veragrid | branch_loading | percentage_points | 5997/5997 | 1.2476349e-08 | 8.5906578e-10 | 1.1231265e-10 | 6.2281265e-11 |
| pglib_opf_case4661_sdet | matpower | pypsa | generator_power | MW | 0/724 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | matpower | pypsa | bus_generation | MW | 0/4661 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | matpower | pypsa | served_load | MW | 0/2683 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | matpower | pypsa | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | matpower | pypsa | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | veragrid | pypsa | generator_power | MW | 0/724 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | veragrid | pypsa | bus_generation | MW | 0/4661 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | veragrid | pypsa | served_load | MW | 0/2683 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | veragrid | pypsa | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | veragrid | pypsa | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | generator_power | MW | 0/724 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | bus_generation | MW | 0/4661 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | served_load | MW | 0/2683 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | generator_power | MW | 0/724 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | bus_generation | MW | 0/4661 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | served_load | MW | 0/2683 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | generator_power | MW | 724/724 | 2.6312591e-08 | 4.9232764e-09 | 1.2280736e-10 | 2.2861262e-10 |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | bus_generation | MW | 4661/4661 | 2.6312591e-08 | 5.9925185e-10 | 0 | 3.5510668e-11 |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | served_load | MW | 2683/2683 | 0 | 0 | 0 | 0 |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 5997/5997 | 4.1313264e-10 | 5.0064983e-11 | 9.7684305e-12 | 4.0266825e-12 |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 5997/5997 | 4.0990606e-09 | 1.2711604e-09 | 2.6038016e-10 | 1.052283e-10 |
| pglib_opf_case4837_goc | matpower | veragrid | generator_power | MW | 332/332 | 18.887534 | 9.4437671 | 2.0292283e-10 | 0.21401066 |
| pglib_opf_case4837_goc | matpower | veragrid | bus_generation | MW | 4837/4837 | 1.6441538e-07 | 1.4955049e-10 | 0 | 6.3197468e-11 |
| pglib_opf_case4837_goc | matpower | veragrid | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc | matpower | veragrid | branch_angle_difference | degrees | 7765/7765 | 5.311847e-09 | 4.0262215e-10 | 5.4368399e-11 | 2.7687755e-11 |
| pglib_opf_case4837_goc | matpower | veragrid | branch_loading | percentage_points | 7765/7765 | 5.5963405e-08 | 5.5165529e-09 | 1.0563348e-09 | 4.6682088e-10 |
| pglib_opf_case4837_goc | matpower | pypsa | generator_power | MW | 332/332 | 18.887534 | 9.4437671 | 2.0292301e-10 | 0.21401066 |
| pglib_opf_case4837_goc | matpower | pypsa | bus_generation | MW | 4837/4837 | 5.042989e-08 | 1.4955049e-10 | 0 | 3.2141957e-11 |
| pglib_opf_case4837_goc | matpower | pypsa | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc | matpower | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939655 | 0.32880025 | 0.019948159 | 0.017321155 |
| pglib_opf_case4837_goc | matpower | pypsa | branch_loading | percentage_points | 7765/7765 | 1.2038782e-08 | 2.2842698e-09 | 4.7644093e-10 | 1.918754e-10 |
| pglib_opf_case4837_goc | veragrid | pypsa | generator_power | MW | 332/332 | 2.1484522e-07 | 2.9465465e-08 | 1.7763568e-15 | 1.1730186e-09 |
| pglib_opf_case4837_goc | veragrid | pypsa | bus_generation | MW | 4837/4837 | 2.1484527e-07 | 0 | 0 | 8.051314e-11 |
| pglib_opf_case4837_goc | veragrid | pypsa | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc | veragrid | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939655 | 0.32880025 | 0.019948159 | 0.017321155 |
| pglib_opf_case4837_goc | veragrid | pypsa | branch_loading | percentage_points | 7765/7765 | 6.8002187e-08 | 7.0399376e-09 | 1.3787437e-09 | 5.8942781e-10 |
| pglib_opf_case4837_goc__api | matpower | veragrid | generator_power | MW | 332/332 | 397.5 | 147.05463 | 22.930247 | 9.4362117 |
| pglib_opf_case4837_goc__api | matpower | veragrid | bus_generation | MW | 4837/4837 | 397.5 | 5.0123163e-10 | 0 | 0.42512987 |
| pglib_opf_case4837_goc__api | matpower | veragrid | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc__api | matpower | veragrid | branch_angle_difference | degrees | 7765/7765 | 22.328093 | 1.1602761 | 0.13593721 | 0.07489435 |
| pglib_opf_case4837_goc__api | matpower | veragrid | branch_loading | percentage_points | 7765/7765 | 59.190332 | 13.719402 | 2.5992664 | 1.0786569 |
| pglib_opf_case4837_goc__api | matpower | pypsa | generator_power | MW | 332/332 | 397.5 | 147.05463 | 22.930247 | 9.4362117 |
| pglib_opf_case4837_goc__api | matpower | pypsa | bus_generation | MW | 4837/4837 | 397.5 | 5.0123163e-10 | 0 | 0.42512987 |
| pglib_opf_case4837_goc__api | matpower | pypsa | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc__api | matpower | pypsa | branch_angle_difference | degrees | 7765/7765 | 22.386545 | 1.4091154 | 0.16611557 | 0.086550085 |
| pglib_opf_case4837_goc__api | matpower | pypsa | branch_loading | percentage_points | 7765/7765 | 59.190332 | 13.719402 | 2.5992664 | 1.0786569 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | generator_power | MW | 332/332 | 6.9410305e-07 | 9.0913727e-08 | 1.8979733e-10 | 4.8089722e-09 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | bus_generation | MW | 4837/4837 | 6.9410305e-07 | 0 | 0 | 3.3007606e-10 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939655 | 0.32880025 | 0.019948159 | 0.017321155 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | branch_loading | percentage_points | 7765/7765 | 7.4303399e-07 | 3.7387773e-08 | 2.8621347e-09 | 2.1083106e-09 |
| pglib_opf_case4917_goc | matpower | veragrid | generator_power | MW | 567/567 | 29.95628 | 1.4225848e-07 | 5.9087711e-09 | 0.10566589 |
| pglib_opf_case4917_goc | matpower | veragrid | bus_generation | MW | 4917/4917 | 29.95628 | 1.1065572e-08 | 5.7972294e-12 | 0.01218478 |
| pglib_opf_case4917_goc | matpower | veragrid | served_load | MW | 2619/2619 | 0 | 0 | 0 | 0 |
| pglib_opf_case4917_goc | matpower | veragrid | branch_angle_difference | degrees | 6726/6726 | 0.51431322 | 3.899281e-10 | 4.0122683e-11 | 0.00015293289 |
| pglib_opf_case4917_goc | matpower | veragrid | branch_loading | percentage_points | 6726/6726 | 11.982512 | 9.2465529e-09 | 1.2636949e-09 | 0.0035630431 |
| pglib_opf_case4917_goc | matpower | pypsa | generator_power | MW | 567/567 | 29.95628 | 1.7135186e-07 | 5.6550906e-09 | 0.10566589 |
| pglib_opf_case4917_goc | matpower | pypsa | bus_generation | MW | 4917/4917 | 29.95628 | 8.145314e-09 | 5.8300031e-12 | 0.01218478 |
| pglib_opf_case4917_goc | matpower | pypsa | served_load | MW | 2619/2619 | 0 | 0 | 0 | 0 |
| pglib_opf_case4917_goc | matpower | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.390788 | 0.43561925 | 0.047776075 | 0.026544855 |
| pglib_opf_case4917_goc | matpower | pypsa | branch_loading | percentage_points | 6726/6726 | 11.982512 | 9.1321954e-09 | 1.1940289e-09 | 0.0035630431 |
| pglib_opf_case4917_goc | veragrid | pypsa | generator_power | MW | 567/567 | 59.912559 | 2.8607147e-08 | 2.2146196e-10 | 0.21133178 |
| pglib_opf_case4917_goc | veragrid | pypsa | bus_generation | MW | 4917/4917 | 59.912559 | 3.4944605e-10 | 0 | 0.024369558 |
| pglib_opf_case4917_goc | veragrid | pypsa | served_load | MW | 2619/2619 | 0 | 0 | 0 | 0 |
| pglib_opf_case4917_goc | veragrid | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.390788 | 0.43561925 | 0.047776075 | 0.026697788 |
| pglib_opf_case4917_goc | veragrid | pypsa | branch_loading | percentage_points | 6726/6726 | 23.965024 | 2.7529765e-09 | 2.1861291e-10 | 0.0071260851 |
| pglib_opf_case4917_goc__api | matpower | veragrid | generator_power | MW | 0/567 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | veragrid | bus_generation | MW | 0/4917 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | veragrid | served_load | MW | 0/2619 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | generator_power | MW | 0/567 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | bus_generation | MW | 0/4917 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | served_load | MW | 0/2619 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | veragrid | pypsa | generator_power | MW | 567/567 | 69.411537 | 3.4499737e-09 | 9.7054453e-11 | 0.24483787 |
| pglib_opf_case4917_goc__api | veragrid | pypsa | bus_generation | MW | 4917/4917 | 69.411537 | 1.2561486e-10 | 0 | 0.028233287 |
| pglib_opf_case4917_goc__api | veragrid | pypsa | served_load | MW | 2619/2619 | 0 | 0 | 0 | 0 |
| pglib_opf_case4917_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.390788 | 0.43561925 | 0.047776075 | 0.026750242 |
| pglib_opf_case4917_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6726/6726 | 56.432144 | 3.6238923e-10 | 3.4447112e-11 | 0.016780298 |
| pglib_opf_case500_goc | matpower | veragrid | generator_power | MW | 171/171 | 5.2459649 | 1.7626941 | 2.9731346e-09 | 0.061356318 |
| pglib_opf_case500_goc | matpower | veragrid | bus_generation | MW | 500/500 | 1.9029477e-07 | 1.20757e-08 | 4.2911239e-10 | 9.2629776e-10 |
| pglib_opf_case500_goc | matpower | veragrid | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc | matpower | veragrid | branch_angle_difference | degrees | 728/728 | 3.290778e-08 | 4.8736012e-10 | 1.4193664e-10 | 1.0299e-10 |
| pglib_opf_case500_goc | matpower | veragrid | branch_loading | percentage_points | 728/728 | 3.9109042e-07 | 7.6289606e-09 | 2.2892769e-09 | 1.4618193e-09 |
| pglib_opf_case500_goc | matpower | pypsa | generator_power | MW | 171/171 | 5.2459649 | 1.7626941 | 2.9731346e-09 | 0.061356318 |
| pglib_opf_case500_goc | matpower | pypsa | bus_generation | MW | 500/500 | 1.9043415e-07 | 1.20757e-08 | 4.2910955e-10 | 9.2660667e-10 |
| pglib_opf_case500_goc | matpower | pypsa | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc | matpower | pypsa | branch_angle_difference | degrees | 728/728 | 3.2963928e-08 | 4.8769468e-10 | 1.4197772e-10 | 1.0308339e-10 |
| pglib_opf_case500_goc | matpower | pypsa | branch_loading | percentage_points | 728/728 | 3.9109042e-07 | 7.6289139e-09 | 2.2891141e-09 | 1.4621533e-09 |
| pglib_opf_case500_goc | veragrid | pypsa | generator_power | MW | 171/171 | 1.3938006e-10 | 4.6178172e-12 | 1.4210855e-14 | 9.0637829e-13 |
| pglib_opf_case500_goc | veragrid | pypsa | bus_generation | MW | 500/500 | 1.3938006e-10 | 2.8421709e-14 | 0 | 3.0993696e-13 |
| pglib_opf_case500_goc | veragrid | pypsa | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc | veragrid | pypsa | branch_angle_difference | degrees | 728/728 | 5.6147975e-11 | 1.2266832e-12 | 2.3954172e-13 | 1.8764812e-13 |
| pglib_opf_case500_goc | veragrid | pypsa | branch_loading | percentage_points | 728/728 | 3.1718628e-11 | 1.0038725e-11 | 2.3895552e-12 | 9.5340139e-13 |
| pglib_opf_case500_goc__api | matpower | veragrid | generator_power | MW | 171/171 | 719.29874 | 346.51978 | 46.572066 | 18.715826 |
| pglib_opf_case500_goc__api | matpower | veragrid | bus_generation | MW | 500/500 | 6.4170799e-06 | 1.021163e-06 | 7.2840978e-10 | 4.2022292e-08 |
| pglib_opf_case500_goc__api | matpower | veragrid | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc__api | matpower | veragrid | branch_angle_difference | degrees | 728/728 | 4.3239373e-08 | 1.2068355e-08 | 1.3348857e-09 | 7.6731791e-10 |
| pglib_opf_case500_goc__api | matpower | veragrid | branch_loading | percentage_points | 728/728 | 1.3267638e-06 | 4.0246213e-07 | 2.0173869e-08 | 1.6202178e-08 |
| pglib_opf_case500_goc__api | matpower | pypsa | generator_power | MW | 171/171 | 719.29874 | 346.51978 | 46.572066 | 18.763 |
| pglib_opf_case500_goc__api | matpower | pypsa | bus_generation | MW | 500/500 | 6.4169117e-06 | 1.0211349e-06 | 7.2840898e-10 | 4.2021354e-08 |
| pglib_opf_case500_goc__api | matpower | pypsa | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc__api | matpower | pypsa | branch_angle_difference | degrees | 728/728 | 4.3346299e-08 | 1.2067466e-08 | 1.3346416e-09 | 7.6742836e-10 |
| pglib_opf_case500_goc__api | matpower | pypsa | branch_loading | percentage_points | 728/728 | 1.3266677e-06 | 4.0246059e-07 | 2.01727e-08 | 1.6201419e-08 |
| pglib_opf_case500_goc__api | veragrid | pypsa | generator_power | MW | 171/171 | 59.7115 | 18.75835 | 1.3642421e-12 | 0.71249708 |
| pglib_opf_case500_goc__api | veragrid | pypsa | bus_generation | MW | 500/500 | 2.6125235e-10 | 2.8441605e-11 | 0 | 1.3364048e-12 |
| pglib_opf_case500_goc__api | veragrid | pypsa | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 728/728 | 1.0692602e-10 | 1.6787671e-12 | 4.2299497e-13 | 3.2608295e-13 |
| pglib_opf_case500_goc__api | veragrid | pypsa | branch_loading | percentage_points | 728/728 | 9.6129327e-11 | 1.7098998e-11 | 2.5970337e-12 | 1.262945e-12 |
| pglib_opf_case5658_epigrids | matpower | veragrid | generator_power | MW | 474/474 | 1.9032541e-08 | 3.2205563e-10 | 2.7063862e-11 | 6.3667002e-11 |
| pglib_opf_case5658_epigrids | matpower | veragrid | bus_generation | MW | 5658/5658 | 1.8923174e-08 | 1.0938379e-11 | 0 | 4.8974894e-12 |
| pglib_opf_case5658_epigrids | matpower | veragrid | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids | matpower | veragrid | branch_angle_difference | degrees | 9072/9072 | 3.8624975e-10 | 5.0014494e-11 | 8.0293328e-12 | 3.6616511e-12 |
| pglib_opf_case5658_epigrids | matpower | veragrid | branch_loading | percentage_points | 9072/9072 | 2.8001892e-08 | 2.4302744e-09 | 3.7578545e-10 | 1.8626733e-10 |
| pglib_opf_case5658_epigrids | matpower | pypsa | generator_power | MW | 474/474 | 5.5709393e-09 | 3.2205563e-10 | 2.7068836e-11 | 3.5266732e-11 |
| pglib_opf_case5658_epigrids | matpower | pypsa | bus_generation | MW | 5658/5658 | 5.4617431e-09 | 1.0938379e-11 | 0 | 2.5183285e-12 |
| pglib_opf_case5658_epigrids | matpower | pypsa | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids | matpower | pypsa | branch_angle_difference | degrees | 9072/9072 | 7.1382011e-11 | 3.5668846e-12 | 7.2851031e-13 | 3.5099613e-13 |
| pglib_opf_case5658_epigrids | matpower | pypsa | branch_loading | percentage_points | 9072/9072 | 2.5977727e-09 | 3.1627894e-10 | 5.8817973e-11 | 2.6496288e-11 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | generator_power | MW | 474/474 | 1.3461602e-08 | 5.6843419e-14 | 4.4408921e-16 | 2.8401622e-11 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | bus_generation | MW | 5658/5658 | 1.3461431e-08 | 0 | 0 | 2.3793016e-12 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | branch_angle_difference | degrees | 9072/9072 | 3.8673598e-10 | 5.0288068e-11 | 8.2378049e-12 | 3.7736372e-12 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | branch_loading | percentage_points | 9072/9072 | 2.8081871e-08 | 2.4467798e-09 | 4.0038941e-10 | 1.9510317e-10 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | generator_power | MW | 474/474 | 2.2233493e-08 | 3.637366e-09 | 1.4195933e-10 | 2.1016381e-10 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | bus_generation | MW | 5658/5658 | 2.3144821e-08 | 4.4614445e-11 | 0 | 1.5785607e-11 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | branch_angle_difference | degrees | 9072/9072 | 1.6132407e-10 | 2.3124169e-11 | 2.6782687e-12 | 1.4039241e-12 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | branch_loading | percentage_points | 9072/9072 | 6.4061498e-09 | 5.5710585e-10 | 1.1155841e-10 | 5.5071881e-11 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | generator_power | MW | 474/474 | 2.6316457e-08 | 1.2789175e-09 | 1.4195933e-10 | 1.6593099e-10 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | bus_generation | MW | 5658/5658 | 2.6294856e-08 | 4.7790785e-11 | 0 | 1.243796e-11 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | branch_angle_difference | degrees | 9072/9072 | 4.1648462e-11 | 3.5062361e-12 | 6.5155381e-13 | 3.1670774e-13 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | branch_loading | percentage_points | 9072/9072 | 1.2199664e-09 | 2.0765714e-10 | 4.3214143e-11 | 1.9114325e-11 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | generator_power | MW | 474/474 | 1.4441667e-08 | 1.2541287e-09 | 1.7763568e-15 | 9.4015179e-11 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | bus_generation | MW | 5658/5658 | 1.4441639e-08 | 0 | 0 | 7.8759414e-12 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | branch_angle_difference | degrees | 9072/9072 | 1.6078605e-10 | 2.2170941e-11 | 2.6094682e-12 | 1.4428986e-12 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | branch_loading | percentage_points | 9072/9072 | 6.4212871e-09 | 5.9506807e-10 | 1.1702204e-10 | 5.7611111e-11 |
| pglib_opf_case57_ieee | matpower | veragrid | generator_power | MW | 7/7 | 1.7056436e-09 | 1.6839399e-09 | 1.4886061e-09 | 5.9082204e-10 |
| pglib_opf_case57_ieee | matpower | veragrid | bus_generation | MW | 57/57 | 1.7056436e-09 | 1.5030752e-09 | 0 | 7.2557093e-11 |
| pglib_opf_case57_ieee | matpower | veragrid | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee | matpower | veragrid | branch_angle_difference | degrees | 80/80 | 3.4988901e-11 | 3.3415777e-11 | 1.6056223e-11 | 5.8566446e-12 |
| pglib_opf_case57_ieee | matpower | veragrid | branch_loading | percentage_points | 80/80 | 2.1124436e-10 | 2.0183649e-10 | 9.7184127e-11 | 3.6884037e-11 |
| pglib_opf_case57_ieee | matpower | pypsa | generator_power | MW | 7/7 | 1.7048478e-09 | 1.6831918e-09 | 1.4882878e-09 | 5.9070429e-10 |
| pglib_opf_case57_ieee | matpower | pypsa | bus_generation | MW | 57/57 | 1.7048478e-09 | 1.5027251e-09 | 0 | 7.2542632e-11 |
| pglib_opf_case57_ieee | matpower | pypsa | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee | matpower | pypsa | branch_angle_difference | degrees | 80/80 | 3.4983572e-11 | 3.3395011e-11 | 1.6033042e-11 | 5.8519662e-12 |
| pglib_opf_case57_ieee | matpower | pypsa | branch_loading | percentage_points | 80/80 | 2.111733e-10 | 2.0182156e-10 | 9.7123376e-11 | 3.6880508e-11 |
| pglib_opf_case57_ieee | veragrid | pypsa | generator_power | MW | 7/7 | 7.9580786e-13 | 7.4976469e-13 | 3.3537617e-13 | 1.1774708e-13 |
| pglib_opf_case57_ieee | veragrid | pypsa | bus_generation | MW | 57/57 | 7.9580786e-13 | 3.6607162e-13 | 0 | 1.4460168e-14 |
| pglib_opf_case57_ieee | veragrid | pypsa | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee | veragrid | pypsa | branch_angle_difference | degrees | 80/80 | 1.3145041e-13 | 1.3145041e-13 | 4.3343107e-14 | 2.2280312e-14 |
| pglib_opf_case57_ieee | veragrid | pypsa | branch_loading | percentage_points | 80/80 | 2.9487524e-13 | 2.8770514e-13 | 9.2070795e-14 | 4.4083999e-14 |
| pglib_opf_case57_ieee__api | matpower | veragrid | generator_power | MW | 7/7 | 1.8674683e-08 | 1.8260521e-08 | 1.4533066e-08 | 5.6849104e-09 |
| pglib_opf_case57_ieee__api | matpower | veragrid | bus_generation | MW | 57/57 | 1.8674683e-08 | 1.4809174e-08 | 0 | 6.9814689e-10 |
| pglib_opf_case57_ieee__api | matpower | veragrid | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 80/80 | 5.0346927e-10 | 3.8765153e-10 | 1.980816e-10 | 6.4805537e-11 |
| pglib_opf_case57_ieee__api | matpower | veragrid | branch_loading | percentage_points | 80/80 | 3.0395029e-09 | 2.347689e-09 | 1.2432624e-09 | 4.0839596e-10 |
| pglib_opf_case57_ieee__api | matpower | pypsa | generator_power | MW | 7/7 | 1.8674342e-08 | 1.8260218e-08 | 1.45331e-08 | 5.684886e-09 |
| pglib_opf_case57_ieee__api | matpower | pypsa | bus_generation | MW | 57/57 | 1.8674342e-08 | 1.4809183e-08 | 0 | 6.981439e-10 |
| pglib_opf_case57_ieee__api | matpower | pypsa | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 80/80 | 5.0347282e-10 | 3.8766701e-10 | 1.980716e-10 | 6.4806532e-11 |
| pglib_opf_case57_ieee__api | matpower | pypsa | branch_loading | percentage_points | 80/80 | 3.0393892e-09 | 2.3477157e-09 | 1.243264e-09 | 4.0838436e-10 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | generator_power | MW | 7/7 | 3.4106051e-13 | 3.3764991e-13 | 3.0695446e-13 | 1.0556635e-13 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | bus_generation | MW | 57/57 | 3.4106051e-13 | 3.092282e-13 | 0 | 1.2964289e-14 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 80/80 | 9.015011e-14 | 8.1203932e-14 | 3.5088599e-14 | 1.539862e-14 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 80/80 | 7.6383344e-13 | 6.908607e-13 | 1.334044e-13 | 7.5101037e-14 |
| pglib_opf_case588_sdet | matpower | veragrid | generator_power | MW | 95/95 | 3.892211e-08 | 2.2233706e-08 | 3.5131279e-09 | 1.6074539e-09 |
| pglib_opf_case588_sdet | matpower | veragrid | bus_generation | MW | 588/588 | 3.892211e-08 | 8.879417e-09 | 9.0571106e-11 | 2.5542666e-10 |
| pglib_opf_case588_sdet | matpower | veragrid | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet | matpower | veragrid | branch_angle_difference | degrees | 686/686 | 1.0056684e-09 | 5.1684577e-10 | 8.0054574e-11 | 3.34701e-11 |
| pglib_opf_case588_sdet | matpower | veragrid | branch_loading | percentage_points | 686/686 | 1.003859e-08 | 5.8037394e-09 | 2.1525484e-09 | 7.6174044e-10 |
| pglib_opf_case588_sdet | matpower | pypsa | generator_power | MW | 95/95 | 3.8925862e-08 | 2.2233932e-08 | 3.474743e-09 | 1.6058352e-09 |
| pglib_opf_case588_sdet | matpower | pypsa | bus_generation | MW | 588/588 | 3.8925862e-08 | 8.8800363e-09 | 9.0571106e-11 | 2.5516518e-10 |
| pglib_opf_case588_sdet | matpower | pypsa | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet | matpower | pypsa | branch_angle_difference | degrees | 686/686 | 1.0055152e-09 | 5.2301843e-10 | 7.9952406e-11 | 3.3571896e-11 |
| pglib_opf_case588_sdet | matpower | pypsa | branch_loading | percentage_points | 686/686 | 9.9435482e-09 | 5.7975662e-09 | 2.1452435e-09 | 7.5978678e-10 |
| pglib_opf_case588_sdet | veragrid | pypsa | generator_power | MW | 95/95 | 1.7567459e-10 | 7.0151458e-11 | 5.570655e-13 | 3.6521149e-12 |
| pglib_opf_case588_sdet | veragrid | pypsa | bus_generation | MW | 588/588 | 1.7567459e-10 | 4.5054094e-12 | 0 | 5.9010091e-13 |
| pglib_opf_case588_sdet | veragrid | pypsa | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet | veragrid | pypsa | branch_angle_difference | degrees | 686/686 | 1.1901591e-11 | 5.8545835e-12 | 1.5225599e-12 | 5.5732693e-13 |
| pglib_opf_case588_sdet | veragrid | pypsa | branch_loading | percentage_points | 686/686 | 9.5042196e-11 | 4.5541526e-11 | 1.0352608e-11 | 3.6681487e-12 |
| pglib_opf_case588_sdet__api | matpower | veragrid | generator_power | MW | 95/95 | 1.6712086e-08 | 1.101343e-08 | 1.2949727e-09 | 7.3359031e-10 |
| pglib_opf_case588_sdet__api | matpower | veragrid | bus_generation | MW | 588/588 | 1.6712086e-08 | 2.2076759e-09 | 1.051142e-10 | 1.1269383e-10 |
| pglib_opf_case588_sdet__api | matpower | veragrid | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 686/686 | 3.8239101e-10 | 3.1146019e-11 | 9.2650332e-12 | 3.557959e-12 |
| pglib_opf_case588_sdet__api | matpower | veragrid | branch_loading | percentage_points | 686/686 | 6.6548935e-09 | 6.8477988e-10 | 2.3324631e-10 | 9.9063659e-11 |
| pglib_opf_case588_sdet__api | matpower | pypsa | generator_power | MW | 95/95 | 1.6712086e-08 | 1.0937288e-08 | 1.2982241e-09 | 7.3460188e-10 |
| pglib_opf_case588_sdet__api | matpower | pypsa | bus_generation | MW | 588/588 | 1.6712086e-08 | 2.3283542e-09 | 1.051142e-10 | 1.1285301e-10 |
| pglib_opf_case588_sdet__api | matpower | pypsa | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 686/686 | 3.7801318e-10 | 3.2349534e-11 | 9.4138031e-12 | 3.6126339e-12 |
| pglib_opf_case588_sdet__api | matpower | pypsa | branch_loading | percentage_points | 686/686 | 6.6044095e-09 | 6.9400343e-10 | 2.3660363e-10 | 9.9128467e-11 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | generator_power | MW | 95/95 | 1.3869794e-10 | 8.4463636e-11 | 6.5938366e-12 | 4.4775972e-12 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | bus_generation | MW | 588/588 | 1.3869794e-10 | 1.2539658e-11 | 0 | 7.2342132e-13 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 686/686 | 4.3778314e-12 | 2.4841462e-12 | 8.4843244e-13 | 2.9599641e-13 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 686/686 | 5.0484061e-11 | 2.8241587e-11 | 6.9100281e-12 | 2.5758844e-12 |
| pglib_opf_case5_pjm | matpower | veragrid | generator_power | MW | 5/5 | 1.0367895e-06 | 1.0233874e-06 | 9.0276866e-07 | 4.2824329e-07 |
| pglib_opf_case5_pjm | matpower | veragrid | bus_generation | MW | 5/5 | 1.0367895e-06 | 1.0233874e-06 | 9.0276866e-07 | 4.2824329e-07 |
| pglib_opf_case5_pjm | matpower | veragrid | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm | matpower | veragrid | branch_angle_difference | degrees | 6/6 | 1.0595879e-08 | 1.0399453e-08 | 8.6316252e-09 | 3.7596196e-09 |
| pglib_opf_case5_pjm | matpower | veragrid | branch_loading | percentage_points | 6/6 | 1.4616665e-07 | 1.4403482e-07 | 1.2484827e-07 | 7.5387696e-08 |
| pglib_opf_case5_pjm | matpower | pypsa | generator_power | MW | 5/5 | 1.0367895e-06 | 1.0233874e-06 | 9.0276862e-07 | 4.2824326e-07 |
| pglib_opf_case5_pjm | matpower | pypsa | bus_generation | MW | 5/5 | 1.0367895e-06 | 1.0233874e-06 | 9.0276862e-07 | 4.2824325e-07 |
| pglib_opf_case5_pjm | matpower | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm | matpower | pypsa | branch_angle_difference | degrees | 6/6 | 1.0595866e-08 | 1.0399441e-08 | 8.6316141e-09 | 3.7596152e-09 |
| pglib_opf_case5_pjm | matpower | pypsa | branch_loading | percentage_points | 6/6 | 1.4616665e-07 | 1.4403481e-07 | 1.2484827e-07 | 7.5387696e-08 |
| pglib_opf_case5_pjm | veragrid | pypsa | generator_power | MW | 5/5 | 1.1368684e-13 | 1.114131e-13 | 9.094947e-14 | 3.4106051e-14 |
| pglib_opf_case5_pjm | veragrid | pypsa | bus_generation | MW | 5/5 | 1.1368684e-13 | 1.114131e-13 | 9.094947e-14 | 3.4106051e-14 |
| pglib_opf_case5_pjm | veragrid | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm | veragrid | pypsa | branch_angle_difference | degrees | 6/6 | 1.2434498e-14 | 1.2301271e-14 | 1.110223e-14 | 4.5981737e-15 |
| pglib_opf_case5_pjm | veragrid | pypsa | branch_loading | percentage_points | 6/6 | 7.1054274e-15 | 7.0166095e-15 | 6.2172489e-15 | 2.0724163e-15 |
| pglib_opf_case5_pjm__api | matpower | veragrid | generator_power | MW | 5/5 | 2.3814465e-07 | 2.380085e-07 | 2.3678311e-07 | 1.0555871e-07 |
| pglib_opf_case5_pjm__api | matpower | veragrid | bus_generation | MW | 5/5 | 2.5752229e-08 | 2.5717635e-08 | 2.5406292e-08 | 1.16624e-08 |
| pglib_opf_case5_pjm__api | matpower | veragrid | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm__api | matpower | veragrid | branch_angle_difference | degrees | 6/6 | 1.9371837e-10 | 1.912426e-10 | 1.6896062e-10 | 8.8606585e-11 |
| pglib_opf_case5_pjm__api | matpower | veragrid | branch_loading | percentage_points | 6/6 | 4.7432991e-09 | 4.6646242e-09 | 3.9565506e-09 | 2.0280823e-09 |
| pglib_opf_case5_pjm__api | matpower | pypsa | generator_power | MW | 5/5 | 2.3814488e-07 | 2.3800872e-07 | 2.3678325e-07 | 1.0555871e-07 |
| pglib_opf_case5_pjm__api | matpower | pypsa | bus_generation | MW | 5/5 | 2.5752001e-08 | 2.5717417e-08 | 2.5406155e-08 | 1.16624e-08 |
| pglib_opf_case5_pjm__api | matpower | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm__api | matpower | pypsa | branch_angle_difference | degrees | 6/6 | 1.9371349e-10 | 1.9123765e-10 | 1.6895507e-10 | 8.8603939e-11 |
| pglib_opf_case5_pjm__api | matpower | pypsa | branch_loading | percentage_points | 6/6 | 4.7432422e-09 | 4.664571e-09 | 3.9565293e-09 | 2.0280622e-09 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | generator_power | MW | 5/5 | 2.2737368e-13 | 2.2737368e-13 | 2.2737368e-13 | 9.094947e-14 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | bus_generation | MW | 5/5 | 2.2737368e-13 | 2.2737368e-13 | 2.2737368e-13 | 9.094947e-14 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | branch_angle_difference | degrees | 6/6 | 6.2172489e-15 | 6.1617378e-15 | 5.6621374e-15 | 3.4972025e-15 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | branch_loading | percentage_points | 6/6 | 5.6843419e-14 | 5.5777605e-14 | 4.6185278e-14 | 2.4868996e-14 |
| pglib_opf_case60_c | matpower | veragrid | generator_power | MW | 23/23 | 485.14279 | 479.34606 | 392.75519 | 94.448666 |
| pglib_opf_case60_c | matpower | veragrid | bus_generation | MW | 60/60 | 485.14279 | 469.59702 | 50.394941 | 36.205322 |
| pglib_opf_case60_c | matpower | veragrid | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c | matpower | veragrid | branch_angle_difference | degrees | 88/88 | 6.5078357 | 6.3651103 | 2.9039269 | 0.91577428 |
| pglib_opf_case60_c | matpower | veragrid | branch_loading | percentage_points | 88/88 | 70.298355 | 70.298355 | 26.648529 | 8.7300934 |
| pglib_opf_case60_c | matpower | pypsa | generator_power | MW | 23/23 | 699.84695 | 690.09479 | 374.32106 | 112.28914 |
| pglib_opf_case60_c | matpower | pypsa | bus_generation | MW | 60/60 | 699.84695 | 673.69345 | 43.277876 | 43.04417 |
| pglib_opf_case60_c | matpower | pypsa | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c | matpower | pypsa | branch_angle_difference | degrees | 88/88 | 9.3566064 | 8.5095744 | 3.0533915 | 1.0245317 |
| pglib_opf_case60_c | matpower | pypsa | branch_loading | percentage_points | 88/88 | 69.984695 | 54.200906 | 42.01937 | 9.6350075 |
| pglib_opf_case60_c | veragrid | pypsa | generator_power | MW | 23/23 | 890 | 850.4 | 235.4196 | 104.83582 |
| pglib_opf_case60_c | veragrid | pypsa | bus_generation | MW | 60/60 | 890 | 783.8 | 71.82739 | 40.187064 |
| pglib_opf_case60_c | veragrid | pypsa | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c | veragrid | pypsa | branch_angle_difference | degrees | 88/88 | 7.6489866 | 7.6302938 | 2.3334343 | 0.86296133 |
| pglib_opf_case60_c | veragrid | pypsa | branch_loading | percentage_points | 88/88 | 89 | 88.7825 | 20.168409 | 8.1107553 |
| pglib_opf_case60_c__api | matpower | veragrid | generator_power | MW | 23/23 | 253.33234 | 244.42442 | 84.166212 | 28.109441 |
| pglib_opf_case60_c__api | matpower | veragrid | bus_generation | MW | 60/60 | 253.33234 | 229.44292 | 6.9001788 | 10.775286 |
| pglib_opf_case60_c__api | matpower | veragrid | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c__api | matpower | veragrid | branch_angle_difference | degrees | 88/88 | 2.7215388 | 2.597254 | 0.6836764 | 0.24001902 |
| pglib_opf_case60_c__api | matpower | veragrid | branch_loading | percentage_points | 88/88 | 31.666542 | 30.220423 | 5.996007 | 2.4035176 |
| pglib_opf_case60_c__api | matpower | pypsa | generator_power | MW | 23/23 | 253.33234 | 244.42442 | 84.166212 | 28.109441 |
| pglib_opf_case60_c__api | matpower | pypsa | bus_generation | MW | 60/60 | 253.33234 | 229.44292 | 6.9001788 | 10.775286 |
| pglib_opf_case60_c__api | matpower | pypsa | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c__api | matpower | pypsa | branch_angle_difference | degrees | 88/88 | 2.7215388 | 2.597254 | 0.6836764 | 0.24001902 |
| pglib_opf_case60_c__api | matpower | pypsa | branch_loading | percentage_points | 88/88 | 31.666542 | 30.220423 | 5.996007 | 2.4035176 |
| pglib_opf_case60_c__api | veragrid | pypsa | generator_power | MW | 23/23 | 4.405365e-12 | 4.0864734e-12 | 1.8644641e-12 | 4.5849315e-13 |
| pglib_opf_case60_c__api | veragrid | pypsa | bus_generation | MW | 60/60 | 4.405365e-12 | 3.5501557e-12 | 0 | 1.7575571e-13 |
| pglib_opf_case60_c__api | veragrid | pypsa | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c__api | veragrid | pypsa | branch_angle_difference | degrees | 88/88 | 2.449152e-13 | 2.449152e-13 | 1.1044499e-13 | 4.3536462e-14 |
| pglib_opf_case60_c__api | veragrid | pypsa | branch_loading | percentage_points | 88/88 | 8.8817842e-13 | 8.8817842e-13 | 3.7321257e-13 | 1.1301944e-13 |
| pglib_opf_case6468_rte | matpower | veragrid | generator_power | MW | 399/399 | 3.1187442e-08 | 2.7665371e-09 | 3.047556e-10 | 2.7284021e-10 |
| pglib_opf_case6468_rte | matpower | veragrid | bus_generation | MW | 6468/6468 | 3.1194836e-08 | 1.6293903e-10 | 0 | 1.6215985e-11 |
| pglib_opf_case6468_rte | matpower | veragrid | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte | matpower | veragrid | branch_angle_difference | degrees | 9000/9000 | 1.4140174e-09 | 3.12509e-11 | 3.9470649e-12 | 2.6616158e-12 |
| pglib_opf_case6468_rte | matpower | veragrid | branch_loading | percentage_points | 9000/9000 | 7.7469391e-09 | 2.259025e-10 | 2.9310776e-11 | 1.8661082e-11 |
| pglib_opf_case6468_rte | matpower | pypsa | generator_power | MW | 399/399 | 3.1187442e-08 | 2.7665371e-09 | 3.047556e-10 | 2.731787e-10 |
| pglib_opf_case6468_rte | matpower | pypsa | bus_generation | MW | 6468/6468 | 3.1194836e-08 | 1.6293903e-10 | 0 | 1.6236868e-11 |
| pglib_opf_case6468_rte | matpower | pypsa | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte | matpower | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte | matpower | pypsa | branch_loading | percentage_points | 9000/9000 | 7.7437097e-09 | 2.2343215e-10 | 3.0083847e-11 | 1.8686417e-11 |
| pglib_opf_case6468_rte | veragrid | pypsa | generator_power | MW | 399/399 | 1.4887291e-10 | 1.1368684e-13 | 0 | 4.0919871e-13 |
| pglib_opf_case6468_rte | veragrid | pypsa | bus_generation | MW | 6468/6468 | 1.4887291e-10 | 0 | 0 | 2.5242778e-14 |
| pglib_opf_case6468_rte | veragrid | pypsa | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte | veragrid | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte | veragrid | pypsa | branch_loading | percentage_points | 9000/9000 | 1.8438406e-10 | 2.8355182e-11 | 3.7342573e-12 | 1.7624974e-12 |
| pglib_opf_case6468_rte__api | matpower | veragrid | generator_power | MW | 399/399 | 7.2638045e-06 | 1.4250771e-06 | 7.7722007e-11 | 5.9250322e-08 |
| pglib_opf_case6468_rte__api | matpower | veragrid | bus_generation | MW | 6468/6468 | 7.263857e-06 | 4.1356003e-11 | 0 | 3.6549778e-09 |
| pglib_opf_case6468_rte__api | matpower | veragrid | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9000/9000 | 1.7414079e-07 | 4.1864043e-09 | 4.5627132e-10 | 2.7081425e-10 |
| pglib_opf_case6468_rte__api | matpower | veragrid | branch_loading | percentage_points | 9000/9000 | 8.1845173e-07 | 3.9554192e-08 | 3.7577994e-09 | 2.470896e-09 |
| pglib_opf_case6468_rte__api | matpower | pypsa | generator_power | MW | 399/399 | 7.2407811e-06 | 1.4204632e-06 | 7.7716322e-11 | 5.9095494e-08 |
| pglib_opf_case6468_rte__api | matpower | pypsa | bus_generation | MW | 6468/6468 | 7.2408335e-06 | 4.1336961e-11 | 0 | 3.6454267e-09 |
| pglib_opf_case6468_rte__api | matpower | pypsa | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte__api | matpower | pypsa | branch_loading | percentage_points | 9000/9000 | 8.1845173e-07 | 3.9447052e-08 | 3.7451828e-09 | 2.4666394e-09 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | generator_power | MW | 399/399 | 2.302346e-08 | 1.5499222e-09 | 0 | 1.623226e-10 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | bus_generation | MW | 6468/6468 | 2.302346e-08 | 0 | 0 | 1.0013393e-11 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9000/9000 | 2.0199877e-09 | 2.2234421e-10 | 2.2873081e-11 | 1.2720865e-11 |
| pglib_opf_case6470_rte | matpower | veragrid | generator_power | MW | 761/761 | 3.0373195e-08 | 2.3862141e-09 | 1.4563284e-10 | 1.5293195e-10 |
| pglib_opf_case6470_rte | matpower | veragrid | bus_generation | MW | 6470/6470 | 3.0373195e-08 | 1.8408835e-10 | 0 | 1.7472911e-11 |
| pglib_opf_case6470_rte | matpower | veragrid | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte | matpower | veragrid | branch_angle_difference | degrees | 9005/9005 | 1.5433801e-09 | 5.8940977e-11 | 6.7355455e-12 | 4.0082108e-12 |
| pglib_opf_case6470_rte | matpower | veragrid | branch_loading | percentage_points | 9005/9005 | 9.3456183e-09 | 4.5840608e-10 | 5.5364691e-11 | 3.021741e-11 |
| pglib_opf_case6470_rte | matpower | pypsa | generator_power | MW | 761/761 | 3.0373195e-08 | 2.9281003e-09 | 1.4680984e-10 | 1.8848264e-10 |
| pglib_opf_case6470_rte | matpower | pypsa | bus_generation | MW | 6470/6470 | 3.0373195e-08 | 1.8668961e-10 | 0 | 2.1671803e-11 |
| pglib_opf_case6470_rte | matpower | pypsa | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte | matpower | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte | matpower | pypsa | branch_loading | percentage_points | 9005/9005 | 9.3456183e-09 | 4.409414e-10 | 4.8050453e-11 | 3.065509e-11 |
| pglib_opf_case6470_rte | veragrid | pypsa | generator_power | MW | 761/761 | 2.2380725e-08 | 1.2162218e-10 | 0 | 4.7277042e-11 |
| pglib_opf_case6470_rte | veragrid | pypsa | bus_generation | MW | 6470/6470 | 2.2380725e-08 | 0 | 0 | 5.5606759e-12 |
| pglib_opf_case6470_rte | veragrid | pypsa | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte | veragrid | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte | veragrid | pypsa | branch_loading | percentage_points | 9005/9005 | 5.5638942e-09 | 2.5544574e-10 | 2.3452884e-11 | 1.6950736e-11 |
| pglib_opf_case6470_rte__api | matpower | veragrid | generator_power | MW | 761/761 | 1.2049668e-08 | 2.0520668e-09 | 2.4380962e-10 | 1.8010979e-10 |
| pglib_opf_case6470_rte__api | matpower | veragrid | bus_generation | MW | 6470/6470 | 9.5220317e-09 | 2.8576177e-10 | 0 | 1.6722645e-11 |
| pglib_opf_case6470_rte__api | matpower | veragrid | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9005/9005 | 6.0619465e-10 | 3.283672e-11 | 4.6340709e-12 | 2.4404595e-12 |
| pglib_opf_case6470_rte__api | matpower | veragrid | branch_loading | percentage_points | 9005/9005 | 3.4549315e-09 | 2.0623621e-10 | 3.8854253e-11 | 1.7940059e-11 |
| pglib_opf_case6470_rte__api | matpower | pypsa | generator_power | MW | 761/761 | 1.203955e-08 | 2.0520668e-09 | 2.504521e-10 | 1.7595475e-10 |
| pglib_opf_case6470_rte__api | matpower | pypsa | bus_generation | MW | 6470/6470 | 9.5220317e-09 | 2.7903553e-10 | 0 | 1.6238498e-11 |
| pglib_opf_case6470_rte__api | matpower | pypsa | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte__api | matpower | pypsa | branch_loading | percentage_points | 9005/9005 | 3.4549359e-09 | 1.9805128e-10 | 3.7035619e-11 | 1.7264323e-11 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | generator_power | MW | 761/761 | 2.9720013e-09 | 2.7694114e-11 | 0 | 5.2394147e-12 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | bus_generation | MW | 6470/6470 | 2.9720013e-09 | 0 | 0 | 6.1621613e-13 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9005/9005 | 5.9686478e-10 | 5.9125256e-11 | 7.3267614e-12 | 3.8823409e-12 |
| pglib_opf_case6495_rte | matpower | veragrid | generator_power | MW | 0/680 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | veragrid | bus_generation | MW | 0/6495 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | veragrid | served_load | MW | 0/3658 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | veragrid | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | veragrid | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | generator_power | MW | 0/680 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | bus_generation | MW | 0/6495 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | served_load | MW | 0/3658 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | veragrid | pypsa | generator_power | MW | 680/680 | 3.7541135e-09 | 7.0262672e-10 | 0 | 2.7471912e-11 |
| pglib_opf_case6495_rte | veragrid | pypsa | bus_generation | MW | 6495/6495 | 3.7541135e-09 | 0 | 0 | 2.8761493e-12 |
| pglib_opf_case6495_rte | veragrid | pypsa | served_load | MW | 3658/3658 | 0 | 0 | 0 | 0 |
| pglib_opf_case6495_rte | veragrid | pypsa | branch_angle_difference | degrees | 9019/9019 | 15.367439 | 0.56722517 | 0.052102237 | 0.03850972 |
| pglib_opf_case6495_rte | veragrid | pypsa | branch_loading | percentage_points | 9019/9019 | 3.2930796e-09 | 1.3486259e-10 | 1.716387e-11 | 8.6250534e-12 |
| pglib_opf_case6495_rte__api | matpower | veragrid | generator_power | MW | 680/680 | 6.7184374e-08 | 3.7730379e-09 | 9.7035107e-11 | 3.1232945e-10 |
| pglib_opf_case6495_rte__api | matpower | veragrid | bus_generation | MW | 6495/6495 | 6.7184374e-08 | 9.5909627e-11 | 0 | 3.2416223e-11 |
| pglib_opf_case6495_rte__api | matpower | veragrid | served_load | MW | 3658/3658 | 0 | 0 | 0 | 0 |
| pglib_opf_case6495_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9019/9019 | 1.0288522e-09 | 4.1918389e-11 | 4.4346333e-12 | 3.030619e-12 |
| pglib_opf_case6495_rte__api | matpower | veragrid | branch_loading | percentage_points | 9019/9019 | 5.6801444e-09 | 4.0849159e-10 | 4.250218e-11 | 2.5639557e-11 |
| pglib_opf_case6495_rte__api | matpower | pypsa | generator_power | MW | 0/680 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | matpower | pypsa | bus_generation | MW | 0/6495 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | matpower | pypsa | served_load | MW | 0/3658 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | matpower | pypsa | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | matpower | pypsa | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | veragrid | pypsa | generator_power | MW | 0/680 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | veragrid | pypsa | bus_generation | MW | 0/6495 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | veragrid | pypsa | served_load | MW | 0/3658 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | veragrid | pypsa | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6515_rte | matpower | veragrid | generator_power | MW | 684/684 | 5.0003223e-08 | 3.2935845e-09 | 2.6287239e-11 | 2.688886e-10 |
| pglib_opf_case6515_rte | matpower | veragrid | bus_generation | MW | 6515/6515 | 5.0003223e-08 | 2.5768259e-11 | 0 | 2.8184694e-11 |
| pglib_opf_case6515_rte | matpower | veragrid | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte | matpower | veragrid | branch_angle_difference | degrees | 9037/9037 | 6.2410521e-10 | 2.8348577e-11 | 2.8968827e-12 | 1.9483245e-12 |
| pglib_opf_case6515_rte | matpower | veragrid | branch_loading | percentage_points | 9037/9037 | 4.938812e-09 | 3.3910707e-10 | 2.7077007e-11 | 2.3052758e-11 |
| pglib_opf_case6515_rte | matpower | pypsa | generator_power | MW | 684/684 | 7.7777827e-08 | 6.5615157e-09 | 2.6421312e-11 | 5.1560615e-10 |
| pglib_opf_case6515_rte | matpower | pypsa | bus_generation | MW | 6515/6515 | 7.7777827e-08 | 2.6108182e-11 | 0 | 5.4078144e-11 |
| pglib_opf_case6515_rte | matpower | pypsa | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte | matpower | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte | matpower | pypsa | branch_loading | percentage_points | 9037/9037 | 3.69734e-08 | 2.0395206e-09 | 3.4597107e-10 | 1.4960971e-10 |
| pglib_opf_case6515_rte | veragrid | pypsa | generator_power | MW | 684/684 | 7.3303333e-08 | 1.5683508e-08 | 0 | 4.7660143e-10 |
| pglib_opf_case6515_rte | veragrid | pypsa | bus_generation | MW | 6515/6515 | 7.3303333e-08 | 0 | 0 | 5.0037694e-11 |
| pglib_opf_case6515_rte | veragrid | pypsa | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte | veragrid | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte | veragrid | pypsa | branch_loading | percentage_points | 9037/9037 | 3.5757726e-08 | 2.2436814e-09 | 3.3072789e-10 | 1.4944964e-10 |
| pglib_opf_case6515_rte__api | matpower | veragrid | generator_power | MW | 684/684 | 5.0541757e-09 | 1.1303422e-09 | 8.3384665e-11 | 6.5916985e-11 |
| pglib_opf_case6515_rte__api | matpower | veragrid | bus_generation | MW | 6515/6515 | 5.0401923e-09 | 8.5072687e-11 | 0 | 6.7433e-12 |
| pglib_opf_case6515_rte__api | matpower | veragrid | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9037/9037 | 1.2667911e-10 | 1.1943717e-11 | 2.0813573e-12 | 9.3369793e-13 |
| pglib_opf_case6515_rte__api | matpower | veragrid | branch_loading | percentage_points | 9037/9037 | 6.1436367e-10 | 9.8426414e-11 | 1.8440005e-11 | 7.7588953e-12 |
| pglib_opf_case6515_rte__api | matpower | pypsa | generator_power | MW | 684/684 | 3.9055976e-09 | 1.1078839e-09 | 8.4068103e-11 | 5.8970466e-11 |
| pglib_opf_case6515_rte__api | matpower | pypsa | bus_generation | MW | 6515/6515 | 3.8915005e-09 | 8.4813303e-11 | 0 | 6.0208805e-12 |
| pglib_opf_case6515_rte__api | matpower | pypsa | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte__api | matpower | pypsa | branch_loading | percentage_points | 9037/9037 | 6.1436367e-10 | 9.307854e-11 | 1.2930101e-11 | 6.2714597e-12 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | generator_power | MW | 684/684 | 3.0473899e-09 | 2.5288198e-10 | 1.4210855e-14 | 1.8860007e-11 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | bus_generation | MW | 6515/6515 | 3.0473899e-09 | 6.6080474e-15 | 0 | 1.9800987e-12 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9037/9037 | 5.8872018e-10 | 1.0255462e-10 | 1.3919532e-11 | 6.5193853e-12 |
| pglib_opf_case7336_epigrids | matpower | veragrid | generator_power | MW | 684/684 | 3.4512027e-08 | 8.9929415e-10 | 3.5765169e-11 | 1.3207931e-10 |
| pglib_opf_case7336_epigrids | matpower | veragrid | bus_generation | MW | 7336/7336 | 3.4530757e-08 | 2.7361935e-11 | 0 | 1.1821215e-11 |
| pglib_opf_case7336_epigrids | matpower | veragrid | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids | matpower | veragrid | branch_angle_difference | degrees | 11519/11519 | 3.9368331e-10 | 4.218224e-11 | 6.8699935e-12 | 3.1129614e-12 |
| pglib_opf_case7336_epigrids | matpower | veragrid | branch_loading | percentage_points | 11519/11519 | 1.3606261e-08 | 1.0563788e-09 | 2.2616007e-10 | 9.8991098e-11 |
| pglib_opf_case7336_epigrids | matpower | pypsa | generator_power | MW | 684/684 | 2.4259691e-08 | 8.9647244e-10 | 3.5765169e-11 | 7.9568088e-11 |
| pglib_opf_case7336_epigrids | matpower | pypsa | bus_generation | MW | 7336/7336 | 2.4259691e-08 | 2.7361935e-11 | 0 | 6.9251337e-12 |
| pglib_opf_case7336_epigrids | matpower | pypsa | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids | matpower | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids | matpower | pypsa | branch_loading | percentage_points | 11519/11519 | 4.2311865e-08 | 1.1828033e-09 | 2.3931781e-10 | 1.1966578e-10 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | generator_power | MW | 684/684 | 3.3510673e-08 | 3.32534e-14 | 4.4408921e-16 | 5.2512652e-11 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | bus_generation | MW | 7336/7336 | 3.3510673e-08 | 0 | 0 | 4.8961705e-12 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | branch_loading | percentage_points | 11519/11519 | 4.2291511e-08 | 1.5733469e-09 | 2.5315501e-10 | 1.2755412e-10 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | generator_power | MW | 684/684 | 5.2974457e-08 | 3.6926949e-09 | 4.4314241e-11 | 2.1594491e-10 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | bus_generation | MW | 7336/7336 | 5.2974457e-08 | 2.9230812e-11 | 0 | 1.9571415e-11 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | branch_angle_difference | degrees | 11519/11519 | 6.8302575e-10 | 4.6556736e-11 | 6.6394112e-12 | 3.4835692e-12 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | branch_loading | percentage_points | 11519/11519 | 8.5870823e-08 | 3.1807611e-09 | 2.6888145e-10 | 2.2579305e-10 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | generator_power | MW | 684/684 | 2.3369864e-08 | 3.2979001e-09 | 4.4314241e-11 | 1.5531815e-10 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | bus_generation | MW | 7336/7336 | 2.3376856e-08 | 2.8871711e-11 | 0 | 1.3886459e-11 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | branch_loading | percentage_points | 11519/11519 | 2.1995533e-08 | 2.0666031e-09 | 2.2754421e-10 | 1.3502293e-10 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | generator_power | MW | 684/684 | 4.5691451e-08 | 3.7369146e-09 | 3.5527137e-15 | 2.161314e-10 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | bus_generation | MW | 7336/7336 | 4.5691422e-08 | 0 | 0 | 2.0151691e-11 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | branch_loading | percentage_points | 11519/11519 | 8.7586723e-08 | 4.162059e-09 | 4.6053898e-10 | 2.935264e-10 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | generator_power | MW | 99/99 | 49.123901 | 38.995339 | 1.1023076e-09 | 2.9720828 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | bus_generation | MW | 73/73 | 116.3659 | 103.13828 | 1.9278446e-09 | 3.1881069 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | branch_angle_difference | degrees | 120/120 | 4.9091771 | 4.6833712 | 1.2197371 | 0.58152606 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | branch_loading | percentage_points | 120/120 | 36.084399 | 28.308311 | 6.3890552 | 3.7372217 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | generator_power | MW | 99/99 | 49.123901 | 49.123901 | 1.1023076e-09 | 3.6370997 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | bus_generation | MW | 73/73 | 147.3717 | 125.04752 | 1.9278446e-09 | 4.0375809 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | branch_angle_difference | degrees | 120/120 | 7.2547171 | 6.5788591 | 1.4337467 | 0.58427078 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | branch_loading | percentage_points | 120/120 | 43.850632 | 38.07891 | 7.0230277 | 3.8730884 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | generator_power | MW | 99/99 | 75 | 75 | 0 | 2.6060606 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | bus_generation | MW | 73/73 | 129 | 129 | 0 | 3.5342466 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | branch_angle_difference | degrees | 120/120 | 6.2323705 | 6.1697421 | 1.4629014 | 0.75641658 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | branch_loading | percentage_points | 120/120 | 37.671129 | 37.292576 | 7.7153566 | 4.6433226 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | generator_power | MW | 99/99 | 362.57289 | 274.30065 | 108.63748 | 27.564693 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | bus_generation | MW | 73/73 | 7.1452791e-07 | 6.9127124e-07 | 3.7483915e-09 | 2.4867874e-08 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | branch_angle_difference | degrees | 120/120 | 2.5849515e-08 | 2.3632354e-08 | 5.0532863e-09 | 2.1990467e-09 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | branch_loading | percentage_points | 120/120 | 9.1979508e-08 | 8.2379278e-08 | 3.6954403e-08 | 1.5167819e-08 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | generator_power | MW | 99/99 | 362.57289 | 274.30065 | 108.63748 | 27.564693 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | bus_generation | MW | 73/73 | 7.1449278e-07 | 6.9126304e-07 | 3.7483915e-09 | 2.486727e-08 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | branch_angle_difference | degrees | 120/120 | 2.5848902e-08 | 2.3631529e-08 | 5.0531144e-09 | 2.1989701e-09 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | branch_loading | percentage_points | 120/120 | 9.1976094e-08 | 8.2377071e-08 | 3.695444e-08 | 1.5167467e-08 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | generator_power | MW | 99/99 | 3.5186076e-11 | 6.8035888e-12 | 2.8421709e-14 | 4.9459875e-13 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | bus_generation | MW | 73/73 | 3.5129233e-11 | 1.4338184e-11 | 0 | 6.6654749e-13 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | branch_angle_difference | degrees | 120/120 | 8.6064489e-13 | 6.6176398e-13 | 1.9548807e-13 | 9.1678517e-14 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | branch_loading | percentage_points | 120/120 | 3.4141578e-12 | 2.8228264e-12 | 1.2227552e-12 | 4.8897923e-13 |
| pglib_opf_case793_goc | matpower | veragrid | generator_power | MW | 97/97 | 2.3459904e-07 | 1.8484044e-07 | 5.5218022e-09 | 6.8974762e-09 |
| pglib_opf_case793_goc | matpower | veragrid | bus_generation | MW | 793/793 | 2.3459904e-07 | 6.9918198e-09 | 1.6073898e-11 | 7.2855157e-10 |
| pglib_opf_case793_goc | matpower | veragrid | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc | matpower | veragrid | branch_angle_difference | degrees | 913/913 | 1.8360256e-09 | 6.8367016e-10 | 9.8084474e-11 | 4.136314e-11 |
| pglib_opf_case793_goc | matpower | veragrid | branch_loading | percentage_points | 913/913 | 2.1103645e-08 | 9.1719358e-09 | 2.967775e-09 | 9.55755e-10 |
| pglib_opf_case793_goc | matpower | pypsa | generator_power | MW | 97/97 | 2.3459904e-07 | 1.8421584e-07 | 5.7917687e-09 | 6.886258e-09 |
| pglib_opf_case793_goc | matpower | pypsa | bus_generation | MW | 793/793 | 2.3459904e-07 | 6.9909452e-09 | 1.6073898e-11 | 7.2717917e-10 |
| pglib_opf_case793_goc | matpower | pypsa | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc | matpower | pypsa | branch_angle_difference | degrees | 913/913 | 1.8393713e-09 | 6.8297632e-10 | 9.7124087e-11 | 4.1429558e-11 |
| pglib_opf_case793_goc | matpower | pypsa | branch_loading | percentage_points | 913/913 | 2.1022075e-08 | 9.1585191e-09 | 2.9583504e-09 | 9.543215e-10 |
| pglib_opf_case793_goc | veragrid | pypsa | generator_power | MW | 97/97 | 6.5062977e-10 | 5.0902145e-10 | 4.4074966e-12 | 2.5371934e-11 |
| pglib_opf_case793_goc | veragrid | pypsa | bus_generation | MW | 793/793 | 6.5074346e-10 | 2.0727384e-11 | 0 | 3.1036101e-12 |
| pglib_opf_case793_goc | veragrid | pypsa | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc | veragrid | pypsa | branch_angle_difference | degrees | 913/913 | 1.8504531e-11 | 8.3579721e-12 | 1.692313e-12 | 6.9807469e-13 |
| pglib_opf_case793_goc | veragrid | pypsa | branch_loading | percentage_points | 913/913 | 1.6852653e-10 | 1.0866756e-10 | 3.8089354e-11 | 1.2663333e-11 |
| pglib_opf_case793_goc__api | matpower | veragrid | generator_power | MW | 97/97 | 5.758011e-09 | 4.2700049e-09 | 1.5771578e-09 | 4.8832179e-10 |
| pglib_opf_case793_goc__api | matpower | veragrid | bus_generation | MW | 793/793 | 5.758011e-09 | 1.7820099e-09 | 5.020766e-11 | 5.9502752e-11 |
| pglib_opf_case793_goc__api | matpower | veragrid | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc__api | matpower | veragrid | branch_angle_difference | degrees | 913/913 | 8.047607e-11 | 3.7929836e-11 | 1.1643708e-11 | 4.0167697e-12 |
| pglib_opf_case793_goc__api | matpower | veragrid | branch_loading | percentage_points | 913/913 | 1.5302959e-09 | 1.0717685e-09 | 3.9745487e-10 | 1.323316e-10 |
| pglib_opf_case793_goc__api | matpower | pypsa | generator_power | MW | 97/97 | 5.7661964e-09 | 4.2703869e-09 | 1.5896235e-09 | 4.8769941e-10 |
| pglib_opf_case793_goc__api | matpower | pypsa | bus_generation | MW | 793/793 | 5.7661964e-09 | 1.8140776e-09 | 5.020766e-11 | 5.9426767e-11 |
| pglib_opf_case793_goc__api | matpower | pypsa | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc__api | matpower | pypsa | branch_angle_difference | degrees | 913/913 | 7.7454487e-11 | 3.7348986e-11 | 1.1963852e-11 | 4.0132909e-12 |
| pglib_opf_case793_goc__api | matpower | pypsa | branch_loading | percentage_points | 913/913 | 1.5219541e-09 | 1.0701264e-09 | 3.9305803e-10 | 1.3125815e-10 |
| pglib_opf_case793_goc__api | veragrid | pypsa | generator_power | MW | 97/97 | 3.8255621e-11 | 3.6611709e-11 | 4.9737992e-12 | 2.6375832e-12 |
| pglib_opf_case793_goc__api | veragrid | pypsa | bus_generation | MW | 793/793 | 3.8255621e-11 | 7.7670848e-12 | 0 | 3.2248549e-13 |
| pglib_opf_case793_goc__api | veragrid | pypsa | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 913/913 | 7.1183059e-12 | 2.3210234e-12 | 6.9748651e-13 | 2.7154437e-13 |
| pglib_opf_case793_goc__api | veragrid | pypsa | branch_loading | percentage_points | 913/913 | 3.707612e-11 | 2.0045121e-11 | 7.1928241e-12 | 2.3596572e-12 |
| pglib_opf_case8387_pegase | matpower | veragrid | generator_power | MW | 1865/1865 | 230.17407 | 21.938947 | 0.078589981 | 1.2846809 |
| pglib_opf_case8387_pegase | matpower | veragrid | bus_generation | MW | 8387/8387 | 230.17407 | 0.69473424 | 4.7012592e-11 | 0.28567185 |
| pglib_opf_case8387_pegase | matpower | veragrid | served_load | MW | 4669/4669 | 0 | 0 | 0 | 0 |
| pglib_opf_case8387_pegase | matpower | veragrid | branch_angle_difference | degrees | 14561/14561 | 11.100789 | 0.13545471 | 0.0047746807 | 0.011589637 |
| pglib_opf_case8387_pegase | matpower | veragrid | branch_loading | percentage_points | 14561/14561 | 20.960679 | 0.6723901 | 0.035744938 | 0.042793408 |
| pglib_opf_case8387_pegase | matpower | pypsa | generator_power | MW | 1865/1865 | 228.29685 | 20.997215 | 0.028641892 | 1.2572756 |
| pglib_opf_case8387_pegase | matpower | pypsa | bus_generation | MW | 8387/8387 | 228.29685 | 0.45254556 | 4.6429705e-11 | 0.2795778 |
| pglib_opf_case8387_pegase | matpower | pypsa | served_load | MW | 4669/4669 | 0 | 0 | 0 | 0 |
| pglib_opf_case8387_pegase | matpower | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.159044 | 2.2581887 | 0.19260647 | 0.12957838 |
| pglib_opf_case8387_pegase | matpower | pypsa | branch_loading | percentage_points | 14561/14561 | 20.995835 | 0.65503948 | 0.013255183 | 0.03678754 |
| pglib_opf_case8387_pegase | veragrid | pypsa | generator_power | MW | 1865/1865 | 23.453955 | 1.6320646 | 0.033978254 | 0.074348944 |
| pglib_opf_case8387_pegase | veragrid | pypsa | bus_generation | MW | 8387/8387 | 23.453955 | 0.24745469 | 0 | 0.016532822 |
| pglib_opf_case8387_pegase | veragrid | pypsa | served_load | MW | 4669/4669 | 0 | 0 | 0 | 0 |
| pglib_opf_case8387_pegase | veragrid | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.159409 | 1.9518491 | 0.18304279 | 0.12246743 |
| pglib_opf_case8387_pegase | veragrid | pypsa | branch_loading | percentage_points | 14561/14561 | 1.1935501 | 0.13585858 | 0.023258594 | 0.0099250722 |
| pglib_opf_case8387_pegase__api | matpower | veragrid | generator_power | MW | 0/1865 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | veragrid | bus_generation | MW | 0/8387 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | veragrid | served_load | MW | 0/4669 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | veragrid | branch_loading | percentage_points | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | generator_power | MW | 0/1865 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | bus_generation | MW | 0/8387 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | served_load | MW | 0/4669 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | branch_loading | percentage_points | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | generator_power | MW | 1865/1865 | 56.505949 | 3.0419103 | 0.011013415 | 0.1610177 |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | bus_generation | MW | 8387/8387 | 56.505949 | 0.33024165 | 0 | 0.035805175 |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | served_load | MW | 4669/4669 | 0 | 0 | 0 | 0 |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.162327 | 1.9664282 | 0.18384332 | 0.12339044 |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 14561/14561 | 6.7583929 | 0.42121236 | 0.10424678 | 0.04146431 |
| pglib_opf_case89_pegase | matpower | veragrid | generator_power | MW | 12/12 | 5.8213468 | 5.2184511 | 0.30642912 | 0.5134853 |
| pglib_opf_case89_pegase | matpower | veragrid | bus_generation | MW | 89/89 | 5.8213468 | 0.9981812 | 1.1587417e-09 | 0.069233973 |
| pglib_opf_case89_pegase | matpower | veragrid | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase | matpower | veragrid | branch_angle_difference | degrees | 210/210 | 0.02266122 | 0.021644053 | 0.012077713 | 0.0036310604 |
| pglib_opf_case89_pegase | matpower | veragrid | branch_loading | percentage_points | 210/210 | 0.37948806 | 0.12120014 | 0.082825385 | 0.027613345 |
| pglib_opf_case89_pegase | matpower | pypsa | generator_power | MW | 12/12 | 5.9764602e-09 | 5.8222521e-09 | 4.4790221e-09 | 2.4803316e-09 |
| pglib_opf_case89_pegase | matpower | pypsa | bus_generation | MW | 89/89 | 5.9764602e-09 | 4.7427953e-09 | 1.1587417e-09 | 3.3442674e-10 |
| pglib_opf_case89_pegase | matpower | pypsa | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase | matpower | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13939198 | 1.9498397e-11 | 0.0036188 |
| pglib_opf_case89_pegase | matpower | pypsa | branch_loading | percentage_points | 210/210 | 3.7607961e-10 | 2.5002459e-10 | 1.4532233e-10 | 4.3583243e-11 |
| pglib_opf_case89_pegase | veragrid | pypsa | generator_power | MW | 12/12 | 5.8213468 | 5.2184511 | 0.30642912 | 0.5134853 |
| pglib_opf_case89_pegase | veragrid | pypsa | bus_generation | MW | 89/89 | 5.8213468 | 0.9981812 | 0 | 0.069233973 |
| pglib_opf_case89_pegase | veragrid | pypsa | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase | veragrid | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13993442 | 0.013939399 | 0.0072341925 |
| pglib_opf_case89_pegase | veragrid | pypsa | branch_loading | percentage_points | 210/210 | 0.37948806 | 0.12120014 | 0.082825385 | 0.027613345 |
| pglib_opf_case89_pegase__api | matpower | veragrid | generator_power | MW | 12/12 | 5.5214467 | 4.918551 | 0.03651903 | 0.46350195 |
| pglib_opf_case89_pegase__api | matpower | veragrid | bus_generation | MW | 89/89 | 5.5214467 | 0.6982811 | 2.5187035e-10 | 0.062494645 |
| pglib_opf_case89_pegase__api | matpower | veragrid | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 210/210 | 0.012018156 | 0.0092417076 | 0.0059184721 | 0.0020582137 |
| pglib_opf_case89_pegase__api | matpower | veragrid | branch_loading | percentage_points | 210/210 | 0.28147793 | 0.17517459 | 0.041019649 | 0.017653284 |
| pglib_opf_case89_pegase__api | matpower | pypsa | generator_power | MW | 12/12 | 2.5082443e-09 | 2.4395482e-09 | 1.7940465e-09 | 8.0292587e-10 |
| pglib_opf_case89_pegase__api | matpower | pypsa | bus_generation | MW | 89/89 | 2.5082443e-09 | 1.9586753e-09 | 2.5187035e-10 | 1.0825967e-10 |
| pglib_opf_case89_pegase__api | matpower | pypsa | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13939198 | 5.7837735e-12 | 0.0036188 |
| pglib_opf_case89_pegase__api | matpower | pypsa | branch_loading | percentage_points | 210/210 | 1.2387069e-10 | 8.5118046e-11 | 3.611369e-11 | 1.3921399e-11 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | generator_power | MW | 12/12 | 5.5214467 | 4.918551 | 0.036519029 | 0.46350195 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | bus_generation | MW | 89/89 | 5.5214467 | 0.6982811 | 0 | 0.062494645 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13897655 | 0.0062608493 | 0.0056613458 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 210/210 | 0.28147793 | 0.17517459 | 0.041019649 | 0.017653284 |
| pglib_opf_case9241_pegase | matpower | veragrid | generator_power | MW | 1445/1445 | 31.925743 | 0.27465987 | 1.0070213e-10 | 0.045966498 |
| pglib_opf_case9241_pegase | matpower | veragrid | bus_generation | MW | 9241/9241 | 31.925743 | 1.6760473e-10 | 1.0040731e-11 | 0.0071877059 |
| pglib_opf_case9241_pegase | matpower | veragrid | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase | matpower | veragrid | branch_angle_difference | degrees | 16049/16049 | 0.14207019 | 0.010386155 | 0.002323564 | 0.00087096043 |
| pglib_opf_case9241_pegase | matpower | veragrid | branch_loading | percentage_points | 16049/16049 | 1.3246728 | 0.078532386 | 0.018367562 | 0.0072398262 |
| pglib_opf_case9241_pegase | matpower | pypsa | generator_power | MW | 1445/1445 | 2.2284439e-08 | 1.0693338e-09 | 1.0047643e-10 | 1.3683042e-10 |
| pglib_opf_case9241_pegase | matpower | pypsa | bus_generation | MW | 9241/9241 | 2.2284439e-08 | 1.6663081e-10 | 1.0018653e-11 | 2.1395948e-11 |
| pglib_opf_case9241_pegase | matpower | pypsa | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase | matpower | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.32255398 | 0.031215356 | 0.0031772365 | 0.0016812745 |
| pglib_opf_case9241_pegase | matpower | pypsa | branch_loading | percentage_points | 16049/16049 | 5.3270952e-09 | 3.8145117e-10 | 8.1553964e-11 | 3.3969533e-11 |
| pglib_opf_case9241_pegase | veragrid | pypsa | generator_power | MW | 1445/1445 | 31.925743 | 0.27465987 | 0 | 0.045966498 |
| pglib_opf_case9241_pegase | veragrid | pypsa | bus_generation | MW | 9241/9241 | 31.925743 | 0 | 0 | 0.0071877059 |
| pglib_opf_case9241_pegase | veragrid | pypsa | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase | veragrid | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.31975751 | 0.032235088 | 0.0046660729 | 0.0021788567 |
| pglib_opf_case9241_pegase | veragrid | pypsa | branch_loading | percentage_points | 16049/16049 | 1.3246728 | 0.078532386 | 0.018367562 | 0.0072398262 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | generator_power | MW | 1445/1445 | 27.940106 | 0.18050962 | 2.7346713e-10 | 0.059205082 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | bus_generation | MW | 9241/9241 | 27.940106 | 4.0523022e-10 | 3.3708147e-11 | 0.0092578015 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 16049/16049 | 0.63066109 | 0.020084764 | 0.0039414089 | 0.0017403282 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | branch_loading | percentage_points | 16049/16049 | 3.562025 | 0.14828931 | 0.031062322 | 0.014086855 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | generator_power | MW | 1445/1445 | 1.4660245e-07 | 5.7069565e-09 | 2.6398221e-10 | 4.446166e-10 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | bus_generation | MW | 9241/9241 | 1.4660245e-07 | 3.8873509e-10 | 3.3679726e-11 | 6.9523968e-11 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.32255398 | 0.031215356 | 0.0031772365 | 0.0016812745 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | branch_loading | percentage_points | 16049/16049 | 1.0609725e-08 | 8.6868305e-10 | 1.780383e-10 | 7.3954802e-11 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | generator_power | MW | 1445/1445 | 27.940106 | 0.18050962 | 8.8817842e-16 | 0.059205082 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | bus_generation | MW | 9241/9241 | 27.940106 | 2.8421709e-14 | 0 | 0.0092578014 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.63066109 | 0.041055473 | 0.0065168313 | 0.0029162541 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 16049/16049 | 3.562025 | 0.14828931 | 0.031062322 | 0.014086855 |
| pglib_opf_case9591_goc | matpower | veragrid | generator_power | MW | 365/365 | 2.942369e-05 | 5.6227066e-10 | 5.8813043e-11 | 8.0648616e-08 |
| pglib_opf_case9591_goc | matpower | veragrid | bus_generation | MW | 9591/9591 | 2.9423089e-05 | 1.2584067e-11 | 0 | 3.0688483e-09 |
| pglib_opf_case9591_goc | matpower | veragrid | served_load | MW | 6659/6659 | 0 | 0 | 0 | 0 |
| pglib_opf_case9591_goc | matpower | veragrid | branch_angle_difference | degrees | 15915/15915 | 1.7849832e-07 | 2.9132251e-08 | 4.4223986e-09 | 2.0263637e-09 |
| pglib_opf_case9591_goc | matpower | veragrid | branch_loading | percentage_points | 15915/15915 | 2.9364243e-06 | 3.9221974e-07 | 8.3382969e-08 | 3.5045841e-08 |
| pglib_opf_case9591_goc | matpower | pypsa | generator_power | MW | 365/365 | 5.354039e-08 | 5.6227066e-10 | 5.8813043e-11 | 1.8245331e-10 |
| pglib_opf_case9591_goc | matpower | pypsa | bus_generation | MW | 9591/9591 | 5.4141196e-08 | 1.2584422e-11 | 0 | 6.7121204e-12 |
| pglib_opf_case9591_goc | matpower | pypsa | served_load | MW | 6659/6659 | 0 | 0 | 0 | 0 |
| pglib_opf_case9591_goc | matpower | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.0762565 | 0.19038092 | 0.010923474 | 0.010089528 |
| pglib_opf_case9591_goc | matpower | pypsa | branch_loading | percentage_points | 15915/15915 | 1.983733e-08 | 9.3042365e-10 | 1.2065104e-10 | 6.6344521e-11 |
| pglib_opf_case9591_goc | veragrid | pypsa | generator_power | MW | 365/365 | 2.947723e-05 | 3.8653525e-14 | 7.1054274e-15 | 8.0759537e-08 |
| pglib_opf_case9591_goc | veragrid | pypsa | bus_generation | MW | 9591/9591 | 2.947723e-05 | 0 | 0 | 3.0734262e-09 |
| pglib_opf_case9591_goc | veragrid | pypsa | served_load | MW | 6659/6659 | 0 | 0 | 0 | 0 |
| pglib_opf_case9591_goc | veragrid | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.0762565 | 0.19038092 | 0.010923469 | 0.010089528 |
| pglib_opf_case9591_goc | veragrid | pypsa | branch_loading | percentage_points | 15915/15915 | 2.9365617e-06 | 3.9204567e-07 | 8.3389221e-08 | 3.5057316e-08 |
| pglib_opf_case9591_goc__api | matpower | veragrid | generator_power | MW | 0/365 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | veragrid | bus_generation | MW | 0/9591 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | veragrid | served_load | MW | 0/6659 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | generator_power | MW | 0/365 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | bus_generation | MW | 0/9591 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | served_load | MW | 0/6659 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | veragrid | pypsa | generator_power | MW | 365/365 | 2.2653627e-06 | 3.0936685e-07 | 1.9192612e-10 | 1.8855385e-08 |
| pglib_opf_case9591_goc__api | veragrid | pypsa | bus_generation | MW | 9591/9591 | 2.2653627e-06 | 0 | 0 | 7.1757018e-10 |
| pglib_opf_case9591_goc__api | veragrid | pypsa | served_load | MW | 6659/6659 | 0 | 0 | 0 | 0 |
| pglib_opf_case9591_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.0762565 | 0.19038092 | 0.010923474 | 0.010089528 |
| pglib_opf_case9591_goc__api | veragrid | pypsa | branch_loading | percentage_points | 15915/15915 | 4.2198371e-07 | 3.8056899e-08 | 5.2481063e-09 | 2.6397533e-09 |

## Generation-cost comparison

Differences are second tool minus first tool. Absolute gaps are also shown. Relative gaps use the first tool's absolute cost with a minimum denominator of 1. Median and maximum relative gaps summarize case-level totals; no component percentiles are applied to cost.

| First | Second | Grids | Median absolute gap | Largest absolute gap | Median relative gap (%) | Largest relative gap (%) |
|---|---|---:|---:|---:|---:|---:|
| matpower | pypsa | 97 | 1.3760291e-07 | 5550.905 | 3.0285026e-11 | 0.22155691 |
| matpower | veragrid | 99 | 2.7101487e-07 | 7267.7653 | 9.4853156e-11 | 0.29008308 |
| veragrid | pypsa | 109 | 7.8231096e-08 | 13009.717 | 4.555184e-12 | 1.2499251 |

### Per-grid generation costs

[Download cost differences](cost_differences_1a.csv). N/A means one or both tools have no accepted result.

| Case | First | Second | First generation cost | Second generation cost | Signed difference | Absolute difference |
|---|---|---|---:|---:|---:|---:|
| pglib_opf_case118_ieee | matpower | veragrid | 93132.679 | 93132.679 | -1.0435178e-07 | 1.0435178e-07 |
| pglib_opf_case118_ieee | matpower | pypsa | 93132.679 | 93132.679 | -1.0426447e-07 | 1.0426447e-07 |
| pglib_opf_case118_ieee | veragrid | pypsa | 93132.679 | 93132.679 | 8.7311491e-11 | 8.7311491e-11 |
| pglib_opf_case118_ieee__api | matpower | veragrid | 234168.63 | 234168.63 | -9.3103154e-08 | 9.3103154e-08 |
| pglib_opf_case118_ieee__api | matpower | pypsa | 234168.63 | 234168.63 | -9.2637492e-08 | 9.2637492e-08 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | 234168.63 | 234168.63 | 4.6566129e-10 | 4.6566129e-10 |
| pglib_opf_case1354_pegase | matpower | veragrid | 1218096.9 | 1218096.9 | -1.9487925e-07 | 1.9487925e-07 |
| pglib_opf_case1354_pegase | matpower | pypsa | 1218096.9 | 1218096.9 | -2.0116568e-07 | 2.0116568e-07 |
| pglib_opf_case1354_pegase | veragrid | pypsa | 1218096.9 | 1218096.9 | -6.2864274e-09 | 6.2864274e-09 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | 1558786.7 | 1558786.7 | -1.0610092e-06 | 1.0610092e-06 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | 1558786.7 | 1558786.7 | -1.0554213e-06 | 1.0554213e-06 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | 1558786.7 | 1558786.7 | 5.5879354e-09 | 5.5879354e-09 |
| pglib_opf_case14_ieee | matpower | veragrid | 2051.5263 | 2051.5263 | -8.9739842e-09 | 8.9739842e-09 |
| pglib_opf_case14_ieee | matpower | pypsa | 2051.5263 | 2051.5263 | -8.9730747e-09 | 8.9730747e-09 |
| pglib_opf_case14_ieee | veragrid | pypsa | 2051.5263 | 2051.5263 | 9.094947e-13 | 9.094947e-13 |
| pglib_opf_case14_ieee__api | matpower | veragrid | 4664.3575 | 4664.3575 | -1.5636033e-08 | 1.5636033e-08 |
| pglib_opf_case14_ieee__api | matpower | pypsa | 4664.3575 | 4664.3575 | -1.5632395e-08 | 1.5632395e-08 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | 4664.3575 | 4664.3575 | 3.6379788e-12 | 3.6379788e-12 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | 101268.29 | 101268.29 | -1.4528632e-07 | 1.4528632e-07 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | 101268.29 | 101268.29 | -1.4067336e-07 | 1.4067336e-07 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | 101268.29 | 101268.29 | 4.6129571e-09 | 4.6129571e-09 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | 111746.51 | 111746.51 | -3.1111995e-08 | 3.1111995e-08 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | 111746.51 | 111746.51 | -3.0311639e-08 | 3.0311639e-08 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | 111746.51 | 111746.51 | 8.0035534e-10 | 8.0035534e-10 |
| pglib_opf_case179_goc | matpower | veragrid | 751888.45 | 751888.45 | -9.1851689e-07 | 9.1851689e-07 |
| pglib_opf_case179_goc | matpower | pypsa | 751888.45 | 751888.45 | -9.1909897e-07 | 9.1909897e-07 |
| pglib_opf_case179_goc | veragrid | pypsa | 751888.45 | 751888.45 | -5.8207661e-10 | 5.8207661e-10 |
| pglib_opf_case179_goc__api | matpower | veragrid | 1813442.6 | 1813442.6 | -2.0808075e-06 | 2.0808075e-06 |
| pglib_opf_case179_goc__api | matpower | pypsa | 1813442.6 | 1813442.6 | -2.0812731e-06 | 2.0812731e-06 |
| pglib_opf_case179_goc__api | veragrid | pypsa | 1813442.6 | 1813442.6 | -4.6566129e-10 | 4.6566129e-10 |
| pglib_opf_case1803_snem | matpower | veragrid | 88005.267 | 88005.267 | -7.6950528e-08 | 7.6950528e-08 |
| pglib_opf_case1803_snem | matpower | pypsa | 88005.267 | 88005.267 | -3.9392035e-08 | 3.9392035e-08 |
| pglib_opf_case1803_snem | veragrid | pypsa | 88005.267 | 88005.267 | 3.7558493e-08 | 3.7558493e-08 |
| pglib_opf_case1803_snem__api | matpower | veragrid | N/A | 63002.059 | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | 63002.059 | N/A | N/A | N/A |
| pglib_opf_case1888_rte | matpower | veragrid | 1352871.8 | 1352871.8 | -3.1013042e-07 | 3.1013042e-07 |
| pglib_opf_case1888_rte | matpower | pypsa | 1352871.8 | 1352871.8 | -2.1979213e-07 | 2.1979213e-07 |
| pglib_opf_case1888_rte | veragrid | pypsa | 1352871.8 | 1352871.8 | 9.033829e-08 | 9.033829e-08 |
| pglib_opf_case1888_rte__api | matpower | veragrid | 1961466 | 1961466 | -4.5751221e-07 | 4.5751221e-07 |
| pglib_opf_case1888_rte__api | matpower | pypsa | 1961466 | 1961466 | -4.3911859e-07 | 4.3911859e-07 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | 1961466 | 1961466 | 1.8393621e-08 | 1.8393621e-08 |
| pglib_opf_case1951_rte | matpower | veragrid | 2031627.9 | 2031627.9 | -2.081506e-07 | 2.081506e-07 |
| pglib_opf_case1951_rte | matpower | pypsa | 2031627.9 | 2031627.9 | -2.0116568e-07 | 2.0116568e-07 |
| pglib_opf_case1951_rte | veragrid | pypsa | 2031627.9 | 2031627.9 | 6.9849193e-09 | 6.9849193e-09 |
| pglib_opf_case1951_rte__api | matpower | veragrid | N/A | 2413304.5 | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | 2413304.5 | N/A | N/A | N/A |
| pglib_opf_case197_snem | matpower | veragrid | 1.4741035 | 1.4741035 | -6.8903625e-09 | 6.8903625e-09 |
| pglib_opf_case197_snem | matpower | pypsa | 1.4741035 | 1.4741035 | -6.8903621e-09 | 6.8903621e-09 |
| pglib_opf_case197_snem | veragrid | pypsa | 1.4741035 | 1.4741035 | 4.4408921e-16 | 4.4408921e-16 |
| pglib_opf_case197_snem__api | matpower | veragrid | 15706.859 | 15706.859 | -5.4549673e-08 | 5.4549673e-08 |
| pglib_opf_case197_snem__api | matpower | pypsa | 15706.859 | 15706.859 | -5.4551492e-08 | 5.4551492e-08 |
| pglib_opf_case197_snem__api | veragrid | pypsa | 15706.859 | 15706.859 | -1.8189894e-12 | 1.8189894e-12 |
| pglib_opf_case2000_goc | matpower | veragrid | 844990.16 | 844990.16 | 7.9162419e-08 | 7.9162419e-08 |
| pglib_opf_case2000_goc | matpower | pypsa | 844990.16 | 844990.16 | -6.3097104e-08 | 6.3097104e-08 |
| pglib_opf_case2000_goc | veragrid | pypsa | 844990.16 | 844990.16 | -1.4225952e-07 | 1.4225952e-07 |
| pglib_opf_case2000_goc__api | matpower | veragrid | 1273563.3 | 1273563.3 | -1.0384247e-07 | 1.0384247e-07 |
| pglib_opf_case2000_goc__api | matpower | pypsa | 1273563.3 | 1273563.3 | -1.299195e-07 | 1.299195e-07 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | 1273563.3 | 1273563.3 | -2.6077032e-08 | 2.6077032e-08 |
| pglib_opf_case200_activ | matpower | veragrid | 27393.311 | 27393.31 | -1.1329757e-07 | 1.1329757e-07 |
| pglib_opf_case200_activ | matpower | pypsa | 27393.311 | 27393.31 | -1.1329757e-07 | 1.1329757e-07 |
| pglib_opf_case200_activ | veragrid | pypsa | 27393.31 | 27393.31 | 0 | 0 |
| pglib_opf_case200_activ__api | matpower | veragrid | N/A | 39989.76 | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | N/A | 39989.76 | N/A | N/A |
| pglib_opf_case200_activ__api | veragrid | pypsa | 39989.76 | 39989.76 | 1.3096724e-10 | 1.3096724e-10 |
| pglib_opf_case2312_goc | matpower | veragrid | 434225.14 | 434225.14 | -5.7043508e-08 | 5.7043508e-08 |
| pglib_opf_case2312_goc | matpower | pypsa | 434225.14 | 434225.14 | -8.8009983e-08 | 8.8009983e-08 |
| pglib_opf_case2312_goc | veragrid | pypsa | 434225.14 | 434225.14 | -3.0966476e-08 | 3.0966476e-08 |
| pglib_opf_case2312_goc__api | matpower | veragrid | 571860.06 | 571860.06 | -5.3201802e-08 | 5.3201802e-08 |
| pglib_opf_case2312_goc__api | matpower | pypsa | 571860.06 | 571860.06 | -1.413282e-07 | 1.413282e-07 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | 571860.06 | 571860.06 | -8.8126399e-08 | 8.8126399e-08 |
| pglib_opf_case2383wp_k | matpower | veragrid | 1796340.1 | 1796340.1 | -2.8638169e-08 | 2.8638169e-08 |
| pglib_opf_case2383wp_k | matpower | pypsa | 1796340.1 | 1796340.1 | -2.6030466e-07 | 2.6030466e-07 |
| pglib_opf_case2383wp_k | veragrid | pypsa | 1796340.1 | 1796340.1 | -2.3166649e-07 | 2.3166649e-07 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | 279125.83 | 279125.82 | -6.4028427e-09 | 6.4028427e-09 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | 279125.83 | 279125.82 | -6.4028427e-09 | 6.4028427e-09 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | 279125.82 | 279125.82 | 0 | 0 |
| pglib_opf_case240_pserc | matpower | veragrid | 3270857.3 | 3270857.3 | -8.2422048e-07 | 8.2422048e-07 |
| pglib_opf_case240_pserc | matpower | pypsa | 3270857.3 | 3270857.3 | -8.2468614e-07 | 8.2468614e-07 |
| pglib_opf_case240_pserc | veragrid | pypsa | 3270857.3 | 3270857.3 | -4.6566129e-10 | 4.6566129e-10 |
| pglib_opf_case240_pserc__api | matpower | veragrid | 4624594 | 4624594 | -6.2957406e-07 | 6.2957406e-07 |
| pglib_opf_case240_pserc__api | matpower | pypsa | 4624594 | 4624594 | -6.2026083e-07 | 6.2026083e-07 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | 4624594 | 4624594 | 9.3132257e-09 | 9.3132257e-09 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | 58448.639 | 58448.639 | -1.1077645e-07 | 1.1077645e-07 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | 58448.639 | 58448.639 | -1.1082011e-07 | 1.1082011e-07 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | 58448.639 | 58448.639 | -4.3655746e-11 | 4.3655746e-11 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | 123919.92 | 123919.92 | -2.051529e-07 | 2.051529e-07 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | 123919.92 | 123919.92 | -2.0509469e-07 | 2.0509469e-07 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | 123919.92 | 123919.92 | 5.8207661e-11 | 5.8207661e-11 |
| pglib_opf_case2736sp_k | matpower | veragrid | 1276033.7 | 1276033.7 | 2.1932647e-07 | 2.1932647e-07 |
| pglib_opf_case2736sp_k | matpower | pypsa | 1276033.7 | 1276033.7 | -1.3969839e-08 | 1.3969839e-08 |
| pglib_opf_case2736sp_k | veragrid | pypsa | 1276033.7 | 1276033.7 | -2.332963e-07 | 2.332963e-07 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | 981969.51 | 981969.51 | -4.6216883e-07 | 4.6216883e-07 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | 981969.51 | 981969.51 | -4.9243681e-08 | 4.9243681e-08 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | 981969.51 | 981969.51 | 4.1292515e-07 | 4.1292515e-07 |
| pglib_opf_case2737sop_k | matpower | veragrid | 764016.25 | 764017.42 | 1.1703544 | 1.1703544 |
| pglib_opf_case2737sop_k | matpower | pypsa | 764016.25 | 764016.25 | 6.3562766e-08 | 6.3562766e-08 |
| pglib_opf_case2737sop_k | veragrid | pypsa | 764017.42 | 764016.25 | -1.1703543 | 1.1703543 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | 754900.99 | 754902.02 | 1.0295098 | 1.0295098 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | 754900.99 | 754900.99 | -1.0139775e-07 | 1.0139775e-07 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | 754902.02 | 754900.99 | -1.0295099 | 1.0295099 |
| pglib_opf_case2742_goc | matpower | veragrid | 226620.87 | 226620.87 | 1.7422135e-06 | 1.7422135e-06 |
| pglib_opf_case2742_goc | matpower | pypsa | 226620.87 | 226620.87 | -5.2386895e-08 | 5.2386895e-08 |
| pglib_opf_case2742_goc | veragrid | pypsa | 226620.87 | 226620.87 | -1.7946004e-06 | 1.7946004e-06 |
| pglib_opf_case2742_goc__api | matpower | veragrid | 416681.14 | 416681.14 | -1.5104888e-06 | 1.5104888e-06 |
| pglib_opf_case2742_goc__api | matpower | pypsa | 416681.14 | 416681.14 | 2.5960617e-08 | 2.5960617e-08 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | 416681.14 | 416681.14 | 1.5364494e-06 | 1.5364494e-06 |
| pglib_opf_case2746wop_k | matpower | veragrid | 1178164 | 1178363.7 | 199.73156 | 199.73156 |
| pglib_opf_case2746wop_k | matpower | pypsa | 1178164 | 1178164 | 2.1886081e-08 | 2.1886081e-08 |
| pglib_opf_case2746wop_k | veragrid | pypsa | 1178363.7 | 1178164 | -199.73156 | 199.73156 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | 534134.59 | 534310.14 | 175.55391 | 175.55391 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | 534134.59 | 534134.59 | -5.7276338e-08 | 5.7276338e-08 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | 534310.14 | 534134.59 | -175.55391 | 175.55391 |
| pglib_opf_case2746wp_k | matpower | veragrid | 1581425 | 1581425 | -5.6577846e-08 | 5.6577846e-08 |
| pglib_opf_case2746wp_k | matpower | pypsa | 1581425 | 1581425 | 2.3515895e-08 | 2.3515895e-08 |
| pglib_opf_case2746wp_k | veragrid | pypsa | 1581425 | 1581425 | 8.0093741e-08 | 8.0093741e-08 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | 581827.52 | 581827.52 | -4.5518391e-08 | 4.5518391e-08 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | 581827.52 | 581827.52 | -4.5518391e-08 | 4.5518391e-08 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | 581827.52 | 581827.52 | 0 | 0 |
| pglib_opf_case2848_rte | matpower | veragrid | 1267731.7 | 1267731.7 | -1.1618249e-07 | 1.1618249e-07 |
| pglib_opf_case2848_rte | matpower | pypsa | 1267731.7 | 1267731.7 | -1.2596138e-07 | 1.2596138e-07 |
| pglib_opf_case2848_rte | veragrid | pypsa | 1267731.7 | 1267731.7 | -9.778887e-09 | 9.778887e-09 |
| pglib_opf_case2848_rte__api | matpower | veragrid | 1489054 | 1489054 | -5.052425e-08 | 5.052425e-08 |
| pglib_opf_case2848_rte__api | matpower | pypsa | 1489054 | 1489054 | -2.3515895e-08 | 2.3515895e-08 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | 1489054 | 1489054 | 2.7008355e-08 | 2.7008355e-08 |
| pglib_opf_case2853_sdet | matpower | veragrid | 2037696.6 | 2037696.6 | -2.628658e-07 | 2.628658e-07 |
| pglib_opf_case2853_sdet | matpower | pypsa | 2037696.6 | 2037696.6 | -2.5099143e-07 | 2.5099143e-07 |
| pglib_opf_case2853_sdet | veragrid | pypsa | 2037696.6 | 2037696.6 | 1.1874363e-08 | 1.1874363e-08 |
| pglib_opf_case2853_sdet__api | matpower | veragrid | N/A | 2455316.9 | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | N/A | 2455316.9 | N/A | N/A |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | 2455316.9 | 2455316.9 | -9.9185854e-08 | 9.9185854e-08 |
| pglib_opf_case2868_rte | matpower | veragrid | 1966683.7 | 1966683.7 | -6.1932951e-08 | 6.1932951e-08 |
| pglib_opf_case2868_rte | matpower | pypsa | 1966683.7 | 1966683.7 | -6.495975e-08 | 6.495975e-08 |
| pglib_opf_case2868_rte | veragrid | pypsa | 1966683.7 | 1966683.7 | -3.0267984e-09 | 3.0267984e-09 |
| pglib_opf_case2868_rte__api | matpower | veragrid | N/A | 2279083.4 | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | 2279083.4 | N/A | N/A | N/A |
| pglib_opf_case2869_pegase | matpower | veragrid | 2386235.3 | 2385970.1 | -265.18061 | 265.18061 |
| pglib_opf_case2869_pegase | matpower | pypsa | 2386235.3 | 2386235.3 | -4.5727938e-07 | 4.5727938e-07 |
| pglib_opf_case2869_pegase | veragrid | pypsa | 2385970.1 | 2386235.3 | 265.18061 | 265.18061 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | 2965660.5 | 2965331.8 | -328.62418 | 328.62418 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | 2965660.5 | 2965660.5 | -8.3819032e-09 | 8.3819032e-09 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | 2965331.8 | 2965660.5 | 328.62418 | 328.62418 |
| pglib_opf_case300_ieee | matpower | veragrid | 517585.53 | 517536.89 | -48.646306 | 48.646306 |
| pglib_opf_case300_ieee | matpower | pypsa | 517585.53 | 517585.53 | -3.0716183e-07 | 3.0716183e-07 |
| pglib_opf_case300_ieee | veragrid | pypsa | 517536.89 | 517585.53 | 48.646306 | 48.646306 |
| pglib_opf_case300_ieee__api | matpower | veragrid | 659560.12 | 659510.85 | -49.26986 | 49.26986 |
| pglib_opf_case300_ieee__api | matpower | pypsa | 659560.12 | 659560.12 | -1.3760291e-07 | 1.3760291e-07 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | 659510.85 | 659560.12 | 49.26986 | 49.26986 |
| pglib_opf_case3012wp_k | matpower | veragrid | 2514315.1 | 2514315.1 | 4.8428774e-07 | 4.8428774e-07 |
| pglib_opf_case3012wp_k | matpower | pypsa | 2514315.1 | 2514315.1 | -2.0070001e-07 | 2.0070001e-07 |
| pglib_opf_case3012wp_k | veragrid | pypsa | 2514315.1 | 2514315.1 | -6.8498775e-07 | 6.8498775e-07 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | 888555.59 | 888555.59 | 1.3106037e-06 | 1.3106037e-06 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | 888555.59 | 888555.59 | 9.8953024e-08 | 9.8953024e-08 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | 888555.59 | 888555.59 | -1.2116507e-06 | 1.2116507e-06 |
| pglib_opf_case3022_goc | matpower | veragrid | 596853.13 | 596853.13 | -1.5173573e-06 | 1.5173573e-06 |
| pglib_opf_case3022_goc | matpower | pypsa | 596853.13 | 596853.13 | -2.3946632e-07 | 2.3946632e-07 |
| pglib_opf_case3022_goc | veragrid | pypsa | 596853.13 | 596853.13 | 1.277891e-06 | 1.277891e-06 |
| pglib_opf_case3022_goc__api | matpower | veragrid | 654780.12 | 654780.12 | -2.8172508e-07 | 2.8172508e-07 |
| pglib_opf_case3022_goc__api | matpower | pypsa | 654780.12 | 654780.12 | -2.8358772e-07 | 2.8358772e-07 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | 654780.12 | 654780.12 | -1.8626451e-09 | 1.8626451e-09 |
| pglib_opf_case30_as | matpower | veragrid | 531.3 | 531.3 | -1.0008648e-08 | 1.0008648e-08 |
| pglib_opf_case30_as | matpower | pypsa | 531.3 | 531.3 | -1.0007625e-08 | 1.0007625e-08 |
| pglib_opf_case30_as | veragrid | pypsa | 531.3 | 531.3 | 1.0231815e-12 | 1.0231815e-12 |
| pglib_opf_case30_as__api | matpower | veragrid | 931.04279 | 931.04279 | -1.8497417e-08 | 1.8497417e-08 |
| pglib_opf_case30_as__api | matpower | pypsa | 931.04279 | 931.04279 | -1.8500145e-08 | 1.8500145e-08 |
| pglib_opf_case30_as__api | veragrid | pypsa | 931.04279 | 931.04279 | -2.7284841e-12 | 2.7284841e-12 |
| pglib_opf_case30_ieee | matpower | veragrid | 7504.4405 | 7504.4405 | -1.970875e-09 | 1.970875e-09 |
| pglib_opf_case30_ieee | matpower | pypsa | 7504.4405 | 7504.4405 | -1.9408617e-09 | 1.9408617e-09 |
| pglib_opf_case30_ieee | veragrid | pypsa | 7504.4405 | 7504.4405 | 3.0013325e-11 | 3.0013325e-11 |
| pglib_opf_case30_ieee__api | matpower | veragrid | 16185.064 | 16185.064 | -5.8062142e-09 | 5.8062142e-09 |
| pglib_opf_case30_ieee__api | matpower | pypsa | 16185.064 | 16185.064 | -5.7480065e-09 | 5.7480065e-09 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | 16185.064 | 16185.064 | 5.8207661e-11 | 5.8207661e-11 |
| pglib_opf_case3120sp_k | matpower | veragrid | 2089097.9 | 2089097.9 | -8.4750354e-08 | 8.4750354e-08 |
| pglib_opf_case3120sp_k | matpower | pypsa | 2089097.9 | 2089097.9 | 4.4237822e-09 | 4.4237822e-09 |
| pglib_opf_case3120sp_k | veragrid | pypsa | 2089097.9 | 2089097.9 | 8.9174137e-08 | 8.9174137e-08 |
| pglib_opf_case3120sp_k__api | matpower | veragrid | N/A | 1358096.6 | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | N/A | 1358096.6 | N/A | N/A |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | 1358096.6 | 1358096.6 | -1.1967495e-06 | 1.1967495e-06 |
| pglib_opf_case3375wp_k | matpower | veragrid | 7321612.7 | 7321612.7 | -2.4437904e-06 | 2.4437904e-06 |
| pglib_opf_case3375wp_k | matpower | pypsa | 7321612.7 | 7321612.7 | -1.0989606e-07 | 1.0989606e-07 |
| pglib_opf_case3375wp_k | veragrid | pypsa | 7321612.7 | 7321612.7 | 2.3338944e-06 | 2.3338944e-06 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | 6281420 | 6281420 | -1.1594966e-06 | 1.1594966e-06 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | 6281420 | 6281420 | -7.7299774e-07 | 7.7299774e-07 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | 6281420 | 6281420 | 3.8649887e-07 | 3.8649887e-07 |
| pglib_opf_case3970_goc | matpower | veragrid | 667753.71 | 667753.71 | -1.5686965e-06 | 1.5686965e-06 |
| pglib_opf_case3970_goc | matpower | pypsa | 667753.71 | 667753.71 | -8.8987872e-07 | 8.8987872e-07 |
| pglib_opf_case3970_goc | veragrid | pypsa | 667753.71 | 667753.71 | 6.7881774e-07 | 6.7881774e-07 |
| pglib_opf_case3970_goc__api | matpower | veragrid | N/A | 893762.74 | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | N/A | 893762.74 | N/A | N/A |
| pglib_opf_case3970_goc__api | veragrid | pypsa | 893762.74 | 893762.74 | -2.1869782e-06 | 2.1869782e-06 |
| pglib_opf_case39_epri | matpower | veragrid | 136816.16 | 136816.16 | -1.9845902e-07 | 1.9845902e-07 |
| pglib_opf_case39_epri | matpower | pypsa | 136816.16 | 136816.16 | -1.9822619e-07 | 1.9822619e-07 |
| pglib_opf_case39_epri | veragrid | pypsa | 136816.16 | 136816.16 | 2.3283064e-10 | 2.3283064e-10 |
| pglib_opf_case39_epri__api | matpower | veragrid | 252766.08 | 252766.08 | -2.0780135e-07 | 2.0780135e-07 |
| pglib_opf_case39_epri__api | matpower | pypsa | 252766.08 | 252766.08 | -2.0637526e-07 | 2.0637526e-07 |
| pglib_opf_case39_epri__api | veragrid | pypsa | 252766.08 | 252766.08 | 1.4260877e-09 | 1.4260877e-09 |
| pglib_opf_case3_lmbd | matpower | veragrid | 926.46667 | 926.46667 | -1.2648013e-07 | 1.2648013e-07 |
| pglib_opf_case3_lmbd | matpower | pypsa | 926.46667 | 926.46667 | -1.264799e-07 | 1.264799e-07 |
| pglib_opf_case3_lmbd | veragrid | pypsa | 926.46667 | 926.46667 | 2.2737368e-13 | 2.2737368e-13 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | 1400.3601 | 1400.3601 | -1.5067212e-07 | 1.5067212e-07 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | 1400.3601 | 1400.3601 | -1.5067189e-07 | 1.5067189e-07 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | 1400.3601 | 1400.3601 | 2.2737368e-13 | 2.2737368e-13 |
| pglib_opf_case4020_goc | matpower | veragrid | 770469.65 | 770469.65 | -1.6572885e-06 | 1.6572885e-06 |
| pglib_opf_case4020_goc | matpower | pypsa | 770469.65 | 770469.65 | -1.185108e-07 | 1.185108e-07 |
| pglib_opf_case4020_goc | veragrid | pypsa | 770469.65 | 770469.65 | 1.5387777e-06 | 1.5387777e-06 |
| pglib_opf_case4020_goc__api | matpower | veragrid | N/A | 1040839.8 | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | N/A | 1053849.5 | N/A | N/A |
| pglib_opf_case4020_goc__api | veragrid | pypsa | 1040839.8 | 1053849.5 | 13009.717 | 13009.717 |
| pglib_opf_case4601_goc | matpower | veragrid | 611155.71 | 611155.71 | -1.6039703e-06 | 1.6039703e-06 |
| pglib_opf_case4601_goc | matpower | pypsa | 611155.71 | 611155.71 | 1.4821999e-06 | 1.4821999e-06 |
| pglib_opf_case4601_goc | veragrid | pypsa | 611155.71 | 611155.71 | 3.0861702e-06 | 3.0861702e-06 |
| pglib_opf_case4601_goc__api | matpower | veragrid | N/A | 665894.84 | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | N/A | 665894.84 | N/A | N/A |
| pglib_opf_case4601_goc__api | veragrid | pypsa | 665894.84 | 665894.84 | -7.7590812e-06 | 7.7590812e-06 |
| pglib_opf_case4619_goc | matpower | veragrid | 437595.68 | 437595.68 | 2.0528678e-06 | 2.0528678e-06 |
| pglib_opf_case4619_goc | matpower | pypsa | 437595.68 | 437595.68 | -2.0204694e-05 | 2.0204694e-05 |
| pglib_opf_case4619_goc | veragrid | pypsa | 437595.68 | 437595.68 | -2.2257562e-05 | 2.2257562e-05 |
| pglib_opf_case4619_goc__api | matpower | veragrid | N/A | 902005.6 | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | N/A | 902005.6 | N/A | N/A |
| pglib_opf_case4619_goc__api | veragrid | pypsa | 902005.6 | 902005.6 | -7.9245074e-06 | 7.9245074e-06 |
| pglib_opf_case4661_sdet | matpower | veragrid | 2217301.7 | 2217301.7 | -7.962808e-08 | 7.962808e-08 |
| pglib_opf_case4661_sdet | matpower | pypsa | 2217301.7 | N/A | N/A | N/A |
| pglib_opf_case4661_sdet | veragrid | pypsa | 2217301.7 | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | N/A | 2671949.6 | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | N/A | 2671949.6 | N/A | N/A |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | 2671949.6 | 2671949.6 | -7.0594251e-07 | 7.0594251e-07 |
| pglib_opf_case4837_goc | matpower | veragrid | 802554.98 | 802554.98 | -4.8462534e-06 | 4.8462534e-06 |
| pglib_opf_case4837_goc | matpower | pypsa | 802554.98 | 802554.98 | 2.253335e-06 | 2.253335e-06 |
| pglib_opf_case4837_goc | veragrid | pypsa | 802554.98 | 802554.98 | 7.0995884e-06 | 7.0995884e-06 |
| pglib_opf_case4837_goc__api | matpower | veragrid | 1165020.7 | 1163487.7 | -1533.0881 | 1533.0881 |
| pglib_opf_case4837_goc__api | matpower | pypsa | 1165020.7 | 1163487.7 | -1533.0881 | 1533.0881 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | 1163487.7 | 1163487.7 | -9.6969306e-06 | 9.6969306e-06 |
| pglib_opf_case4917_goc | matpower | veragrid | 1365760.8 | 1365760.8 | -2.9569492e-08 | 2.9569492e-08 |
| pglib_opf_case4917_goc | matpower | pypsa | 1365760.8 | 1365760.8 | -1.0291114e-07 | 1.0291114e-07 |
| pglib_opf_case4917_goc | veragrid | pypsa | 1365760.8 | 1365760.8 | -7.3341653e-08 | 7.3341653e-08 |
| pglib_opf_case4917_goc__api | matpower | veragrid | N/A | 1629323.5 | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | N/A | 1629323.5 | N/A | N/A |
| pglib_opf_case4917_goc__api | veragrid | pypsa | 1629323.5 | 1629323.5 | -1.3038516e-07 | 1.3038516e-07 |
| pglib_opf_case500_goc | matpower | veragrid | 387205.98 | 387205.98 | -5.2794348e-07 | 5.2794348e-07 |
| pglib_opf_case500_goc | matpower | pypsa | 387205.98 | 387205.98 | -5.3277472e-07 | 5.3277472e-07 |
| pglib_opf_case500_goc | veragrid | pypsa | 387205.98 | 387205.98 | -4.8312359e-09 | 4.8312359e-09 |
| pglib_opf_case500_goc__api | matpower | veragrid | 599423.84 | 599423.84 | -5.6857243e-07 | 5.6857243e-07 |
| pglib_opf_case500_goc__api | matpower | pypsa | 599423.84 | 599423.84 | -5.6938734e-07 | 5.6938734e-07 |
| pglib_opf_case500_goc__api | veragrid | pypsa | 599423.84 | 599423.84 | -8.1490725e-10 | 8.1490725e-10 |
| pglib_opf_case5658_epigrids | matpower | veragrid | 1195466.1 | 1195466.1 | 3.2922253e-07 | 3.2922253e-07 |
| pglib_opf_case5658_epigrids | matpower | pypsa | 1195466.1 | 1195466.1 | -3.981404e-08 | 3.981404e-08 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | 1195466.1 | 1195466.1 | -3.6903657e-07 | 3.6903657e-07 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | 1308932.9 | 1308932.9 | -7.8836456e-07 | 7.8836456e-07 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | 1308932.9 | 1308932.9 | -1.4388934e-07 | 1.4388934e-07 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | 1308932.9 | 1308932.9 | 6.4447522e-07 | 6.4447522e-07 |
| pglib_opf_case57_ieee | matpower | veragrid | 34772.948 | 34772.948 | -1.4646503e-08 | 1.4646503e-08 |
| pglib_opf_case57_ieee | matpower | pypsa | 34772.948 | 34772.948 | -1.4675607e-08 | 1.4675607e-08 |
| pglib_opf_case57_ieee | veragrid | pypsa | 34772.948 | 34772.948 | -2.910383e-11 | 2.910383e-11 |
| pglib_opf_case57_ieee__api | matpower | veragrid | 33896.88 | 33896.88 | -3.4575351e-08 | 3.4575351e-08 |
| pglib_opf_case57_ieee__api | matpower | pypsa | 33896.88 | 33896.88 | -3.4560799e-08 | 3.4560799e-08 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | 33896.88 | 33896.88 | 1.4551915e-11 | 1.4551915e-11 |
| pglib_opf_case588_sdet | matpower | veragrid | 310092.84 | 310092.84 | -1.1600787e-07 | 1.1600787e-07 |
| pglib_opf_case588_sdet | matpower | pypsa | 310092.84 | 310092.84 | -1.1327211e-07 | 1.1327211e-07 |
| pglib_opf_case588_sdet | veragrid | pypsa | 310092.84 | 310092.84 | 2.7357601e-09 | 2.7357601e-09 |
| pglib_opf_case588_sdet__api | matpower | veragrid | 392870.73 | 392870.73 | -1.352746e-07 | 1.352746e-07 |
| pglib_opf_case588_sdet__api | matpower | pypsa | 392870.73 | 392870.73 | -1.3277167e-07 | 1.3277167e-07 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | 392870.73 | 392870.73 | 2.5029294e-09 | 2.5029294e-09 |
| pglib_opf_case5_pjm | matpower | veragrid | 17479.897 | 17479.897 | -1.6073682e-07 | 1.6073682e-07 |
| pglib_opf_case5_pjm | matpower | pypsa | 17479.897 | 17479.897 | -1.6073682e-07 | 1.6073682e-07 |
| pglib_opf_case5_pjm | veragrid | pypsa | 17479.897 | 17479.897 | 0 | 0 |
| pglib_opf_case5_pjm__api | matpower | veragrid | 78025.187 | 78025.187 | -9.3897688e-07 | 9.3897688e-07 |
| pglib_opf_case5_pjm__api | matpower | pypsa | 78025.187 | 78025.187 | -9.3897688e-07 | 9.3897688e-07 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | 78025.187 | 78025.187 | 0 | 0 |
| pglib_opf_case60_c | matpower | veragrid | 90700 | 90700 | -1.2615055e-07 | 1.2615055e-07 |
| pglib_opf_case60_c | matpower | pypsa | 90700 | 90700 | -1.2623786e-07 | 1.2623786e-07 |
| pglib_opf_case60_c | veragrid | pypsa | 90700 | 90700 | -8.7311491e-11 | 8.7311491e-11 |
| pglib_opf_case60_c__api | matpower | veragrid | 176303.98 | 175988.53 | -315.45052 | 315.45052 |
| pglib_opf_case60_c__api | matpower | pypsa | 176303.98 | 175988.53 | -315.45052 | 315.45052 |
| pglib_opf_case60_c__api | veragrid | pypsa | 175988.53 | 175988.53 | -1.4551915e-10 | 1.4551915e-10 |
| pglib_opf_case6468_rte | matpower | veragrid | 1999729.3 | 1999729.3 | -1.9976869e-07 | 1.9976869e-07 |
| pglib_opf_case6468_rte | matpower | pypsa | 1999729.3 | 1999729.3 | -1.9441359e-07 | 1.9441359e-07 |
| pglib_opf_case6468_rte | veragrid | pypsa | 1999729.3 | 1999729.3 | 5.3551048e-09 | 5.3551048e-09 |
| pglib_opf_case6468_rte__api | matpower | veragrid | 2342953.9 | 2342953.9 | 5.5972487e-07 | 5.5972487e-07 |
| pglib_opf_case6468_rte__api | matpower | pypsa | 2342953.9 | 2342953.9 | 2.8405339e-08 | 2.8405339e-08 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | 2342953.9 | 2342953.9 | -5.3131953e-07 | 5.3131953e-07 |
| pglib_opf_case6470_rte | matpower | veragrid | 2161309.9 | 2161309.9 | -5.8440492e-07 | 5.8440492e-07 |
| pglib_opf_case6470_rte | matpower | pypsa | 2161309.9 | 2161309.9 | -1.648441e-07 | 1.648441e-07 |
| pglib_opf_case6470_rte | veragrid | pypsa | 2161309.9 | 2161309.9 | 4.1956082e-07 | 4.1956082e-07 |
| pglib_opf_case6470_rte__api | matpower | veragrid | 2606311 | 2606311 | -4.642643e-07 | 4.642643e-07 |
| pglib_opf_case6470_rte__api | matpower | pypsa | 2606311 | 2606311 | -3.5716221e-07 | 3.5716221e-07 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | 2606311 | 2606311 | 1.071021e-07 | 1.071021e-07 |
| pglib_opf_case6495_rte | matpower | veragrid | N/A | 2705180 | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | N/A | 2705180 | N/A | N/A |
| pglib_opf_case6495_rte | veragrid | pypsa | 2705180 | 2705180 | 4.0698797e-07 | 4.0698797e-07 |
| pglib_opf_case6495_rte__api | matpower | veragrid | 2944525 | 2944525 | 7.2503462e-07 | 7.2503462e-07 |
| pglib_opf_case6495_rte__api | matpower | pypsa | 2944525 | N/A | N/A | N/A |
| pglib_opf_case6495_rte__api | veragrid | pypsa | 2944525 | N/A | N/A | N/A |
| pglib_opf_case6515_rte | matpower | veragrid | 2634228.9 | 2634228.9 | -4.212372e-06 | 4.212372e-06 |
| pglib_opf_case6515_rte | matpower | pypsa | 2634228.9 | 2634228.9 | -9.9800527e-06 | 9.9800527e-06 |
| pglib_opf_case6515_rte | veragrid | pypsa | 2634228.9 | 2634228.9 | -5.7676807e-06 | 5.7676807e-06 |
| pglib_opf_case6515_rte__api | matpower | veragrid | 2960903.8 | 2960903.8 | -5.5879354e-08 | 5.5879354e-08 |
| pglib_opf_case6515_rte__api | matpower | pypsa | 2960903.8 | 2960903.8 | -1.3411045e-07 | 1.3411045e-07 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | 2960903.8 | 2960903.8 | -7.8231096e-08 | 7.8231096e-08 |
| pglib_opf_case7336_epigrids | matpower | veragrid | 1855878.1 | 1855878.1 | -2.7101487e-07 | 2.7101487e-07 |
| pglib_opf_case7336_epigrids | matpower | pypsa | 1855878.1 | 1855878.1 | 5.6205317e-07 | 5.6205317e-07 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | 1855878.1 | 1855878.1 | 8.3306804e-07 | 8.3306804e-07 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | 1988098.9 | 1988098.9 | 1.7974526e-07 | 1.7974526e-07 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | 1988098.9 | 1988098.9 | 1.8016435e-06 | 1.8016435e-06 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | 1988098.9 | 1988098.9 | 1.6218983e-06 | 1.6218983e-06 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | 175345.92 | 175345.92 | -4.718022e-07 | 4.718022e-07 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | 175345.92 | 175345.92 | -4.7165668e-07 | 4.7165668e-07 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | 175345.92 | 175345.92 | 1.4551915e-10 | 1.4551915e-10 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | 393709.05 | 393709.05 | -5.2375253e-07 | 5.2375253e-07 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | 393709.05 | 393709.05 | -5.2212272e-07 | 5.2212272e-07 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | 393709.05 | 393709.05 | 1.6298145e-09 | 1.6298145e-09 |
| pglib_opf_case793_goc | matpower | veragrid | 253173.89 | 253173.89 | -7.0460374e-08 | 7.0460374e-08 |
| pglib_opf_case793_goc | matpower | pypsa | 253173.89 | 253173.89 | -6.7666406e-08 | 6.7666406e-08 |
| pglib_opf_case793_goc | veragrid | pypsa | 253173.89 | 253173.89 | 2.7939677e-09 | 2.7939677e-09 |
| pglib_opf_case793_goc__api | matpower | veragrid | 331614.87 | 331614.87 | -1.5471596e-07 | 1.5471596e-07 |
| pglib_opf_case793_goc__api | matpower | pypsa | 331614.87 | 331614.87 | -1.5750993e-07 | 1.5750993e-07 |
| pglib_opf_case793_goc__api | veragrid | pypsa | 331614.87 | 331614.87 | -2.7939677e-09 | 2.7939677e-09 |
| pglib_opf_case8387_pegase | matpower | veragrid | 2505408.2 | 2498140.4 | -7267.7653 | 7267.7653 |
| pglib_opf_case8387_pegase | matpower | pypsa | 2505408.2 | 2499857.3 | -5550.905 | 5550.905 |
| pglib_opf_case8387_pegase | veragrid | pypsa | 2498140.4 | 2499857.3 | 1716.8603 | 1716.8603 |
| pglib_opf_case8387_pegase__api | matpower | veragrid | N/A | 4963394 | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | N/A | 4965298.6 | N/A | N/A |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | 4963394 | 4965298.6 | 1904.5576 | 1904.5576 |
| pglib_opf_case89_pegase | matpower | veragrid | 104939.29 | 104813.91 | -125.37663 | 125.37663 |
| pglib_opf_case89_pegase | matpower | pypsa | 104939.29 | 104939.29 | -1.9320578e-07 | 1.9320578e-07 |
| pglib_opf_case89_pegase | veragrid | pypsa | 104813.91 | 104939.29 | 125.37663 | 125.37663 |
| pglib_opf_case89_pegase__api | matpower | veragrid | 114763.16 | 114583.97 | -179.19021 | 179.19021 |
| pglib_opf_case89_pegase__api | matpower | pypsa | 114763.16 | 114763.16 | -5.7640136e-08 | 5.7640136e-08 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | 114583.97 | 114763.16 | 179.19021 | 179.19021 |
| pglib_opf_case9241_pegase | matpower | veragrid | 6043859.1 | 6042266.2 | -1592.9351 | 1592.9351 |
| pglib_opf_case9241_pegase | matpower | pypsa | 6043859.1 | 6043859.1 | 1.5553087e-07 | 1.5553087e-07 |
| pglib_opf_case9241_pegase | veragrid | pypsa | 6042266.2 | 6043859.1 | 1592.9351 | 1592.9351 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | 6817171.4 | 6815368.1 | -1803.3206 | 1803.3206 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | 6817171.4 | 6817171.4 | 1.7974526e-07 | 1.7974526e-07 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | 6815368.1 | 6817171.4 | 1803.3206 | 1803.3206 |
| pglib_opf_case9591_goc | matpower | veragrid | 936934.07 | 936934.07 | 0.00082138774 | 0.00082138774 |
| pglib_opf_case9591_goc | matpower | pypsa | 936934.07 | 936934.07 | -1.3217796e-06 | 1.3217796e-06 |
| pglib_opf_case9591_goc | veragrid | pypsa | 936934.07 | 936934.07 | -0.00082270952 | 0.00082270952 |
| pglib_opf_case9591_goc__api | matpower | veragrid | N/A | 1381842 | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | N/A | 1381842 | N/A | N/A |
| pglib_opf_case9591_goc__api | veragrid | pypsa | 1381842 | 1381842 | -3.7167454e-05 | 3.7167454e-05 |

## Generation allocation versus bus injections

Candidate alternative allocations require generator maximum difference > 1 MW, bus-generation maximum difference <= 0.001 MW, equal marginal costs within each affected bus (spread <= 1e-9), and generation-cost gap <= max(0.01, abs(first cost) * 1e-8). Affected generators differ by > 0.001 MW. These are diagnostic tolerances, not solver options. Loading agreement is shown separately; this classification does not excuse other constraint or angle discrepancies.

[All accepted-pair diagnostics](bus_allocation_diagnostics_1a.csv).

| Case | First | Second | Generator max (MW) | Bus max (MW) | Cost gap | Loading max (pp) |
|---|---|---|---:|---:|---:|---:|
| pglib_opf_case24_ieee_rts | matpower | pypsa | 39.333333 | 2.3306939e-09 | 1.1082011e-07 | 1.2032118e-09 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | 39.333333 | 2.3306939e-09 | 1.1076918e-07 | 1.2037589e-09 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | 288.65558 | 7.1006525e-09 | 2.051238e-07 | 8.0906659e-10 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | 288.65558 | 7.1006525e-09 | 2.051529e-07 | 8.0906659e-10 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | 377.43 | 1.0231815e-12 | 2.910383e-11 | 1.030287e-13 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | 43.401904 | 6.1385094e-08 | 1.0139775e-07 | 4.5991158e-09 |
| pglib_opf_case2742_goc__api | matpower | pypsa | 191.72299 | 3.9429722e-09 | 2.5960617e-08 | 1.3437145e-09 |
| pglib_opf_case2742_goc__api | matpower | veragrid | 191.72299 | 6.2202616e-08 | 1.5104888e-06 | 2.0570326e-08 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | 112.32401 | 3.9454818e-08 | 5.7276338e-08 | 3.104077e-09 |
| pglib_opf_case3012wp_k | matpower | pypsa | 38.472487 | 2.0364268e-08 | 2.0070001e-07 | 3.4812153e-09 |
| pglib_opf_case3012wp_k | matpower | veragrid | 38.472487 | 2.219798e-08 | 4.8428774e-07 | 3.6708521e-09 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | 268.94253 | 1.0529821e-06 | 9.8953024e-08 | 4.9838511e-07 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | 306.06737 | 1.0529821e-06 | 1.3106037e-06 | 4.9756574e-07 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | 575.0099 | 2.0890525e-08 | 1.2116507e-06 | 6.0146945e-09 |
| pglib_opf_case3120sp_k | matpower | pypsa | 79.033091 | 2.3911753e-08 | 4.8894435e-09 | 5.6040008e-09 |
| pglib_opf_case3120sp_k | matpower | veragrid | 79.033091 | 2.5765189e-08 | 8.4517524e-08 | 5.9099392e-09 |
| pglib_opf_case4020_goc | matpower | pypsa | 7.8555 | 5.7211764e-09 | 1.185108e-07 | 1.9981407e-08 |
| pglib_opf_case4020_goc | matpower | veragrid | 7.8555001 | 5.3777626e-08 | 1.6572885e-06 | 2.1852202e-08 |
| pglib_opf_case4837_goc | matpower | pypsa | 18.887534 | 5.042989e-08 | 2.253335e-06 | 1.2038782e-08 |
| pglib_opf_case4837_goc | matpower | veragrid | 18.887534 | 1.6441538e-07 | 4.8462534e-06 | 5.5963405e-08 |
| pglib_opf_case500_goc | matpower | pypsa | 5.2459649 | 1.9043415e-07 | 5.3277472e-07 | 3.9109042e-07 |
| pglib_opf_case500_goc | matpower | veragrid | 5.2459649 | 1.9029477e-07 | 5.2794348e-07 | 3.9109042e-07 |
| pglib_opf_case500_goc__api | matpower | pypsa | 719.29874 | 6.4169117e-06 | 5.6938734e-07 | 1.3266677e-06 |
| pglib_opf_case500_goc__api | matpower | veragrid | 719.29874 | 6.4170799e-06 | 5.6857243e-07 | 1.3267638e-06 |
| pglib_opf_case500_goc__api | veragrid | pypsa | 59.7115 | 2.6125235e-10 | 8.1490725e-10 | 9.6129327e-11 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | 362.57289 | 7.1449278e-07 | 5.2212272e-07 | 9.1976094e-08 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | 362.57289 | 7.1452791e-07 | 5.2375253e-07 | 9.1979508e-08 |
