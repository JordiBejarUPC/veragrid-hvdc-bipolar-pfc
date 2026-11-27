# Branch loading and angle-difference comparison

Scope: 114 base/API AC grids with fewer than 10,000 buses; SAD and AC/DC grids excluded. Saved results only; no simulations were run for this report. MATPOWER uses MIPS step control with 500 maximum iterations. Failed or non-finite results are excluded independently for each tool pair.

Loading is 100 × max(|P_from|, |P_to|) / source RATE_A. Loading differences are percentage points (pp), not relative percentages. Unrated branches are excluded from loading statistics. Branch angle is theta_from minus theta_to in degrees; comparisons use the saved angles directly, without wrapping differences modulo 360 degrees. Parallel branches retain separate canonical rows.

Each grid's statistics are the maximum, 99th percentile, 90th percentile and mean absolute difference across corresponding branches. Percentiles use linear interpolation. The overview below takes the median of each per-grid statistic, giving every grid equal weight; its final column is the largest individual difference across all grids.

## Overview

| First | Second | Quantity | Units | Grids | Median largest | Median P99 | Median P90 | Median average | Largest overall |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| matpower | pypsa | branch_angle_difference | degrees | 99 | 0.31249776 | 0.023008301 | 0.00058906337 | 0.0013826218 | 33.159044 |
| matpower | pypsa | branch_loading | percentage_points | 99 | 9.9313144e-09 | 1.4374962e-09 | 2.6934401e-10 | 1.6313694e-10 | 79.679517 |
| matpower | veragrid | branch_angle_difference | degrees | 99 | 0.75294017 | 0.29482401 | 0.051994813 | 0.022283358 | 28.040298 |
| matpower | veragrid | branch_loading | percentage_points | 99 | 3.5491045 | 1.1680647 | 0.37044781 | 0.14905495 | 97.317144 |
| veragrid | pypsa | branch_angle_difference | degrees | 111 | 1.5809143 | 0.38771786 | 0.071999873 | 0.032494416 | 33.138294 |
| veragrid | pypsa | branch_loading | percentage_points | 111 | 3.5491045 | 1.0956971 | 0.34145727 | 0.13929686 | 100 |

## Largest individual branch discrepancies

The ten largest discrepancies for each quantity and tool pair are listed below. Branch names and bus numbers use the canonical imported model. Source ratings and angle limits are included in [the outlier CSV](branch_difference_outliers_1a.csv). A difference between tools is not itself a source-limit violation.

| Case | Branch | From | To | First | Second | Quantity | First value | Second value | Absolute difference | Units |
|---|---|---:|---:|---|---|---|---:|---:|---:|---|
| pglib_opf_case1803_snem | branch_2165 | 1361 | 1356 | veragrid | pypsa | branch_loading | 5.2427198e-13 | 100 | 100 | pp |
| pglib_opf_case2312_goc__api | branch_2216 | 362 | 365 | veragrid | pypsa | branch_loading | 2.6828558 | 100 | 97.317144 | pp |
| pglib_opf_case2312_goc__api | branch_2216 | 362 | 365 | matpower | veragrid | branch_loading | 100 | 2.6828558 | 97.317144 | pp |
| pglib_opf_case2383wp_k__api | branch_423 | 351 | 198 | veragrid | pypsa | branch_loading | 3.6387098 | 100 | 96.36129 | pp |
| pglib_opf_case200_activ__api | branch_140 | 94 | 93 | veragrid | pypsa | branch_loading | 4.3478261 | 100 | 95.652174 | pp |
| pglib_opf_case200_activ__api | branch_106 | 70 | 66 | veragrid | pypsa | branch_loading | 5.9432624 | 100 | 94.056738 | pp |
| pglib_opf_case200_activ__api | branch_109 | 73 | 66 | veragrid | pypsa | branch_loading | 6.4461538 | 100 | 93.553846 | pp |
| pglib_opf_case60_c | branch_65 | 26 | 46 | veragrid | pypsa | branch_loading | 90 | 1 | 89 | pp |
| pglib_opf_case60_c | branch_57 | 2 | 38 | veragrid | pypsa | branch_loading | 1.25 | 90 | 88.75 | pp |
| pglib_opf_case200_activ__api | branch_185 | 125 | 123 | veragrid | pypsa | branch_loading | 100 | 11.476471 | 88.523529 | pp |
| pglib_opf_case4619_goc__api | branch_212 | 95 | 1756 | veragrid | pypsa | branch_loading | 100 | 13.367819 | 86.632181 | pp |
| pglib_opf_case1803_snem | branch_1083 | 1424 | 1435 | matpower | pypsa | branch_loading | 20.320483 | 100 | 79.679517 | pp |
| pglib_opf_case1803_snem | branch_1082 | 1424 | 1431 | matpower | pypsa | branch_loading | 20.25596 | 99.935477 | 79.679517 | pp |
| pglib_opf_case2383wp_k__api | branch_423 | 351 | 198 | matpower | veragrid | branch_loading | 80.520789 | 3.6387098 | 76.882079 | pp |
| pglib_opf_case2383wp_k__api | branch_2489 | 1995 | 1921 | matpower | pypsa | branch_loading | 6.6157947 | 82.219686 | 75.603891 | pp |
| pglib_opf_case60_c | branch_2 | 2 | 24 | matpower | veragrid | branch_loading | 25.634071 | 95.852781 | 70.21871 | pp |
| pglib_opf_case60_c | branch_3 | 2 | 24 | matpower | veragrid | branch_loading | 25.634071 | 95.852781 | 70.21871 | pp |
| pglib_opf_case60_c | branch_65 | 26 | 46 | matpower | pypsa | branch_loading | 70.984695 | 1 | 69.984695 | pp |
| pglib_opf_case3375wp_k__api | branch_273 | 236 | 244 | matpower | veragrid | branch_loading | 0.99371878 | 70 | 69.006281 | pp |
| pglib_opf_case3375wp_k__api | branch_273 | 236 | 244 | matpower | pypsa | branch_loading | 0.99371878 | 70 | 69.006281 | pp |
| pglib_opf_case2383wp_k__api | branch_651 | 347 | 336 | matpower | pypsa | branch_loading | 95.124388 | 27.498246 | 67.626142 | pp |
| pglib_opf_case2383wp_k__api | branch_763 | 515 | 464 | matpower | pypsa | branch_loading | 34.450786 | 100 | 65.549214 | pp |
| pglib_opf_case2383wp_k__api | branch_136 | 181 | 55 | matpower | pypsa | branch_loading | 87.476087 | 22.081218 | 65.394869 | pp |
| pglib_opf_case8387_pegase | branch_9555 | 145 | 1986 | matpower | veragrid | branch_loading | 35.924217 | 100 | 64.075783 | pp |
| pglib_opf_case8387_pegase | branch_9553 | 1986 | 6684 | matpower | veragrid | branch_loading | 3.0183848 | 65.913315 | 62.894931 | pp |
| pglib_opf_case2383wp_k__api | branch_1465 | 994 | 1289 | matpower | veragrid | branch_loading | 21.45867 | 83.358506 | 61.899836 | pp |
| pglib_opf_case60_c | branch_66 | 23 | 47 | matpower | veragrid | branch_loading | 61.892848 | 1.25 | 60.642848 | pp |
| pglib_opf_case4837_goc__api | branch_2528 | 2410 | 4463 | matpower | pypsa | branch_loading | 0.64672565 | 59.837058 | 59.190332 | pp |
| pglib_opf_case4837_goc__api | branch_2528 | 2410 | 4463 | matpower | veragrid | branch_loading | 0.64672565 | 59.823034 | 59.176308 | pp |
| pglib_opf_case2383wp_k__api | branch_2685 | 2282 | 2166 | matpower | pypsa | branch_loading | 32.818127 | 90.823687 | 58.00556 | pp |
| pglib_opf_case8387_pegase | branch_13802 | 679 | 3936 | matpower | pypsa | branch_angle_difference | -28.920599 | 4.2384454 | 33.159044 | degrees |
| pglib_opf_case8387_pegase | branch_13802 | 679 | 3936 | veragrid | pypsa | branch_angle_difference | -28.899848 | 4.2384454 | 33.138294 | degrees |
| pglib_opf_case8387_pegase__api | branch_13802 | 679 | 3936 | veragrid | pypsa | branch_angle_difference | -24.702764 | 8.4249213 | 33.127686 | degrees |
| pglib_opf_case2742_goc__api | branch_3150 | 58 | 1984 | veragrid | pypsa | branch_angle_difference | 28.866301 | 0.0385216 | 28.82778 | degrees |
| pglib_opf_case2742_goc__api | branch_3151 | 58 | 1984 | veragrid | pypsa | branch_angle_difference | 28.866301 | 0.0385216 | 28.82778 | degrees |
| pglib_opf_case2742_goc__api | branch_3149 | 58 | 1984 | veragrid | pypsa | branch_angle_difference | 28.866301 | 0.0385216 | 28.82778 | degrees |
| pglib_opf_case2742_goc | branch_3150 | 58 | 1984 | veragrid | pypsa | branch_angle_difference | 29.191251 | 0.36642845 | 28.824822 | degrees |
| pglib_opf_case2742_goc | branch_3149 | 58 | 1984 | veragrid | pypsa | branch_angle_difference | 29.191251 | 0.36642845 | 28.824822 | degrees |
| pglib_opf_case2742_goc | branch_3151 | 58 | 1984 | veragrid | pypsa | branch_angle_difference | 29.191251 | 0.36642845 | 28.824822 | degrees |
| pglib_opf_case2742_goc__api | branch_3149 | 58 | 1984 | matpower | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3150 | 58 | 1984 | matpower | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc__api | branch_3151 | 58 | 1984 | matpower | pypsa | branch_angle_difference | 28.858735 | 0.0385216 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3150 | 58 | 1984 | matpower | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3151 | 58 | 1984 | matpower | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case2742_goc | branch_3149 | 58 | 1984 | matpower | pypsa | branch_angle_difference | 29.186642 | 0.36642845 | 28.820214 | degrees |
| pglib_opf_case8387_pegase | branch_14212 | 5545 | 2069 | matpower | veragrid | branch_angle_difference | -30 | -58.040298 | 28.040298 | degrees |
| pglib_opf_case4837_goc__api | branch_4392 | 4383 | 3066 | matpower | pypsa | branch_angle_difference | -30 | -52.386545 | 22.386545 | degrees |
| pglib_opf_case4837_goc__api | branch_4392 | 4383 | 3066 | matpower | veragrid | branch_angle_difference | -30 | -52.326491 | 22.326491 | degrees |
| pglib_opf_case6468_rte__api | branch_8759 | 6028 | 6225 | veragrid | pypsa | branch_angle_difference | -21.382584 | 0.67498369 | 22.057567 | degrees |
| pglib_opf_case6468_rte | branch_8759 | 6028 | 6225 | veragrid | pypsa | branch_angle_difference | -21.209828 | 0.83687158 | 22.0467 | degrees |
| pglib_opf_case6468_rte__api | branch_8759 | 6028 | 6225 | matpower | pypsa | branch_angle_difference | -21.36585 | 0.67498369 | 22.040834 | degrees |
| pglib_opf_case6468_rte | branch_8759 | 6028 | 6225 | matpower | pypsa | branch_angle_difference | -21.203962 | 0.83687158 | 22.040834 | degrees |
| pglib_opf_case8387_pegase | branch_14213 | 902 | 2069 | matpower | veragrid | branch_angle_difference | -3.2191419 | -22.05765 | 18.838508 | degrees |
| pglib_opf_case8387_pegase | branch_10379 | 7160 | 2069 | matpower | veragrid | branch_angle_difference | -7.4712632 | -24.249166 | 16.777903 | degrees |
| pglib_opf_case8387_pegase | branch_10380 | 1373 | 2069 | matpower | veragrid | branch_angle_difference | -7.4716721 | -24.243112 | 16.77144 | degrees |
| pglib_opf_case2312_goc__api | branch_2216 | 362 | 365 | matpower | veragrid | branch_angle_difference | -13.916853 | -0.36967237 | 13.54718 | degrees |
| pglib_opf_case8387_pegase | branch_10566 | 7952 | 3581 | matpower | veragrid | branch_angle_difference | 4.9959583 | 17.987706 | 12.991747 | degrees |
| pglib_opf_case8387_pegase | branch_14274 | 2678 | 2331 | matpower | veragrid | branch_angle_difference | -24.007102 | -36.682478 | 12.675376 | degrees |
| pglib_opf_case4837_goc__api | branch_4444 | 4443 | 4517 | matpower | veragrid | branch_angle_difference | 12.598447 | 0.01653117 | 12.581916 | degrees |
| pglib_opf_case8387_pegase | branch_10383 | 693 | 2069 | matpower | veragrid | branch_angle_difference | -2.0576176 | -12.788604 | 10.730987 | degrees |

## Source-limit audit

Only accepted finite optimal results are audited. Angle violations use source ANGMIN/ANGMAX; overloads use source RATE_A. Numerical flag thresholds are 0.0001 degrees and 0.0001 percentage points.

| Tool | Accepted grids | Grids with overload | Grids with angle violations | Largest angle violation (degrees) |
|---|---:|---:|---:|---:|
| matpower | 99 | 0 | 0 | 0 |
| pypsa | 111 | 0 | 5 | 22.386545 |
| veragrid | 114 | 0 | 6 | 28.040298 |

Interpretation: the model adapters do not impose source branch angle limits equivalently across the tools. Transformer/phase-shift modeling, result mapping, and alternative optimal dispatches also require investigation before attributing an outlier to a solver. VeraGrid permits penalized thermal violations. Agreement in loading does not imply agreement in reported angle differences. This report identifies discrepancies; it does not establish their causes.

## Per-grid statistics

All three tool pairs are included, even when the third tool failed. Blank statistics mean no accepted comparison. Counts show compared branches / total branches; excluded unrated branches reduce loading coverage.

[Download all branch statistics](branch_difference_statistics_1a.csv). Detailed aligned values are in each grid's branches_comparison_1a.csv.

| Case | First | Second | Quantity | Units | Compared/total | Largest | P99 | P90 | Average |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| pglib_opf_case118_ieee | matpower | veragrid | branch_angle_difference | degrees | 186/186 | 0.39600004 | 0.2968259 | 0.11118661 | 0.036829617 |
| pglib_opf_case118_ieee | matpower | veragrid | branch_loading | percentage_points | 186/186 | 2.0018016 | 1.8143933 | 0.82702547 | 0.29322198 |
| pglib_opf_case118_ieee | matpower | pypsa | branch_angle_difference | degrees | 186/186 | 3.4396486e-10 | 3.4393466e-10 | 1.4324897e-10 | 5.415146e-11 |
| pglib_opf_case118_ieee | matpower | pypsa | branch_loading | percentage_points | 186/186 | 4.7193613e-09 | 2.4810427e-09 | 1.20653e-09 | 5.1126986e-10 |
| pglib_opf_case118_ieee | veragrid | pypsa | branch_angle_difference | degrees | 186/186 | 0.39600004 | 0.2968259 | 0.11118661 | 0.036829617 |
| pglib_opf_case118_ieee | veragrid | pypsa | branch_loading | percentage_points | 186/186 | 2.0018016 | 1.8143933 | 0.82702547 | 0.29322198 |
| pglib_opf_case118_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 186/186 | 0.62529693 | 0.58014263 | 0.27854106 | 0.06800049 |
| pglib_opf_case118_ieee__api | matpower | veragrid | branch_loading | percentage_points | 186/186 | 9.4823643 | 3.6202004 | 1.5973574 | 0.53730285 |
| pglib_opf_case118_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 186/186 | 6.2174266e-11 | 4.6023985e-11 | 1.7322588e-11 | 6.3068614e-12 |
| pglib_opf_case118_ieee__api | matpower | pypsa | branch_loading | percentage_points | 186/186 | 5.2438054e-10 | 4.5702637e-10 | 1.5609114e-10 | 6.2776738e-11 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 186/186 | 0.62529693 | 0.58014263 | 0.27854106 | 0.06800049 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 186/186 | 9.4823643 | 3.6202004 | 1.5973574 | 0.53730285 |
| pglib_opf_case1354_pegase | matpower | veragrid | branch_angle_difference | degrees | 1991/1991 | 1.0112995 | 0.38507612 | 0.095967814 | 0.032383616 |
| pglib_opf_case1354_pegase | matpower | veragrid | branch_loading | percentage_points | 1991/1991 | 6.1221516 | 1.6750023 | 0.51726586 | 0.18373507 |
| pglib_opf_case1354_pegase | matpower | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906332 | 0.00055799217 |
| pglib_opf_case1354_pegase | matpower | pypsa | branch_loading | percentage_points | 1991/1991 | 2.965062e-09 | 3.5769645e-10 | 5.6079585e-11 | 3.1621031e-11 |
| pglib_opf_case1354_pegase | veragrid | pypsa | branch_angle_difference | degrees | 1991/1991 | 1.0110467 | 0.38771786 | 0.095606915 | 0.032494416 |
| pglib_opf_case1354_pegase | veragrid | pypsa | branch_loading | percentage_points | 1991/1991 | 6.1221516 | 1.6750023 | 0.51726586 | 0.18373507 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 1991/1991 | 0.71892028 | 0.40338766 | 0.091839287 | 0.031376253 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | branch_loading | percentage_points | 1991/1991 | 6.1859994 | 1.6865081 | 0.57323343 | 0.19821213 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906337 | 0.00055799217 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | branch_loading | percentage_points | 1991/1991 | 8.978753e-08 | 2.8421631e-09 | 3.1532466e-10 | 2.5002521e-10 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.71620876 | 0.40337884 | 0.091801892 | 0.03150721 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 1991/1991 | 6.1859994 | 1.6865081 | 0.57323343 | 0.19821213 |
| pglib_opf_case14_ieee | matpower | veragrid | branch_angle_difference | degrees | 20/20 | 0.31964856 | 0.29482401 | 0.15345581 | 0.049486341 |
| pglib_opf_case14_ieee | matpower | veragrid | branch_loading | percentage_points | 20/20 | 0.60559996 | 0.57495117 | 0.37823261 | 0.16746193 |
| pglib_opf_case14_ieee | matpower | pypsa | branch_angle_difference | degrees | 20/20 | 1.6606272e-11 | 1.5748833e-11 | 5.2704952e-12 | 2.1515553e-12 |
| pglib_opf_case14_ieee | matpower | pypsa | branch_loading | percentage_points | 20/20 | 1.0377477e-10 | 9.8108686e-11 | 3.2706282e-11 | 1.3378587e-11 |
| pglib_opf_case14_ieee | veragrid | pypsa | branch_angle_difference | degrees | 20/20 | 0.31964856 | 0.29482401 | 0.15345581 | 0.049486341 |
| pglib_opf_case14_ieee | veragrid | pypsa | branch_loading | percentage_points | 20/20 | 0.60559996 | 0.57495117 | 0.37823261 | 0.16746193 |
| pglib_opf_case14_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 20/20 | 0.61863663 | 0.57143189 | 0.30160188 | 0.095722065 |
| pglib_opf_case14_ieee__api | matpower | veragrid | branch_loading | percentage_points | 20/20 | 1.1515694 | 1.0956971 | 0.72048953 | 0.31771738 |
| pglib_opf_case14_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 20/20 | 2.8919089e-11 | 2.742528e-11 | 9.1840313e-12 | 3.7487684e-12 |
| pglib_opf_case14_ieee__api | matpower | pypsa | branch_loading | percentage_points | 20/20 | 1.8071233e-10 | 1.7083146e-10 | 5.698908e-11 | 2.3305247e-11 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 20/20 | 0.61863663 | 0.57143189 | 0.30160188 | 0.095722065 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 20/20 | 1.1515694 | 1.0956971 | 0.72048953 | 0.31771738 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | branch_angle_difference | degrees | 284/284 | 2.5621668 | 0.96008674 | 0.30949647 | 0.12248413 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | branch_loading | percentage_points | 284/284 | 38.865439 | 10.21239 | 2.603685 | 1.1530705 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | branch_angle_difference | degrees | 284/284 | 6.3784089e-10 | 2.3657173e-10 | 8.4255165e-11 | 3.0336629e-11 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | branch_loading | percentage_points | 284/284 | 1.0264699e-08 | 2.7368324e-09 | 6.8148598e-10 | 3.1933049e-10 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | branch_angle_difference | degrees | 284/284 | 2.5621668 | 0.96008674 | 0.30949647 | 0.12248413 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | branch_loading | percentage_points | 284/284 | 38.865439 | 10.21239 | 2.603685 | 1.1530705 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | branch_angle_difference | degrees | 284/284 | 0.47162943 | 0.31634789 | 0.17297147 | 0.060821963 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | branch_loading | percentage_points | 284/284 | 7.3052627 | 4.3210425 | 1.1872484 | 0.58350078 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | branch_angle_difference | degrees | 284/284 | 5.1184834e-11 | 2.4671475e-11 | 8.9301899e-12 | 3.7367764e-12 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | branch_loading | percentage_points | 284/284 | 7.3573858e-10 | 3.5048065e-10 | 1.0774117e-10 | 4.6519765e-11 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | branch_angle_difference | degrees | 284/284 | 0.47162943 | 0.31634789 | 0.17297147 | 0.060821963 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | branch_loading | percentage_points | 284/284 | 7.3052627 | 4.3210425 | 1.1872484 | 0.58350078 |
| pglib_opf_case179_goc | matpower | veragrid | branch_angle_difference | degrees | 263/263 | 0.75294017 | 0.48719884 | 0.087548538 | 0.030837379 |
| pglib_opf_case179_goc | matpower | veragrid | branch_loading | percentage_points | 263/263 | 1.2225796 | 0.7332382 | 0.13226806 | 0.050762131 |
| pglib_opf_case179_goc | matpower | pypsa | branch_angle_difference | degrees | 263/263 | 1.607102e-09 | 5.8553486e-10 | 2.2413147e-10 | 8.1804804e-11 |
| pglib_opf_case179_goc | matpower | pypsa | branch_loading | percentage_points | 263/263 | 8.7353129e-09 | 3.2007898e-09 | 1.224862e-09 | 4.539624e-10 |
| pglib_opf_case179_goc | veragrid | pypsa | branch_angle_difference | degrees | 263/263 | 0.75294017 | 0.48719884 | 0.087548538 | 0.030837379 |
| pglib_opf_case179_goc | veragrid | pypsa | branch_loading | percentage_points | 263/263 | 1.2225796 | 0.7332382 | 0.13226806 | 0.050762131 |
| pglib_opf_case179_goc__api | matpower | veragrid | branch_angle_difference | degrees | 263/263 | 1.6312178 | 1.2764416 | 0.095436929 | 0.068502626 |
| pglib_opf_case179_goc__api | matpower | veragrid | branch_loading | percentage_points | 263/263 | 0.47754859 | 0.30600043 | 0.10576226 | 0.030849782 |
| pglib_opf_case179_goc__api | matpower | pypsa | branch_angle_difference | degrees | 263/263 | 1.2453704e-08 | 1.910703e-09 | 1.0981834e-10 | 1.1282613e-10 |
| pglib_opf_case179_goc__api | matpower | pypsa | branch_loading | percentage_points | 263/263 | 6.7800826e-08 | 9.9077337e-09 | 6.3217573e-10 | 6.920225e-10 |
| pglib_opf_case179_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 263/263 | 1.6312178 | 1.2764416 | 0.095436929 | 0.068502626 |
| pglib_opf_case179_goc__api | veragrid | pypsa | branch_loading | percentage_points | 263/263 | 0.47754859 | 0.30600043 | 0.10576226 | 0.030849781 |
| pglib_opf_case1803_snem | matpower | veragrid | branch_angle_difference | degrees | 2795/2795 | 10.564133 | 4.4021737 | 0.20033782 | 0.17982978 |
| pglib_opf_case1803_snem | matpower | veragrid | branch_loading | percentage_points | 2795/2795 | 55.345246 | 27.398063 | 1.2114574 | 1.2625293 |
| pglib_opf_case1803_snem | matpower | pypsa | branch_angle_difference | degrees | 2795/2795 | 9.064964 | 4.0486618 | 0.017302854 | 0.13395686 |
| pglib_opf_case1803_snem | matpower | pypsa | branch_loading | percentage_points | 2795/2795 | 79.679517 | 25.439051 | 0.6126952 | 1.0212861 |
| pglib_opf_case1803_snem | veragrid | pypsa | branch_angle_difference | degrees | 2795/2795 | 18.357824 | 6.194283 | 0.14317798 | 0.20890906 |
| pglib_opf_case1803_snem | veragrid | pypsa | branch_loading | percentage_points | 2795/2795 | 100 | 35.938813 | 0.65802814 | 1.2791285 |
| pglib_opf_case1803_snem__api | matpower | veragrid | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | veragrid | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1888_rte | matpower | veragrid | branch_angle_difference | degrees | 2531/2531 | 1.0905537 | 0.59997742 | 0.025841179 | 0.026285529 |
| pglib_opf_case1888_rte | matpower | veragrid | branch_loading | percentage_points | 2531/2531 | 0.49053181 | 0.12470227 | 0.017599435 | 0.0075662403 |
| pglib_opf_case1888_rte | matpower | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte | matpower | pypsa | branch_loading | percentage_points | 2531/2531 | 1.8193212e-08 | 1.8559243e-09 | 3.2810732e-10 | 1.6037834e-10 |
| pglib_opf_case1888_rte | veragrid | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.62275834 | 0.094043386 | 0.047866739 |
| pglib_opf_case1888_rte | veragrid | pypsa | branch_loading | percentage_points | 2531/2531 | 0.49053181 | 0.12470227 | 0.017599435 | 0.0075662402 |
| pglib_opf_case1888_rte__api | matpower | veragrid | branch_angle_difference | degrees | 2531/2531 | 2.1153217 | 0.93160293 | 0.024855425 | 0.040680992 |
| pglib_opf_case1888_rte__api | matpower | veragrid | branch_loading | percentage_points | 2531/2531 | 0.49053181 | 0.13979138 | 0.022508882 | 0.0088098629 |
| pglib_opf_case1888_rte__api | matpower | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte__api | matpower | pypsa | branch_loading | percentage_points | 2531/2531 | 8.9368999e-08 | 3.4474032e-09 | 2.8595437e-10 | 2.4597014e-10 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 1.1324048 | 0.093699288 | 0.062190759 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | branch_loading | percentage_points | 2531/2531 | 0.49053181 | 0.13979138 | 0.022508882 | 0.0088098628 |
| pglib_opf_case1951_rte | matpower | veragrid | branch_angle_difference | degrees | 2596/2596 | 1.0754106 | 0.64215017 | 0.084401967 | 0.039193157 |
| pglib_opf_case1951_rte | matpower | veragrid | branch_loading | percentage_points | 2596/2596 | 0.68763113 | 0.19790657 | 0.0243419 | 0.011435254 |
| pglib_opf_case1951_rte | matpower | pypsa | branch_angle_difference | degrees | 2596/2596 | 9.95 | 0.33247641 | 0.019402237 | 0.022911238 |
| pglib_opf_case1951_rte | matpower | pypsa | branch_loading | percentage_points | 2596/2596 | 1.2660522e-09 | 2.166511e-10 | 3.9380055e-11 | 1.752416e-11 |
| pglib_opf_case1951_rte | veragrid | pypsa | branch_angle_difference | degrees | 2596/2596 | 9.95 | 0.67822496 | 0.14324433 | 0.061603735 |
| pglib_opf_case1951_rte | veragrid | pypsa | branch_loading | percentage_points | 2596/2596 | 0.68763113 | 0.19790657 | 0.0243419 | 0.011435254 |
| pglib_opf_case1951_rte__api | matpower | veragrid | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | veragrid | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case197_snem | matpower | veragrid | branch_angle_difference | degrees | 286/286 | 5.9012131 | 5.3150539 | 2.2859749 | 0.56039107 |
| pglib_opf_case197_snem | matpower | veragrid | branch_loading | percentage_points | 286/286 | 32.424572 | 29.10471 | 14.100766 | 3.8763393 |
| pglib_opf_case197_snem | matpower | pypsa | branch_angle_difference | degrees | 286/286 | 8.0038679 | 5.7030654 | 2.830367 | 0.73788671 |
| pglib_opf_case197_snem | matpower | pypsa | branch_loading | percentage_points | 286/286 | 38.981699 | 36.949869 | 19.265101 | 5.3321232 |
| pglib_opf_case197_snem | veragrid | pypsa | branch_angle_difference | degrees | 286/286 | 9.5344325 | 9.1780943 | 2.2384926 | 0.77942374 |
| pglib_opf_case197_snem | veragrid | pypsa | branch_loading | percentage_points | 286/286 | 52.631579 | 47.469846 | 23.9577 | 5.530751 |
| pglib_opf_case197_snem__api | matpower | veragrid | branch_angle_difference | degrees | 286/286 | 10.014697 | 1.8187279 | 0.22640598 | 0.14206797 |
| pglib_opf_case197_snem__api | matpower | veragrid | branch_loading | percentage_points | 286/286 | 54.864147 | 17.626925 | 0.96146496 | 0.86940083 |
| pglib_opf_case197_snem__api | matpower | pypsa | branch_angle_difference | degrees | 286/286 | 3.938727 | 0.74685783 | 0.02403725 | 0.039691474 |
| pglib_opf_case197_snem__api | matpower | pypsa | branch_loading | percentage_points | 286/286 | 21.939086 | 7.1356529 | 0.34259846 | 0.3582715 |
| pglib_opf_case197_snem__api | veragrid | pypsa | branch_angle_difference | degrees | 286/286 | 13.953424 | 2.5655857 | 0.22663617 | 0.18175003 |
| pglib_opf_case197_snem__api | veragrid | pypsa | branch_loading | percentage_points | 286/286 | 76.803233 | 24.762578 | 1.1394799 | 1.1539234 |
| pglib_opf_case2000_goc | matpower | veragrid | branch_angle_difference | degrees | 3633/3633 | 0.66339085 | 0.13804615 | 0.040024961 | 0.014161316 |
| pglib_opf_case2000_goc | matpower | veragrid | branch_loading | percentage_points | 3633/3633 | 2.098218 | 0.90881429 | 0.41868324 | 0.16162363 |
| pglib_opf_case2000_goc | matpower | pypsa | branch_angle_difference | degrees | 3633/3633 | 9.0985663e-10 | 4.020775e-11 | 1.0374901e-11 | 5.0947093e-12 |
| pglib_opf_case2000_goc | matpower | pypsa | branch_loading | percentage_points | 3633/3633 | 9.3146717e-09 | 8.9755758e-10 | 2.626372e-10 | 1.1424028e-10 |
| pglib_opf_case2000_goc | veragrid | pypsa | branch_angle_difference | degrees | 3633/3633 | 0.66339085 | 0.13804615 | 0.040024961 | 0.014161316 |
| pglib_opf_case2000_goc | veragrid | pypsa | branch_loading | percentage_points | 3633/3633 | 2.098218 | 0.90881429 | 0.41868324 | 0.16162363 |
| pglib_opf_case2000_goc__api | matpower | veragrid | branch_angle_difference | degrees | 3633/3633 | 1.8847106 | 0.18817642 | 0.057079872 | 0.021896024 |
| pglib_opf_case2000_goc__api | matpower | veragrid | branch_loading | percentage_points | 3633/3633 | 35.142911 | 1.4530931 | 0.68858895 | 0.2839002 |
| pglib_opf_case2000_goc__api | matpower | pypsa | branch_angle_difference | degrees | 3633/3633 | 1.7567578 | 1.5268547e-10 | 2.048503e-11 | 0.001295188 |
| pglib_opf_case2000_goc__api | matpower | pypsa | branch_loading | percentage_points | 3633/3633 | 30.004504 | 4.4289095e-09 | 4.147779e-10 | 0.022839902 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 3633/3633 | 3.6414684 | 0.18817642 | 0.057079872 | 0.023191212 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | branch_loading | percentage_points | 3633/3633 | 65.147415 | 1.4530931 | 0.68858895 | 0.30674011 |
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
| pglib_opf_case2312_goc | matpower | veragrid | branch_angle_difference | degrees | 3013/3013 | 0.87127291 | 0.11074486 | 0.019565843 | 0.0081350942 |
| pglib_opf_case2312_goc | matpower | veragrid | branch_loading | percentage_points | 3013/3013 | 10.781682 | 1.9682606 | 0.37044781 | 0.15820978 |
| pglib_opf_case2312_goc | matpower | pypsa | branch_angle_difference | degrees | 3013/3013 | 4.5073367e-10 | 1.0244442e-10 | 1.1257306e-11 | 5.7353672e-12 |
| pglib_opf_case2312_goc | matpower | pypsa | branch_loading | percentage_points | 3013/3013 | 8.257885e-09 | 2.1755e-09 | 3.8941437e-10 | 1.6313694e-10 |
| pglib_opf_case2312_goc | veragrid | pypsa | branch_angle_difference | degrees | 3013/3013 | 0.87127291 | 0.11074486 | 0.019565843 | 0.0081350942 |
| pglib_opf_case2312_goc | veragrid | pypsa | branch_loading | percentage_points | 3013/3013 | 10.781682 | 1.9682606 | 0.37044781 | 0.15820978 |
| pglib_opf_case2312_goc__api | matpower | veragrid | branch_angle_difference | degrees | 3013/3013 | 13.54718 | 0.36445966 | 0.061969077 | 0.030077613 |
| pglib_opf_case2312_goc__api | matpower | veragrid | branch_loading | percentage_points | 3013/3013 | 97.317144 | 6.2225547 | 1.7102885 | 0.61859492 |
| pglib_opf_case2312_goc__api | matpower | pypsa | branch_angle_difference | degrees | 3013/3013 | 4.1498671e-10 | 2.532607e-11 | 4.114252e-12 | 2.1230866e-12 |
| pglib_opf_case2312_goc__api | matpower | pypsa | branch_loading | percentage_points | 3013/3013 | 5.2371618e-09 | 7.245724e-10 | 1.4923813e-10 | 6.4112574e-11 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 3013/3013 | 13.54718 | 0.36445966 | 0.061969077 | 0.030077613 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | branch_loading | percentage_points | 3013/3013 | 97.317144 | 6.2225547 | 1.7102885 | 0.61859492 |
| pglib_opf_case2383wp_k | matpower | veragrid | branch_angle_difference | degrees | 2896/2896 | 2.3103629 | 0.34124085 | 0.063027428 | 0.025986929 |
| pglib_opf_case2383wp_k | matpower | veragrid | branch_loading | percentage_points | 2896/2896 | 21.035081 | 4.0876963 | 1.0640161 | 0.4225507 |
| pglib_opf_case2383wp_k | matpower | pypsa | branch_angle_difference | degrees | 2896/2896 | 2.2243983 | 0.32547192 | 0.041884149 | 0.021567205 |
| pglib_opf_case2383wp_k | matpower | pypsa | branch_loading | percentage_points | 2896/2896 | 9.9313144e-09 | 4.3081485e-10 | 9.7635233e-11 | 4.4393989e-11 |
| pglib_opf_case2383wp_k | veragrid | pypsa | branch_angle_difference | degrees | 2896/2896 | 2.3149106 | 0.51331886 | 0.10297585 | 0.039592529 |
| pglib_opf_case2383wp_k | veragrid | pypsa | branch_loading | percentage_points | 2896/2896 | 21.035082 | 4.0876963 | 1.0640161 | 0.4225507 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 2896/2896 | 7.0640317 | 2.1970601 | 0.55459599 | 0.2083962 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | branch_loading | percentage_points | 2896/2896 | 76.882079 | 38.010501 | 13.070563 | 5.1128219 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 2896/2896 | 12.331191 | 2.4207645 | 0.67986691 | 0.25008777 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | branch_loading | percentage_points | 2896/2896 | 75.603891 | 42.854263 | 14.988733 | 5.7000339 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 2896/2896 | 13.687538 | 3.9803903 | 0.92406618 | 0.33568601 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 2896/2896 | 96.36129 | 52.065351 | 19.139034 | 6.6249752 |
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
| pglib_opf_case24_ieee_rts | matpower | veragrid | branch_angle_difference | degrees | 38/38 | 0.26709023 | 0.23665148 | 0.162294 | 0.031207502 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | branch_loading | percentage_points | 38/38 | 0.28948367 | 0.25624209 | 0.13853318 | 0.060128244 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | branch_angle_difference | degrees | 38/38 | 1.0141488e-10 | 1.0008871e-10 | 2.8224445e-11 | 1.5752578e-11 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | branch_loading | percentage_points | 38/38 | 1.2032118e-09 | 9.8459395e-10 | 1.9045121e-10 | 1.1804212e-10 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | branch_angle_difference | degrees | 38/38 | 0.26709023 | 0.23665148 | 0.162294 | 0.031207502 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | branch_loading | percentage_points | 38/38 | 0.28948367 | 0.25624209 | 0.13853318 | 0.060128244 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | branch_angle_difference | degrees | 38/38 | 0.38912974 | 0.38771344 | 0.31183761 | 0.054437659 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | branch_loading | percentage_points | 38/38 | 0.2293787 | 0.20844514 | 0.16398028 | 0.079121098 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | branch_angle_difference | degrees | 38/38 | 9.2107655e-11 | 8.517989e-11 | 5.4917848e-11 | 2.0584829e-11 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | branch_loading | percentage_points | 38/38 | 8.0906659e-10 | 7.9164153e-10 | 4.0389523e-10 | 1.6699792e-10 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | branch_angle_difference | degrees | 38/38 | 0.38912974 | 0.38771344 | 0.31183761 | 0.054437659 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | branch_loading | percentage_points | 38/38 | 0.2293787 | 0.20844514 | 0.16398028 | 0.079121098 |
| pglib_opf_case2736sp_k | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.67984141 | 0.18923878 | 0.017200688 | 0.0095821551 |
| pglib_opf_case2736sp_k | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 7.121439 | 1.6479994 | 0.3965946 | 0.16139477 |
| pglib_opf_case2736sp_k | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0073264 | 0.16369511 | 0.014779217 | 0.010649797 |
| pglib_opf_case2736sp_k | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 21.175569 | 0.86687636 | 0.0060176998 | 0.048378086 |
| pglib_opf_case2736sp_k | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.886469 | 0.3085858 | 0.029374831 | 0.017342848 |
| pglib_opf_case2736sp_k | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 24.929072 | 1.8125901 | 0.43935255 | 0.20514842 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.67572077 | 0.16319232 | 0.022356765 | 0.010901015 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 14.181523 | 2.0283968 | 0.57621515 | 0.23404074 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0074615 | 0.14215742 | 0.012051895 | 0.0081074736 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 2.7126662 | 1.3791109e-09 | 1.258968e-10 | 0.00082981552 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9048218 | 0.26530992 | 0.033146231 | 0.016322706 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 14.181522 | 2.0283968 | 0.57621515 | 0.23487055 |
| pglib_opf_case2737sop_k | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.18902453 | 0.06270607 | 0.0086899671 | 0.0040419504 |
| pglib_opf_case2737sop_k | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 2.2392929 | 0.52058552 | 0.21999477 | 0.079357161 |
| pglib_opf_case2737sop_k | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743058 | 0.14127357 | 0.011873123 | 0.0079531563 |
| pglib_opf_case2737sop_k | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 2.0286994e-08 | 3.3522858e-09 | 1.9557262e-10 | 1.5810729e-10 |
| pglib_opf_case2737sop_k | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9690678 | 0.15388236 | 0.018682723 | 0.010430802 |
| pglib_opf_case2737sop_k | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 2.2392929 | 0.52058552 | 0.21999477 | 0.079357161 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.32763006 | 0.10314965 | 0.011872733 | 0.0061175902 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 2.8264425 | 0.89074104 | 0.31380171 | 0.11772348 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743058 | 0.14127357 | 0.011873123 | 0.0079531563 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 4.5993716e-09 | 2.3466214e-10 | 2.7868907e-11 | 2.7167556e-11 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0508228 | 0.2449647 | 0.020456261 | 0.012499501 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 2.8264425 | 0.89074104 | 0.31380171 | 0.11772348 |
| pglib_opf_case2742_goc | matpower | veragrid | branch_angle_difference | degrees | 4673/4673 | 0.22611708 | 0.076602467 | 0.027027688 | 0.010863077 |
| pglib_opf_case2742_goc | matpower | veragrid | branch_loading | percentage_points | 4673/4673 | 4.2457112 | 0.91389867 | 0.39005574 | 0.14905495 |
| pglib_opf_case2742_goc | matpower | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc | matpower | pypsa | branch_loading | percentage_points | 4673/4673 | 2.4193891e-09 | 4.2484601e-10 | 1.3303989e-10 | 5.0007503e-11 |
| pglib_opf_case2742_goc | veragrid | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.824822 | 3.5883768 | 0.32426713 | 0.20486018 |
| pglib_opf_case2742_goc | veragrid | pypsa | branch_loading | percentage_points | 4673/4673 | 4.2457112 | 0.91389867 | 0.39005574 | 0.14905495 |
| pglib_opf_case2742_goc__api | matpower | veragrid | branch_angle_difference | degrees | 4673/4673 | 1.7923089 | 0.46721163 | 0.098150817 | 0.041745561 |
| pglib_opf_case2742_goc__api | matpower | veragrid | branch_loading | percentage_points | 4673/4673 | 38.010796 | 9.0823577 | 1.9657733 | 0.81009881 |
| pglib_opf_case2742_goc__api | matpower | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc__api | matpower | pypsa | branch_loading | percentage_points | 4673/4673 | 1.6068e-09 | 2.7028349e-10 | 5.5591443e-11 | 2.4060148e-11 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.82778 | 3.595501 | 0.39279265 | 0.22887576 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | branch_loading | percentage_points | 4673/4673 | 38.010796 | 9.0823577 | 1.9657733 | 0.81009881 |
| pglib_opf_case2746wop_k | matpower | veragrid | branch_angle_difference | degrees | 3307/3307 | 0.65699704 | 0.15215707 | 0.020473951 | 0.0099682334 |
| pglib_opf_case2746wop_k | matpower | veragrid | branch_loading | percentage_points | 3307/3307 | 14.812314 | 3.8336451 | 0.55778665 | 0.28513178 |
| pglib_opf_case2746wop_k | matpower | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.54751852 | 0.13124187 | 0.01125189 | 0.006804812 |
| pglib_opf_case2746wop_k | matpower | pypsa | branch_loading | percentage_points | 3307/3307 | 14.895868 | 3.871998 | 0.33547509 | 0.21147559 |
| pglib_opf_case2746wop_k | veragrid | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.46799987 | 0.092345553 | 0.013025009 | 0.0058444757 |
| pglib_opf_case2746wop_k | veragrid | pypsa | branch_loading | percentage_points | 3307/3307 | 2.0101969 | 0.93176904 | 0.29851559 | 0.11311827 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | branch_angle_difference | degrees | 3307/3307 | 0.21083895 | 0.04239923 | 0.0095927625 | 0.0036691395 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | branch_loading | percentage_points | 3307/3307 | 1.7746252 | 0.62953996 | 0.236276 | 0.084758241 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.34279871 | 0.022917884 | 0.0021231692 | 0.0013774272 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | branch_loading | percentage_points | 3307/3307 | 3.104077e-09 | 2.0187498e-10 | 1.8824053e-11 | 1.6844427e-11 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.35677694 | 0.051722515 | 0.011643688 | 0.0044598389 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | branch_loading | percentage_points | 3307/3307 | 1.7746252 | 0.62953996 | 0.236276 | 0.084758241 |
| pglib_opf_case2746wp_k | matpower | veragrid | branch_angle_difference | degrees | 3279/3279 | 0.68982188 | 0.23048533 | 0.021553913 | 0.011628199 |
| pglib_opf_case2746wp_k | matpower | veragrid | branch_loading | percentage_points | 3279/3279 | 3.2097136 | 1.3220883 | 0.47695128 | 0.1710629 |
| pglib_opf_case2746wp_k | matpower | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34340977 | 0.023008301 | 0.0021484021 | 0.0013826218 |
| pglib_opf_case2746wp_k | matpower | pypsa | branch_loading | percentage_points | 3279/3279 | 0.024551379 | 0.004930535 | 0.00048234904 | 0.00025903494 |
| pglib_opf_case2746wp_k | veragrid | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.74065052 | 0.23339627 | 0.021312635 | 0.011814435 |
| pglib_opf_case2746wp_k | veragrid | pypsa | branch_loading | percentage_points | 3279/3279 | 3.2097136 | 1.3220892 | 0.47696019 | 0.17110766 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3279/3279 | 0.88926988 | 0.15927953 | 0.028971294 | 0.012549973 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | branch_loading | percentage_points | 3279/3279 | 16.198261 | 2.0430154 | 0.65399167 | 0.25509223 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34341064 | 0.023304859 | 0.0021577426 | 0.001426156 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | branch_loading | percentage_points | 3279/3279 | 4.2666686 | 8.6909827e-07 | 4.4308705e-08 | 0.0019763971 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.8893138 | 0.17561808 | 0.030121886 | 0.012920801 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3279/3279 | 16.198267 | 2.0134237 | 0.6536956 | 0.25311591 |
| pglib_opf_case2848_rte | matpower | veragrid | branch_angle_difference | degrees | 3776/3776 | 0.79703026 | 0.49629994 | 0.024540947 | 0.01762574 |
| pglib_opf_case2848_rte | matpower | veragrid | branch_loading | percentage_points | 3776/3776 | 0.72053436 | 0.21511898 | 0.042709344 | 0.016012914 |
| pglib_opf_case2848_rte | matpower | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte | matpower | pypsa | branch_loading | percentage_points | 3776/3776 | 2.5746134e-09 | 1.2164802e-10 | 2.1795898e-11 | 1.0460717e-11 |
| pglib_opf_case2848_rte | veragrid | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9030031 | 0.58626283 | 0.069904853 | 0.035459903 |
| pglib_opf_case2848_rte | veragrid | pypsa | branch_loading | percentage_points | 3776/3776 | 0.72053436 | 0.21511898 | 0.042709344 | 0.016012914 |
| pglib_opf_case2848_rte__api | matpower | veragrid | branch_angle_difference | degrees | 3776/3776 | 2.2714697 | 0.56058546 | 0.026866848 | 0.021921395 |
| pglib_opf_case2848_rte__api | matpower | veragrid | branch_loading | percentage_points | 3776/3776 | 2.6111827 | 0.32058578 | 0.068539566 | 0.027057627 |
| pglib_opf_case2848_rte__api | matpower | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte__api | matpower | pypsa | branch_loading | percentage_points | 3776/3776 | 2.0999948e-09 | 1.4875656e-10 | 4.117684e-11 | 1.6033941e-11 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9026331 | 0.7659408 | 0.065138405 | 0.039370294 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | branch_loading | percentage_points | 3776/3776 | 2.6111827 | 0.32058578 | 0.068539566 | 0.027057627 |
| pglib_opf_case2853_sdet | matpower | veragrid | branch_angle_difference | degrees | 3921/3921 | 0.59873618 | 0.071976548 | 0.020824048 | 0.0073871869 |
| pglib_opf_case2853_sdet | matpower | veragrid | branch_loading | percentage_points | 3921/3921 | 7.0158081 | 1.399808 | 0.27694094 | 0.11128801 |
| pglib_opf_case2853_sdet | matpower | pypsa | branch_angle_difference | degrees | 3921/3921 | 0.23843886 | 0.048284779 | 0.0025713929 | 0.0019132314 |
| pglib_opf_case2853_sdet | matpower | pypsa | branch_loading | percentage_points | 3921/3921 | 1.2958019e-08 | 1.4374962e-09 | 2.7669245e-10 | 1.2796316e-10 |
| pglib_opf_case2853_sdet | veragrid | pypsa | branch_angle_difference | degrees | 3921/3921 | 0.59873618 | 0.098799065 | 0.023645968 | 0.0088223438 |
| pglib_opf_case2853_sdet | veragrid | pypsa | branch_loading | percentage_points | 3921/3921 | 7.0158081 | 1.399808 | 0.27694094 | 0.11128801 |
| pglib_opf_case2853_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | veragrid | branch_loading | percentage_points | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | branch_loading | percentage_points | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 3921/3921 | 1.1301909 | 0.14024164 | 0.037344535 | 0.014324711 |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 3921/3921 | 36.576215 | 3.8154371 | 0.63695269 | 0.28999892 |
| pglib_opf_case2868_rte | matpower | veragrid | branch_angle_difference | degrees | 3808/3808 | 0.9751139 | 0.59710032 | 0.046807763 | 0.025437103 |
| pglib_opf_case2868_rte | matpower | veragrid | branch_loading | percentage_points | 3808/3808 | 1.147648 | 0.28674937 | 0.055910177 | 0.021584458 |
| pglib_opf_case2868_rte | matpower | pypsa | branch_angle_difference | degrees | 3808/3808 | 5.9019299 | 0.28278795 | 0.021189235 | 0.018890451 |
| pglib_opf_case2868_rte | matpower | pypsa | branch_loading | percentage_points | 3808/3808 | 1.0727987e-09 | 2.0491688e-10 | 2.0507507e-11 | 1.1485659e-11 |
| pglib_opf_case2868_rte | veragrid | pypsa | branch_angle_difference | degrees | 3808/3808 | 5.903138 | 0.63936582 | 0.094314101 | 0.042927246 |
| pglib_opf_case2868_rte | veragrid | pypsa | branch_loading | percentage_points | 3808/3808 | 1.147648 | 0.28674937 | 0.055910177 | 0.021584458 |
| pglib_opf_case2868_rte__api | matpower | veragrid | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | veragrid | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2869_pegase | matpower | veragrid | branch_angle_difference | degrees | 4582/4582 | 0.83321078 | 0.39181127 | 0.065303274 | 0.026882095 |
| pglib_opf_case2869_pegase | matpower | veragrid | branch_loading | percentage_points | 4582/4582 | 3.875835 | 1.3699923 | 0.38927869 | 0.13929686 |
| pglib_opf_case2869_pegase | matpower | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.27340222 | 0.027399017 | 0.0015148051 | 0.0014122379 |
| pglib_opf_case2869_pegase | matpower | pypsa | branch_loading | percentage_points | 4582/4582 | 3.6348569e-09 | 7.8892183e-10 | 2.4862277e-10 | 8.5380627e-11 |
| pglib_opf_case2869_pegase | veragrid | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.82695805 | 0.39017069 | 0.067374184 | 0.026909719 |
| pglib_opf_case2869_pegase | veragrid | pypsa | branch_loading | percentage_points | 4582/4582 | 3.875835 | 1.3699923 | 0.38927869 | 0.13929686 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 4582/4582 | 5.2975215 | 0.41509439 | 0.068129374 | 0.028910804 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | branch_loading | percentage_points | 4582/4582 | 36.090275 | 2.1518031 | 0.4064641 | 0.18994568 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.27340222 | 0.027399017 | 0.0015148051 | 0.0014122379 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | branch_loading | percentage_points | 4582/4582 | 2.0177993e-10 | 1.7107311e-11 | 2.5430325e-12 | 1.2251669e-12 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 4582/4582 | 5.2975215 | 0.4168487 | 0.072493381 | 0.029110836 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 4582/4582 | 36.090275 | 2.1518031 | 0.4064641 | 0.18994568 |
| pglib_opf_case300_ieee | matpower | veragrid | branch_angle_difference | degrees | 411/411 | 0.97735656 | 0.53608379 | 0.1608937 | 0.053063263 |
| pglib_opf_case300_ieee | matpower | veragrid | branch_loading | percentage_points | 411/411 | 3.2854551 | 1.6819584 | 0.61407386 | 0.20241178 |
| pglib_opf_case300_ieee | matpower | pypsa | branch_angle_difference | degrees | 411/411 | 10.835041 | 1.2607501 | 0.067662267 | 0.092212033 |
| pglib_opf_case300_ieee | matpower | pypsa | branch_loading | percentage_points | 411/411 | 1.7985911e-08 | 1.0278497e-08 | 1.7313937e-09 | 7.6095502e-10 |
| pglib_opf_case300_ieee | veragrid | pypsa | branch_angle_difference | degrees | 411/411 | 10.815671 | 1.3111431 | 0.2677088 | 0.14254545 |
| pglib_opf_case300_ieee | veragrid | pypsa | branch_loading | percentage_points | 411/411 | 3.2854551 | 1.6819584 | 0.61407386 | 0.20241178 |
| pglib_opf_case300_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 411/411 | 0.97877622 | 0.60720427 | 0.12987264 | 0.044759464 |
| pglib_opf_case300_ieee__api | matpower | veragrid | branch_loading | percentage_points | 411/411 | 1.9310835 | 1.4257143 | 0.39481198 | 0.14254369 |
| pglib_opf_case300_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 411/411 | 10.835041 | 1.2607501 | 0.067662267 | 0.092212033 |
| pglib_opf_case300_ieee__api | matpower | pypsa | branch_loading | percentage_points | 411/411 | 1.0968357e-08 | 4.8131227e-09 | 9.2363805e-10 | 3.6093548e-10 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 411/411 | 10.812184 | 1.3158056 | 0.20004691 | 0.13431527 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 411/411 | 1.9310835 | 1.4257143 | 0.39481198 | 0.14254369 |
| pglib_opf_case3012wp_k | matpower | veragrid | branch_angle_difference | degrees | 3572/3572 | 1.1891129 | 0.27698221 | 0.044884439 | 0.018623313 |
| pglib_opf_case3012wp_k | matpower | veragrid | branch_loading | percentage_points | 3572/3572 | 28.016838 | 4.3360908 | 1.009691 | 0.43558713 |
| pglib_opf_case3012wp_k | matpower | pypsa | branch_angle_difference | degrees | 3572/3572 | 3.6664005e-11 | 1.5865895e-11 | 4.1162802e-12 | 1.5108616e-12 |
| pglib_opf_case3012wp_k | matpower | pypsa | branch_loading | percentage_points | 3572/3572 | 3.4812153e-09 | 5.2284186e-11 | 1.4088641e-11 | 7.2334816e-12 |
| pglib_opf_case3012wp_k | veragrid | pypsa | branch_angle_difference | degrees | 3572/3572 | 1.1891129 | 0.27698221 | 0.044884439 | 0.018623313 |
| pglib_opf_case3012wp_k | veragrid | pypsa | branch_loading | percentage_points | 3572/3572 | 28.016838 | 4.3360908 | 1.009691 | 0.43558713 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3572/3572 | 1.5809143 | 0.34041424 | 0.054661124 | 0.021853322 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | branch_loading | percentage_points | 3572/3572 | 39.337471 | 6.3919476 | 1.6612626 | 0.67268765 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3572/3572 | 4.9296689e-10 | 2.0091218e-11 | 4.1933776e-12 | 2.0494462e-12 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | branch_loading | percentage_points | 3572/3572 | 4.9838511e-07 | 4.6276632e-10 | 2.7355213e-11 | 1.7925603e-10 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3572/3572 | 1.5809143 | 0.34041424 | 0.054661124 | 0.021853322 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3572/3572 | 39.337471 | 6.3919476 | 1.6612626 | 0.67268765 |
| pglib_opf_case3022_goc | matpower | veragrid | branch_angle_difference | degrees | 4135/4135 | 4.1227343 | 0.077755405 | 0.015107445 | 0.0079582342 |
| pglib_opf_case3022_goc | matpower | veragrid | branch_loading | percentage_points | 4135/4135 | 33.209382 | 1.9443343 | 0.3272229 | 0.149391 |
| pglib_opf_case3022_goc | matpower | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.4635363 | 0.056576285 | 0.035094177 |
| pglib_opf_case3022_goc | matpower | pypsa | branch_loading | percentage_points | 4135/4135 | 33.543145 | 4.5056718e-08 | 7.4805826e-09 | 0.016143299 |
| pglib_opf_case3022_goc | veragrid | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.426391 | 0.46295031 | 0.063817168 | 0.036855513 |
| pglib_opf_case3022_goc | veragrid | pypsa | branch_loading | percentage_points | 4135/4135 | 6.8311891 | 1.9351108 | 0.32677284 | 0.13342609 |
| pglib_opf_case3022_goc__api | matpower | veragrid | branch_angle_difference | degrees | 4135/4135 | 4.2029102 | 0.071619724 | 0.01538758 | 0.0069609687 |
| pglib_opf_case3022_goc__api | matpower | veragrid | branch_loading | percentage_points | 4135/4135 | 34.560742 | 1.6912234 | 0.30923411 | 0.15051874 |
| pglib_opf_case3022_goc__api | matpower | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.46161467 | 0.056442152 | 0.033111871 |
| pglib_opf_case3022_goc__api | matpower | pypsa | branch_loading | percentage_points | 4135/4135 | 7.0676194e-08 | 2.8687396e-09 | 4.1263029e-10 | 2.3085212e-10 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.414995 | 0.46450226 | 0.064115265 | 0.038163101 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | branch_loading | percentage_points | 4135/4135 | 34.560742 | 1.6912234 | 0.30923411 | 0.15051874 |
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
| pglib_opf_case30_ieee | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 0.30257675 | 0.25533297 | 0.042597996 | 0.030071645 |
| pglib_opf_case30_ieee | matpower | veragrid | branch_loading | percentage_points | 41/41 | 1.2472325 | 1.2184685 | 0.7749694 | 0.34693422 |
| pglib_opf_case30_ieee | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 1.5862867e-12 | 1.3166357e-12 | 2.0761171e-13 | 1.0597702e-13 |
| pglib_opf_case30_ieee | matpower | pypsa | branch_loading | percentage_points | 41/41 | 3.4631853e-11 | 2.3598545e-11 | 3.0908609e-12 | 1.6167352e-12 |
| pglib_opf_case30_ieee | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 0.30257675 | 0.25533297 | 0.042597996 | 0.030071645 |
| pglib_opf_case30_ieee | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 1.2472325 | 1.2184685 | 0.7749694 | 0.34693422 |
| pglib_opf_case30_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 0.49980988 | 0.42232393 | 0.069867483 | 0.049668742 |
| pglib_opf_case30_ieee__api | matpower | veragrid | branch_loading | percentage_points | 41/41 | 2.0456595 | 1.9982983 | 1.2703863 | 0.56883208 |
| pglib_opf_case30_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 4.6789239e-12 | 3.8852477e-12 | 6.1373129e-13 | 3.0947709e-13 |
| pglib_opf_case30_ieee__api | matpower | pypsa | branch_loading | percentage_points | 41/41 | 1.0267343e-10 | 6.9999828e-11 | 9.3507424e-12 | 4.7872627e-12 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 0.49980988 | 0.42232393 | 0.069867483 | 0.049668742 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 2.0456595 | 1.9982983 | 1.2703863 | 0.56883208 |
| pglib_opf_case3120sp_k | matpower | veragrid | branch_angle_difference | degrees | 3693/3693 | 0.67308167 | 0.20851072 | 0.031014102 | 0.013960137 |
| pglib_opf_case3120sp_k | matpower | veragrid | branch_loading | percentage_points | 3693/3693 | 8.5883938 | 2.8265145 | 1.0177024 | 0.37810409 |
| pglib_opf_case3120sp_k | matpower | pypsa | branch_angle_difference | degrees | 3693/3693 | 3.1379344e-11 | 1.2032491e-11 | 3.562084e-12 | 1.2669756e-12 |
| pglib_opf_case3120sp_k | matpower | pypsa | branch_loading | percentage_points | 3693/3693 | 5.604285e-09 | 1.8087562e-10 | 3.2087399e-11 | 1.5100098e-11 |
| pglib_opf_case3120sp_k | veragrid | pypsa | branch_angle_difference | degrees | 3693/3693 | 0.67308167 | 0.20851072 | 0.031014102 | 0.013960137 |
| pglib_opf_case3120sp_k | veragrid | pypsa | branch_loading | percentage_points | 3693/3693 | 8.5883938 | 2.8265145 | 1.0177024 | 0.37810409 |
| pglib_opf_case3120sp_k__api | matpower | veragrid | branch_angle_difference | degrees | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | veragrid | branch_loading | percentage_points | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | branch_angle_difference | degrees | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | branch_loading | percentage_points | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3693/3693 | 0.49180297 | 0.20892095 | 0.033670441 | 0.013132814 |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3693/3693 | 9.2270659 | 2.6655954 | 0.96424339 | 0.34266706 |
| pglib_opf_case3375wp_k | matpower | veragrid | branch_angle_difference | degrees | 4161/4161 | 0.91769821 | 0.27318644 | 0.034235595 | 0.016916616 |
| pglib_opf_case3375wp_k | matpower | veragrid | branch_loading | percentage_points | 4161/4161 | 6.1655691 | 1.8915278 | 0.65255774 | 0.23162244 |
| pglib_opf_case3375wp_k | matpower | pypsa | branch_angle_difference | degrees | 4161/4161 | 2.5267814 | 0.09814848 | 0.01231935 | 0.008478768 |
| pglib_opf_case3375wp_k | matpower | pypsa | branch_loading | percentage_points | 4161/4161 | 10.639655 | 8.8323304e-11 | 1.7102764e-11 | 0.007499213 |
| pglib_opf_case3375wp_k | veragrid | pypsa | branch_angle_difference | degrees | 4161/4161 | 2.5163619 | 0.30321116 | 0.045863694 | 0.021879636 |
| pglib_opf_case3375wp_k | veragrid | pypsa | branch_loading | percentage_points | 4161/4161 | 12.956381 | 1.8915278 | 0.65255774 | 0.23550727 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 4161/4161 | 4.2698554 | 0.43824865 | 0.065247127 | 0.033646911 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | branch_loading | percentage_points | 4161/4161 | 69.006281 | 8.7651287 | 1.2426446 | 0.62583779 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 4161/4161 | 4.4458712 | 0.15202498 | 0.013788419 | 0.015162513 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | branch_loading | percentage_points | 4161/4161 | 69.006281 | 7.8415127e-09 | 3.7715608e-11 | 0.089713049 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 4161/4161 | 5.9721973 | 0.43329525 | 0.078479835 | 0.035924569 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 4161/4161 | 41.029284 | 8.4321799 | 1.2145965 | 0.59682573 |
| pglib_opf_case3970_goc | matpower | veragrid | branch_angle_difference | degrees | 6641/6641 | 1.5696311e-10 | 1.9316282e-11 | 3.6530778e-12 | 1.7774198e-12 |
| pglib_opf_case3970_goc | matpower | veragrid | branch_loading | percentage_points | 6641/6641 | 8.7271825e-09 | 6.1738632e-10 | 1.5813839e-10 | 7.2571443e-11 |
| pglib_opf_case3970_goc | matpower | pypsa | branch_angle_difference | degrees | 6641/6641 | 9.9973363e-12 | 1.4646062e-12 | 4.3143267e-13 | 1.8768107e-13 |
| pglib_opf_case3970_goc | matpower | pypsa | branch_loading | percentage_points | 6641/6641 | 8.4702094e-09 | 6.5739201e-10 | 6.6988193e-11 | 4.5485819e-11 |
| pglib_opf_case3970_goc | veragrid | pypsa | branch_angle_difference | degrees | 6641/6641 | 1.5596879e-10 | 2.0022561e-11 | 3.8997694e-12 | 1.8492151e-12 |
| pglib_opf_case3970_goc | veragrid | pypsa | branch_loading | percentage_points | 6641/6641 | 8.5748102e-09 | 1.0829424e-09 | 2.060343e-10 | 1.0318586e-10 |
| pglib_opf_case3970_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6641/6641 | 4.7467097e-09 | 3.1127558e-10 | 4.7951643e-11 | 2.5249239e-11 |
| pglib_opf_case3970_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6641/6641 | 6.4592736e-08 | 1.0214191e-08 | 1.9379343e-09 | 9.1649215e-10 |
| pglib_opf_case39_epri | matpower | veragrid | branch_angle_difference | degrees | 46/46 | 0.63850417 | 0.61287576 | 0.13195603 | 0.044560237 |
| pglib_opf_case39_epri | matpower | veragrid | branch_loading | percentage_points | 46/46 | 0.0037584711 | 0.0037584711 | 0.00059401705 | 0.00034797969 |
| pglib_opf_case39_epri | matpower | pypsa | branch_angle_difference | degrees | 46/46 | 2.5237379e-10 | 2.3576442e-10 | 5.5324634e-11 | 3.3082516e-11 |
| pglib_opf_case39_epri | matpower | pypsa | branch_loading | percentage_points | 46/46 | 3.7650834e-09 | 3.3083803e-09 | 9.1081809e-10 | 5.0524585e-10 |
| pglib_opf_case39_epri | veragrid | pypsa | branch_angle_difference | degrees | 46/46 | 0.63850417 | 0.61287576 | 0.13195603 | 0.044560237 |
| pglib_opf_case39_epri | veragrid | pypsa | branch_loading | percentage_points | 46/46 | 0.0037584711 | 0.0037584711 | 0.00059401669 | 0.00034797947 |
| pglib_opf_case39_epri__api | matpower | veragrid | branch_angle_difference | degrees | 46/46 | 1.4988504 | 1.1253555 | 0.22501771 | 0.077991464 |
| pglib_opf_case39_epri__api | matpower | veragrid | branch_loading | percentage_points | 46/46 | 0.019295532 | 0.019295532 | 0.010089869 | 0.0042809452 |
| pglib_opf_case39_epri__api | matpower | pypsa | branch_angle_difference | degrees | 46/46 | 2.3336888e-10 | 2.1898878e-10 | 1.05147e-10 | 4.3378802e-11 |
| pglib_opf_case39_epri__api | matpower | pypsa | branch_loading | percentage_points | 46/46 | 3.4814747e-09 | 3.0715498e-09 | 1.0068097e-09 | 6.0905564e-10 |
| pglib_opf_case39_epri__api | veragrid | pypsa | branch_angle_difference | degrees | 46/46 | 1.4988504 | 1.1253555 | 0.22501771 | 0.077991464 |
| pglib_opf_case39_epri__api | veragrid | pypsa | branch_loading | percentage_points | 46/46 | 0.019295532 | 0.019295532 | 0.010089868 | 0.0042809449 |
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
| pglib_opf_case4020_goc | matpower | veragrid | branch_angle_difference | degrees | 6988/6988 | 0.10401932 | 0.054014882 | 0.02709552 | 0.0079073961 |
| pglib_opf_case4020_goc | matpower | veragrid | branch_loading | percentage_points | 6988/6988 | 2.655138 | 0.86116246 | 0.2973866 | 0.11762986 |
| pglib_opf_case4020_goc | matpower | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.92992 | 0.79906616 | 0.098768621 | 0.055851125 |
| pglib_opf_case4020_goc | matpower | pypsa | branch_loading | percentage_points | 6988/6988 | 9.6156143e-08 | 5.3303539e-09 | 5.3803291e-10 | 3.5740823e-10 |
| pglib_opf_case4020_goc | veragrid | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.928116 | 0.80196536 | 0.10085535 | 0.060644255 |
| pglib_opf_case4020_goc | veragrid | pypsa | branch_loading | percentage_points | 6988/6988 | 2.655138 | 0.86116247 | 0.2973866 | 0.11762986 |
| pglib_opf_case4020_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.8253087 | 1.1127067 | 0.22252079 | 0.099499627 |
| pglib_opf_case4020_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6988/6988 | 27.805276 | 10.016881 | 2.7749073 | 1.0729997 |
| pglib_opf_case4601_goc | matpower | veragrid | branch_angle_difference | degrees | 7199/7199 | 5.403713e-10 | 4.1444852e-11 | 5.1289417e-12 | 2.919125e-12 |
| pglib_opf_case4601_goc | matpower | veragrid | branch_loading | percentage_points | 7199/7199 | 1.0326275e-08 | 9.2145008e-10 | 1.6512089e-10 | 7.893624e-11 |
| pglib_opf_case4601_goc | matpower | pypsa | branch_angle_difference | degrees | 7199/7199 | 5.9024785e-11 | 5.3495874e-12 | 1.0630163e-12 | 4.7801073e-13 |
| pglib_opf_case4601_goc | matpower | pypsa | branch_loading | percentage_points | 7199/7199 | 1.0233348e-08 | 1.6688175e-09 | 2.470486e-10 | 1.1961516e-10 |
| pglib_opf_case4601_goc | veragrid | pypsa | branch_angle_difference | degrees | 7199/7199 | 5.4223825e-10 | 4.0808732e-11 | 4.6538988e-12 | 2.7656821e-12 |
| pglib_opf_case4601_goc | veragrid | pypsa | branch_loading | percentage_points | 7199/7199 | 1.5679387e-08 | 1.8195218e-09 | 3.0970426e-10 | 1.4962304e-10 |
| pglib_opf_case4601_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 7199/7199 | 1.2443016e-09 | 3.1929472e-10 | 6.1238925e-11 | 2.4662095e-11 |
| pglib_opf_case4601_goc__api | veragrid | pypsa | branch_loading | percentage_points | 7199/7199 | 4.5236985e-07 | 1.1393991e-08 | 2.8990961e-09 | 1.1513209e-09 |
| pglib_opf_case4619_goc | matpower | veragrid | branch_angle_difference | degrees | 8150/8150 | 0.090402402 | 0.036856857 | 0.010382127 | 0.0039666028 |
| pglib_opf_case4619_goc | matpower | veragrid | branch_loading | percentage_points | 8150/8150 | 2.3042489 | 0.80010098 | 0.2620639 | 0.093978327 |
| pglib_opf_case4619_goc | matpower | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2331153 | 1.4447466 | 0.17804657 | 0.08813975 |
| pglib_opf_case4619_goc | matpower | pypsa | branch_loading | percentage_points | 8150/8150 | 2.0472086e-09 | 2.682059e-10 | 6.3695582e-11 | 2.8323339e-11 |
| pglib_opf_case4619_goc | veragrid | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2330134 | 1.4489321 | 0.1798681 | 0.089531109 |
| pglib_opf_case4619_goc | veragrid | pypsa | branch_loading | percentage_points | 8150/8150 | 2.3042489 | 0.80010098 | 0.2620639 | 0.093978327 |
| pglib_opf_case4619_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2312962 | 1.6299904 | 0.26174852 | 0.12227447 |
| pglib_opf_case4619_goc__api | veragrid | pypsa | branch_loading | percentage_points | 8150/8150 | 86.632181 | 10.154282 | 2.195468 | 0.98214084 |
| pglib_opf_case4661_sdet | matpower | veragrid | branch_angle_difference | degrees | 5997/5997 | 2.5630792 | 0.23598943 | 0.047039035 | 0.018053488 |
| pglib_opf_case4661_sdet | matpower | veragrid | branch_loading | percentage_points | 5997/5997 | 38.916714 | 2.3088468 | 0.80856155 | 0.29674848 |
| pglib_opf_case4661_sdet | matpower | pypsa | branch_angle_difference | degrees | 5997/5997 | 3.4261849e-10 | 3.7412469e-11 | 5.4735383e-12 | 2.6540079e-12 |
| pglib_opf_case4661_sdet | matpower | pypsa | branch_loading | percentage_points | 5997/5997 | 1.2472526e-08 | 8.5942322e-10 | 1.2723689e-10 | 6.5663599e-11 |
| pglib_opf_case4661_sdet | veragrid | pypsa | branch_angle_difference | degrees | 5997/5997 | 2.5630792 | 0.23598943 | 0.047039035 | 0.018053488 |
| pglib_opf_case4661_sdet | veragrid | pypsa | branch_loading | percentage_points | 5997/5997 | 38.916714 | 2.3088468 | 0.80856155 | 0.29674848 |
| pglib_opf_case4661_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 5997/5997 | 1.1664313 | 0.29704324 | 0.058601736 | 0.021590126 |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 5997/5997 | 22.943798 | 3.9293756 | 0.97043081 | 0.37387634 |
| pglib_opf_case4837_goc | matpower | veragrid | branch_angle_difference | degrees | 7765/7765 | 0.035191864 | 0.0014720265 | 2.5182226e-05 | 7.2464376e-05 |
| pglib_opf_case4837_goc | matpower | veragrid | branch_loading | percentage_points | 7765/7765 | 0.29883895 | 0.013779669 | 0.00041919085 | 0.00062056818 |
| pglib_opf_case4837_goc | matpower | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939655 | 0.32880025 | 0.019948159 | 0.017321155 |
| pglib_opf_case4837_goc | matpower | pypsa | branch_loading | percentage_points | 7765/7765 | 1.48983e-08 | 1.9758172e-09 | 2.6934401e-10 | 1.4330802e-10 |
| pglib_opf_case4837_goc | veragrid | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939592 | 0.32468641 | 0.019935329 | 0.017261849 |
| pglib_opf_case4837_goc | veragrid | pypsa | branch_loading | percentage_points | 7765/7765 | 0.29883895 | 0.013779672 | 0.00041919102 | 0.00062056813 |
| pglib_opf_case4837_goc__api | matpower | veragrid | branch_angle_difference | degrees | 7765/7765 | 22.326491 | 1.1666993 | 0.13684203 | 0.075217521 |
| pglib_opf_case4837_goc__api | matpower | veragrid | branch_loading | percentage_points | 7765/7765 | 59.176308 | 13.655433 | 2.6396252 | 1.0842746 |
| pglib_opf_case4837_goc__api | matpower | pypsa | branch_angle_difference | degrees | 7765/7765 | 22.386545 | 1.4091154 | 0.16611557 | 0.086550085 |
| pglib_opf_case4837_goc__api | matpower | pypsa | branch_loading | percentage_points | 7765/7765 | 59.190332 | 13.719402 | 2.5992664 | 1.0786569 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939524 | 0.32025064 | 0.020967455 | 0.017387756 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | branch_loading | percentage_points | 7765/7765 | 1.0882622 | 0.17884564 | 0.023033283 | 0.011143788 |
| pglib_opf_case4917_goc | matpower | veragrid | branch_angle_difference | degrees | 6726/6726 | 2.7103372 | 0.28185356 | 0.051994813 | 0.022027702 |
| pglib_opf_case4917_goc | matpower | veragrid | branch_loading | percentage_points | 6726/6726 | 39.958599 | 7.2336329 | 1.6202531 | 0.59882043 |
| pglib_opf_case4917_goc | matpower | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.390788 | 0.43561925 | 0.047776075 | 0.026544855 |
| pglib_opf_case4917_goc | matpower | pypsa | branch_loading | percentage_points | 6726/6726 | 11.982512 | 9.1270245e-09 | 1.20738e-09 | 0.0035630431 |
| pglib_opf_case4917_goc | veragrid | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.295776 | 0.50561458 | 0.086807835 | 0.03998271 |
| pglib_opf_case4917_goc | veragrid | pypsa | branch_loading | percentage_points | 6726/6726 | 39.958599 | 7.2336329 | 1.6202531 | 0.60238347 |
| pglib_opf_case4917_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.433453 | 0.49391383 | 0.071999873 | 0.035516852 |
| pglib_opf_case4917_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6726/6726 | 62.452188 | 4.4459146 | 0.49839381 | 0.27599559 |
| pglib_opf_case500_goc | matpower | veragrid | branch_angle_difference | degrees | 728/728 | 0.4397861 | 0.25567281 | 0.039665213 | 0.019744347 |
| pglib_opf_case500_goc | matpower | veragrid | branch_loading | percentage_points | 728/728 | 1.6106578 | 0.94756749 | 0.34145727 | 0.13675267 |
| pglib_opf_case500_goc | matpower | pypsa | branch_angle_difference | degrees | 728/728 | 3.2963929e-08 | 4.8767085e-10 | 1.4197492e-10 | 1.0308278e-10 |
| pglib_opf_case500_goc | matpower | pypsa | branch_loading | percentage_points | 728/728 | 3.9109042e-07 | 7.6287842e-09 | 2.2890754e-09 | 1.4621184e-09 |
| pglib_opf_case500_goc | veragrid | pypsa | branch_angle_difference | degrees | 728/728 | 0.4397861 | 0.25567281 | 0.039665213 | 0.019744347 |
| pglib_opf_case500_goc | veragrid | pypsa | branch_loading | percentage_points | 728/728 | 1.6106578 | 0.94756749 | 0.34145727 | 0.13675267 |
| pglib_opf_case500_goc__api | matpower | veragrid | branch_angle_difference | degrees | 728/728 | 1.2517277 | 0.52534252 | 0.13478626 | 0.04979744 |
| pglib_opf_case500_goc__api | matpower | veragrid | branch_loading | percentage_points | 728/728 | 30.488277 | 6.2896911 | 1.1302256 | 0.58466398 |
| pglib_opf_case500_goc__api | matpower | pypsa | branch_angle_difference | degrees | 728/728 | 4.3346306e-08 | 1.2072124e-08 | 1.3350671e-09 | 7.6758158e-10 |
| pglib_opf_case500_goc__api | matpower | pypsa | branch_loading | percentage_points | 728/728 | 1.327178e-06 | 4.0247664e-07 | 2.0175567e-08 | 1.6204477e-08 |
| pglib_opf_case500_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 728/728 | 1.2517277 | 0.52534254 | 0.13478626 | 0.049797441 |
| pglib_opf_case500_goc__api | veragrid | pypsa | branch_loading | percentage_points | 728/728 | 30.488279 | 6.2896914 | 1.1302256 | 0.58466399 |
| pglib_opf_case5658_epigrids | matpower | veragrid | branch_angle_difference | degrees | 9072/9072 | 3.8624975e-10 | 5.0014494e-11 | 8.0293328e-12 | 3.6616511e-12 |
| pglib_opf_case5658_epigrids | matpower | veragrid | branch_loading | percentage_points | 9072/9072 | 2.8001892e-08 | 2.4302744e-09 | 3.7578545e-10 | 1.8626733e-10 |
| pglib_opf_case5658_epigrids | matpower | pypsa | branch_angle_difference | degrees | 9072/9072 | 7.15219e-11 | 3.5315079e-12 | 7.0609976e-13 | 3.4303803e-13 |
| pglib_opf_case5658_epigrids | matpower | pypsa | branch_loading | percentage_points | 9072/9072 | 2.6138736e-09 | 2.1347805e-10 | 4.5020343e-11 | 2.0086567e-11 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | branch_angle_difference | degrees | 9072/9072 | 3.8646245e-10 | 4.9370506e-11 | 8.0656329e-12 | 3.7030202e-12 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | branch_loading | percentage_points | 9072/9072 | 2.8084344e-08 | 2.4535046e-09 | 4.0130566e-10 | 1.9293302e-10 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | branch_angle_difference | degrees | 9072/9072 | 1.6132407e-10 | 2.3124169e-11 | 2.6782687e-12 | 1.4039241e-12 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | branch_loading | percentage_points | 9072/9072 | 6.4061498e-09 | 5.5710585e-10 | 1.1155841e-10 | 5.5071881e-11 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | branch_angle_difference | degrees | 9072/9072 | 5.148415e-11 | 6.9259309e-12 | 1.3546941e-12 | 6.1198603e-13 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | branch_loading | percentage_points | 9072/9072 | 1.1319753e-08 | 1.1102779e-09 | 1.9785569e-10 | 9.3772697e-11 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | branch_angle_difference | degrees | 9072/9072 | 1.6386781e-10 | 1.8843437e-11 | 2.4714453e-12 | 1.3202609e-12 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | branch_loading | percentage_points | 9072/9072 | 1.1244258e-08 | 1.527294e-09 | 2.5974778e-10 | 1.2161999e-10 |
| pglib_opf_case57_ieee | matpower | veragrid | branch_angle_difference | degrees | 80/80 | 0.17565751 | 0.14223328 | 0.07993515 | 0.022091069 |
| pglib_opf_case57_ieee | matpower | veragrid | branch_loading | percentage_points | 80/80 | 0.66852178 | 0.53706227 | 0.1732204 | 0.073462511 |
| pglib_opf_case57_ieee | matpower | pypsa | branch_angle_difference | degrees | 80/80 | 3.4983572e-11 | 3.3395011e-11 | 1.6033042e-11 | 5.8519662e-12 |
| pglib_opf_case57_ieee | matpower | pypsa | branch_loading | percentage_points | 80/80 | 2.111733e-10 | 2.0182156e-10 | 9.7123376e-11 | 3.6880508e-11 |
| pglib_opf_case57_ieee | veragrid | pypsa | branch_angle_difference | degrees | 80/80 | 0.17565751 | 0.14223328 | 0.07993515 | 0.022091069 |
| pglib_opf_case57_ieee | veragrid | pypsa | branch_loading | percentage_points | 80/80 | 0.66852178 | 0.53706227 | 0.1732204 | 0.073462511 |
| pglib_opf_case57_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 80/80 | 0.27815519 | 0.2544731 | 0.095039398 | 0.033234099 |
| pglib_opf_case57_ieee__api | matpower | veragrid | branch_loading | percentage_points | 80/80 | 0.96691049 | 0.75172061 | 0.30857797 | 0.12491691 |
| pglib_opf_case57_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 80/80 | 5.0347282e-10 | 3.8766701e-10 | 1.980716e-10 | 6.4806532e-11 |
| pglib_opf_case57_ieee__api | matpower | pypsa | branch_loading | percentage_points | 80/80 | 3.0393892e-09 | 2.3477157e-09 | 1.243264e-09 | 4.0838436e-10 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 80/80 | 0.27815519 | 0.2544731 | 0.095039398 | 0.033234099 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 80/80 | 0.96691049 | 0.75172061 | 0.30857797 | 0.12491691 |
| pglib_opf_case588_sdet | matpower | veragrid | branch_angle_difference | degrees | 686/686 | 0.73167569 | 0.41093459 | 0.066022464 | 0.027518665 |
| pglib_opf_case588_sdet | matpower | veragrid | branch_loading | percentage_points | 686/686 | 7.8684911 | 4.7281128 | 1.4325682 | 0.47414661 |
| pglib_opf_case588_sdet | matpower | pypsa | branch_angle_difference | degrees | 686/686 | 1.0055152e-09 | 5.2301843e-10 | 7.9952406e-11 | 3.3571896e-11 |
| pglib_opf_case588_sdet | matpower | pypsa | branch_loading | percentage_points | 686/686 | 9.9435482e-09 | 5.7975662e-09 | 2.1452435e-09 | 7.5978678e-10 |
| pglib_opf_case588_sdet | veragrid | pypsa | branch_angle_difference | degrees | 686/686 | 0.73167569 | 0.41093459 | 0.066022464 | 0.027518665 |
| pglib_opf_case588_sdet | veragrid | pypsa | branch_loading | percentage_points | 686/686 | 7.8684911 | 4.7281128 | 1.4325682 | 0.47414661 |
| pglib_opf_case588_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 686/686 | 1.2458377 | 0.40845735 | 0.065238728 | 0.024859499 |
| pglib_opf_case588_sdet__api | matpower | veragrid | branch_loading | percentage_points | 686/686 | 23.233648 | 7.670197 | 1.7243805 | 0.59124267 |
| pglib_opf_case588_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 686/686 | 3.7801318e-10 | 3.2349534e-11 | 9.4138031e-12 | 3.6126339e-12 |
| pglib_opf_case588_sdet__api | matpower | pypsa | branch_loading | percentage_points | 686/686 | 6.6044095e-09 | 6.9400343e-10 | 2.3660363e-10 | 9.9128467e-11 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 686/686 | 1.2458377 | 0.40845735 | 0.065238728 | 0.024859499 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 686/686 | 23.233648 | 7.670197 | 1.7243805 | 0.59124267 |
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
| pglib_opf_case60_c | matpower | veragrid | branch_angle_difference | degrees | 88/88 | 6.5080989 | 6.3588916 | 2.9035753 | 0.91772819 |
| pglib_opf_case60_c | matpower | veragrid | branch_loading | percentage_points | 88/88 | 70.21871 | 70.21871 | 26.694296 | 8.7312987 |
| pglib_opf_case60_c | matpower | pypsa | branch_angle_difference | degrees | 88/88 | 9.3566064 | 8.5095744 | 3.0533915 | 1.0245317 |
| pglib_opf_case60_c | matpower | pypsa | branch_loading | percentage_points | 88/88 | 69.984695 | 54.200906 | 42.01937 | 9.6350075 |
| pglib_opf_case60_c | veragrid | pypsa | branch_angle_difference | degrees | 88/88 | 7.6489866 | 7.6302938 | 2.3268547 | 0.86445111 |
| pglib_opf_case60_c | veragrid | pypsa | branch_loading | percentage_points | 88/88 | 89 | 88.7825 | 20.16951 | 8.1050813 |
| pglib_opf_case60_c__api | matpower | veragrid | branch_angle_difference | degrees | 88/88 | 2.7215388 | 2.597254 | 0.70355425 | 0.24777449 |
| pglib_opf_case60_c__api | matpower | veragrid | branch_loading | percentage_points | 88/88 | 31.666542 | 30.220423 | 6.2067491 | 2.4829344 |
| pglib_opf_case60_c__api | matpower | pypsa | branch_angle_difference | degrees | 88/88 | 2.7215388 | 2.597254 | 0.6836764 | 0.24001902 |
| pglib_opf_case60_c__api | matpower | pypsa | branch_loading | percentage_points | 88/88 | 31.666542 | 30.220423 | 5.996007 | 2.4035176 |
| pglib_opf_case60_c__api | veragrid | pypsa | branch_angle_difference | degrees | 88/88 | 0.1286912 | 0.10616657 | 0.041812016 | 0.01013479 |
| pglib_opf_case60_c__api | veragrid | pypsa | branch_loading | percentage_points | 88/88 | 1.0117172 | 1.0117172 | 0.13185137 | 0.085937481 |
| pglib_opf_case6468_rte | matpower | veragrid | branch_angle_difference | degrees | 9000/9000 | 0.7821313 | 0.29330945 | 0.041701789 | 0.017648827 |
| pglib_opf_case6468_rte | matpower | veragrid | branch_loading | percentage_points | 9000/9000 | 1.392454 | 0.44624112 | 0.12202487 | 0.042891158 |
| pglib_opf_case6468_rte | matpower | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte | matpower | pypsa | branch_loading | percentage_points | 9000/9000 | 7.7467348e-09 | 2.2010134e-10 | 2.9551472e-11 | 1.8619757e-11 |
| pglib_opf_case6468_rte | veragrid | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.0467 | 0.65568677 | 0.1056309 | 0.057609657 |
| pglib_opf_case6468_rte | veragrid | pypsa | branch_loading | percentage_points | 9000/9000 | 1.392454 | 0.44624112 | 0.12202487 | 0.042891158 |
| pglib_opf_case6468_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9000/9000 | 2.1917865 | 0.27662176 | 0.045853308 | 0.020335918 |
| pglib_opf_case6468_rte__api | matpower | veragrid | branch_loading | percentage_points | 9000/9000 | 2.2147276 | 0.52614942 | 0.14189197 | 0.050517139 |
| pglib_opf_case6468_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte__api | matpower | pypsa | branch_loading | percentage_points | 9000/9000 | 8.1845173e-07 | 3.9445893e-08 | 3.7522241e-09 | 2.4669687e-09 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.057567 | 0.77568837 | 0.10822148 | 0.059770118 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9000/9000 | 2.2147276 | 0.52614941 | 0.14189197 | 0.050517138 |
| pglib_opf_case6470_rte | matpower | veragrid | branch_angle_difference | degrees | 9005/9005 | 2.7212172 | 0.38785987 | 0.052061631 | 0.022283358 |
| pglib_opf_case6470_rte | matpower | veragrid | branch_loading | percentage_points | 9005/9005 | 13.76064 | 0.71180623 | 0.17562069 | 0.069362797 |
| pglib_opf_case6470_rte | matpower | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte | matpower | pypsa | branch_loading | percentage_points | 9005/9005 | 9.3456183e-09 | 4.409414e-10 | 4.8050453e-11 | 3.065509e-11 |
| pglib_opf_case6470_rte | veragrid | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.375982 | 0.63940158 | 0.10262462 | 0.051409715 |
| pglib_opf_case6470_rte | veragrid | pypsa | branch_loading | percentage_points | 9005/9005 | 13.76064 | 0.71180623 | 0.17562069 | 0.069362797 |
| pglib_opf_case6470_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9005/9005 | 2.3252716 | 0.29063568 | 0.051418511 | 0.021964701 |
| pglib_opf_case6470_rte__api | matpower | veragrid | branch_loading | percentage_points | 9005/9005 | 4.9602477 | 0.6900652 | 0.21074182 | 0.074930666 |
| pglib_opf_case6470_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte__api | matpower | pypsa | branch_loading | percentage_points | 9005/9005 | 3.4549359e-09 | 1.9805128e-10 | 3.7035619e-11 | 1.7264323e-11 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.377662 | 0.6642618 | 0.1036458 | 0.050963072 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9005/9005 | 4.9602477 | 0.6900652 | 0.21074182 | 0.074930666 |
| pglib_opf_case6495_rte | matpower | veragrid | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | veragrid | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | veragrid | pypsa | branch_angle_difference | degrees | 9019/9019 | 15.367439 | 0.7139667 | 0.12428018 | 0.062715742 |
| pglib_opf_case6495_rte | veragrid | pypsa | branch_loading | percentage_points | 9019/9019 | 31.893543 | 0.98705522 | 0.22710469 | 0.10228703 |
| pglib_opf_case6495_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9019/9019 | 3.0655256 | 0.45106393 | 0.059141036 | 0.026355114 |
| pglib_opf_case6495_rte__api | matpower | veragrid | branch_loading | percentage_points | 9019/9019 | 6.3263912 | 0.78083103 | 0.2301243 | 0.083026808 |
| pglib_opf_case6495_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9019/9019 | 15.367439 | 0.56722517 | 0.052102237 | 0.03850972 |
| pglib_opf_case6495_rte__api | matpower | pypsa | branch_loading | percentage_points | 9019/9019 | 1.4204655e-09 | 8.8371399e-11 | 1.1309353e-11 | 6.0729884e-12 |
| pglib_opf_case6495_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9019/9019 | 15.367439 | 0.77906585 | 0.11745747 | 0.060123128 |
| pglib_opf_case6495_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9019/9019 | 6.3263912 | 0.78083103 | 0.2301243 | 0.083026808 |
| pglib_opf_case6515_rte | matpower | veragrid | branch_angle_difference | degrees | 9037/9037 | 7.0996257 | 0.50493416 | 0.065056688 | 0.027291093 |
| pglib_opf_case6515_rte | matpower | veragrid | branch_loading | percentage_points | 9037/9037 | 34.328358 | 1.0637009 | 0.24994462 | 0.10347645 |
| pglib_opf_case6515_rte | matpower | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte | matpower | pypsa | branch_loading | percentage_points | 9037/9037 | 7.4941298e-08 | 5.4237938e-09 | 4.7017963e-10 | 3.0359281e-10 |
| pglib_opf_case6515_rte | veragrid | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.64880455 | 0.10650521 | 0.055374375 |
| pglib_opf_case6515_rte | veragrid | pypsa | branch_loading | percentage_points | 9037/9037 | 34.328358 | 1.0637009 | 0.24994462 | 0.10347645 |
| pglib_opf_case6515_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9037/9037 | 2.1461796 | 0.44008524 | 0.06052364 | 0.027028845 |
| pglib_opf_case6515_rte__api | matpower | veragrid | branch_loading | percentage_points | 9037/9037 | 12.866755 | 1.1680647 | 0.25040125 | 0.1019588 |
| pglib_opf_case6515_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte__api | matpower | pypsa | branch_loading | percentage_points | 9037/9037 | 9.4507691e-10 | 9.1092147e-11 | 1.5666934e-11 | 7.1866538e-12 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.75769303 | 0.10945967 | 0.055828361 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9037/9037 | 12.866755 | 1.1680647 | 0.25040125 | 0.1019588 |
| pglib_opf_case7336_epigrids | matpower | veragrid | branch_angle_difference | degrees | 11519/11519 | 0.045335867 | 0.00074140435 | 1.909108e-05 | 5.7929023e-05 |
| pglib_opf_case7336_epigrids | matpower | veragrid | branch_loading | percentage_points | 11519/11519 | 3.5491045 | 0.045262019 | 0.00092352283 | 0.0030174324 |
| pglib_opf_case7336_epigrids | matpower | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids | matpower | pypsa | branch_loading | percentage_points | 11519/11519 | 6.0708183e-09 | 4.6393062e-10 | 1.6317969e-10 | 6.0789072e-11 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.35783363 | 0.0058519629 | 0.000148222 | 0.00045612712 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | branch_loading | percentage_points | 11519/11519 | 3.5491045 | 0.04526202 | 0.00092352286 | 0.0030174325 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | branch_angle_difference | degrees | 11519/11519 | 0.052131636 | 0.0038278646 | 0.00022844189 | 0.00019835201 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | branch_loading | percentage_points | 11519/11519 | 4.7327534 | 0.26994933 | 0.01071976 | 0.013056889 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | branch_loading | percentage_points | 11519/11519 | 1.1918445e-08 | 7.1086767e-10 | 8.7530516e-11 | 5.1638327e-11 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.3646294 | 0.0076633506 | 0.00025313108 | 0.00054991514 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | branch_loading | percentage_points | 11519/11519 | 4.7327534 | 0.26994933 | 0.01071976 | 0.013056889 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | branch_angle_difference | degrees | 120/120 | 4.9064982 | 4.6965066 | 1.2204798 | 0.58509773 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | branch_loading | percentage_points | 120/120 | 36.100994 | 28.387707 | 6.4302395 | 3.7349774 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | branch_angle_difference | degrees | 120/120 | 7.2547171 | 6.5788591 | 1.4337467 | 0.58427078 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | branch_loading | percentage_points | 120/120 | 43.850632 | 38.07891 | 7.0230277 | 3.8730884 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | branch_angle_difference | degrees | 120/120 | 6.2350811 | 6.1723183 | 1.4787839 | 0.7594067 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | branch_loading | percentage_points | 120/120 | 37.687513 | 37.308148 | 7.7131858 | 4.6463987 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | branch_angle_difference | degrees | 120/120 | 0.33502545 | 0.307492 | 0.20251067 | 0.041485656 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | branch_loading | percentage_points | 120/120 | 0.43352234 | 0.35745122 | 0.23189267 | 0.093156017 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | branch_angle_difference | degrees | 120/120 | 2.5848902e-08 | 2.3631529e-08 | 5.0531144e-09 | 2.1989701e-09 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | branch_loading | percentage_points | 120/120 | 9.1976094e-08 | 8.2377071e-08 | 3.695444e-08 | 1.5167467e-08 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | branch_angle_difference | degrees | 120/120 | 0.33502546 | 0.307492 | 0.20251067 | 0.041485654 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | branch_loading | percentage_points | 120/120 | 0.43352231 | 0.35745123 | 0.23189267 | 0.093156007 |
| pglib_opf_case793_goc | matpower | veragrid | branch_angle_difference | degrees | 913/913 | 0.69326952 | 0.24137222 | 0.032360254 | 0.013804211 |
| pglib_opf_case793_goc | matpower | veragrid | branch_loading | percentage_points | 913/913 | 8.1690153 | 3.6646631 | 0.97291967 | 0.31763381 |
| pglib_opf_case793_goc | matpower | pypsa | branch_angle_difference | degrees | 913/913 | 1.8393713e-09 | 6.8297632e-10 | 9.7124087e-11 | 4.1429558e-11 |
| pglib_opf_case793_goc | matpower | pypsa | branch_loading | percentage_points | 913/913 | 2.1022075e-08 | 9.1585191e-09 | 2.9583504e-09 | 9.543215e-10 |
| pglib_opf_case793_goc | veragrid | pypsa | branch_angle_difference | degrees | 913/913 | 0.69326952 | 0.24137223 | 0.032360254 | 0.013804211 |
| pglib_opf_case793_goc | veragrid | pypsa | branch_loading | percentage_points | 913/913 | 8.1690153 | 3.6646632 | 0.97291968 | 0.31763381 |
| pglib_opf_case793_goc__api | matpower | veragrid | branch_angle_difference | degrees | 913/913 | 0.12794847 | 0.040483709 | 0.008149324 | 0.0030858577 |
| pglib_opf_case793_goc__api | matpower | veragrid | branch_loading | percentage_points | 913/913 | 1.0799531 | 0.59755928 | 0.22524081 | 0.075437762 |
| pglib_opf_case793_goc__api | matpower | pypsa | branch_angle_difference | degrees | 913/913 | 7.7454487e-11 | 3.7348986e-11 | 1.1963852e-11 | 4.0132909e-12 |
| pglib_opf_case793_goc__api | matpower | pypsa | branch_loading | percentage_points | 913/913 | 1.5219541e-09 | 1.0701264e-09 | 3.9305803e-10 | 1.3125815e-10 |
| pglib_opf_case793_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 913/913 | 0.12794847 | 0.040483709 | 0.008149324 | 0.0030858577 |
| pglib_opf_case793_goc__api | veragrid | pypsa | branch_loading | percentage_points | 913/913 | 1.0799531 | 0.59755928 | 0.22524081 | 0.075437762 |
| pglib_opf_case8387_pegase | matpower | veragrid | branch_angle_difference | degrees | 14561/14561 | 28.040298 | 1.3683986 | 0.19224632 | 0.096390953 |
| pglib_opf_case8387_pegase | matpower | veragrid | branch_loading | percentage_points | 14561/14561 | 64.075783 | 8.0824263 | 1.5274745 | 0.65911248 |
| pglib_opf_case8387_pegase | matpower | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.159044 | 2.2581887 | 0.19260647 | 0.12957838 |
| pglib_opf_case8387_pegase | matpower | pypsa | branch_loading | percentage_points | 14561/14561 | 20.995835 | 0.65503948 | 0.013255183 | 0.03678754 |
| pglib_opf_case8387_pegase | veragrid | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.138294 | 2.9935271 | 0.30775968 | 0.17683589 |
| pglib_opf_case8387_pegase | veragrid | pypsa | branch_loading | percentage_points | 14561/14561 | 64.313899 | 7.5875155 | 1.5090018 | 0.63435654 |
| pglib_opf_case8387_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | veragrid | branch_loading | percentage_points | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | branch_loading | percentage_points | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.127686 | 2.4328674 | 0.36410746 | 0.18167086 |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 14561/14561 | 67.837437 | 9.3232058 | 1.702762 | 0.74146399 |
| pglib_opf_case89_pegase | matpower | veragrid | branch_angle_difference | degrees | 210/210 | 0.63203957 | 0.58687658 | 0.39250805 | 0.11395485 |
| pglib_opf_case89_pegase | matpower | veragrid | branch_loading | percentage_points | 210/210 | 2.509995 | 2.0751559 | 1.1826869 | 0.43378698 |
| pglib_opf_case89_pegase | matpower | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13939198 | 1.9498397e-11 | 0.0036188 |
| pglib_opf_case89_pegase | matpower | pypsa | branch_loading | percentage_points | 210/210 | 3.7607961e-10 | 2.5002459e-10 | 1.4532233e-10 | 4.3583243e-11 |
| pglib_opf_case89_pegase | veragrid | pypsa | branch_angle_difference | degrees | 210/210 | 0.63203957 | 0.58687658 | 0.40123557 | 0.11755798 |
| pglib_opf_case89_pegase | veragrid | pypsa | branch_loading | percentage_points | 210/210 | 2.509995 | 2.0751559 | 1.1826869 | 0.43378698 |
| pglib_opf_case89_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 210/210 | 1.6861048 | 1.4786344 | 0.81242983 | 0.30976597 |
| pglib_opf_case89_pegase__api | matpower | veragrid | branch_loading | percentage_points | 210/210 | 20.544305 | 12.807868 | 5.7875541 | 2.1541122 |
| pglib_opf_case89_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13939198 | 5.7837735e-12 | 0.0036188 |
| pglib_opf_case89_pegase__api | matpower | pypsa | branch_loading | percentage_points | 210/210 | 1.2387069e-10 | 8.5118046e-11 | 3.611369e-11 | 1.3921399e-11 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 210/210 | 1.6861048 | 1.4786344 | 0.81242983 | 0.3133691 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 210/210 | 20.544305 | 12.807868 | 5.7875541 | 2.1541122 |
| pglib_opf_case9241_pegase | matpower | veragrid | branch_angle_difference | degrees | 16049/16049 | 2.1232637 | 0.43447166 | 0.12782359 | 0.04222115 |
| pglib_opf_case9241_pegase | matpower | veragrid | branch_loading | percentage_points | 16049/16049 | 19.336732 | 2.9054988 | 0.76293768 | 0.27904662 |
| pglib_opf_case9241_pegase | matpower | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.32255398 | 0.031215356 | 0.0031772365 | 0.0016812745 |
| pglib_opf_case9241_pegase | matpower | pypsa | branch_loading | percentage_points | 16049/16049 | 5.2329234e-09 | 3.1196592e-10 | 4.8316906e-11 | 2.5646184e-11 |
| pglib_opf_case9241_pegase | veragrid | pypsa | branch_angle_difference | degrees | 16049/16049 | 2.1251415 | 0.43473454 | 0.12885927 | 0.04237744 |
| pglib_opf_case9241_pegase | veragrid | pypsa | branch_loading | percentage_points | 16049/16049 | 19.336732 | 2.9054988 | 0.76293768 | 0.27904662 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 16049/16049 | 7.2549966 | 0.43140475 | 0.092038789 | 0.03832517 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | branch_loading | percentage_points | 16049/16049 | 42.367741 | 2.6141442 | 0.55290797 | 0.2435229 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.32255398 | 0.031215356 | 0.0031772365 | 0.0016812745 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | branch_loading | percentage_points | 16049/16049 | 1.060841e-08 | 7.9891905e-10 | 1.5975417e-10 | 6.6517645e-11 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 16049/16049 | 7.2549959 | 0.43354564 | 0.093272458 | 0.038673045 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 16049/16049 | 42.367741 | 2.6141442 | 0.55290797 | 0.2435229 |
| pglib_opf_case9591_goc | matpower | veragrid | branch_angle_difference | degrees | 15915/15915 | 0.030649084 | 0.0004829364 | 7.6670419e-06 | 3.2253014e-05 |
| pglib_opf_case9591_goc | matpower | veragrid | branch_loading | percentage_points | 15915/15915 | 0.20057537 | 0.0061630726 | 0.00012665732 | 0.00032060214 |
| pglib_opf_case9591_goc | matpower | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.0762565 | 0.19038092 | 0.010923474 | 0.010089528 |
| pglib_opf_case9591_goc | matpower | pypsa | branch_loading | percentage_points | 15915/15915 | 1.5123821e-07 | 5.5416362e-09 | 1.1439845e-09 | 5.2686884e-10 |
| pglib_opf_case9591_goc | veragrid | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.0762556 | 0.19037258 | 0.010921637 | 0.01006751 |
| pglib_opf_case9591_goc | veragrid | pypsa | branch_loading | percentage_points | 15915/15915 | 0.20057537 | 0.0061630733 | 0.00012665826 | 0.00032060221 |
| pglib_opf_case9591_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.076251 | 0.19035963 | 0.010948529 | 0.010083264 |
| pglib_opf_case9591_goc__api | veragrid | pypsa | branch_loading | percentage_points | 15915/15915 | 0.34808792 | 0.0038828059 | 0.00032270635 | 0.00041152156 |