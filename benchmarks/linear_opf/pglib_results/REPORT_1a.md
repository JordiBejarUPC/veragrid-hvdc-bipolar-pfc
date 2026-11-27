# Snapshot economic dispatch: 1a

Only grids with fewer than 10000 buses are included. Runs were stopped at the user's request; this report uses saved checkpoints.

Scope: base and API AC cases only. SAD and AC/DC cases are excluded.

MATPOWER uses MIPS with step-size control enabled and a 500-iteration limit. Original baseline checkpoints are preserved. Actual iterations and termination codes are recorded in summary_1a.csv.

Constraint caveat: PyPSA and VeraGrid model adapters do not enforce the source branch ANGMIN/ANGMAX limits equivalently to MATPOWER. Differences are diagnostic, not proof of solver error. VeraGrid permits penalized load shedding and thermal violations.

Native DC formulations, with losses, quadratic costs and contingencies disabled. Failed solves have no accepted numeric results.

Detailed branch loading and angle differences are in each engine's `*_1a_branches.csv`; generation, demand, served demand and generation cost per bus are in `*_1a_buses.csv`.

Generation cost uses source linear/constant coefficients. VeraGrid total cost is its logged objective including native penalties, converted from the per-unit objective by baseMVA. Other tools have hard constraints and no added shedding. Equal-cost alternatives and native constraint differences must be considered before calling a difference a solver error.

## Saved outcomes

| Tool | Cases | Optimal | Other completed | Pending |
|---|---:|---:|---:|---:|
| veragrid | 114 | 114 | 0 | 0 |
| pypsa | 114 | 111 | 3 | 0 |
| matpower | 114 | 99 | 15 | 0 |
## Physical audit flags

Thresholds: nodal residual > 0.001 MW; loading > 100.0001%; source angle limit violation > 0.0001 degrees; shedding > 0.001 MW. These are diagnostic thresholds, not solver settings.

| Tool | Balance flags | Overload flags | Angle flags | Shedding flags |
|---|---:|---:|---:|---:|
| veragrid | 14 | 0 | 6 | 3 |
| pypsa | 0 | 0 | 5 | 0 |
| matpower | 0 | 0 | 0 | 0 |

## MATPOWER step-control experiment

MIPS step control was enabled with a 500-iteration limit, keeping physical limits and tolerances unchanged. The original baseline reported 68 optimal cases. The trial reported 100 optimal cases; 32 previously unsuccessful cases recovered; 0 previously successful cases regressed; 0 trial cases remain unfinished. These are native statuses: the report separately rejects 1 selected result sets containing NaN or infinity, so accepted optimal counts can be smaller. No missing trial result is replaced silently with a baseline result. The main tables use the MATPOWER configuration stated above; the separate matpower_step_control_500_comparison.csv contains original baseline status, trial status and actual iterations per case.


## Physical residual cases

Large residuals need model/import or result-mapping investigation; a native optimal status alone does not validate the source equations.

| Case | Tool | Maximum nodal residual (MW) | Maximum branch-equation residual (MW) | Angle violation (degrees) | Shedding (MW) |
|---|---|---:|---:|---:|---:|
| pglib_opf_case118_ieee | veragrid | 6.2812e-12 | 23.4583 | 0 | 0 |
| pglib_opf_case118_ieee__api | veragrid | 1.02318e-12 | 24.6311 | 0 | 0 |
| pglib_opf_case1354_pegase | veragrid | 1.89459e-10 | 35.9036 | 0 | 0 |
| pglib_opf_case1354_pegase | pypsa | 1.64732e-10 | 22.362 | 0 | 0 |
| pglib_opf_case1354_pegase__api | veragrid | 8.97842e-11 | 41.5703 | 0 | 0 |
| pglib_opf_case1354_pegase__api | pypsa | 1.98554e-10 | 22.362 | 0 | 0 |
| pglib_opf_case14_ieee | veragrid | 3.76588e-13 | 3.08375 | 0 | 0 |
| pglib_opf_case14_ieee__api | veragrid | 2.27374e-13 | 5.9442 | 0 | 0 |
| pglib_opf_case162_ieee_dtc | veragrid | 7.89129e-11 | 43.3462 | 0 | 0 |
| pglib_opf_case162_ieee_dtc__api | veragrid | 1.43352e-11 | 48.0769 | 0 | 0 |
| pglib_opf_case179_goc | veragrid | 1.25397e-10 | 351.609 | 0 | 0 |
| pglib_opf_case179_goc__api | veragrid | 6.11635e-11 | 743.899 | 0 | 0 |
| pglib_opf_case1803_snem | veragrid | 1.27639e-09 | 44.6284 | 0 | 0 |
| pglib_opf_case1803_snem__api | veragrid | 2.73644e-10 | 34.3135 | 15.0927 | 0 |
| pglib_opf_case1888_rte | veragrid | 2.9047e-10 | 113.265 | 0 | 0 |
| pglib_opf_case1888_rte | pypsa | 1.88493e-09 | 51227.2 | 0 | 0 |
| pglib_opf_case1888_rte__api | veragrid | 3.86319e-09 | 130.301 | 0 | 0 |
| pglib_opf_case1888_rte__api | pypsa | 1.87697e-10 | 51227.2 | 0 | 0 |
| pglib_opf_case1951_rte | veragrid | 5.0386e-10 | 126.759 | 0 | 0 |
| pglib_opf_case1951_rte | pypsa | 2.63611e-11 | 51227.2 | 0 | 0 |
| pglib_opf_case1951_rte__api | veragrid | 1.31772e-09 | 141.349 | 0 | 3.51605 |
| pglib_opf_case197_snem | veragrid | 2.72848e-12 | 14.9986 | 0 | 0 |
| pglib_opf_case197_snem__api | veragrid | 3.9968e-13 | 13.8321 | 0 | 0 |
| pglib_opf_case2000_goc | veragrid | 3.43522e-09 | 49.5698 | 0 | 0 |
| pglib_opf_case2000_goc__api | veragrid | 4.06537e-09 | 64.4407 | 0 | 0 |
| pglib_opf_case2312_goc | veragrid | 9.5449e-09 | 4.97578 | 0 | 0 |
| pglib_opf_case2312_goc__api | veragrid | 1.19286e-10 | 5.07921 | 0 | 0 |
| pglib_opf_case2383wp_k | veragrid | 2.36346e-09 | 31.1304 | 0 | 0 |
| pglib_opf_case2383wp_k | pypsa | 9.52696e-11 | 114.31 | 0 | 0 |
| pglib_opf_case2383wp_k__api | veragrid | 4.1527e-10 | 16.5229 | 0 | 0 |
| pglib_opf_case2383wp_k__api | pypsa | 3.50937e-10 | 114.31 | 0 | 0 |
| pglib_opf_case24_ieee_rts | veragrid | 3.46745e-12 | 6.19288 | 0 | 0 |
| pglib_opf_case24_ieee_rts__api | veragrid | 1.98952e-12 | 8.43134 | 0 | 0 |
| pglib_opf_case2736sp_k | veragrid | 7.86557e-10 | 34.5726 | 0 | 0 |
| pglib_opf_case2736sp_k | pypsa | 8.64375e-11 | 109.2 | 0 | 0 |
| pglib_opf_case2736sp_k__api | veragrid | 9.61932e-08 | 32.3534 | 0 | 0 |
| pglib_opf_case2736sp_k__api | pypsa | 5.79163e-11 | 109.2 | 0 | 0 |
| pglib_opf_case2737sop_k | veragrid | 0.013 | 12.9318 | 0 | 0 |
| pglib_opf_case2737sop_k | pypsa | 9.2534e-11 | 105.813 | 0 | 0 |
| pglib_opf_case2737sop_k__api | veragrid | 0.013 | 33.4457 | 0 | 0 |
| pglib_opf_case2737sop_k__api | pypsa | 1.53488e-10 | 105.813 | 0 | 0 |
| pglib_opf_case2742_goc | veragrid | 3.40294e-08 | 9.19523 | 0 | 0 |
| pglib_opf_case2742_goc | pypsa | 5.08887e-09 | 2981.17 | 0 | 0 |
| pglib_opf_case2742_goc__api | veragrid | 6.67417e-09 | 15.9017 | 0 | 0 |
| pglib_opf_case2742_goc__api | pypsa | 2.26397e-09 | 2981.17 | 0 | 0 |
| pglib_opf_case2746wop_k | veragrid | 1.089 | 16.2554 | 0 | 0 |
| pglib_opf_case2746wop_k | pypsa | 1.098e-10 | 18.7985 | 0 | 0 |
| pglib_opf_case2746wop_k__api | veragrid | 1.089 | 9.97675 | 0 | 0 |
| pglib_opf_case2746wop_k__api | pypsa | 4.18652e-11 | 18.7985 | 0 | 0 |
| pglib_opf_case2746wp_k | veragrid | 4.67438e-10 | 27.8406 | 0 | 0 |
| pglib_opf_case2746wp_k | pypsa | 6.69317e-10 | 18.8321 | 0 | 0 |
| pglib_opf_case2746wp_k__api | veragrid | 1.01132e-09 | 24.0248 | 0 | 0 |
| pglib_opf_case2746wp_k__api | pypsa | 1.2316e-09 | 18.8321 | 0 | 0 |
| pglib_opf_case2848_rte | veragrid | 1.18655e-09 | 113.012 | 0 | 0 |
| pglib_opf_case2848_rte | pypsa | 3.04794e-10 | 24080.3 | 0 | 0 |
| pglib_opf_case2848_rte__api | veragrid | 4.6289e-10 | 143.441 | 0 | 0 |
| pglib_opf_case2848_rte__api | pypsa | 1.87374e-09 | 24080.3 | 0 | 0 |
| pglib_opf_case2853_sdet | veragrid | 1.16071e-09 | 18.0471 | 0 | 0 |
| pglib_opf_case2853_sdet | pypsa | 7.83928e-10 | 30.2218 | 0 | 0 |
| pglib_opf_case2853_sdet__api | veragrid | 9.43601e-10 | 19.2797 | 0 | 0 |
| pglib_opf_case2853_sdet__api | pypsa | 1.64349e-10 | 30.2218 | 0 | 0 |
| pglib_opf_case2868_rte | veragrid | 4.57931e-10 | 126.759 | 0 | 0 |
| pglib_opf_case2868_rte | pypsa | 7.9817e-09 | 24080.3 | 0 | 0 |
| pglib_opf_case2868_rte__api | veragrid | 5.93275e-10 | 137.217 | 0 | 4.81941 |
| pglib_opf_case2869_pegase | veragrid | 0.447839 | 63.4456 | 0 | 0 |
| pglib_opf_case2869_pegase | pypsa | 1.04738e-10 | 68.0145 | 0 | 0 |
| pglib_opf_case2869_pegase__api | veragrid | 0.447839 | 73.8245 | 0 | 0 |
| pglib_opf_case2869_pegase__api | pypsa | 3.61069e-10 | 68.0145 | 0 | 0 |
| pglib_opf_case300_ieee | veragrid | 0.14 | 57.6355 | 0 | 0 |
| pglib_opf_case300_ieee | pypsa | 7.27596e-12 | 945.536 | 0 | 0 |
| pglib_opf_case300_ieee__api | veragrid | 0.14 | 62.0187 | 0 | 0 |
| pglib_opf_case300_ieee__api | pypsa | 1.7053e-12 | 945.536 | 0 | 0 |
| pglib_opf_case3012wp_k | veragrid | 3.03011e-09 | 41.752 | 0 | 0 |
| pglib_opf_case3012wp_k__api | veragrid | 2.3663e-08 | 23.2528 | 0 | 0 |
| pglib_opf_case3022_goc | veragrid | 1.48187e-07 | 8.52508 | 0 | 0 |
| pglib_opf_case3022_goc | pypsa | 5.19478e-10 | 2066.09 | 0 | 0 |
| pglib_opf_case3022_goc__api | veragrid | 3.69344e-09 | 9.85149 | 0 | 0 |
| pglib_opf_case3022_goc__api | pypsa | 1.14466e-09 | 2066.09 | 0 | 0 |
| pglib_opf_case30_ieee | veragrid | 5.11591e-13 | 3.02595 | 0 | 0 |
| pglib_opf_case30_ieee__api | veragrid | 9.09495e-13 | 4.98874 | 0 | 0 |
| pglib_opf_case3120sp_k | veragrid | 1.19571e-09 | 38.8575 | 0 | 0 |
| pglib_opf_case3120sp_k__api | veragrid | 4.18063e-09 | 26.3541 | 0 | 0 |
| pglib_opf_case3375wp_k | veragrid | 6.06935e-08 | 58.5881 | 0 | 0 |
| pglib_opf_case3375wp_k | pypsa | 8.36424e-11 | 330.357 | 0 | 0 |
| pglib_opf_case3375wp_k__api | veragrid | 4.8031e-09 | 33.4659 | 0 | 0 |
| pglib_opf_case3375wp_k__api | pypsa | 1.35955e-10 | 330.357 | 0 | 0 |
| pglib_opf_case39_epri | veragrid | 3.73745e-12 | 47.4299 | 0 | 0 |
| pglib_opf_case39_epri__api | veragrid | 2.98286e-11 | 97.7939 | 0 | 0 |
| pglib_opf_case4020_goc | veragrid | 1.2103e-07 | 8.788 | 0 | 0 |
| pglib_opf_case4020_goc | pypsa | 1.55336e-07 | 396.077 | 0 | 0 |
| pglib_opf_case4020_goc__api | veragrid | 1.67506e-08 | 13.1301 | 0 | 0.958888 |
| pglib_opf_case4020_goc__api | pypsa | 3.6781e-08 | 396.077 | 0 | 0 |
| pglib_opf_case4619_goc | veragrid | 6.76511e-08 | 16.4926 | 0 | 0 |
| pglib_opf_case4619_goc | pypsa | 2.09104e-09 | 1026.5 | 0 | 0 |
| pglib_opf_case4619_goc__api | veragrid | 8.58164e-07 | 22.8944 | 2.08762 | 0 |
| pglib_opf_case4619_goc__api | pypsa | 1.38979e-08 | 1026.5 | 1.955 | 0 |
| pglib_opf_case4661_sdet | veragrid | 3.76494e-09 | 38.8575 | 0 | 0 |
| pglib_opf_case4661_sdet__api | veragrid | 2.79258e-08 | 41.656 | 0 | 0 |
| pglib_opf_case4837_goc | veragrid | 8.4588e-07 | 3.01535 | 0 | 0 |
| pglib_opf_case4837_goc | pypsa | 6.77581e-08 | 237.243 | 0 | 0 |
| pglib_opf_case4837_goc__api | veragrid | 2.69445e-07 | 9.61972 | 22.3265 | 0 |
| pglib_opf_case4837_goc__api | pypsa | 4.33984e-07 | 237.243 | 22.3865 | 0 |
| pglib_opf_case4917_goc | veragrid | 2.80938e-08 | 27.8603 | 0 | 0 |
| pglib_opf_case4917_goc | pypsa | 1.29328e-08 | 1824.86 | 0 | 0 |
| pglib_opf_case4917_goc__api | veragrid | 2.88396e-09 | 26.0297 | 0 | 0 |
| pglib_opf_case4917_goc__api | pypsa | 2.27971e-10 | 1824.86 | 0 | 0 |
| pglib_opf_case500_goc | veragrid | 4.58499e-10 | 55.4603 | 0 | 0 |
| pglib_opf_case500_goc__api | veragrid | 6.71321e-11 | 72.0986 | 0 | 0 |
| pglib_opf_case57_ieee | veragrid | 6.34159e-13 | 3.40202 | 0 | 0 |
| pglib_opf_case57_ieee__api | veragrid | 1.59872e-12 | 6.63268 | 0 | 0 |
| pglib_opf_case588_sdet | veragrid | 1.17154e-10 | 26.1203 | 0 | 0 |
| pglib_opf_case588_sdet__api | veragrid | 7.62057e-11 | 32.1778 | 0 | 0 |
| pglib_opf_case60_c | veragrid | 1.07434e-11 | 14.5003 | 0 | 0 |
| pglib_opf_case60_c__api | veragrid | 5.74119e-12 | 34.248 | 1.25524 | 0 |
| pglib_opf_case60_c__api | pypsa | 2.50111e-12 | 1.1255e-11 | 1.25072 | 0 |
| pglib_opf_case6468_rte | veragrid | 1.93688e-09 | 126.759 | 0 | 0 |
| pglib_opf_case6468_rte | pypsa | 3.15337e-09 | 50852.1 | 0 | 0 |
| pglib_opf_case6468_rte__api | veragrid | 5.27416e-08 | 152.566 | 0 | 0 |
| pglib_opf_case6468_rte__api | pypsa | 1.78503e-09 | 50852.1 | 0 | 0 |
| pglib_opf_case6470_rte | veragrid | 3.36797e-09 | 126.759 | 0 | 0 |
| pglib_opf_case6470_rte | pypsa | 2.82177e-09 | 50834.3 | 0 | 0 |
| pglib_opf_case6470_rte__api | veragrid | 4.82285e-09 | 155.518 | 0 | 0 |
| pglib_opf_case6470_rte__api | pypsa | 1.59681e-09 | 50834.3 | 0 | 0 |
| pglib_opf_case6495_rte | veragrid | 4.23867e-09 | 126.759 | 0 | 0 |
| pglib_opf_case6495_rte | pypsa | 6.93115e-09 | 50834.4 | 0 | 0 |
| pglib_opf_case6495_rte__api | veragrid | 7.08178e-09 | 133.843 | 0 | 0 |
| pglib_opf_case6495_rte__api | pypsa | 4.99813e-09 | 50834.4 | 0 | 0 |
| pglib_opf_case6515_rte | veragrid | 2.44589e-09 | 126.759 | 0 | 0 |
| pglib_opf_case6515_rte | pypsa | 2.80146e-07 | 50834.3 | 0 | 0 |
| pglib_opf_case6515_rte__api | veragrid | 4.32421e-09 | 138.566 | 0 | 0 |
| pglib_opf_case6515_rte__api | pypsa | 5.84056e-09 | 50834.3 | 0 | 0 |
| pglib_opf_case7336_epigrids | veragrid | 1.4992e-08 | 14.6728 | 0 | 0 |
| pglib_opf_case7336_epigrids | pypsa | 9.47958e-10 | 45.611 | 0 | 0 |
| pglib_opf_case7336_epigrids__api | veragrid | 2.41623e-08 | 19.1455 | 0 | 0 |
| pglib_opf_case7336_epigrids__api | pypsa | 1.77354e-09 | 45.611 | 0 | 0 |
| pglib_opf_case73_ieee_rts | veragrid | 2.33058e-12 | 4.60475 | 0 | 0 |
| pglib_opf_case73_ieee_rts__api | veragrid | 6.36646e-12 | 8.09171 | 0 | 0 |
| pglib_opf_case793_goc | veragrid | 2.22377e-08 | 4.4996 | 0 | 0 |
| pglib_opf_case793_goc__api | veragrid | 1.61833e-10 | 5.91915 | 0 | 0 |
| pglib_opf_case8387_pegase | veragrid | 0.715884 | 122.481 | 28.0403 | 0 |
| pglib_opf_case8387_pegase | pypsa | 2.27956e-08 | 2774.67 | 10.8897 | 0 |
| pglib_opf_case8387_pegase__api | veragrid | 0.715884 | 224.934 | 22.1426 | 0 |
| pglib_opf_case8387_pegase__api | pypsa | 4.88332e-07 | 2774.67 | 20.7974 | 0 |
| pglib_opf_case89_pegase | veragrid | 0.447839 | 29.9548 | 0 | 0 |
| pglib_opf_case89_pegase | pypsa | 1.00044e-11 | 48.218 | 0 | 0 |
| pglib_opf_case89_pegase__api | veragrid | 0.447839 | 35.4691 | 0 | 0 |
| pglib_opf_case89_pegase__api | pypsa | 1.61435e-11 | 48.218 | 0 | 0 |
| pglib_opf_case9241_pegase | veragrid | 0.684311 | 77.1518 | 0 | 0 |
| pglib_opf_case9241_pegase | pypsa | 4.34887e-08 | 68.0145 | 0 | 0 |
| pglib_opf_case9241_pegase__api | veragrid | 0.684311 | 86.4176 | 0 | 0 |
| pglib_opf_case9241_pegase__api | pypsa | 1.5869e-08 | 68.0145 | 0 | 0 |
| pglib_opf_case9591_goc | veragrid | 2.06657e-05 | 1.32706 | 0 | 0 |
| pglib_opf_case9591_goc | pypsa | 2.39561e-07 | 232.519 | 0 | 0 |
| pglib_opf_case9591_goc__api | veragrid | 1.16812e-06 | 1.23451 | 0 | 0 |
| pglib_opf_case9591_goc__api | pypsa | 1.86073e-06 | 232.519 | 0 | 0 |
## Largest generation-cost discrepancies

Gaps are absolute differences divided by the first tool's absolute generation cost (minimum denominator 1). Penalty-inclusive total costs are listed separately in summary_1a.csv.

| Case | First | Second | Cost gap (%) | Flow difference (MW) | Angle difference (degrees) |
|---|---|---|---:|---:|---:|
| pglib_opf_case89_pegase__api | pypsa | veragrid | 3.67916 | 294.811 | 1.6861 |
| pglib_opf_case89_pegase__api | matpower | veragrid | 3.67916 | 294.811 | 1.6861 |
| pglib_opf_case2742_goc__api | pypsa | veragrid | 1.81807 | 89.5148 | 28.8278 |
| pglib_opf_case2742_goc__api | matpower | veragrid | 1.81807 | 89.5148 | 1.79231 |
| pglib_opf_case4619_goc__api | pypsa | veragrid | 0.615948 | 414.102 | 9.2313 |
| pglib_opf_case4020_goc__api | pypsa | veragrid | 0.463329 | 221.052 | 5.82531 |
| pglib_opf_case3120sp_k__api | pypsa | veragrid | 0.302505 | 26.9745 | 0.491803 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | 0.232945 | 36.1611 | 0.471629 |
| pglib_opf_case162_ieee_dtc__api | pypsa | veragrid | 0.232945 | 36.1611 | 0.471629 |
| pglib_opf_case8387_pegase | matpower | pypsa | 0.221557 | 126.48 | 33.159 |
| pglib_opf_case8387_pegase | pypsa | veragrid | 0.203879 | 522.638 | 33.1383 |
| pglib_opf_case6515_rte | matpower | veragrid | 0.191514 | 92 | 7.09963 |
| pglib_opf_case6515_rte | pypsa | veragrid | 0.191514 | 92 | 15.3673 |
| pglib_opf_case60_c__api | matpower | veragrid | 0.181413 | 253.332 | 2.72154 |
| pglib_opf_case60_c__api | matpower | pypsa | 0.178924 | 253.332 | 2.72154 |
## Unsuccessful attempts

| Case | Tool | Status | Detail |
|---|---|---|---|
| pglib_opf_case1803_snem__api | pypsa | error | Traceback (most recent call last):   File "C:\Users\nuagb\Documents\eRoots\VeraGrid_Private\VeraGrid\benchmarks\linear_opf\run_pglib_benchmark.py", line 411, in run     status, message, arrays = solve_pypsa(data, network, study)                               ~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^   File "C:\Users\nuagb\Documents\eRoots\VeraGrid_Private\VeraGrid\benchmarks\linear_opf\run_pglib_benchmark.py", line 331, in solve_pypsa     status = network.optimize.solve_model(solver_name="highs", io_api="direct", log_to_console=False)   File "C:\Users\nuagb\Documents\eRoots\VeraGrid_Private\VeraGrid\b |
| pglib_opf_case1803_snem__api | matpower | invalid_results | Native solver reported optimal, but result arrays contain NaN or infinity; numeric comparisons excluded. [] |
| pglib_opf_case1951_rte__api | pypsa | not_solved | ('warning', 'infeasible') |
| pglib_opf_case1951_rte__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case200_activ__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case2853_sdet__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case2868_rte__api | pypsa | not_solved | ('warning', 'infeasible') |
| pglib_opf_case2868_rte__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case3120sp_k__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case3970_goc__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case4020_goc__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case4601_goc__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case4619_goc__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case4661_sdet__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case4917_goc__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case6495_rte | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case8387_pegase__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |
| pglib_opf_case9591_goc__api | matpower | not_solved | MATPOWER solver did not converge; do not interpret native arrays as a feasible dispatch. |


## Three-tool comparison

Every generator, load and branch is aligned by its canonical MATPOWER row and model name. The linked CSV tables contain MATPOWER, VeraGrid and PyPSA values side by side, plus signed pairwise differences. Blank values mean no accepted finite result; they never mean zero. Component rows refer to the canonical imported model, including parallel branches and multiple generators on the same bus.

MATPOWER source demand is aggregated per bus, so a load here means the single load constructed from that bus's PD/QD fields. Served active load is reconstructed from input demand minus saved shedding, rather than independently metered output. Bus shunt GS is shown separately and is not counted as a demand device. Reactive demand is input context only for this DC study.

Branch angles use theta_from minus theta_to in degrees. Loading uses 100 times max(abs(P_from), abs(P_to)) divided by source RATE_A; unrated branches have blank percentages. Loading differences are percentage points. Generator power and active load are MW. Generation cost is the sum of source linear and constant generator costs; system cost includes VeraGrid's native penalties. MATPOWER/PyPSA have no added shedding or overload penalties in this study, so their system and generation costs coincide. No elapsed-time energy scaling is applied.

[Download all case costs side by side](costs_comparison_1a.csv). Solver statuses and physical audit flags are in [summary_1a.csv](summary_1a.csv).

| Case | MATPOWER generation cost | VeraGrid generation cost | PyPSA generation cost | MATPOWER system cost | VeraGrid system cost | PyPSA system cost | Component comparisons |
|---|---:|---:|---:|---:|---:|---:|---|
| pglib_opf_case118_ieee | 93132.679 | 93152.377 | 93132.679 | 93132.679 | 93152.377 | 93132.679 | [Generators](pglib_opf_case118_ieee/generators_comparison_1a.csv), [Loads](pglib_opf_case118_ieee/loads_comparison_1a.csv), [Branches](pglib_opf_case118_ieee/branches_comparison_1a.csv) |
| pglib_opf_case118_ieee__api | 234168.63 | 234165.15 | 234168.63 | 234168.63 | 234165.15 | 234168.63 | [Generators](pglib_opf_case118_ieee__api/generators_comparison_1a.csv), [Loads](pglib_opf_case118_ieee__api/loads_comparison_1a.csv), [Branches](pglib_opf_case118_ieee__api/branches_comparison_1a.csv) |
| pglib_opf_case1354_pegase | 1218096.9 | 1218029.8 | 1218096.9 | 1218096.9 | 1218029.8 | 1218096.9 | [Generators](pglib_opf_case1354_pegase/generators_comparison_1a.csv), [Loads](pglib_opf_case1354_pegase/loads_comparison_1a.csv), [Branches](pglib_opf_case1354_pegase/branches_comparison_1a.csv) |
| pglib_opf_case1354_pegase__api | 1558786.7 | 1559187.2 | 1558786.7 | 1558786.7 | 1559187.2 | 1558786.7 | [Generators](pglib_opf_case1354_pegase__api/generators_comparison_1a.csv), [Loads](pglib_opf_case1354_pegase__api/loads_comparison_1a.csv), [Branches](pglib_opf_case1354_pegase__api/branches_comparison_1a.csv) |
| pglib_opf_case14_ieee | 2051.5263 | 2051.5263 | 2051.5263 | 2051.5263 | 2051.5263 | 2051.5263 | [Generators](pglib_opf_case14_ieee/generators_comparison_1a.csv), [Loads](pglib_opf_case14_ieee/loads_comparison_1a.csv), [Branches](pglib_opf_case14_ieee/branches_comparison_1a.csv) |
| pglib_opf_case14_ieee__api | 4664.3575 | 4664.3575 | 4664.3575 | 4664.3575 | 4664.3575 | 4664.3575 | [Generators](pglib_opf_case14_ieee__api/generators_comparison_1a.csv), [Loads](pglib_opf_case14_ieee__api/loads_comparison_1a.csv), [Branches](pglib_opf_case14_ieee__api/branches_comparison_1a.csv) |
| pglib_opf_case162_ieee_dtc | 101268.29 | 101172.43 | 101268.29 | 101268.29 | 101172.43 | 101268.29 | [Generators](pglib_opf_case162_ieee_dtc/generators_comparison_1a.csv), [Loads](pglib_opf_case162_ieee_dtc/loads_comparison_1a.csv), [Branches](pglib_opf_case162_ieee_dtc/branches_comparison_1a.csv) |
| pglib_opf_case162_ieee_dtc__api | 111746.51 | 111486.2 | 111746.51 | 111746.51 | 111486.2 | 111746.51 | [Generators](pglib_opf_case162_ieee_dtc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case162_ieee_dtc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case162_ieee_dtc__api/branches_comparison_1a.csv) |
| pglib_opf_case179_goc | 751888.45 | 751888.14 | 751888.45 | 751888.45 | 751888.14 | 751888.45 | [Generators](pglib_opf_case179_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case179_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case179_goc/branches_comparison_1a.csv) |
| pglib_opf_case179_goc__api | 1813442.6 | 1813447.9 | 1813442.6 | 1813442.6 | 1813447.9 | 1813442.6 | [Generators](pglib_opf_case179_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case179_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case179_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case1803_snem | 88005.267 | 88077.437 | 88005.267 | 88005.267 | 88077.437 | 88005.267 | [Generators](pglib_opf_case1803_snem/generators_comparison_1a.csv), [Loads](pglib_opf_case1803_snem/loads_comparison_1a.csv), [Branches](pglib_opf_case1803_snem/branches_comparison_1a.csv) |
| pglib_opf_case1803_snem__api | N/A | 64003.511 | N/A | N/A | 64003.511 | N/A | [Generators](pglib_opf_case1803_snem__api/generators_comparison_1a.csv), [Loads](pglib_opf_case1803_snem__api/loads_comparison_1a.csv), [Branches](pglib_opf_case1803_snem__api/branches_comparison_1a.csv) |
| pglib_opf_case1888_rte | 1352871.8 | 1352871.8 | 1352871.8 | 1352871.8 | 1352871.8 | 1352871.8 | [Generators](pglib_opf_case1888_rte/generators_comparison_1a.csv), [Loads](pglib_opf_case1888_rte/loads_comparison_1a.csv), [Branches](pglib_opf_case1888_rte/branches_comparison_1a.csv) |
| pglib_opf_case1888_rte__api | 1961466 | 1961465.7 | 1961466 | 1961466 | 1961465.7 | 1961466 | [Generators](pglib_opf_case1888_rte__api/generators_comparison_1a.csv), [Loads](pglib_opf_case1888_rte__api/loads_comparison_1a.csv), [Branches](pglib_opf_case1888_rte__api/branches_comparison_1a.csv) |
| pglib_opf_case1951_rte | 2031627.9 | 2031627.9 | 2031627.9 | 2031627.9 | 2031627.9 | 2031627.9 | [Generators](pglib_opf_case1951_rte/generators_comparison_1a.csv), [Loads](pglib_opf_case1951_rte/loads_comparison_1a.csv), [Branches](pglib_opf_case1951_rte/branches_comparison_1a.csv) |
| pglib_opf_case1951_rte__api | N/A | 2413278.5 | N/A | N/A | 2448439.1 | N/A | [Generators](pglib_opf_case1951_rte__api/generators_comparison_1a.csv), [Loads](pglib_opf_case1951_rte__api/loads_comparison_1a.csv), [Branches](pglib_opf_case1951_rte__api/branches_comparison_1a.csv) |
| pglib_opf_case197_snem | 1.4741035 | 1.4741035 | 1.4741035 | 1.4741035 | 1.4741035 | 1.4741035 | [Generators](pglib_opf_case197_snem/generators_comparison_1a.csv), [Loads](pglib_opf_case197_snem/loads_comparison_1a.csv), [Branches](pglib_opf_case197_snem/branches_comparison_1a.csv) |
| pglib_opf_case197_snem__api | 15706.859 | 15706.859 | 15706.859 | 15706.859 | 15706.859 | 15706.859 | [Generators](pglib_opf_case197_snem__api/generators_comparison_1a.csv), [Loads](pglib_opf_case197_snem__api/loads_comparison_1a.csv), [Branches](pglib_opf_case197_snem__api/branches_comparison_1a.csv) |
| pglib_opf_case2000_goc | 844990.16 | 844987.73 | 844990.16 | 844990.16 | 715810.65 | 844990.16 | [Generators](pglib_opf_case2000_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case2000_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case2000_goc/branches_comparison_1a.csv) |
| pglib_opf_case2000_goc__api | 1273563.3 | 1273539.7 | 1273563.3 | 1273563.3 | 1144362.6 | 1273563.3 | [Generators](pglib_opf_case2000_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2000_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2000_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case200_activ | 27393.311 | 27393.31 | 27393.31 | 27393.311 | 1420366.9 | 27393.31 | [Generators](pglib_opf_case200_activ/generators_comparison_1a.csv), [Loads](pglib_opf_case200_activ/loads_comparison_1a.csv), [Branches](pglib_opf_case200_activ/branches_comparison_1a.csv) |
| pglib_opf_case200_activ__api | N/A | 39989.76 | 39989.76 | N/A | 1432963.3 | 39989.76 | [Generators](pglib_opf_case200_activ__api/generators_comparison_1a.csv), [Loads](pglib_opf_case200_activ__api/loads_comparison_1a.csv), [Branches](pglib_opf_case200_activ__api/branches_comparison_1a.csv) |
| pglib_opf_case2312_goc | 434225.14 | 434249.04 | 434225.14 | 434225.14 | 36048959 | 434225.14 | [Generators](pglib_opf_case2312_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case2312_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case2312_goc/branches_comparison_1a.csv) |
| pglib_opf_case2312_goc__api | 571860.06 | 572117.87 | 571860.06 | 571860.06 | 36186828 | 571860.06 | [Generators](pglib_opf_case2312_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2312_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2312_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case2383wp_k | 1796340.1 | 1799050.2 | 1796340.1 | 1796340.1 | 1799050.2 | 1796340.1 | [Generators](pglib_opf_case2383wp_k/generators_comparison_1a.csv), [Loads](pglib_opf_case2383wp_k/loads_comparison_1a.csv), [Branches](pglib_opf_case2383wp_k/branches_comparison_1a.csv) |
| pglib_opf_case2383wp_k__api | 279125.83 | 279125.82 | 279125.82 | 279125.83 | 279125.83 | 279125.82 | [Generators](pglib_opf_case2383wp_k__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2383wp_k__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2383wp_k__api/branches_comparison_1a.csv) |
| pglib_opf_case240_pserc | 3270857.3 | 3270857.3 | 3270857.3 | 3270857.3 | 3270857.3 | 3270857.3 | [Generators](pglib_opf_case240_pserc/generators_comparison_1a.csv), [Loads](pglib_opf_case240_pserc/loads_comparison_1a.csv), [Branches](pglib_opf_case240_pserc/branches_comparison_1a.csv) |
| pglib_opf_case240_pserc__api | 4624594 | 4624594 | 4624594 | 4624594 | 4624594 | 4624594 | [Generators](pglib_opf_case240_pserc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case240_pserc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case240_pserc__api/branches_comparison_1a.csv) |
| pglib_opf_case24_ieee_rts | 58448.639 | 58448.639 | 58448.639 | 58448.639 | 1118892.4 | 58448.639 | [Generators](pglib_opf_case24_ieee_rts/generators_comparison_1a.csv), [Loads](pglib_opf_case24_ieee_rts/loads_comparison_1a.csv), [Branches](pglib_opf_case24_ieee_rts/branches_comparison_1a.csv) |
| pglib_opf_case24_ieee_rts__api | 123919.92 | 123875.6 | 123919.92 | 123919.92 | 1184319.4 | 123919.92 | [Generators](pglib_opf_case24_ieee_rts__api/generators_comparison_1a.csv), [Loads](pglib_opf_case24_ieee_rts__api/loads_comparison_1a.csv), [Branches](pglib_opf_case24_ieee_rts__api/branches_comparison_1a.csv) |
| pglib_opf_case2736sp_k | 1276033.7 | 1276033.7 | 1276033.7 | 1276033.7 | 1276033.7 | 1276033.7 | [Generators](pglib_opf_case2736sp_k/generators_comparison_1a.csv), [Loads](pglib_opf_case2736sp_k/loads_comparison_1a.csv), [Branches](pglib_opf_case2736sp_k/branches_comparison_1a.csv) |
| pglib_opf_case2736sp_k__api | 981969.51 | 982124.18 | 981969.51 | 981969.51 | 982124.18 | 981969.51 | [Generators](pglib_opf_case2736sp_k__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2736sp_k__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2736sp_k__api/branches_comparison_1a.csv) |
| pglib_opf_case2737sop_k | 764016.25 | 764016.68 | 764016.25 | 764016.25 | 764016.68 | 764016.25 | [Generators](pglib_opf_case2737sop_k/generators_comparison_1a.csv), [Loads](pglib_opf_case2737sop_k/loads_comparison_1a.csv), [Branches](pglib_opf_case2737sop_k/branches_comparison_1a.csv) |
| pglib_opf_case2737sop_k__api | 754900.99 | 754852.16 | 754900.99 | 754900.99 | 754852.16 | 754900.99 | [Generators](pglib_opf_case2737sop_k__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2737sop_k__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2737sop_k__api/branches_comparison_1a.csv) |
| pglib_opf_case2742_goc | 226620.87 | 226624.59 | 226620.87 | 226620.87 | -689122.93 | 226620.87 | [Generators](pglib_opf_case2742_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case2742_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case2742_goc/branches_comparison_1a.csv) |
| pglib_opf_case2742_goc__api | 416681.14 | 424256.71 | 416681.14 | 416681.14 | -491490.81 | 416681.14 | [Generators](pglib_opf_case2742_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2742_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2742_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case2746wop_k | 1178164 | 1178363.7 | 1178164 | 1178164 | 1178363.7 | 1178164 | [Generators](pglib_opf_case2746wop_k/generators_comparison_1a.csv), [Loads](pglib_opf_case2746wop_k/loads_comparison_1a.csv), [Branches](pglib_opf_case2746wop_k/branches_comparison_1a.csv) |
| pglib_opf_case2746wop_k__api | 534134.59 | 534128.6 | 534134.59 | 534134.59 | 534128.6 | 534134.59 | [Generators](pglib_opf_case2746wop_k__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2746wop_k__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2746wop_k__api/branches_comparison_1a.csv) |
| pglib_opf_case2746wp_k | 1581425 | 1581425 | 1581425 | 1581425 | 1581425 | 1581425 | [Generators](pglib_opf_case2746wp_k/generators_comparison_1a.csv), [Loads](pglib_opf_case2746wp_k/loads_comparison_1a.csv), [Branches](pglib_opf_case2746wp_k/branches_comparison_1a.csv) |
| pglib_opf_case2746wp_k__api | 581827.52 | 581827.77 | 581827.52 | 581827.52 | 581827.77 | 581827.52 | [Generators](pglib_opf_case2746wp_k__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2746wp_k__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2746wp_k__api/branches_comparison_1a.csv) |
| pglib_opf_case2848_rte | 1267731.7 | 1267731.7 | 1267731.7 | 1267731.7 | 1267731.7 | 1267731.7 | [Generators](pglib_opf_case2848_rte/generators_comparison_1a.csv), [Loads](pglib_opf_case2848_rte/loads_comparison_1a.csv), [Branches](pglib_opf_case2848_rte/branches_comparison_1a.csv) |
| pglib_opf_case2848_rte__api | 1489054 | 1489151.9 | 1489054 | 1489054 | 1489151.9 | 1489054 | [Generators](pglib_opf_case2848_rte__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2848_rte__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2848_rte__api/branches_comparison_1a.csv) |
| pglib_opf_case2853_sdet | 2037696.6 | 2037664 | 2037696.6 | 2037696.6 | 2037664 | 2037696.6 | [Generators](pglib_opf_case2853_sdet/generators_comparison_1a.csv), [Loads](pglib_opf_case2853_sdet/loads_comparison_1a.csv), [Branches](pglib_opf_case2853_sdet/branches_comparison_1a.csv) |
| pglib_opf_case2853_sdet__api | N/A | 2455617.5 | 2455316.9 | N/A | 2455617.5 | 2455316.9 | [Generators](pglib_opf_case2853_sdet__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2853_sdet__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2853_sdet__api/branches_comparison_1a.csv) |
| pglib_opf_case2868_rte | 1966683.7 | 1966683.7 | 1966683.7 | 1966683.7 | 1966683.7 | 1966683.7 | [Generators](pglib_opf_case2868_rte/generators_comparison_1a.csv), [Loads](pglib_opf_case2868_rte/loads_comparison_1a.csv), [Branches](pglib_opf_case2868_rte/branches_comparison_1a.csv) |
| pglib_opf_case2868_rte__api | N/A | 2279106.6 | N/A | N/A | 2327300.7 | N/A | [Generators](pglib_opf_case2868_rte__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2868_rte__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2868_rte__api/branches_comparison_1a.csv) |
| pglib_opf_case2869_pegase | 2386235.3 | 2386349.7 | 2386235.3 | 2386235.3 | 2386349.7 | 2386235.3 | [Generators](pglib_opf_case2869_pegase/generators_comparison_1a.csv), [Loads](pglib_opf_case2869_pegase/loads_comparison_1a.csv), [Branches](pglib_opf_case2869_pegase/branches_comparison_1a.csv) |
| pglib_opf_case2869_pegase__api | 2965660.5 | 2965577.2 | 2965660.5 | 2965660.5 | 2965577.2 | 2965660.5 | [Generators](pglib_opf_case2869_pegase__api/generators_comparison_1a.csv), [Loads](pglib_opf_case2869_pegase__api/loads_comparison_1a.csv), [Branches](pglib_opf_case2869_pegase__api/branches_comparison_1a.csv) |
| pglib_opf_case300_ieee | 517585.53 | 517314.65 | 517585.53 | 517585.53 | 517314.65 | 517585.53 | [Generators](pglib_opf_case300_ieee/generators_comparison_1a.csv), [Loads](pglib_opf_case300_ieee/loads_comparison_1a.csv), [Branches](pglib_opf_case300_ieee/branches_comparison_1a.csv) |
| pglib_opf_case300_ieee__api | 659560.12 | 659537.31 | 659560.12 | 659560.12 | 659537.31 | 659560.12 | [Generators](pglib_opf_case300_ieee__api/generators_comparison_1a.csv), [Loads](pglib_opf_case300_ieee__api/loads_comparison_1a.csv), [Branches](pglib_opf_case300_ieee__api/branches_comparison_1a.csv) |
| pglib_opf_case3012wp_k | 2514315.1 | 2514311.8 | 2514315.1 | 2514315.1 | 2514311.8 | 2514315.1 | [Generators](pglib_opf_case3012wp_k/generators_comparison_1a.csv), [Loads](pglib_opf_case3012wp_k/loads_comparison_1a.csv), [Branches](pglib_opf_case3012wp_k/branches_comparison_1a.csv) |
| pglib_opf_case3012wp_k__api | 888555.59 | 888557.28 | 888555.59 | 888555.59 | 888557.28 | 888555.59 | [Generators](pglib_opf_case3012wp_k__api/generators_comparison_1a.csv), [Loads](pglib_opf_case3012wp_k__api/loads_comparison_1a.csv), [Branches](pglib_opf_case3012wp_k__api/branches_comparison_1a.csv) |
| pglib_opf_case3022_goc | 596853.13 | 596809.58 | 596853.13 | 596853.13 | 51716078 | 596853.13 | [Generators](pglib_opf_case3022_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case3022_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case3022_goc/branches_comparison_1a.csv) |
| pglib_opf_case3022_goc__api | 654780.12 | 654995.45 | 654780.12 | 654780.12 | 51774264 | 654780.12 | [Generators](pglib_opf_case3022_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case3022_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case3022_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case30_as | 531.3 | 531.3 | 531.3 | 531.3 | 531.3 | 531.3 | [Generators](pglib_opf_case30_as/generators_comparison_1a.csv), [Loads](pglib_opf_case30_as/loads_comparison_1a.csv), [Branches](pglib_opf_case30_as/branches_comparison_1a.csv) |
| pglib_opf_case30_as__api | 931.04279 | 931.04279 | 931.04279 | 931.04279 | 931.04279 | 931.04279 | [Generators](pglib_opf_case30_as__api/generators_comparison_1a.csv), [Loads](pglib_opf_case30_as__api/loads_comparison_1a.csv), [Branches](pglib_opf_case30_as__api/branches_comparison_1a.csv) |
| pglib_opf_case30_ieee | 7504.4405 | 7506.4773 | 7504.4405 | 7504.4405 | 7506.4773 | 7504.4405 | [Generators](pglib_opf_case30_ieee/generators_comparison_1a.csv), [Loads](pglib_opf_case30_ieee/loads_comparison_1a.csv), [Branches](pglib_opf_case30_ieee/branches_comparison_1a.csv) |
| pglib_opf_case30_ieee__api | 16185.064 | 16188.404 | 16185.064 | 16185.064 | 16188.404 | 16185.064 | [Generators](pglib_opf_case30_ieee__api/generators_comparison_1a.csv), [Loads](pglib_opf_case30_ieee__api/loads_comparison_1a.csv), [Branches](pglib_opf_case30_ieee__api/branches_comparison_1a.csv) |
| pglib_opf_case3120sp_k | 2089097.9 | 2089044.5 | 2089097.9 | 2089097.9 | 2089044.5 | 2089097.9 | [Generators](pglib_opf_case3120sp_k/generators_comparison_1a.csv), [Loads](pglib_opf_case3120sp_k/loads_comparison_1a.csv), [Branches](pglib_opf_case3120sp_k/branches_comparison_1a.csv) |
| pglib_opf_case3120sp_k__api | N/A | 1353988.2 | 1358096.6 | N/A | 1353988.2 | 1358096.6 | [Generators](pglib_opf_case3120sp_k__api/generators_comparison_1a.csv), [Loads](pglib_opf_case3120sp_k__api/loads_comparison_1a.csv), [Branches](pglib_opf_case3120sp_k__api/branches_comparison_1a.csv) |
| pglib_opf_case3375wp_k | 7321612.7 | 7322185 | 7321612.7 | 7321612.7 | 7322185 | 7321612.7 | [Generators](pglib_opf_case3375wp_k/generators_comparison_1a.csv), [Loads](pglib_opf_case3375wp_k/loads_comparison_1a.csv), [Branches](pglib_opf_case3375wp_k/branches_comparison_1a.csv) |
| pglib_opf_case3375wp_k__api | 6281420 | 6280768.8 | 6281420 | 6281420 | 6280768.8 | 6281420 | [Generators](pglib_opf_case3375wp_k__api/generators_comparison_1a.csv), [Loads](pglib_opf_case3375wp_k__api/loads_comparison_1a.csv), [Branches](pglib_opf_case3375wp_k__api/branches_comparison_1a.csv) |
| pglib_opf_case3970_goc | 667753.71 | 667753.71 | 667753.71 | 667753.71 | -366385.44 | 667753.71 | [Generators](pglib_opf_case3970_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case3970_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case3970_goc/branches_comparison_1a.csv) |
| pglib_opf_case3970_goc__api | N/A | 893762.74 | 893762.74 | N/A | -140376.41 | 893762.74 | [Generators](pglib_opf_case3970_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case3970_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case3970_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case39_epri | 136816.16 | 136816.16 | 136816.16 | 136816.16 | 136816.16 | 136816.16 | [Generators](pglib_opf_case39_epri/generators_comparison_1a.csv), [Loads](pglib_opf_case39_epri/loads_comparison_1a.csv), [Branches](pglib_opf_case39_epri/branches_comparison_1a.csv) |
| pglib_opf_case39_epri__api | 252766.08 | 252765.83 | 252766.08 | 252766.08 | 252765.83 | 252766.08 | [Generators](pglib_opf_case39_epri__api/generators_comparison_1a.csv), [Loads](pglib_opf_case39_epri__api/loads_comparison_1a.csv), [Branches](pglib_opf_case39_epri__api/branches_comparison_1a.csv) |
| pglib_opf_case3_lmbd | 926.46667 | 926.46667 | 926.46667 | 926.46667 | 926.46667 | 926.46667 | [Generators](pglib_opf_case3_lmbd/generators_comparison_1a.csv), [Loads](pglib_opf_case3_lmbd/loads_comparison_1a.csv), [Branches](pglib_opf_case3_lmbd/branches_comparison_1a.csv) |
| pglib_opf_case3_lmbd__api | 1400.3601 | 1400.3601 | 1400.3601 | 1400.3601 | 1400.3601 | 1400.3601 | [Generators](pglib_opf_case3_lmbd__api/generators_comparison_1a.csv), [Loads](pglib_opf_case3_lmbd__api/loads_comparison_1a.csv), [Branches](pglib_opf_case3_lmbd__api/branches_comparison_1a.csv) |
| pglib_opf_case4020_goc | 770469.65 | 770469.65 | 770469.65 | 770469.65 | -885073.89 | 770469.65 | [Generators](pglib_opf_case4020_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case4020_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case4020_goc/branches_comparison_1a.csv) |
| pglib_opf_case4020_goc__api | N/A | 1048966.7 | 1053849.5 | N/A | -596987.96 | 1053849.5 | [Generators](pglib_opf_case4020_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case4020_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case4020_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case4601_goc | 611155.71 | 611155.71 | 611155.71 | 611155.71 | -375854.09 | 611155.71 | [Generators](pglib_opf_case4601_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case4601_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case4601_goc/branches_comparison_1a.csv) |
| pglib_opf_case4601_goc__api | N/A | 665894.84 | 665894.84 | N/A | -321114.96 | 665894.84 | [Generators](pglib_opf_case4601_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case4601_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case4601_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case4619_goc | 437595.68 | 437595.68 | 437595.68 | 437595.68 | -2209925.4 | 437595.68 | [Generators](pglib_opf_case4619_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case4619_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case4619_goc/branches_comparison_1a.csv) |
| pglib_opf_case4619_goc__api | N/A | 907561.49 | 902005.6 | N/A | -1739959.6 | 902005.6 | [Generators](pglib_opf_case4619_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case4619_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case4619_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case4661_sdet | 2217301.7 | 2217129.8 | 2217301.7 | 2217301.7 | 2217129.8 | 2217301.7 | [Generators](pglib_opf_case4661_sdet/generators_comparison_1a.csv), [Loads](pglib_opf_case4661_sdet/loads_comparison_1a.csv), [Branches](pglib_opf_case4661_sdet/branches_comparison_1a.csv) |
| pglib_opf_case4661_sdet__api | N/A | 2671761.1 | 2671949.6 | N/A | 2671761.1 | 2671949.6 | [Generators](pglib_opf_case4661_sdet__api/generators_comparison_1a.csv), [Loads](pglib_opf_case4661_sdet__api/loads_comparison_1a.csv), [Branches](pglib_opf_case4661_sdet__api/branches_comparison_1a.csv) |
| pglib_opf_case4837_goc | 802554.98 | 802555.02 | 802554.98 | 802554.98 | -2019630.8 | 802554.98 | [Generators](pglib_opf_case4837_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case4837_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case4837_goc/branches_comparison_1a.csv) |
| pglib_opf_case4837_goc__api | 1165020.7 | 1163510.5 | 1163487.7 | 1165020.7 | -1658675.3 | 1163487.7 | [Generators](pglib_opf_case4837_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case4837_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case4837_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case4917_goc | 1365760.8 | 1365914.9 | 1365760.8 | 1365760.8 | 1.2094598e+08 | 1365760.8 | [Generators](pglib_opf_case4917_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case4917_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case4917_goc/branches_comparison_1a.csv) |
| pglib_opf_case4917_goc__api | N/A | 1629901.3 | 1629323.5 | N/A | 1.2120996e+08 | 1629323.5 | [Generators](pglib_opf_case4917_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case4917_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case4917_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case500_goc | 387205.98 | 387214.42 | 387205.98 | 387205.98 | 317722.95 | 387205.98 | [Generators](pglib_opf_case500_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case500_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case500_goc/branches_comparison_1a.csv) |
| pglib_opf_case500_goc__api | 599423.84 | 599126.28 | 599423.84 | 599423.84 | 529634.81 | 599423.84 | [Generators](pglib_opf_case500_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case500_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case500_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case5658_epigrids | 1195466.1 | 1195466.1 | 1195466.1 | 1195466.1 | 1195466.1 | 1195466.1 | [Generators](pglib_opf_case5658_epigrids/generators_comparison_1a.csv), [Loads](pglib_opf_case5658_epigrids/loads_comparison_1a.csv), [Branches](pglib_opf_case5658_epigrids/branches_comparison_1a.csv) |
| pglib_opf_case5658_epigrids__api | 1308932.9 | 1308932.9 | 1308932.9 | 1308932.9 | 1308932.9 | 1308932.9 | [Generators](pglib_opf_case5658_epigrids__api/generators_comparison_1a.csv), [Loads](pglib_opf_case5658_epigrids__api/loads_comparison_1a.csv), [Branches](pglib_opf_case5658_epigrids__api/branches_comparison_1a.csv) |
| pglib_opf_case57_ieee | 34772.948 | 34772.948 | 34772.948 | 34772.948 | 34772.948 | 34772.948 | [Generators](pglib_opf_case57_ieee/generators_comparison_1a.csv), [Loads](pglib_opf_case57_ieee/loads_comparison_1a.csv), [Branches](pglib_opf_case57_ieee/branches_comparison_1a.csv) |
| pglib_opf_case57_ieee__api | 33896.88 | 33896.89 | 33896.88 | 33896.88 | 33896.89 | 33896.88 | [Generators](pglib_opf_case57_ieee__api/generators_comparison_1a.csv), [Loads](pglib_opf_case57_ieee__api/loads_comparison_1a.csv), [Branches](pglib_opf_case57_ieee__api/branches_comparison_1a.csv) |
| pglib_opf_case588_sdet | 310092.84 | 310117.57 | 310092.84 | 310092.84 | 310117.57 | 310092.84 | [Generators](pglib_opf_case588_sdet/generators_comparison_1a.csv), [Loads](pglib_opf_case588_sdet/loads_comparison_1a.csv), [Branches](pglib_opf_case588_sdet/branches_comparison_1a.csv) |
| pglib_opf_case588_sdet__api | 392870.73 | 392869.12 | 392870.73 | 392870.73 | 392869.12 | 392870.73 | [Generators](pglib_opf_case588_sdet__api/generators_comparison_1a.csv), [Loads](pglib_opf_case588_sdet__api/loads_comparison_1a.csv), [Branches](pglib_opf_case588_sdet__api/branches_comparison_1a.csv) |
| pglib_opf_case5_pjm | 17479.897 | 17479.897 | 17479.897 | 17479.897 | 17479.897 | 17479.897 | [Generators](pglib_opf_case5_pjm/generators_comparison_1a.csv), [Loads](pglib_opf_case5_pjm/loads_comparison_1a.csv), [Branches](pglib_opf_case5_pjm/branches_comparison_1a.csv) |
| pglib_opf_case5_pjm__api | 78025.187 | 78025.187 | 78025.187 | 78025.187 | 78025.187 | 78025.187 | [Generators](pglib_opf_case5_pjm__api/generators_comparison_1a.csv), [Loads](pglib_opf_case5_pjm__api/loads_comparison_1a.csv), [Branches](pglib_opf_case5_pjm__api/branches_comparison_1a.csv) |
| pglib_opf_case60_c | 90700 | 90700 | 90700 | 90700 | 90700 | 90700 | [Generators](pglib_opf_case60_c/generators_comparison_1a.csv), [Loads](pglib_opf_case60_c/loads_comparison_1a.csv), [Branches](pglib_opf_case60_c/branches_comparison_1a.csv) |
| pglib_opf_case60_c__api | 176303.98 | 175984.15 | 175988.53 | 176303.98 | 175984.15 | 175988.53 | [Generators](pglib_opf_case60_c__api/generators_comparison_1a.csv), [Loads](pglib_opf_case60_c__api/loads_comparison_1a.csv), [Branches](pglib_opf_case60_c__api/branches_comparison_1a.csv) |
| pglib_opf_case6468_rte | 1999729.3 | 1999741.3 | 1999729.3 | 1999729.3 | 1999741.3 | 1999729.3 | [Generators](pglib_opf_case6468_rte/generators_comparison_1a.csv), [Loads](pglib_opf_case6468_rte/loads_comparison_1a.csv), [Branches](pglib_opf_case6468_rte/branches_comparison_1a.csv) |
| pglib_opf_case6468_rte__api | 2342953.9 | 2342998.7 | 2342953.9 | 2342953.9 | 2342998.7 | 2342953.9 | [Generators](pglib_opf_case6468_rte__api/generators_comparison_1a.csv), [Loads](pglib_opf_case6468_rte__api/loads_comparison_1a.csv), [Branches](pglib_opf_case6468_rte__api/branches_comparison_1a.csv) |
| pglib_opf_case6470_rte | 2161309.9 | 2161457 | 2161309.9 | 2161309.9 | 2161457 | 2161309.9 | [Generators](pglib_opf_case6470_rte/generators_comparison_1a.csv), [Loads](pglib_opf_case6470_rte/loads_comparison_1a.csv), [Branches](pglib_opf_case6470_rte/branches_comparison_1a.csv) |
| pglib_opf_case6470_rte__api | 2606311 | 2607381 | 2606311 | 2606311 | 2607381 | 2606311 | [Generators](pglib_opf_case6470_rte__api/generators_comparison_1a.csv), [Loads](pglib_opf_case6470_rte__api/loads_comparison_1a.csv), [Branches](pglib_opf_case6470_rte__api/branches_comparison_1a.csv) |
| pglib_opf_case6495_rte | N/A | 2707666.7 | 2705180 | N/A | 2707666.7 | 2705180 | [Generators](pglib_opf_case6495_rte/generators_comparison_1a.csv), [Loads](pglib_opf_case6495_rte/loads_comparison_1a.csv), [Branches](pglib_opf_case6495_rte/branches_comparison_1a.csv) |
| pglib_opf_case6495_rte__api | 2944525 | 2944326.4 | 2944525 | 2944525 | 2944326.4 | 2944525 | [Generators](pglib_opf_case6495_rte__api/generators_comparison_1a.csv), [Loads](pglib_opf_case6495_rte__api/loads_comparison_1a.csv), [Branches](pglib_opf_case6495_rte__api/branches_comparison_1a.csv) |
| pglib_opf_case6515_rte | 2634228.9 | 2639273.8 | 2634228.9 | 2634228.9 | 2639273.8 | 2634228.9 | [Generators](pglib_opf_case6515_rte/generators_comparison_1a.csv), [Loads](pglib_opf_case6515_rte/loads_comparison_1a.csv), [Branches](pglib_opf_case6515_rte/branches_comparison_1a.csv) |
| pglib_opf_case6515_rte__api | 2960903.8 | 2960807.4 | 2960903.8 | 2960903.8 | 2960807.4 | 2960903.8 | [Generators](pglib_opf_case6515_rte__api/generators_comparison_1a.csv), [Loads](pglib_opf_case6515_rte__api/loads_comparison_1a.csv), [Branches](pglib_opf_case6515_rte__api/branches_comparison_1a.csv) |
| pglib_opf_case7336_epigrids | 1855878.1 | 1855878.1 | 1855878.1 | 1855878.1 | 1855878.1 | 1855878.1 | [Generators](pglib_opf_case7336_epigrids/generators_comparison_1a.csv), [Loads](pglib_opf_case7336_epigrids/loads_comparison_1a.csv), [Branches](pglib_opf_case7336_epigrids/branches_comparison_1a.csv) |
| pglib_opf_case7336_epigrids__api | 1988098.9 | 1988003.8 | 1988098.9 | 1988098.9 | 1988003.8 | 1988098.9 | [Generators](pglib_opf_case7336_epigrids__api/generators_comparison_1a.csv), [Loads](pglib_opf_case7336_epigrids__api/loads_comparison_1a.csv), [Branches](pglib_opf_case7336_epigrids__api/branches_comparison_1a.csv) |
| pglib_opf_case73_ieee_rts | 175345.92 | 175345.92 | 175345.92 | 175345.92 | 3356677.2 | 175345.92 | [Generators](pglib_opf_case73_ieee_rts/generators_comparison_1a.csv), [Loads](pglib_opf_case73_ieee_rts/loads_comparison_1a.csv), [Branches](pglib_opf_case73_ieee_rts/branches_comparison_1a.csv) |
| pglib_opf_case73_ieee_rts__api | 393709.05 | 393729.54 | 393709.05 | 393709.05 | 3575060.8 | 393709.05 | [Generators](pglib_opf_case73_ieee_rts__api/generators_comparison_1a.csv), [Loads](pglib_opf_case73_ieee_rts__api/loads_comparison_1a.csv), [Branches](pglib_opf_case73_ieee_rts__api/branches_comparison_1a.csv) |
| pglib_opf_case793_goc | 253173.89 | 253152.51 | 253173.89 | 253173.89 | 18633129 | 253173.89 | [Generators](pglib_opf_case793_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case793_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case793_goc/branches_comparison_1a.csv) |
| pglib_opf_case793_goc__api | 331614.87 | 331509.55 | 331614.87 | 331614.87 | 18711486 | 331614.87 | [Generators](pglib_opf_case793_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case793_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case793_goc__api/branches_comparison_1a.csv) |
| pglib_opf_case8387_pegase | 2505408.2 | 2504954 | 2499857.3 | 2505408.2 | 2504954 | 2499857.3 | [Generators](pglib_opf_case8387_pegase/generators_comparison_1a.csv), [Loads](pglib_opf_case8387_pegase/loads_comparison_1a.csv), [Branches](pglib_opf_case8387_pegase/branches_comparison_1a.csv) |
| pglib_opf_case8387_pegase__api | N/A | 4967449.4 | 4965298.6 | N/A | 4967449.4 | 4965298.6 | [Generators](pglib_opf_case8387_pegase__api/generators_comparison_1a.csv), [Loads](pglib_opf_case8387_pegase__api/loads_comparison_1a.csv), [Branches](pglib_opf_case8387_pegase__api/branches_comparison_1a.csv) |
| pglib_opf_case89_pegase | 104939.29 | 104992.54 | 104939.29 | 104939.29 | 104992.54 | 104939.29 | [Generators](pglib_opf_case89_pegase/generators_comparison_1a.csv), [Loads](pglib_opf_case89_pegase/loads_comparison_1a.csv), [Branches](pglib_opf_case89_pegase/branches_comparison_1a.csv) |
| pglib_opf_case89_pegase__api | 114763.16 | 118985.48 | 114763.16 | 114763.16 | 118985.48 | 114763.16 | [Generators](pglib_opf_case89_pegase__api/generators_comparison_1a.csv), [Loads](pglib_opf_case89_pegase__api/loads_comparison_1a.csv), [Branches](pglib_opf_case89_pegase__api/branches_comparison_1a.csv) |
| pglib_opf_case9241_pegase | 6043859.1 | 6044227.8 | 6043859.1 | 6043859.1 | 6044227.8 | 6043859.1 | [Generators](pglib_opf_case9241_pegase/generators_comparison_1a.csv), [Loads](pglib_opf_case9241_pegase/loads_comparison_1a.csv), [Branches](pglib_opf_case9241_pegase/branches_comparison_1a.csv) |
| pglib_opf_case9241_pegase__api | 6817171.4 | 6815895.6 | 6817171.4 | 6817171.4 | 6815895.6 | 6817171.4 | [Generators](pglib_opf_case9241_pegase__api/generators_comparison_1a.csv), [Loads](pglib_opf_case9241_pegase__api/loads_comparison_1a.csv), [Branches](pglib_opf_case9241_pegase__api/branches_comparison_1a.csv) |
| pglib_opf_case9591_goc | 936934.07 | 936934.07 | 936934.07 | 936934.07 | -2497249.2 | 936934.07 | [Generators](pglib_opf_case9591_goc/generators_comparison_1a.csv), [Loads](pglib_opf_case9591_goc/loads_comparison_1a.csv), [Branches](pglib_opf_case9591_goc/branches_comparison_1a.csv) |
| pglib_opf_case9591_goc__api | N/A | 1381842 | 1381842 | N/A | -2052341.3 | 1381842 | [Generators](pglib_opf_case9591_goc__api/generators_comparison_1a.csv), [Loads](pglib_opf_case9591_goc__api/loads_comparison_1a.csv), [Branches](pglib_opf_case9591_goc__api/branches_comparison_1a.csv) |

## Per-grid component difference statistics

For each grid, each quantity and each tool pair, statistics use absolute differences across corresponding components: maximum, 99th percentile, 90th percentile and arithmetic mean. Percentiles use linear interpolation, not confidence intervals or relative percentages. All three tool pairs are included. Unavailable results and unrated branch loadings are excluded, with compared/total counts shown; no valid pairs gives N/A, not zero.

[Download component difference statistics](component_difference_statistics_1a.csv). Each grid also has difference_statistics_1a.csv.

| Case | First | Second | Quantity | Units | Compared/total | Largest | P99 | P90 | Average |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| pglib_opf_case118_ieee | matpower | veragrid | generator_power | MW | 54/54 | 12.968409 | 12.968409 | 3.1985792e-09 | 0.48031144 |
| pglib_opf_case118_ieee | matpower | veragrid | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee | matpower | veragrid | branch_angle_difference | degrees | 186/186 | 0.39600004 | 0.2968259 | 0.11118661 | 0.036829617 |
| pglib_opf_case118_ieee | matpower | veragrid | branch_loading | percentage_points | 186/186 | 2.0018016 | 1.8143933 | 0.82702547 | 0.29322198 |
| pglib_opf_case118_ieee | matpower | pypsa | generator_power | MW | 54/54 | 1.5625393e-08 | 1.2279927e-08 | 3.1985792e-09 | 1.0312182e-09 |
| pglib_opf_case118_ieee | matpower | pypsa | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee | matpower | pypsa | branch_angle_difference | degrees | 186/186 | 3.4396486e-10 | 3.4393466e-10 | 1.4324897e-10 | 5.415146e-11 |
| pglib_opf_case118_ieee | matpower | pypsa | branch_loading | percentage_points | 186/186 | 4.7193613e-09 | 2.4810427e-09 | 1.20653e-09 | 5.1126986e-10 |
| pglib_opf_case118_ieee | veragrid | pypsa | generator_power | MW | 54/54 | 12.968409 | 12.968409 | 0 | 0.48031144 |
| pglib_opf_case118_ieee | veragrid | pypsa | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee | veragrid | pypsa | branch_angle_difference | degrees | 186/186 | 0.39600004 | 0.2968259 | 0.11118661 | 0.036829617 |
| pglib_opf_case118_ieee | veragrid | pypsa | branch_loading | percentage_points | 186/186 | 2.0018016 | 1.8143933 | 0.82702547 | 0.29322198 |
| pglib_opf_case118_ieee__api | matpower | veragrid | generator_power | MW | 54/54 | 37.883476 | 33.86877 | 0.43857163 | 1.4387125 |
| pglib_opf_case118_ieee__api | matpower | veragrid | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 186/186 | 0.62529693 | 0.58014263 | 0.27854106 | 0.06800049 |
| pglib_opf_case118_ieee__api | matpower | veragrid | branch_loading | percentage_points | 186/186 | 9.4823643 | 3.6202004 | 1.5973574 | 0.53730285 |
| pglib_opf_case118_ieee__api | matpower | pypsa | generator_power | MW | 54/54 | 1.9583504e-09 | 1.9311558e-09 | 6.8891381e-10 | 2.0385092e-10 |
| pglib_opf_case118_ieee__api | matpower | pypsa | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 186/186 | 6.2174266e-11 | 4.6023985e-11 | 1.7322588e-11 | 6.3068614e-12 |
| pglib_opf_case118_ieee__api | matpower | pypsa | branch_loading | percentage_points | 186/186 | 5.2438054e-10 | 4.5702637e-10 | 1.5609114e-10 | 6.2776738e-11 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | generator_power | MW | 54/54 | 37.883476 | 33.86877 | 0.43857163 | 1.4387125 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | served_load | MW | 99/99 | 0 | 0 | 0 | 0 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 186/186 | 0.62529693 | 0.58014263 | 0.27854106 | 0.06800049 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 186/186 | 9.4823643 | 3.6202004 | 1.5973574 | 0.53730285 |
| pglib_opf_case1354_pegase | matpower | veragrid | generator_power | MW | 260/260 | 78.38917 | 23.509563 | 4.5181565e-10 | 0.74721336 |
| pglib_opf_case1354_pegase | matpower | veragrid | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase | matpower | veragrid | branch_angle_difference | degrees | 1991/1991 | 1.0112995 | 0.38507612 | 0.095967814 | 0.032383616 |
| pglib_opf_case1354_pegase | matpower | veragrid | branch_loading | percentage_points | 1991/1991 | 6.1221516 | 1.6750023 | 0.51726586 | 0.18373507 |
| pglib_opf_case1354_pegase | matpower | pypsa | generator_power | MW | 260/260 | 1.5425783e-08 | 4.2464387e-09 | 4.3334803e-10 | 3.090371e-10 |
| pglib_opf_case1354_pegase | matpower | pypsa | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase | matpower | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906332 | 0.00055799217 |
| pglib_opf_case1354_pegase | matpower | pypsa | branch_loading | percentage_points | 1991/1991 | 2.965062e-09 | 3.5769645e-10 | 5.6079585e-11 | 3.1621031e-11 |
| pglib_opf_case1354_pegase | veragrid | pypsa | generator_power | MW | 260/260 | 78.38917 | 23.509563 | 0 | 0.74721335 |
| pglib_opf_case1354_pegase | veragrid | pypsa | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase | veragrid | pypsa | branch_angle_difference | degrees | 1991/1991 | 1.0110467 | 0.38771786 | 0.095606915 | 0.032494416 |
| pglib_opf_case1354_pegase | veragrid | pypsa | branch_loading | percentage_points | 1991/1991 | 6.1221516 | 1.6750023 | 0.51726586 | 0.18373507 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | generator_power | MW | 260/260 | 70.323776 | 35.675962 | 7.2051438e-09 | 1.0113461 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 1991/1991 | 0.71892028 | 0.40338766 | 0.091839287 | 0.031376253 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | branch_loading | percentage_points | 1991/1991 | 6.1859994 | 1.6865081 | 0.57323343 | 0.19821213 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | generator_power | MW | 260/260 | 2.5311795e-07 | 6.4810997e-08 | 4.1428479e-09 | 4.1086815e-09 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.086984 | 0.0077286029 | 0.00058906337 | 0.00055799217 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | branch_loading | percentage_points | 1991/1991 | 8.978753e-08 | 2.8421631e-09 | 3.1532466e-10 | 2.5002521e-10 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | generator_power | MW | 260/260 | 70.323776 | 35.675962 | 2.8421709e-14 | 1.0113461 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | served_load | MW | 673/673 | 0 | 0 | 0 | 0 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 1991/1991 | 0.71620876 | 0.40337884 | 0.091801892 | 0.03150721 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 1991/1991 | 6.1859994 | 1.6865081 | 0.57323343 | 0.19821213 |
| pglib_opf_case14_ieee | matpower | veragrid | generator_power | MW | 5/5 | 5.8491878e-10 | 5.849046e-10 | 5.8477702e-10 | 2.3389663e-10 |
| pglib_opf_case14_ieee | matpower | veragrid | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee | matpower | veragrid | branch_angle_difference | degrees | 20/20 | 0.31964856 | 0.29482401 | 0.15345581 | 0.049486341 |
| pglib_opf_case14_ieee | matpower | veragrid | branch_loading | percentage_points | 20/20 | 0.60559996 | 0.57495117 | 0.37823261 | 0.16746193 |
| pglib_opf_case14_ieee | matpower | pypsa | generator_power | MW | 5/5 | 5.8456439e-10 | 5.8456037e-10 | 5.8452425e-10 | 2.3380568e-10 |
| pglib_opf_case14_ieee | matpower | pypsa | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee | matpower | pypsa | branch_angle_difference | degrees | 20/20 | 1.6606272e-11 | 1.5748833e-11 | 5.2704952e-12 | 2.1515553e-12 |
| pglib_opf_case14_ieee | matpower | pypsa | branch_loading | percentage_points | 20/20 | 1.0377477e-10 | 9.8108686e-11 | 3.2706282e-11 | 1.3378587e-11 |
| pglib_opf_case14_ieee | veragrid | pypsa | generator_power | MW | 5/5 | 4.5474735e-13 | 4.3655746e-13 | 2.7284841e-13 | 9.094947e-14 |
| pglib_opf_case14_ieee | veragrid | pypsa | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee | veragrid | pypsa | branch_angle_difference | degrees | 20/20 | 0.31964856 | 0.29482401 | 0.15345581 | 0.049486341 |
| pglib_opf_case14_ieee | veragrid | pypsa | branch_loading | percentage_points | 20/20 | 0.60559996 | 0.57495117 | 0.37823261 | 0.16746193 |
| pglib_opf_case14_ieee__api | matpower | veragrid | generator_power | MW | 5/5 | 1.0177956e-09 | 1.0177882e-09 | 1.0177217e-09 | 4.070813e-10 |
| pglib_opf_case14_ieee__api | matpower | veragrid | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 20/20 | 0.61863663 | 0.57143189 | 0.30160188 | 0.095722065 |
| pglib_opf_case14_ieee__api | matpower | veragrid | branch_loading | percentage_points | 20/20 | 1.1515694 | 1.0956971 | 0.72048953 | 0.31771738 |
| pglib_opf_case14_ieee__api | matpower | pypsa | generator_power | MW | 5/5 | 1.0181793e-09 | 1.0181566e-09 | 1.0179519e-09 | 4.0715804e-10 |
| pglib_opf_case14_ieee__api | matpower | pypsa | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 20/20 | 2.8919089e-11 | 2.742528e-11 | 9.1840313e-12 | 3.7487684e-12 |
| pglib_opf_case14_ieee__api | matpower | pypsa | branch_loading | percentage_points | 20/20 | 1.8071233e-10 | 1.7083146e-10 | 5.698908e-11 | 2.3305247e-11 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | generator_power | MW | 5/5 | 3.8369308e-13 | 3.6834535e-13 | 2.3021585e-13 | 7.6738615e-14 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | served_load | MW | 11/11 | 0 | 0 | 0 | 0 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 20/20 | 0.61863663 | 0.57143189 | 0.30160188 | 0.095722065 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 20/20 | 1.1515694 | 1.0956971 | 0.72048953 | 0.31771738 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | generator_power | MW | 12/12 | 101.69511 | 99.059044 | 72.354214 | 16.949185 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | branch_angle_difference | degrees | 284/284 | 2.5621668 | 0.96008674 | 0.30949647 | 0.12248413 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | branch_loading | percentage_points | 284/284 | 38.865439 | 10.21239 | 2.603685 | 1.1530705 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | generator_power | MW | 12/12 | 2.052937e-08 | 1.9592876e-08 | 1.1578032e-08 | 5.1750501e-09 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | branch_angle_difference | degrees | 284/284 | 6.3784089e-10 | 2.3657173e-10 | 8.4255165e-11 | 3.0336629e-11 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | branch_loading | percentage_points | 284/284 | 1.0264699e-08 | 2.7368324e-09 | 6.8148598e-10 | 3.1933049e-10 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | generator_power | MW | 12/12 | 101.69511 | 99.059044 | 72.354214 | 16.949185 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | branch_angle_difference | degrees | 284/284 | 2.5621668 | 0.96008674 | 0.30949647 | 0.12248413 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | branch_loading | percentage_points | 284/284 | 38.865439 | 10.21239 | 2.603685 | 1.1530705 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | generator_power | MW | 12/12 | 36.16105 | 36.081837 | 31.968852 | 6.0268417 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | branch_angle_difference | degrees | 284/284 | 0.47162943 | 0.31634789 | 0.17297147 | 0.060821963 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | branch_loading | percentage_points | 284/284 | 7.3052627 | 4.3210425 | 1.1872484 | 0.58350078 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | generator_power | MW | 12/12 | 2.9046987e-09 | 2.7684538e-09 | 1.636468e-09 | 8.2830697e-10 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | branch_angle_difference | degrees | 284/284 | 5.1184834e-11 | 2.4671475e-11 | 8.9301899e-12 | 3.7367764e-12 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | branch_loading | percentage_points | 284/284 | 7.3573858e-10 | 3.5048065e-10 | 1.0774117e-10 | 4.6519765e-11 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | generator_power | MW | 12/12 | 36.16105 | 36.081837 | 31.968852 | 6.0268417 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | served_load | MW | 113/113 | 0 | 0 | 0 | 0 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | branch_angle_difference | degrees | 284/284 | 0.47162943 | 0.31634789 | 0.17297147 | 0.060821963 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | branch_loading | percentage_points | 284/284 | 7.3052627 | 4.3210425 | 1.1872484 | 0.58350078 |
| pglib_opf_case179_goc | matpower | veragrid | generator_power | MW | 29/29 | 0.29177389 | 0.26713494 | 0.1041789 | 0.026093349 |
| pglib_opf_case179_goc | matpower | veragrid | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc | matpower | veragrid | branch_angle_difference | degrees | 263/263 | 0.75294017 | 0.48719884 | 0.087548538 | 0.030837379 |
| pglib_opf_case179_goc | matpower | veragrid | branch_loading | percentage_points | 263/263 | 1.2225796 | 0.7332382 | 0.13226806 | 0.050762131 |
| pglib_opf_case179_goc | matpower | pypsa | generator_power | MW | 29/29 | 1.1388602e-07 | 1.0311058e-07 | 3.0371996e-08 | 1.0561202e-08 |
| pglib_opf_case179_goc | matpower | pypsa | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc | matpower | pypsa | branch_angle_difference | degrees | 263/263 | 1.607102e-09 | 5.8553486e-10 | 2.2413147e-10 | 8.1804804e-11 |
| pglib_opf_case179_goc | matpower | pypsa | branch_loading | percentage_points | 263/263 | 8.7353129e-09 | 3.2007898e-09 | 1.224862e-09 | 4.539624e-10 |
| pglib_opf_case179_goc | veragrid | pypsa | generator_power | MW | 29/29 | 0.29177377 | 0.26713486 | 0.10417889 | 0.026093341 |
| pglib_opf_case179_goc | veragrid | pypsa | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc | veragrid | pypsa | branch_angle_difference | degrees | 263/263 | 0.75294017 | 0.48719884 | 0.087548538 | 0.030837379 |
| pglib_opf_case179_goc | veragrid | pypsa | branch_loading | percentage_points | 263/263 | 1.2225796 | 0.7332382 | 0.13226806 | 0.050762131 |
| pglib_opf_case179_goc__api | matpower | veragrid | generator_power | MW | 29/29 | 0.38326992 | 0.35231572 | 0.10673039 | 0.032268314 |
| pglib_opf_case179_goc__api | matpower | veragrid | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc__api | matpower | veragrid | branch_angle_difference | degrees | 263/263 | 1.6312178 | 1.2764416 | 0.095436929 | 0.068502626 |
| pglib_opf_case179_goc__api | matpower | veragrid | branch_loading | percentage_points | 263/263 | 0.47754859 | 0.30600043 | 0.10576226 | 0.030849782 |
| pglib_opf_case179_goc__api | matpower | pypsa | generator_power | MW | 29/29 | 3.1751733e-07 | 3.1555977e-07 | 4.2064357e-08 | 3.0337452e-08 |
| pglib_opf_case179_goc__api | matpower | pypsa | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc__api | matpower | pypsa | branch_angle_difference | degrees | 263/263 | 1.2453704e-08 | 1.910703e-09 | 1.0981834e-10 | 1.1282613e-10 |
| pglib_opf_case179_goc__api | matpower | pypsa | branch_loading | percentage_points | 263/263 | 6.7800826e-08 | 9.9077337e-09 | 6.3217573e-10 | 6.920225e-10 |
| pglib_opf_case179_goc__api | veragrid | pypsa | generator_power | MW | 29/29 | 0.38327 | 0.35231579 | 0.1067304 | 0.032268293 |
| pglib_opf_case179_goc__api | veragrid | pypsa | served_load | MW | 104/104 | 0 | 0 | 0 | 0 |
| pglib_opf_case179_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 263/263 | 1.6312178 | 1.2764416 | 0.095436929 | 0.068502626 |
| pglib_opf_case179_goc__api | veragrid | pypsa | branch_loading | percentage_points | 263/263 | 0.47754859 | 0.30600043 | 0.10576226 | 0.030849781 |
| pglib_opf_case1803_snem | matpower | veragrid | generator_power | MW | 230/230 | 386.67477 | 235.81368 | 42.143186 | 15.016564 |
| pglib_opf_case1803_snem | matpower | veragrid | served_load | MW | 849/849 | 0 | 0 | 0 | 0 |
| pglib_opf_case1803_snem | matpower | veragrid | branch_angle_difference | degrees | 2795/2795 | 10.564133 | 4.4021737 | 0.20033782 | 0.17982978 |
| pglib_opf_case1803_snem | matpower | veragrid | branch_loading | percentage_points | 2795/2795 | 55.345246 | 27.398063 | 1.2114574 | 1.2625293 |
| pglib_opf_case1803_snem | matpower | pypsa | generator_power | MW | 230/230 | 390.41714 | 235.42384 | 34.865159 | 14.782664 |
| pglib_opf_case1803_snem | matpower | pypsa | served_load | MW | 849/849 | 0 | 0 | 0 | 0 |
| pglib_opf_case1803_snem | matpower | pypsa | branch_angle_difference | degrees | 2795/2795 | 9.064964 | 4.0486618 | 0.017302854 | 0.13395686 |
| pglib_opf_case1803_snem | matpower | pypsa | branch_loading | percentage_points | 2795/2795 | 79.679517 | 25.439051 | 0.6126952 | 1.0212861 |
| pglib_opf_case1803_snem | veragrid | pypsa | generator_power | MW | 230/230 | 777.0919 | 286.01068 | 39.878242 | 17.227629 |
| pglib_opf_case1803_snem | veragrid | pypsa | served_load | MW | 849/849 | 0 | 0 | 0 | 0 |
| pglib_opf_case1803_snem | veragrid | pypsa | branch_angle_difference | degrees | 2795/2795 | 18.357824 | 6.194283 | 0.14317798 | 0.20890906 |
| pglib_opf_case1803_snem | veragrid | pypsa | branch_loading | percentage_points | 2795/2795 | 100 | 35.938813 | 0.65802814 | 1.2791285 |
| pglib_opf_case1803_snem__api | matpower | veragrid | generator_power | MW | 0/230 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | veragrid | served_load | MW | 0/849 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | veragrid | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | veragrid | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | generator_power | MW | 0/230 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | served_load | MW | 0/849 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | generator_power | MW | 0/230 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | served_load | MW | 0/849 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | branch_angle_difference | degrees | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | branch_loading | percentage_points | 0/2795 | N/A | N/A | N/A | N/A |
| pglib_opf_case1888_rte | matpower | veragrid | generator_power | MW | 290/290 | 2.0041057e-07 | 2.141682e-08 | 7.4136395e-10 | 1.8795354e-09 |
| pglib_opf_case1888_rte | matpower | veragrid | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte | matpower | veragrid | branch_angle_difference | degrees | 2531/2531 | 1.0905537 | 0.59997742 | 0.025841179 | 0.026285529 |
| pglib_opf_case1888_rte | matpower | veragrid | branch_loading | percentage_points | 2531/2531 | 0.49053181 | 0.12470227 | 0.017599435 | 0.0075662403 |
| pglib_opf_case1888_rte | matpower | pypsa | generator_power | MW | 290/290 | 1.9794197e-07 | 2.141682e-08 | 7.4136395e-10 | 1.8710221e-09 |
| pglib_opf_case1888_rte | matpower | pypsa | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte | matpower | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte | matpower | pypsa | branch_loading | percentage_points | 2531/2531 | 1.8193212e-08 | 1.8559243e-09 | 3.2810732e-10 | 1.6037834e-10 |
| pglib_opf_case1888_rte | veragrid | pypsa | generator_power | MW | 290/290 | 2.468596e-09 | 1.7678303e-13 | 7.1054274e-15 | 8.5214276e-12 |
| pglib_opf_case1888_rte | veragrid | pypsa | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte | veragrid | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.62275834 | 0.094043386 | 0.047866739 |
| pglib_opf_case1888_rte | veragrid | pypsa | branch_loading | percentage_points | 2531/2531 | 0.49053181 | 0.12470227 | 0.017599435 | 0.0075662402 |
| pglib_opf_case1888_rte__api | matpower | veragrid | generator_power | MW | 290/290 | 0.21432729 | 0.0104906 | 7.3093673e-10 | 0.0014781211 |
| pglib_opf_case1888_rte__api | matpower | veragrid | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte__api | matpower | veragrid | branch_angle_difference | degrees | 2531/2531 | 2.1153217 | 0.93160293 | 0.024855425 | 0.040680992 |
| pglib_opf_case1888_rte__api | matpower | veragrid | branch_loading | percentage_points | 2531/2531 | 0.49053181 | 0.13979138 | 0.022508882 | 0.0088098629 |
| pglib_opf_case1888_rte__api | matpower | pypsa | generator_power | MW | 290/290 | 2.2764507e-07 | 8.2591328e-09 | 7.3093673e-10 | 1.83887e-09 |
| pglib_opf_case1888_rte__api | matpower | pypsa | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte__api | matpower | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 0.29036405 | 0.015345844 | 0.021869848 |
| pglib_opf_case1888_rte__api | matpower | pypsa | branch_loading | percentage_points | 2531/2531 | 8.9368999e-08 | 3.4474032e-09 | 2.8595437e-10 | 2.4597014e-10 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | generator_power | MW | 290/290 | 0.2143273 | 0.010490575 | 1.1368684e-13 | 0.0014781193 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | served_load | MW | 1000/1000 | 0 | 0 | 0 | 0 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 2531/2531 | 9.95 | 1.1324048 | 0.093699288 | 0.062190759 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | branch_loading | percentage_points | 2531/2531 | 0.49053181 | 0.13979138 | 0.022508882 | 0.0088098628 |
| pglib_opf_case1951_rte | matpower | veragrid | generator_power | MW | 366/366 | 2.8080507e-09 | 1.1681392e-09 | 2.6246028e-10 | 1.2104626e-10 |
| pglib_opf_case1951_rte | matpower | veragrid | served_load | MW | 1015/1015 | 0 | 0 | 0 | 0 |
| pglib_opf_case1951_rte | matpower | veragrid | branch_angle_difference | degrees | 2596/2596 | 1.0754106 | 0.64215017 | 0.084401967 | 0.039193157 |
| pglib_opf_case1951_rte | matpower | veragrid | branch_loading | percentage_points | 2596/2596 | 0.68763113 | 0.19790657 | 0.0243419 | 0.011435254 |
| pglib_opf_case1951_rte | matpower | pypsa | generator_power | MW | 366/366 | 2.8080507e-09 | 1.1681392e-09 | 2.6240343e-10 | 1.199195e-10 |
| pglib_opf_case1951_rte | matpower | pypsa | served_load | MW | 1015/1015 | 0 | 0 | 0 | 0 |
| pglib_opf_case1951_rte | matpower | pypsa | branch_angle_difference | degrees | 2596/2596 | 9.95 | 0.33247641 | 0.019402237 | 0.022911238 |
| pglib_opf_case1951_rte | matpower | pypsa | branch_loading | percentage_points | 2596/2596 | 1.2660522e-09 | 2.166511e-10 | 3.9380055e-11 | 1.752416e-11 |
| pglib_opf_case1951_rte | veragrid | pypsa | generator_power | MW | 366/366 | 4.117453e-10 | 1.1368684e-13 | 8.8817842e-16 | 1.1304015e-12 |
| pglib_opf_case1951_rte | veragrid | pypsa | served_load | MW | 1015/1015 | 0 | 0 | 0 | 0 |
| pglib_opf_case1951_rte | veragrid | pypsa | branch_angle_difference | degrees | 2596/2596 | 9.95 | 0.67822496 | 0.14324433 | 0.061603735 |
| pglib_opf_case1951_rte | veragrid | pypsa | branch_loading | percentage_points | 2596/2596 | 0.68763113 | 0.19790657 | 0.0243419 | 0.011435254 |
| pglib_opf_case1951_rte__api | matpower | veragrid | generator_power | MW | 0/366 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | veragrid | served_load | MW | 0/1015 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | veragrid | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | veragrid | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | generator_power | MW | 0/366 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | served_load | MW | 0/1015 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | generator_power | MW | 0/366 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | served_load | MW | 0/1015 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | branch_loading | percentage_points | 0/2596 | N/A | N/A | N/A | N/A |
| pglib_opf_case197_snem | matpower | veragrid | generator_power | MW | 35/35 | 101.44638 | 100.77476 | 63.273079 | 30.067212 |
| pglib_opf_case197_snem | matpower | veragrid | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem | matpower | veragrid | branch_angle_difference | degrees | 286/286 | 5.9012131 | 5.3150539 | 2.2859749 | 0.56039107 |
| pglib_opf_case197_snem | matpower | veragrid | branch_loading | percentage_points | 286/286 | 32.424572 | 29.10471 | 14.100766 | 3.8763393 |
| pglib_opf_case197_snem | matpower | pypsa | generator_power | MW | 35/35 | 105.1975 | 103.61844 | 47.257967 | 27.341463 |
| pglib_opf_case197_snem | matpower | pypsa | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem | matpower | pypsa | branch_angle_difference | degrees | 286/286 | 8.0038679 | 5.7030654 | 2.830367 | 0.73788671 |
| pglib_opf_case197_snem | matpower | pypsa | branch_loading | percentage_points | 286/286 | 38.981699 | 36.949869 | 19.265101 | 5.3321232 |
| pglib_opf_case197_snem | veragrid | pypsa | generator_power | MW | 35/35 | 180 | 176.6 | 70 | 30.622657 |
| pglib_opf_case197_snem | veragrid | pypsa | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem | veragrid | pypsa | branch_angle_difference | degrees | 286/286 | 9.5344325 | 9.1780943 | 2.2384926 | 0.77942374 |
| pglib_opf_case197_snem | veragrid | pypsa | branch_loading | percentage_points | 286/286 | 52.631579 | 47.469846 | 23.9577 | 5.530751 |
| pglib_opf_case197_snem__api | matpower | veragrid | generator_power | MW | 35/35 | 100.18752 | 99.887161 | 5.4377551e-10 | 5.7250013 |
| pglib_opf_case197_snem__api | matpower | veragrid | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem__api | matpower | veragrid | branch_angle_difference | degrees | 286/286 | 10.014697 | 1.8187279 | 0.22640598 | 0.14206797 |
| pglib_opf_case197_snem__api | matpower | veragrid | branch_loading | percentage_points | 286/286 | 54.864147 | 17.626925 | 0.96146496 | 0.86940083 |
| pglib_opf_case197_snem__api | matpower | pypsa | generator_power | MW | 35/35 | 40.826329 | 40.446691 | 5.4376917e-10 | 2.3329331 |
| pglib_opf_case197_snem__api | matpower | pypsa | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem__api | matpower | pypsa | branch_angle_difference | degrees | 286/286 | 3.938727 | 0.74685783 | 0.02403725 | 0.039691474 |
| pglib_opf_case197_snem__api | matpower | pypsa | branch_loading | percentage_points | 286/286 | 21.939086 | 7.1356529 | 0.34259846 | 0.3582715 |
| pglib_opf_case197_snem__api | veragrid | pypsa | generator_power | MW | 35/35 | 141.01385 | 140.33385 | 1.0493828e-13 | 8.0579344 |
| pglib_opf_case197_snem__api | veragrid | pypsa | served_load | MW | 65/65 | 0 | 0 | 0 | 0 |
| pglib_opf_case197_snem__api | veragrid | pypsa | branch_angle_difference | degrees | 286/286 | 13.953424 | 2.5655857 | 0.22663617 | 0.18175003 |
| pglib_opf_case197_snem__api | veragrid | pypsa | branch_loading | percentage_points | 286/286 | 76.803233 | 24.762578 | 1.1394799 | 1.1539234 |
| pglib_opf_case2000_goc | matpower | veragrid | generator_power | MW | 238/238 | 7.1353682 | 9.8586412e-09 | 8.2680884e-10 | 0.059961078 |
| pglib_opf_case2000_goc | matpower | veragrid | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc | matpower | veragrid | branch_angle_difference | degrees | 3633/3633 | 0.66339085 | 0.13804615 | 0.040024961 | 0.014161316 |
| pglib_opf_case2000_goc | matpower | veragrid | branch_loading | percentage_points | 3633/3633 | 2.098218 | 0.90881429 | 0.41868324 | 0.16162363 |
| pglib_opf_case2000_goc | matpower | pypsa | generator_power | MW | 238/238 | 1.6213306e-08 | 8.926973e-09 | 8.267989e-10 | 4.8147511e-10 |
| pglib_opf_case2000_goc | matpower | pypsa | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc | matpower | pypsa | branch_angle_difference | degrees | 3633/3633 | 9.0985663e-10 | 4.020775e-11 | 1.0374901e-11 | 5.0947093e-12 |
| pglib_opf_case2000_goc | matpower | pypsa | branch_loading | percentage_points | 3633/3633 | 9.3146717e-09 | 8.9755758e-10 | 2.626372e-10 | 1.1424028e-10 |
| pglib_opf_case2000_goc | veragrid | pypsa | generator_power | MW | 238/238 | 7.1353682 | 4.6327386e-14 | 1.7763568e-15 | 0.059961078 |
| pglib_opf_case2000_goc | veragrid | pypsa | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc | veragrid | pypsa | branch_angle_difference | degrees | 3633/3633 | 0.66339085 | 0.13804615 | 0.040024961 | 0.014161316 |
| pglib_opf_case2000_goc | veragrid | pypsa | branch_loading | percentage_points | 3633/3633 | 2.098218 | 0.90881429 | 0.41868324 | 0.16162363 |
| pglib_opf_case2000_goc__api | matpower | veragrid | generator_power | MW | 238/238 | 185.67417 | 164.99416 | 0.74553868 | 7.1314135 |
| pglib_opf_case2000_goc__api | matpower | veragrid | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc__api | matpower | veragrid | branch_angle_difference | degrees | 3633/3633 | 1.8847106 | 0.18817642 | 0.057079872 | 0.021896024 |
| pglib_opf_case2000_goc__api | matpower | veragrid | branch_loading | percentage_points | 3633/3633 | 35.142911 | 1.4530931 | 0.68858895 | 0.2839002 |
| pglib_opf_case2000_goc__api | matpower | pypsa | generator_power | MW | 238/238 | 156.80354 | 144.34399 | 1.3046451e-08 | 6.649967 |
| pglib_opf_case2000_goc__api | matpower | pypsa | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc__api | matpower | pypsa | branch_angle_difference | degrees | 3633/3633 | 1.7567578 | 1.5268547e-10 | 2.048503e-11 | 0.001295188 |
| pglib_opf_case2000_goc__api | matpower | pypsa | branch_loading | percentage_points | 3633/3633 | 30.004504 | 4.4289095e-09 | 4.147779e-10 | 0.022839902 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | generator_power | MW | 238/238 | 340.46039 | 315.40114 | 1.1368684e-13 | 5.4792417 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | served_load | MW | 1010/1010 | 0 | 0 | 0 | 0 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 3633/3633 | 3.6414684 | 0.18817642 | 0.057079872 | 0.023191212 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | branch_loading | percentage_points | 3633/3633 | 65.147415 | 1.4530931 | 0.68858895 | 0.30674011 |
| pglib_opf_case200_activ | matpower | veragrid | generator_power | MW | 38/38 | 8.7616172e-09 | 5.6298297e-09 | 2.9732412e-10 | 4.6123306e-10 |
| pglib_opf_case200_activ | matpower | veragrid | served_load | MW | 108/108 | 0 | 0 | 0 | 0 |
| pglib_opf_case200_activ | matpower | veragrid | branch_angle_difference | degrees | 245/245 | 2.9031377e-10 | 1.0559844e-10 | 3.6993342e-11 | 1.4914894e-11 |
| pglib_opf_case200_activ | matpower | veragrid | branch_loading | percentage_points | 245/245 | 3.0043648e-09 | 1.3708602e-09 | 4.414531e-10 | 1.9011473e-10 |
| pglib_opf_case200_activ | matpower | pypsa | generator_power | MW | 38/38 | 8.7616741e-09 | 5.6298655e-09 | 2.9732412e-10 | 4.6123462e-10 |
| pglib_opf_case200_activ | matpower | pypsa | served_load | MW | 108/108 | 0 | 0 | 0 | 0 |
| pglib_opf_case200_activ | matpower | pypsa | branch_angle_difference | degrees | 245/245 | 2.8879432e-10 | 1.0513846e-10 | 3.6973447e-11 | 1.4894233e-11 |
| pglib_opf_case200_activ | matpower | pypsa | branch_loading | percentage_points | 245/245 | 3.0043612e-09 | 1.3708582e-09 | 4.4142752e-10 | 1.9014154e-10 |
| pglib_opf_case200_activ | veragrid | pypsa | generator_power | MW | 38/38 | 5.6843419e-14 | 3.613998e-14 | 2.220446e-16 | 1.5601555e-15 |
| pglib_opf_case200_activ | veragrid | pypsa | served_load | MW | 108/108 | 0 | 0 | 0 | 0 |
| pglib_opf_case200_activ | veragrid | pypsa | branch_angle_difference | degrees | 245/245 | 1.6759927e-12 | 8.891643e-13 | 8.4354745e-14 | 5.0570696e-14 |
| pglib_opf_case200_activ | veragrid | pypsa | branch_loading | percentage_points | 245/245 | 8.9928065e-13 | 5.9785066e-13 | 2.5721647e-13 | 9.4990569e-14 |
| pglib_opf_case200_activ__api | matpower | veragrid | generator_power | MW | 0/38 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | veragrid | served_load | MW | 0/108 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | veragrid | branch_angle_difference | degrees | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | veragrid | branch_loading | percentage_points | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | generator_power | MW | 0/38 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | served_load | MW | 0/108 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | branch_angle_difference | degrees | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | branch_loading | percentage_points | 0/245 | N/A | N/A | N/A | N/A |
| pglib_opf_case200_activ__api | veragrid | pypsa | generator_power | MW | 38/38 | 150.49 | 119.3434 | 44.546 | 12.016316 |
| pglib_opf_case200_activ__api | veragrid | pypsa | served_load | MW | 108/108 | 0 | 0 | 0 | 0 |
| pglib_opf_case200_activ__api | veragrid | pypsa | branch_angle_difference | degrees | 245/245 | 9.5499223 | 7.2371051 | 1.1803836 | 0.57678253 |
| pglib_opf_case200_activ__api | veragrid | pypsa | branch_loading | percentage_points | 245/245 | 95.652174 | 91.340507 | 15.796536 | 6.5576298 |
| pglib_opf_case2312_goc | matpower | veragrid | generator_power | MW | 226/226 | 35.192185 | 11.442282 | 0.49272126 | 0.57100564 |
| pglib_opf_case2312_goc | matpower | veragrid | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc | matpower | veragrid | branch_angle_difference | degrees | 3013/3013 | 0.87127291 | 0.11074486 | 0.019565843 | 0.0081350942 |
| pglib_opf_case2312_goc | matpower | veragrid | branch_loading | percentage_points | 3013/3013 | 10.781682 | 1.9682606 | 0.37044781 | 0.15820978 |
| pglib_opf_case2312_goc | matpower | pypsa | generator_power | MW | 226/226 | 2.1877156e-08 | 1.3597981e-08 | 2.4955966e-09 | 9.7274127e-10 |
| pglib_opf_case2312_goc | matpower | pypsa | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc | matpower | pypsa | branch_angle_difference | degrees | 3013/3013 | 4.5073367e-10 | 1.0244442e-10 | 1.1257306e-11 | 5.7353672e-12 |
| pglib_opf_case2312_goc | matpower | pypsa | branch_loading | percentage_points | 3013/3013 | 8.257885e-09 | 2.1755e-09 | 3.8941437e-10 | 1.6313694e-10 |
| pglib_opf_case2312_goc | veragrid | pypsa | generator_power | MW | 226/226 | 35.192185 | 11.442282 | 0.49272126 | 0.57100564 |
| pglib_opf_case2312_goc | veragrid | pypsa | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc | veragrid | pypsa | branch_angle_difference | degrees | 3013/3013 | 0.87127291 | 0.11074486 | 0.019565843 | 0.0081350942 |
| pglib_opf_case2312_goc | veragrid | pypsa | branch_loading | percentage_points | 3013/3013 | 10.781682 | 1.9682606 | 0.37044781 | 0.15820978 |
| pglib_opf_case2312_goc__api | matpower | veragrid | generator_power | MW | 226/226 | 234.038 | 37.577821 | 5.1628983 | 3.3679551 |
| pglib_opf_case2312_goc__api | matpower | veragrid | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc__api | matpower | veragrid | branch_angle_difference | degrees | 3013/3013 | 13.54718 | 0.36445966 | 0.061969077 | 0.030077613 |
| pglib_opf_case2312_goc__api | matpower | veragrid | branch_loading | percentage_points | 3013/3013 | 97.317144 | 6.2225547 | 1.7102885 | 0.61859492 |
| pglib_opf_case2312_goc__api | matpower | pypsa | generator_power | MW | 226/226 | 8.9816865e-09 | 3.5944581e-09 | 5.4035354e-10 | 2.6501792e-10 |
| pglib_opf_case2312_goc__api | matpower | pypsa | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc__api | matpower | pypsa | branch_angle_difference | degrees | 3013/3013 | 4.1498671e-10 | 2.532607e-11 | 4.114252e-12 | 2.1230866e-12 |
| pglib_opf_case2312_goc__api | matpower | pypsa | branch_loading | percentage_points | 3013/3013 | 5.2371618e-09 | 7.245724e-10 | 1.4923813e-10 | 6.4112574e-11 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | generator_power | MW | 226/226 | 234.038 | 37.577821 | 5.1628983 | 3.3679551 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | served_load | MW | 1279/1279 | 0 | 0 | 0 | 0 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 3013/3013 | 13.54718 | 0.36445966 | 0.061969077 | 0.030077613 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | branch_loading | percentage_points | 3013/3013 | 97.317144 | 6.2225547 | 1.7102885 | 0.61859492 |
| pglib_opf_case2383wp_k | matpower | veragrid | generator_power | MW | 327/327 | 102.99516 | 27.417589 | 3.5606718e-11 | 0.85353167 |
| pglib_opf_case2383wp_k | matpower | veragrid | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k | matpower | veragrid | branch_angle_difference | degrees | 2896/2896 | 2.3103629 | 0.34124085 | 0.063027428 | 0.025986929 |
| pglib_opf_case2383wp_k | matpower | veragrid | branch_loading | percentage_points | 2896/2896 | 21.035081 | 4.0876963 | 1.0640161 | 0.4225507 |
| pglib_opf_case2383wp_k | matpower | pypsa | generator_power | MW | 327/327 | 1.1699171e-08 | 5.3844778e-09 | 3.3367087e-11 | 1.3578378e-10 |
| pglib_opf_case2383wp_k | matpower | pypsa | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k | matpower | pypsa | branch_angle_difference | degrees | 2896/2896 | 2.2243983 | 0.32547192 | 0.041884149 | 0.021567205 |
| pglib_opf_case2383wp_k | matpower | pypsa | branch_loading | percentage_points | 2896/2896 | 9.9313144e-09 | 4.3081485e-10 | 9.7635233e-11 | 4.4393989e-11 |
| pglib_opf_case2383wp_k | veragrid | pypsa | generator_power | MW | 327/327 | 102.99516 | 27.417589 | 4.4408921e-16 | 0.85353167 |
| pglib_opf_case2383wp_k | veragrid | pypsa | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k | veragrid | pypsa | branch_angle_difference | degrees | 2896/2896 | 2.3149106 | 0.51331886 | 0.10297585 | 0.039592529 |
| pglib_opf_case2383wp_k | veragrid | pypsa | branch_loading | percentage_points | 2896/2896 | 21.035082 | 4.0876963 | 1.0640161 | 0.4225507 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | generator_power | MW | 327/327 | 196.14212 | 111.87826 | 37.190265 | 16.757218 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 2896/2896 | 7.0640317 | 2.1970601 | 0.55459599 | 0.2083962 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | branch_loading | percentage_points | 2896/2896 | 76.882079 | 38.010501 | 13.070563 | 5.1128219 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | generator_power | MW | 327/327 | 257.65578 | 138.01156 | 34.096282 | 16.951187 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 2896/2896 | 12.331191 | 2.4207645 | 0.67986691 | 0.25008777 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | branch_loading | percentage_points | 2896/2896 | 75.603891 | 42.854263 | 14.988733 | 5.7000339 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | generator_power | MW | 327/327 | 285.99617 | 210.5597 | 69.057 | 17.974068 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | served_load | MW | 1826/1826 | 0 | 0 | 0 | 0 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 2896/2896 | 13.687538 | 3.9803903 | 0.92406618 | 0.33568601 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 2896/2896 | 96.36129 | 52.065351 | 19.139034 | 6.6249752 |
| pglib_opf_case240_pserc | matpower | veragrid | generator_power | MW | 143/143 | 3.3480774e-08 | 2.4354694e-08 | 5.8209293e-09 | 2.2414044e-09 |
| pglib_opf_case240_pserc | matpower | veragrid | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc | matpower | veragrid | branch_angle_difference | degrees | 448/448 | 8.7716501e-11 | 7.4351254e-11 | 3.1792435e-11 | 1.0926315e-11 |
| pglib_opf_case240_pserc | matpower | veragrid | branch_loading | percentage_points | 448/448 | 4.8470383e-10 | 4.1096904e-10 | 1.7628743e-10 | 6.0579206e-11 |
| pglib_opf_case240_pserc | matpower | pypsa | generator_power | MW | 143/143 | 3.3486515e-08 | 2.4314346e-08 | 5.929341e-09 | 2.2438668e-09 |
| pglib_opf_case240_pserc | matpower | pypsa | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc | matpower | pypsa | branch_angle_difference | degrees | 448/448 | 8.7652552e-11 | 7.4217041e-11 | 3.2210412e-11 | 1.1015373e-11 |
| pglib_opf_case240_pserc | matpower | pypsa | branch_loading | percentage_points | 448/448 | 4.8301274e-10 | 4.1129478e-10 | 1.7792168e-10 | 6.0877595e-11 |
| pglib_opf_case240_pserc | veragrid | pypsa | generator_power | MW | 143/143 | 2.4783731e-10 | 1.3709723e-10 | 1.1368684e-13 | 5.5000977e-12 |
| pglib_opf_case240_pserc | veragrid | pypsa | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc | veragrid | pypsa | branch_angle_difference | degrees | 448/448 | 2.0996538e-12 | 1.9404744e-12 | 9.0327745e-13 | 3.6083878e-13 |
| pglib_opf_case240_pserc | veragrid | pypsa | branch_loading | percentage_points | 448/448 | 8.363088e-12 | 4.6895465e-12 | 1.8175683e-12 | 6.789809e-13 |
| pglib_opf_case240_pserc__api | matpower | veragrid | generator_power | MW | 143/143 | 1.5193791e-08 | 1.1424904e-08 | 2.2356739e-09 | 1.0506095e-09 |
| pglib_opf_case240_pserc__api | matpower | veragrid | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc__api | matpower | veragrid | branch_angle_difference | degrees | 448/448 | 1.2608359e-10 | 1.0173059e-10 | 3.5588243e-11 | 1.1167182e-11 |
| pglib_opf_case240_pserc__api | matpower | veragrid | branch_loading | percentage_points | 448/448 | 6.9836048e-10 | 5.6265826e-10 | 1.976332e-10 | 6.1909562e-11 |
| pglib_opf_case240_pserc__api | matpower | pypsa | generator_power | MW | 143/143 | 1.5127625e-08 | 1.1361158e-08 | 2.2356739e-09 | 1.0474684e-09 |
| pglib_opf_case240_pserc__api | matpower | pypsa | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc__api | matpower | pypsa | branch_angle_difference | degrees | 448/448 | 1.2640156e-10 | 1.009397e-10 | 3.5415981e-11 | 1.1115813e-11 |
| pglib_opf_case240_pserc__api | matpower | pypsa | branch_loading | percentage_points | 448/448 | 7.0163964e-10 | 5.6138539e-10 | 1.974616e-10 | 6.1695227e-11 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | generator_power | MW | 143/143 | 1.5268142e-10 | 7.386916e-11 | 1.1368684e-13 | 3.4734111e-12 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | served_load | MW | 139/139 | 0 | 0 | 0 | 0 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | branch_angle_difference | degrees | 448/448 | 2.1334046e-12 | 1.9845103e-12 | 8.198775e-13 | 3.215537e-13 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | branch_loading | percentage_points | 448/448 | 4.4764192e-12 | 3.6915004e-12 | 1.1645795e-12 | 3.7124908e-13 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | generator_power | MW | 33/33 | 39.333333 | 38.16 | 7.7689322e-10 | 2.3838384 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | branch_angle_difference | degrees | 38/38 | 0.26709023 | 0.23665148 | 0.162294 | 0.031207502 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | branch_loading | percentage_points | 38/38 | 0.28948367 | 0.25624209 | 0.13853318 | 0.060128244 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | generator_power | MW | 33/33 | 39.333333 | 38.16 | 7.7689322e-10 | 2.3838384 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | branch_angle_difference | degrees | 38/38 | 1.0141488e-10 | 1.0008871e-10 | 2.8224445e-11 | 1.5752578e-11 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | branch_loading | percentage_points | 38/38 | 1.2032118e-09 | 9.8459395e-10 | 1.9045121e-10 | 1.1804212e-10 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | generator_power | MW | 33/33 | 1.4495072e-12 | 9.8566488e-13 | 0 | 4.392446e-14 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | branch_angle_difference | degrees | 38/38 | 0.26709023 | 0.23665148 | 0.162294 | 0.031207502 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | branch_loading | percentage_points | 38/38 | 0.28948367 | 0.25624209 | 0.13853318 | 0.060128244 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | generator_power | MW | 33/33 | 288.65558 | 275.89984 | 123.197 | 33.627809 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | branch_angle_difference | degrees | 38/38 | 0.38912974 | 0.38771344 | 0.31183761 | 0.054437659 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | branch_loading | percentage_points | 38/38 | 0.2293787 | 0.20844514 | 0.16398028 | 0.079121098 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | generator_power | MW | 33/33 | 288.65558 | 275.89984 | 154.78859 | 35.947512 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | branch_angle_difference | degrees | 38/38 | 9.2107655e-11 | 8.517989e-11 | 5.4917848e-11 | 2.0584829e-11 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | branch_loading | percentage_points | 38/38 | 8.0906659e-10 | 7.9164153e-10 | 4.0389523e-10 | 1.6699792e-10 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | generator_power | MW | 33/33 | 377.43 | 377.43 | 0.943859 | 22.949192 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | served_load | MW | 17/17 | 0 | 0 | 0 | 0 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | branch_angle_difference | degrees | 38/38 | 0.38912974 | 0.38771344 | 0.31183761 | 0.054437659 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | branch_loading | percentage_points | 38/38 | 0.2293787 | 0.20844514 | 0.16398028 | 0.079121098 |
| pglib_opf_case2736sp_k | matpower | veragrid | generator_power | MW | 270/270 | 75.052912 | 15.314977 | 9.6591179e-12 | 0.5559475 |
| pglib_opf_case2736sp_k | matpower | veragrid | served_load | MW | 2048/2048 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.67984141 | 0.18923878 | 0.017200688 | 0.0095821551 |
| pglib_opf_case2736sp_k | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 7.121439 | 1.6479994 | 0.3965946 | 0.16139477 |
| pglib_opf_case2736sp_k | matpower | pypsa | generator_power | MW | 270/270 | 79.189033 | 18.690772 | 9.6591179e-12 | 0.58658543 |
| pglib_opf_case2736sp_k | matpower | pypsa | served_load | MW | 2048/2048 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0073264 | 0.16369511 | 0.014779217 | 0.010649797 |
| pglib_opf_case2736sp_k | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 21.175569 | 0.86687636 | 0.0060176998 | 0.048378086 |
| pglib_opf_case2736sp_k | veragrid | pypsa | generator_power | MW | 270/270 | 93.188 | 2.22828 | 0 | 0.69028148 |
| pglib_opf_case2736sp_k | veragrid | pypsa | served_load | MW | 2048/2048 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.886469 | 0.3085858 | 0.029374831 | 0.017342848 |
| pglib_opf_case2736sp_k | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 24.929072 | 1.8125901 | 0.43935255 | 0.20514842 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | generator_power | MW | 270/270 | 642.36909 | 154.52543 | 5.1634206 | 8.4144381 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | served_load | MW | 2047/2047 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.67572077 | 0.16319232 | 0.022356765 | 0.010901015 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 14.181523 | 2.0283968 | 0.57621515 | 0.23404074 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | generator_power | MW | 270/270 | 405.44022 | 107.81624 | 0.33365801 | 6.9970783 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | served_load | MW | 2047/2047 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0074615 | 0.14215742 | 0.012051895 | 0.0081074736 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 2.7126662 | 1.3791109e-09 | 1.258968e-10 | 0.00082981552 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | generator_power | MW | 270/270 | 236.92887 | 52.9169 | 0.04502517 | 2.5728427 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | served_load | MW | 2047/2047 | 0 | 0 | 0 | 0 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9048218 | 0.26530992 | 0.033146231 | 0.016322706 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 14.181522 | 2.0283968 | 0.57621515 | 0.23487055 |
| pglib_opf_case2737sop_k | matpower | veragrid | generator_power | MW | 219/219 | 0.91347387 | 8.8557631e-08 | 1.4009061e-11 | 0.0082828664 |
| pglib_opf_case2737sop_k | matpower | veragrid | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.18902453 | 0.06270607 | 0.0086899671 | 0.0040419504 |
| pglib_opf_case2737sop_k | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 2.2392929 | 0.52058552 | 0.21999477 | 0.079357161 |
| pglib_opf_case2737sop_k | matpower | pypsa | generator_power | MW | 219/219 | 1.0803438e-07 | 1.7075081e-10 | 1.4009061e-11 | 9.925743e-10 |
| pglib_opf_case2737sop_k | matpower | pypsa | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743058 | 0.14127357 | 0.011873123 | 0.0079531563 |
| pglib_opf_case2737sop_k | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 2.0286994e-08 | 3.3522858e-09 | 1.9557262e-10 | 1.5810729e-10 |
| pglib_opf_case2737sop_k | veragrid | pypsa | generator_power | MW | 219/219 | 0.91347387 | 2.8421709e-14 | 0 | 0.0082828664 |
| pglib_opf_case2737sop_k | veragrid | pypsa | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9690678 | 0.15388236 | 0.018682723 | 0.010430802 |
| pglib_opf_case2737sop_k | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 2.2392929 | 0.52058552 | 0.21999477 | 0.079357161 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | generator_power | MW | 219/219 | 43.401904 | 23.270486 | 0.045077065 | 1.0650166 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | branch_angle_difference | degrees | 3269/3269 | 0.32763006 | 0.10314965 | 0.011872733 | 0.0061175902 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | branch_loading | percentage_points | 3269/3269 | 2.8264425 | 0.89074104 | 0.31380171 | 0.11772348 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | generator_power | MW | 219/219 | 43.401904 | 23.270486 | 1.5934631e-10 | 0.90722029 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | branch_angle_difference | degrees | 3269/3269 | 1.9743058 | 0.14127357 | 0.011873123 | 0.0079531563 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | branch_loading | percentage_points | 3269/3269 | 4.5993716e-09 | 2.3466214e-10 | 2.7868907e-11 | 2.7167556e-11 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | generator_power | MW | 219/219 | 18.74246 | 4.1432832 | 1.4210855e-14 | 0.18635032 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | served_load | MW | 2034/2034 | 0 | 0 | 0 | 0 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3269/3269 | 2.0508228 | 0.2449647 | 0.020456261 | 0.012499501 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | branch_loading | percentage_points | 3269/3269 | 2.8264425 | 0.89074104 | 0.31380171 | 0.11772348 |
| pglib_opf_case2742_goc | matpower | veragrid | generator_power | MW | 182/182 | 37.606974 | 16.517465 | 3.180439e-10 | 0.52355595 |
| pglib_opf_case2742_goc | matpower | veragrid | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc | matpower | veragrid | branch_angle_difference | degrees | 4673/4673 | 0.22611708 | 0.076602467 | 0.027027688 | 0.010863077 |
| pglib_opf_case2742_goc | matpower | veragrid | branch_loading | percentage_points | 4673/4673 | 4.2457112 | 0.91389867 | 0.39005574 | 0.14905495 |
| pglib_opf_case2742_goc | matpower | pypsa | generator_power | MW | 182/182 | 1.6687274e-08 | 3.779088e-09 | 3.180439e-10 | 3.0548686e-10 |
| pglib_opf_case2742_goc | matpower | pypsa | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc | matpower | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc | matpower | pypsa | branch_loading | percentage_points | 4673/4673 | 2.4193891e-09 | 4.2484601e-10 | 1.3303989e-10 | 5.0007503e-11 |
| pglib_opf_case2742_goc | veragrid | pypsa | generator_power | MW | 182/182 | 37.606974 | 16.517465 | 3.5527137e-15 | 0.52355595 |
| pglib_opf_case2742_goc | veragrid | pypsa | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc | veragrid | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.824822 | 3.5883768 | 0.32426713 | 0.20486018 |
| pglib_opf_case2742_goc | veragrid | pypsa | branch_loading | percentage_points | 4673/4673 | 4.2457112 | 0.91389867 | 0.39005574 | 0.14905495 |
| pglib_opf_case2742_goc__api | matpower | veragrid | generator_power | MW | 182/182 | 234.83598 | 172.05902 | 50.192591 | 14.503739 |
| pglib_opf_case2742_goc__api | matpower | veragrid | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc__api | matpower | veragrid | branch_angle_difference | degrees | 4673/4673 | 1.7923089 | 0.46721163 | 0.098150817 | 0.041745561 |
| pglib_opf_case2742_goc__api | matpower | veragrid | branch_loading | percentage_points | 4673/4673 | 38.010796 | 9.0823577 | 1.9657733 | 0.81009881 |
| pglib_opf_case2742_goc__api | matpower | pypsa | generator_power | MW | 182/182 | 191.72299 | 165.70377 | 22.403961 | 7.2524467 |
| pglib_opf_case2742_goc__api | matpower | pypsa | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc__api | matpower | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.820214 | 3.5815668 | 0.31595613 | 0.20279913 |
| pglib_opf_case2742_goc__api | matpower | pypsa | branch_loading | percentage_points | 4673/4673 | 1.6068e-09 | 2.7028349e-10 | 5.5591443e-11 | 2.4060148e-11 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | generator_power | MW | 182/182 | 234.83598 | 129.66878 | 7.1942402 | 7.6041682 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | served_load | MW | 1830/1830 | 0 | 0 | 0 | 0 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 4673/4673 | 28.82778 | 3.595501 | 0.39279265 | 0.22887576 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | branch_loading | percentage_points | 4673/4673 | 38.010796 | 9.0823577 | 1.9657733 | 0.81009881 |
| pglib_opf_case2746wop_k | matpower | veragrid | generator_power | MW | 431/431 | 57.47352 | 19.62392 | 6.5654149e-12 | 0.49609455 |
| pglib_opf_case2746wop_k | matpower | veragrid | served_load | MW | 1997/1997 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k | matpower | veragrid | branch_angle_difference | degrees | 3307/3307 | 0.65699704 | 0.15215707 | 0.020473951 | 0.0099682334 |
| pglib_opf_case2746wop_k | matpower | veragrid | branch_loading | percentage_points | 3307/3307 | 14.812314 | 3.8336451 | 0.55778665 | 0.28513178 |
| pglib_opf_case2746wop_k | matpower | pypsa | generator_power | MW | 431/431 | 57.47352 | 20.28122 | 6.5796257e-12 | 0.50117808 |
| pglib_opf_case2746wop_k | matpower | pypsa | served_load | MW | 1997/1997 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k | matpower | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.54751852 | 0.13124187 | 0.01125189 | 0.006804812 |
| pglib_opf_case2746wop_k | matpower | pypsa | branch_loading | percentage_points | 3307/3307 | 14.895868 | 3.871998 | 0.33547509 | 0.21147559 |
| pglib_opf_case2746wop_k | veragrid | pypsa | generator_power | MW | 431/431 | 2.191 | 1.4210855e-14 | 0 | 0.0050835267 |
| pglib_opf_case2746wop_k | veragrid | pypsa | served_load | MW | 1997/1997 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k | veragrid | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.46799987 | 0.092345553 | 0.013025009 | 0.0058444757 |
| pglib_opf_case2746wop_k | veragrid | pypsa | branch_loading | percentage_points | 3307/3307 | 2.0101969 | 0.93176904 | 0.29851559 | 0.11311827 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | generator_power | MW | 431/431 | 112.45175 | 32.617799 | 1.9298341e-11 | 1.5367821 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | served_load | MW | 1996/1996 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | branch_angle_difference | degrees | 3307/3307 | 0.21083895 | 0.04239923 | 0.0095927625 | 0.0036691395 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | branch_loading | percentage_points | 3307/3307 | 1.7746252 | 0.62953996 | 0.236276 | 0.084758241 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | generator_power | MW | 431/431 | 112.32401 | 32.858619 | 1.7422508e-11 | 1.5352903 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | served_load | MW | 1996/1996 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.34279871 | 0.022917884 | 0.0021231692 | 0.0013774272 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | branch_loading | percentage_points | 3307/3307 | 3.104077e-09 | 2.0187498e-10 | 1.8824053e-11 | 1.6844427e-11 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | generator_power | MW | 431/431 | 1.7400284 | 0.41414974 | 8.8817842e-16 | 0.013990036 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | served_load | MW | 1996/1996 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3307/3307 | 0.35677694 | 0.051722515 | 0.011643688 | 0.0044598389 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | branch_loading | percentage_points | 3307/3307 | 1.7746252 | 0.62953996 | 0.236276 | 0.084758241 |
| pglib_opf_case2746wp_k | matpower | veragrid | generator_power | MW | 456/456 | 0.10249944 | 1.3091039e-10 | 1.3201884e-11 | 0.00044955897 |
| pglib_opf_case2746wp_k | matpower | veragrid | served_load | MW | 2024/2024 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k | matpower | veragrid | branch_angle_difference | degrees | 3279/3279 | 0.68982188 | 0.23048533 | 0.021553913 | 0.011628199 |
| pglib_opf_case2746wp_k | matpower | veragrid | branch_loading | percentage_points | 3279/3279 | 3.2097136 | 1.3220883 | 0.47695128 | 0.1710629 |
| pglib_opf_case2746wp_k | matpower | pypsa | generator_power | MW | 456/456 | 0.10629902 | 1.3092318e-10 | 1.3216095e-11 | 0.00046622377 |
| pglib_opf_case2746wp_k | matpower | pypsa | served_load | MW | 2024/2024 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k | matpower | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34340977 | 0.023008301 | 0.0021484021 | 0.0013826218 |
| pglib_opf_case2746wp_k | matpower | pypsa | branch_loading | percentage_points | 3279/3279 | 0.024551379 | 0.004930535 | 0.00048234904 | 0.00025903494 |
| pglib_opf_case2746wp_k | veragrid | pypsa | generator_power | MW | 456/456 | 0.138 | 2.0605739e-14 | 0 | 0.00060526316 |
| pglib_opf_case2746wp_k | veragrid | pypsa | served_load | MW | 2024/2024 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k | veragrid | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.74065052 | 0.23339627 | 0.021312635 | 0.011814435 |
| pglib_opf_case2746wp_k | veragrid | pypsa | branch_loading | percentage_points | 3279/3279 | 3.2097136 | 1.3220892 | 0.47696019 | 0.17110766 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | generator_power | MW | 456/456 | 68.825309 | 51.213706 | 6.8201527e-07 | 1.8338354 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | served_load | MW | 2023/2023 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3279/3279 | 0.88926988 | 0.15927953 | 0.028971294 | 0.012549973 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | branch_loading | percentage_points | 3279/3279 | 16.198261 | 2.0430154 | 0.65399167 | 0.25509223 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | generator_power | MW | 456/456 | 69.205883 | 53.603743 | 4.6711558e-07 | 1.7147613 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | served_load | MW | 2023/2023 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.34341064 | 0.023304859 | 0.0021577426 | 0.001426156 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | branch_loading | percentage_points | 3279/3279 | 4.2666686 | 8.6909827e-07 | 4.4308705e-08 | 0.0019763971 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | generator_power | MW | 456/456 | 31.544529 | 0.85459201 | 1.7763568e-15 | 0.14929205 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | served_load | MW | 2023/2023 | 0 | 0 | 0 | 0 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3279/3279 | 0.8893138 | 0.17561808 | 0.030121886 | 0.012920801 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3279/3279 | 16.198267 | 2.0134237 | 0.6536956 | 0.25311591 |
| pglib_opf_case2848_rte | matpower | veragrid | generator_power | MW | 511/511 | 4.6354387e-09 | 6.5577117e-10 | 1.1682744e-10 | 6.7902562e-11 |
| pglib_opf_case2848_rte | matpower | veragrid | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte | matpower | veragrid | branch_angle_difference | degrees | 3776/3776 | 0.79703026 | 0.49629994 | 0.024540947 | 0.01762574 |
| pglib_opf_case2848_rte | matpower | veragrid | branch_loading | percentage_points | 3776/3776 | 0.72053436 | 0.21511898 | 0.042709344 | 0.016012914 |
| pglib_opf_case2848_rte | matpower | pypsa | generator_power | MW | 511/511 | 3.5275889e-09 | 6.5579675e-10 | 1.1682744e-10 | 6.5734733e-11 |
| pglib_opf_case2848_rte | matpower | pypsa | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte | matpower | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte | matpower | pypsa | branch_loading | percentage_points | 3776/3776 | 2.5746134e-09 | 1.2164802e-10 | 2.1795898e-11 | 1.0460717e-11 |
| pglib_opf_case2848_rte | veragrid | pypsa | generator_power | MW | 511/511 | 1.1078498e-09 | 2.1600499e-13 | 8.8817842e-16 | 2.1736359e-12 |
| pglib_opf_case2848_rte | veragrid | pypsa | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte | veragrid | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9030031 | 0.58626283 | 0.069904853 | 0.035459903 |
| pglib_opf_case2848_rte | veragrid | pypsa | branch_loading | percentage_points | 3776/3776 | 0.72053436 | 0.21511898 | 0.042709344 | 0.016012914 |
| pglib_opf_case2848_rte__api | matpower | veragrid | generator_power | MW | 511/511 | 6.2721622 | 2.8086674e-09 | 1.0556178e-10 | 0.026254994 |
| pglib_opf_case2848_rte__api | matpower | veragrid | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte__api | matpower | veragrid | branch_angle_difference | degrees | 3776/3776 | 2.2714697 | 0.56058546 | 0.026866848 | 0.021921395 |
| pglib_opf_case2848_rte__api | matpower | veragrid | branch_loading | percentage_points | 3776/3776 | 2.6111827 | 0.32058578 | 0.068539566 | 0.027057627 |
| pglib_opf_case2848_rte__api | matpower | pypsa | generator_power | MW | 511/511 | 1.2023406e-08 | 9.2223953e-10 | 9.7543307e-11 | 7.9846373e-11 |
| pglib_opf_case2848_rte__api | matpower | pypsa | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte__api | matpower | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9019641 | 0.28293957 | 0.022644094 | 0.019142828 |
| pglib_opf_case2848_rte__api | matpower | pypsa | branch_loading | percentage_points | 3776/3776 | 2.0999948e-09 | 1.4875656e-10 | 4.117684e-11 | 1.6033941e-11 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | generator_power | MW | 511/511 | 6.2721622 | 2.0738966e-12 | 4.4408921e-16 | 0.026254994 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | served_load | MW | 1511/1511 | 0 | 0 | 0 | 0 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 3776/3776 | 5.9026331 | 0.7659408 | 0.065138405 | 0.039370294 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | branch_loading | percentage_points | 3776/3776 | 2.6111827 | 0.32058578 | 0.068539566 | 0.027057627 |
| pglib_opf_case2853_sdet | matpower | veragrid | generator_power | MW | 819/819 | 6.4573041 | 2.3731214 | 2.5354439e-10 | 0.071446153 |
| pglib_opf_case2853_sdet | matpower | veragrid | served_load | MW | 1614/1614 | 0 | 0 | 0 | 0 |
| pglib_opf_case2853_sdet | matpower | veragrid | branch_angle_difference | degrees | 3921/3921 | 0.59873618 | 0.071976548 | 0.020824048 | 0.0073871869 |
| pglib_opf_case2853_sdet | matpower | veragrid | branch_loading | percentage_points | 3921/3921 | 7.0158081 | 1.399808 | 0.27694094 | 0.11128801 |
| pglib_opf_case2853_sdet | matpower | pypsa | generator_power | MW | 819/819 | 8.2458698e-09 | 1.9732329e-09 | 2.2730688e-10 | 1.5592232e-10 |
| pglib_opf_case2853_sdet | matpower | pypsa | served_load | MW | 1614/1614 | 0 | 0 | 0 | 0 |
| pglib_opf_case2853_sdet | matpower | pypsa | branch_angle_difference | degrees | 3921/3921 | 0.23843886 | 0.048284779 | 0.0025713929 | 0.0019132314 |
| pglib_opf_case2853_sdet | matpower | pypsa | branch_loading | percentage_points | 3921/3921 | 1.2958019e-08 | 1.4374962e-09 | 2.7669245e-10 | 1.2796316e-10 |
| pglib_opf_case2853_sdet | veragrid | pypsa | generator_power | MW | 819/819 | 6.4573041 | 2.3731214 | 9.5923269e-15 | 0.071446153 |
| pglib_opf_case2853_sdet | veragrid | pypsa | served_load | MW | 1614/1614 | 0 | 0 | 0 | 0 |
| pglib_opf_case2853_sdet | veragrid | pypsa | branch_angle_difference | degrees | 3921/3921 | 0.59873618 | 0.098799065 | 0.023645968 | 0.0088223438 |
| pglib_opf_case2853_sdet | veragrid | pypsa | branch_loading | percentage_points | 3921/3921 | 7.0158081 | 1.399808 | 0.27694094 | 0.11128801 |
| pglib_opf_case2853_sdet__api | matpower | veragrid | generator_power | MW | 0/819 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | veragrid | served_load | MW | 0/1614 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | veragrid | branch_loading | percentage_points | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | generator_power | MW | 0/819 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | served_load | MW | 0/1614 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | branch_loading | percentage_points | 0/3921 | N/A | N/A | N/A | N/A |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | generator_power | MW | 819/819 | 23.367218 | 9.9616662 | 9.1660013e-13 | 0.37250988 |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | served_load | MW | 1614/1614 | 0 | 0 | 0 | 0 |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 3921/3921 | 1.1301909 | 0.14024164 | 0.037344535 | 0.014324711 |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 3921/3921 | 36.576215 | 3.8154371 | 0.63695269 | 0.28999892 |
| pglib_opf_case2868_rte | matpower | veragrid | generator_power | MW | 561/561 | 3.34893e-09 | 1.8008954e-10 | 4.2206239e-11 | 2.8399419e-11 |
| pglib_opf_case2868_rte | matpower | veragrid | served_load | MW | 1551/1551 | 0 | 0 | 0 | 0 |
| pglib_opf_case2868_rte | matpower | veragrid | branch_angle_difference | degrees | 3808/3808 | 0.9751139 | 0.59710032 | 0.046807763 | 0.025437103 |
| pglib_opf_case2868_rte | matpower | veragrid | branch_loading | percentage_points | 3808/3808 | 1.147648 | 0.28674937 | 0.055910177 | 0.021584458 |
| pglib_opf_case2868_rte | matpower | pypsa | generator_power | MW | 561/561 | 2.1482833e-09 | 1.8008954e-10 | 4.2206239e-11 | 2.6260491e-11 |
| pglib_opf_case2868_rte | matpower | pypsa | served_load | MW | 1551/1551 | 0 | 0 | 0 | 0 |
| pglib_opf_case2868_rte | matpower | pypsa | branch_angle_difference | degrees | 3808/3808 | 5.9019299 | 0.28278795 | 0.021189235 | 0.018890451 |
| pglib_opf_case2868_rte | matpower | pypsa | branch_loading | percentage_points | 3808/3808 | 1.0727987e-09 | 2.0491688e-10 | 2.0507507e-11 | 1.1485659e-11 |
| pglib_opf_case2868_rte | veragrid | pypsa | generator_power | MW | 561/561 | 5.4972134e-09 | 1.1368684e-13 | 8.8817842e-16 | 9.8032444e-12 |
| pglib_opf_case2868_rte | veragrid | pypsa | served_load | MW | 1551/1551 | 0 | 0 | 0 | 0 |
| pglib_opf_case2868_rte | veragrid | pypsa | branch_angle_difference | degrees | 3808/3808 | 5.903138 | 0.63936582 | 0.094314101 | 0.042927246 |
| pglib_opf_case2868_rte | veragrid | pypsa | branch_loading | percentage_points | 3808/3808 | 1.147648 | 0.28674937 | 0.055910177 | 0.021584458 |
| pglib_opf_case2868_rte__api | matpower | veragrid | generator_power | MW | 0/561 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | veragrid | served_load | MW | 0/1551 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | veragrid | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | veragrid | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | generator_power | MW | 0/561 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | served_load | MW | 0/1551 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | generator_power | MW | 0/561 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | served_load | MW | 0/1551 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | branch_loading | percentage_points | 0/3808 | N/A | N/A | N/A | N/A |
| pglib_opf_case2869_pegase | matpower | veragrid | generator_power | MW | 510/510 | 52.454472 | 10.314722 | 8.0608373e-10 | 0.43105863 |
| pglib_opf_case2869_pegase | matpower | veragrid | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase | matpower | veragrid | branch_angle_difference | degrees | 4582/4582 | 0.83321078 | 0.39181127 | 0.065303274 | 0.026882095 |
| pglib_opf_case2869_pegase | matpower | veragrid | branch_loading | percentage_points | 4582/4582 | 3.875835 | 1.3699923 | 0.38927869 | 0.13929686 |
| pglib_opf_case2869_pegase | matpower | pypsa | generator_power | MW | 510/510 | 8.336503e-08 | 2.9103273e-08 | 7.8034077e-10 | 1.105215e-09 |
| pglib_opf_case2869_pegase | matpower | pypsa | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase | matpower | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.27340222 | 0.027399017 | 0.0015148051 | 0.0014122379 |
| pglib_opf_case2869_pegase | matpower | pypsa | branch_loading | percentage_points | 4582/4582 | 3.6348569e-09 | 7.8892183e-10 | 2.4862277e-10 | 8.5380627e-11 |
| pglib_opf_case2869_pegase | veragrid | pypsa | generator_power | MW | 510/510 | 52.454472 | 10.314722 | 0 | 0.43105863 |
| pglib_opf_case2869_pegase | veragrid | pypsa | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase | veragrid | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.82695805 | 0.39017069 | 0.067374184 | 0.026909719 |
| pglib_opf_case2869_pegase | veragrid | pypsa | branch_loading | percentage_points | 4582/4582 | 3.875835 | 1.3699923 | 0.38927869 | 0.13929686 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | generator_power | MW | 510/510 | 233.33911 | 15.988984 | 5.0519589e-13 | 1.1289854 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 4582/4582 | 5.2975215 | 0.41509439 | 0.068129374 | 0.028910804 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | branch_loading | percentage_points | 4582/4582 | 36.090275 | 2.1518031 | 0.4064641 | 0.18994568 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | generator_power | MW | 510/510 | 1.3985755e-09 | 2.1589017e-10 | 4.7211959e-13 | 8.7012934e-12 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 4582/4582 | 0.27340222 | 0.027399017 | 0.0015148051 | 0.0014122379 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | branch_loading | percentage_points | 4582/4582 | 2.0177993e-10 | 1.7107311e-11 | 2.5430325e-12 | 1.2251669e-12 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | generator_power | MW | 510/510 | 233.33911 | 15.988984 | 7.1054274e-15 | 1.1289854 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | served_load | MW | 1491/1491 | 0 | 0 | 0 | 0 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 4582/4582 | 5.2975215 | 0.4168487 | 0.072493381 | 0.029110836 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 4582/4582 | 36.090275 | 2.1518031 | 0.4064641 | 0.18994568 |
| pglib_opf_case300_ieee | matpower | veragrid | generator_power | MW | 69/69 | 22.537081 | 16.489408 | 0.34870952 | 0.68680643 |
| pglib_opf_case300_ieee | matpower | veragrid | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee | matpower | veragrid | branch_angle_difference | degrees | 411/411 | 0.97735656 | 0.53608379 | 0.1608937 | 0.053063263 |
| pglib_opf_case300_ieee | matpower | veragrid | branch_loading | percentage_points | 411/411 | 3.2854551 | 1.6819584 | 0.61407386 | 0.20241178 |
| pglib_opf_case300_ieee | matpower | pypsa | generator_power | MW | 69/69 | 1.2220636e-07 | 8.6081915e-08 | 6.511127e-09 | 5.5958281e-09 |
| pglib_opf_case300_ieee | matpower | pypsa | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee | matpower | pypsa | branch_angle_difference | degrees | 411/411 | 10.835041 | 1.2607501 | 0.067662267 | 0.092212033 |
| pglib_opf_case300_ieee | matpower | pypsa | branch_loading | percentage_points | 411/411 | 1.7985911e-08 | 1.0278497e-08 | 1.7313937e-09 | 7.6095502e-10 |
| pglib_opf_case300_ieee | veragrid | pypsa | generator_power | MW | 69/69 | 22.537081 | 16.489408 | 0.34870953 | 0.68680643 |
| pglib_opf_case300_ieee | veragrid | pypsa | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee | veragrid | pypsa | branch_angle_difference | degrees | 411/411 | 10.815671 | 1.3111431 | 0.2677088 | 0.14254545 |
| pglib_opf_case300_ieee | veragrid | pypsa | branch_loading | percentage_points | 411/411 | 3.2854551 | 1.6819584 | 0.61407386 | 0.20241178 |
| pglib_opf_case300_ieee__api | matpower | veragrid | generator_power | MW | 69/69 | 7.5285269 | 5.9893884 | 4.775688e-09 | 0.28295447 |
| pglib_opf_case300_ieee__api | matpower | veragrid | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 411/411 | 0.97877622 | 0.60720427 | 0.12987264 | 0.044759464 |
| pglib_opf_case300_ieee__api | matpower | veragrid | branch_loading | percentage_points | 411/411 | 1.9310835 | 1.4257143 | 0.39481198 | 0.14254369 |
| pglib_opf_case300_ieee__api | matpower | pypsa | generator_power | MW | 69/69 | 3.1062086e-08 | 3.1052404e-08 | 3.8053826e-09 | 2.2360421e-09 |
| pglib_opf_case300_ieee__api | matpower | pypsa | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 411/411 | 10.835041 | 1.2607501 | 0.067662267 | 0.092212033 |
| pglib_opf_case300_ieee__api | matpower | pypsa | branch_loading | percentage_points | 411/411 | 1.0968357e-08 | 4.8131227e-09 | 9.2363805e-10 | 3.6093548e-10 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | generator_power | MW | 69/69 | 7.5285269 | 5.9893884 | 1.3642421e-13 | 0.28295447 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | served_load | MW | 201/201 | 0 | 0 | 0 | 0 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 411/411 | 10.812184 | 1.3158056 | 0.20004691 | 0.13431527 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 411/411 | 1.9310835 | 1.4257143 | 0.39481198 | 0.14254369 |
| pglib_opf_case3012wp_k | matpower | veragrid | generator_power | MW | 385/385 | 272.17059 | 39.850003 | 1.7061552e-11 | 1.7559251 |
| pglib_opf_case3012wp_k | matpower | veragrid | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k | matpower | veragrid | branch_angle_difference | degrees | 3572/3572 | 1.1891129 | 0.27698221 | 0.044884439 | 0.018623313 |
| pglib_opf_case3012wp_k | matpower | veragrid | branch_loading | percentage_points | 3572/3572 | 28.016838 | 4.3360908 | 1.009691 | 0.43558713 |
| pglib_opf_case3012wp_k | matpower | pypsa | generator_power | MW | 385/385 | 38.472487 | 10.365298 | 1.7067237e-11 | 0.45666213 |
| pglib_opf_case3012wp_k | matpower | pypsa | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k | matpower | pypsa | branch_angle_difference | degrees | 3572/3572 | 3.6664005e-11 | 1.5865895e-11 | 4.1162802e-12 | 1.5108616e-12 |
| pglib_opf_case3012wp_k | matpower | pypsa | branch_loading | percentage_points | 3572/3572 | 3.4812153e-09 | 5.2284186e-11 | 1.4088641e-11 | 7.2334816e-12 |
| pglib_opf_case3012wp_k | veragrid | pypsa | generator_power | MW | 385/385 | 272.17059 | 25.021414 | 7.1054274e-15 | 1.452561 |
| pglib_opf_case3012wp_k | veragrid | pypsa | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k | veragrid | pypsa | branch_angle_difference | degrees | 3572/3572 | 1.1891129 | 0.27698221 | 0.044884439 | 0.018623313 |
| pglib_opf_case3012wp_k | veragrid | pypsa | branch_loading | percentage_points | 3572/3572 | 28.016838 | 4.3360908 | 1.009691 | 0.43558713 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | generator_power | MW | 385/385 | 306.06737 | 136.84399 | 34.189962 | 9.9905161 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 3572/3572 | 1.5809143 | 0.34041424 | 0.054661124 | 0.021853322 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | branch_loading | percentage_points | 3572/3572 | 39.337471 | 6.3919476 | 1.6612626 | 0.67268765 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | generator_power | MW | 385/385 | 268.94253 | 138.06608 | 32.899103 | 8.6258797 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 3572/3572 | 4.9296689e-10 | 2.0091218e-11 | 4.1933776e-12 | 2.0494462e-12 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | branch_loading | percentage_points | 3572/3572 | 4.9838511e-07 | 4.6276632e-10 | 2.7355213e-11 | 1.7925603e-10 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | generator_power | MW | 385/385 | 575.0099 | 160.28163 | 0.92154204 | 6.481579 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | served_load | MW | 2271/2271 | 0 | 0 | 0 | 0 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3572/3572 | 1.5809143 | 0.34041424 | 0.054661124 | 0.021853322 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3572/3572 | 39.337471 | 6.3919476 | 1.6612626 | 0.67268765 |
| pglib_opf_case3022_goc | matpower | veragrid | generator_power | MW | 327/327 | 333.75429 | 22.175658 | 1.4940199 | 2.8287495 |
| pglib_opf_case3022_goc | matpower | veragrid | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc | matpower | veragrid | branch_angle_difference | degrees | 4135/4135 | 4.1227343 | 0.077755405 | 0.015107445 | 0.0079582342 |
| pglib_opf_case3022_goc | matpower | veragrid | branch_loading | percentage_points | 4135/4135 | 33.209382 | 1.9443343 | 0.3272229 | 0.149391 |
| pglib_opf_case3022_goc | matpower | pypsa | generator_power | MW | 327/327 | 333.75429 | 4.9244741e-07 | 3.8427561e-08 | 2.0413107 |
| pglib_opf_case3022_goc | matpower | pypsa | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc | matpower | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.4635363 | 0.056576285 | 0.035094177 |
| pglib_opf_case3022_goc | matpower | pypsa | branch_loading | percentage_points | 4135/4135 | 33.543145 | 4.5056718e-08 | 7.4805826e-09 | 0.016143299 |
| pglib_opf_case3022_goc | veragrid | pypsa | generator_power | MW | 327/327 | 64.112117 | 15.746347 | 1.4121692 | 0.80988385 |
| pglib_opf_case3022_goc | veragrid | pypsa | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc | veragrid | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.426391 | 0.46295031 | 0.063817168 | 0.036855513 |
| pglib_opf_case3022_goc | veragrid | pypsa | branch_loading | percentage_points | 4135/4135 | 6.8311891 | 1.9351108 | 0.32677284 | 0.13342609 |
| pglib_opf_case3022_goc__api | matpower | veragrid | generator_power | MW | 327/327 | 23.846673 | 11.283204 | 0.85405417 | 0.53302641 |
| pglib_opf_case3022_goc__api | matpower | veragrid | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc__api | matpower | veragrid | branch_angle_difference | degrees | 4135/4135 | 4.2029102 | 0.071619724 | 0.01538758 | 0.0069609687 |
| pglib_opf_case3022_goc__api | matpower | veragrid | branch_loading | percentage_points | 4135/4135 | 34.560742 | 1.6912234 | 0.30923411 | 0.15051874 |
| pglib_opf_case3022_goc__api | matpower | pypsa | generator_power | MW | 327/327 | 1.716657e-08 | 1.3287101e-08 | 2.0405253e-09 | 9.8145828e-10 |
| pglib_opf_case3022_goc__api | matpower | pypsa | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc__api | matpower | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.425238 | 0.46161467 | 0.056442152 | 0.033111871 |
| pglib_opf_case3022_goc__api | matpower | pypsa | branch_loading | percentage_points | 4135/4135 | 7.0676194e-08 | 2.8687396e-09 | 4.1263029e-10 | 2.3085212e-10 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | generator_power | MW | 327/327 | 23.846673 | 11.283204 | 0.85405417 | 0.53302641 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | served_load | MW | 1574/1574 | 0 | 0 | 0 | 0 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 4135/4135 | 17.414995 | 0.46450226 | 0.064115265 | 0.038163101 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | branch_loading | percentage_points | 4135/4135 | 34.560742 | 1.6912234 | 0.30923411 | 0.15051874 |
| pglib_opf_case30_as | matpower | veragrid | generator_power | MW | 6/6 | 8.0059692e-09 | 7.8258658e-09 | 6.2049352e-09 | 3.3359241e-09 |
| pglib_opf_case30_as | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 2.385272e-10 | 2.3476425e-10 | 1.756848e-10 | 5.3100989e-11 |
| pglib_opf_case30_as | matpower | veragrid | branch_loading | percentage_points | 41/41 | 4.4737902e-09 | 4.097879e-09 | 2.8178988e-09 | 1.1154648e-09 |
| pglib_opf_case30_as | matpower | pypsa | generator_power | MW | 6/6 | 8.0059692e-09 | 7.825841e-09 | 6.2046865e-09 | 3.3358412e-09 |
| pglib_opf_case30_as | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 2.3852142e-10 | 2.3477535e-10 | 1.7569057e-10 | 5.3103971e-11 |
| pglib_opf_case30_as | matpower | pypsa | branch_loading | percentage_points | 41/41 | 4.4738755e-09 | 4.0978279e-09 | 2.818112e-09 | 1.1155073e-09 |
| pglib_opf_case30_as | veragrid | pypsa | generator_power | MW | 6/6 | 4.9737992e-13 | 4.7251092e-13 | 2.4868996e-13 | 8.2896653e-14 |
| pglib_opf_case30_as | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 3.6415315e-14 | 3.3928416e-14 | 1.2878587e-14 | 6.9802734e-15 |
| pglib_opf_case30_as | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 8.1001872e-13 | 6.4801498e-13 | 2.9665159e-13 | 1.5326493e-13 |
| pglib_opf_case30_as__api | matpower | veragrid | generator_power | MW | 6/6 | 1.4883835e-07 | 1.4746626e-07 | 1.3511751e-07 | 6.7149456e-08 |
| pglib_opf_case30_as__api | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as__api | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 4.5173034e-09 | 4.5048258e-09 | 3.3811212e-09 | 9.1151319e-10 |
| pglib_opf_case30_as__api | matpower | veragrid | branch_loading | percentage_points | 41/41 | 1.3783514e-07 | 1.1930593e-07 | 4.8721326e-08 | 2.0861578e-08 |
| pglib_opf_case30_as__api | matpower | pypsa | generator_power | MW | 6/6 | 1.4883835e-07 | 1.4746626e-07 | 1.3511744e-07 | 6.7149876e-08 |
| pglib_opf_case30_as__api | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as__api | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 4.5173785e-09 | 4.5048793e-09 | 3.3811673e-09 | 9.1151979e-10 |
| pglib_opf_case30_as__api | matpower | pypsa | branch_loading | percentage_points | 41/41 | 1.3783938e-07 | 1.1930845e-07 | 4.8722256e-08 | 2.0861809e-08 |
| pglib_opf_case30_as__api | veragrid | pypsa | generator_power | MW | 6/6 | 1.6342483e-12 | 1.5837998e-12 | 1.1297629e-12 | 4.6658973e-13 |
| pglib_opf_case30_as__api | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_as__api | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 7.5051076e-14 | 6.6702199e-14 | 2.4424907e-14 | 1.3783013e-14 |
| pglib_opf_case30_as__api | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 4.2348347e-12 | 2.9245939e-12 | 7.1054274e-13 | 3.564195e-13 |
| pglib_opf_case30_ieee | matpower | veragrid | generator_power | MW | 6/6 | 0.060330954 | 0.060330954 | 0.060330954 | 0.020110318 |
| pglib_opf_case30_ieee | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 0.30257675 | 0.25533297 | 0.042597996 | 0.030071645 |
| pglib_opf_case30_ieee | matpower | veragrid | branch_loading | percentage_points | 41/41 | 1.2472325 | 1.2184685 | 0.7749694 | 0.34693422 |
| pglib_opf_case30_ieee | matpower | pypsa | generator_power | MW | 6/6 | 5.7411853e-11 | 5.740759e-11 | 5.736922e-11 | 1.9123073e-11 |
| pglib_opf_case30_ieee | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 1.5862867e-12 | 1.3166357e-12 | 2.0761171e-13 | 1.0597702e-13 |
| pglib_opf_case30_ieee | matpower | pypsa | branch_loading | percentage_points | 41/41 | 3.4631853e-11 | 2.3598545e-11 | 3.0908609e-12 | 1.6167352e-12 |
| pglib_opf_case30_ieee | veragrid | pypsa | generator_power | MW | 6/6 | 0.060330954 | 0.060330954 | 0.060330954 | 0.020110318 |
| pglib_opf_case30_ieee | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 0.30257675 | 0.25533297 | 0.042597996 | 0.030071645 |
| pglib_opf_case30_ieee | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 1.2472325 | 1.2184685 | 0.7749694 | 0.34693422 |
| pglib_opf_case30_ieee__api | matpower | veragrid | generator_power | MW | 6/6 | 0.098939631 | 0.098939631 | 0.098939631 | 0.032979877 |
| pglib_opf_case30_ieee__api | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 41/41 | 0.49980988 | 0.42232393 | 0.069867483 | 0.049668742 |
| pglib_opf_case30_ieee__api | matpower | veragrid | branch_loading | percentage_points | 41/41 | 2.0456595 | 1.9982983 | 1.2703863 | 0.56883208 |
| pglib_opf_case30_ieee__api | matpower | pypsa | generator_power | MW | 6/6 | 1.7021762e-10 | 1.7020909e-10 | 1.7013235e-10 | 5.6710784e-11 |
| pglib_opf_case30_ieee__api | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 41/41 | 4.6789239e-12 | 3.8852477e-12 | 6.1373129e-13 | 3.0947709e-13 |
| pglib_opf_case30_ieee__api | matpower | pypsa | branch_loading | percentage_points | 41/41 | 1.0267343e-10 | 6.9999828e-11 | 9.3507424e-12 | 4.7872627e-12 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | generator_power | MW | 6/6 | 0.098939631 | 0.098939631 | 0.098939631 | 0.032979877 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 41/41 | 0.49980988 | 0.42232393 | 0.069867483 | 0.049668742 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 41/41 | 2.0456595 | 1.9982983 | 1.2703863 | 0.56883208 |
| pglib_opf_case3120sp_k | matpower | veragrid | generator_power | MW | 298/298 | 79.956678 | 30.05543 | 3.6772008e-11 | 1.4325258 |
| pglib_opf_case3120sp_k | matpower | veragrid | served_load | MW | 2314/2314 | 0 | 0 | 0 | 0 |
| pglib_opf_case3120sp_k | matpower | veragrid | branch_angle_difference | degrees | 3693/3693 | 0.67308167 | 0.20851072 | 0.031014102 | 0.013960137 |
| pglib_opf_case3120sp_k | matpower | veragrid | branch_loading | percentage_points | 3693/3693 | 8.5883938 | 2.8265145 | 1.0177024 | 0.37810409 |
| pglib_opf_case3120sp_k | matpower | pypsa | generator_power | MW | 298/298 | 79.033091 | 28.411191 | 3.536087e-11 | 1.1283608 |
| pglib_opf_case3120sp_k | matpower | pypsa | served_load | MW | 2314/2314 | 0 | 0 | 0 | 0 |
| pglib_opf_case3120sp_k | matpower | pypsa | branch_angle_difference | degrees | 3693/3693 | 3.1379344e-11 | 1.2032491e-11 | 3.562084e-12 | 1.2669756e-12 |
| pglib_opf_case3120sp_k | matpower | pypsa | branch_loading | percentage_points | 3693/3693 | 5.604285e-09 | 1.8087562e-10 | 3.2087399e-11 | 1.5100098e-11 |
| pglib_opf_case3120sp_k | veragrid | pypsa | generator_power | MW | 298/298 | 36.735661 | 5.8092647 | 7.1054274e-15 | 0.32798586 |
| pglib_opf_case3120sp_k | veragrid | pypsa | served_load | MW | 2314/2314 | 0 | 0 | 0 | 0 |
| pglib_opf_case3120sp_k | veragrid | pypsa | branch_angle_difference | degrees | 3693/3693 | 0.67308167 | 0.20851072 | 0.031014102 | 0.013960137 |
| pglib_opf_case3120sp_k | veragrid | pypsa | branch_loading | percentage_points | 3693/3693 | 8.5883938 | 2.8265145 | 1.0177024 | 0.37810409 |
| pglib_opf_case3120sp_k__api | matpower | veragrid | generator_power | MW | 0/298 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | veragrid | served_load | MW | 0/2314 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | veragrid | branch_angle_difference | degrees | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | veragrid | branch_loading | percentage_points | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | generator_power | MW | 0/298 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | served_load | MW | 0/2314 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | branch_angle_difference | degrees | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | branch_loading | percentage_points | 0/3693 | N/A | N/A | N/A | N/A |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | generator_power | MW | 298/298 | 44.79374 | 17.707457 | 0.63096466 | 0.74872584 |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | served_load | MW | 2314/2314 | 0 | 0 | 0 | 0 |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 3693/3693 | 0.49180297 | 0.20892095 | 0.033670441 | 0.013132814 |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | branch_loading | percentage_points | 3693/3693 | 9.2270659 | 2.6655954 | 0.96424339 | 0.34266706 |
| pglib_opf_case3375wp_k | matpower | veragrid | generator_power | MW | 479/479 | 71.924418 | 34.043126 | 3.7977088e-11 | 0.93357618 |
| pglib_opf_case3375wp_k | matpower | veragrid | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k | matpower | veragrid | branch_angle_difference | degrees | 4161/4161 | 0.91769821 | 0.27318644 | 0.034235595 | 0.016916616 |
| pglib_opf_case3375wp_k | matpower | veragrid | branch_loading | percentage_points | 4161/4161 | 6.1655691 | 1.8915278 | 0.65255774 | 0.23162244 |
| pglib_opf_case3375wp_k | matpower | pypsa | generator_power | MW | 479/479 | 76.924708 | 34.043126 | 3.7988457e-11 | 1.0681925 |
| pglib_opf_case3375wp_k | matpower | pypsa | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k | matpower | pypsa | branch_angle_difference | degrees | 4161/4161 | 2.5267814 | 0.09814848 | 0.01231935 | 0.008478768 |
| pglib_opf_case3375wp_k | matpower | pypsa | branch_loading | percentage_points | 4161/4161 | 10.639655 | 8.8323304e-11 | 1.7102764e-11 | 0.007499213 |
| pglib_opf_case3375wp_k | veragrid | pypsa | generator_power | MW | 479/479 | 80.2 | 5.82777 | 7.1054274e-15 | 0.44550189 |
| pglib_opf_case3375wp_k | veragrid | pypsa | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k | veragrid | pypsa | branch_angle_difference | degrees | 4161/4161 | 2.5163619 | 0.30321116 | 0.045863694 | 0.021879636 |
| pglib_opf_case3375wp_k | veragrid | pypsa | branch_loading | percentage_points | 4161/4161 | 12.956381 | 1.8915278 | 0.65255774 | 0.23550727 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | generator_power | MW | 479/479 | 215.5571 | 143.01833 | 37.407871 | 9.6391372 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | branch_angle_difference | degrees | 4161/4161 | 4.2698554 | 0.43824865 | 0.065247127 | 0.033646911 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | branch_loading | percentage_points | 4161/4161 | 69.006281 | 8.7651287 | 1.2426446 | 0.62583779 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | generator_power | MW | 479/479 | 161.15087 | 119.60915 | 36.135234 | 8.9050787 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | branch_angle_difference | degrees | 4161/4161 | 4.4458712 | 0.15202498 | 0.013788419 | 0.015162513 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | branch_loading | percentage_points | 4161/4161 | 69.006281 | 7.8415127e-09 | 3.7715608e-11 | 0.089713049 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | generator_power | MW | 479/479 | 207.19715 | 93.885422 | 0.21444545 | 3.0117635 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | served_load | MW | 2434/2434 | 0 | 0 | 0 | 0 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | branch_angle_difference | degrees | 4161/4161 | 5.9721973 | 0.43329525 | 0.078479835 | 0.035924569 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | branch_loading | percentage_points | 4161/4161 | 41.029284 | 8.4321799 | 1.2145965 | 0.59682573 |
| pglib_opf_case3970_goc | matpower | veragrid | generator_power | MW | 383/383 | 1.9980973e-08 | 1.1974095e-10 | 7.5459639e-12 | 6.0171819e-11 |
| pglib_opf_case3970_goc | matpower | veragrid | served_load | MW | 2744/2744 | 0 | 0 | 0 | 0 |
| pglib_opf_case3970_goc | matpower | veragrid | branch_angle_difference | degrees | 6641/6641 | 1.5696311e-10 | 1.9316282e-11 | 3.6530778e-12 | 1.7774198e-12 |
| pglib_opf_case3970_goc | matpower | veragrid | branch_loading | percentage_points | 6641/6641 | 8.7271825e-09 | 6.1738632e-10 | 1.5813839e-10 | 7.2571443e-11 |
| pglib_opf_case3970_goc | matpower | pypsa | generator_power | MW | 383/383 | 5.8417982e-10 | 1.135264e-10 | 7.5459639e-12 | 8.2175346e-12 |
| pglib_opf_case3970_goc | matpower | pypsa | served_load | MW | 2744/2744 | 0 | 0 | 0 | 0 |
| pglib_opf_case3970_goc | matpower | pypsa | branch_angle_difference | degrees | 6641/6641 | 9.9973363e-12 | 1.4646062e-12 | 4.3143267e-13 | 1.8768107e-13 |
| pglib_opf_case3970_goc | matpower | pypsa | branch_loading | percentage_points | 6641/6641 | 8.4702094e-09 | 6.5739201e-10 | 6.6988193e-11 | 4.5485819e-11 |
| pglib_opf_case3970_goc | veragrid | pypsa | generator_power | MW | 383/383 | 2.0063453e-08 | 8.3844043e-15 | 2.220446e-16 | 5.2385391e-11 |
| pglib_opf_case3970_goc | veragrid | pypsa | served_load | MW | 2744/2744 | 0 | 0 | 0 | 0 |
| pglib_opf_case3970_goc | veragrid | pypsa | branch_angle_difference | degrees | 6641/6641 | 1.5596879e-10 | 2.0022561e-11 | 3.8997694e-12 | 1.8492151e-12 |
| pglib_opf_case3970_goc | veragrid | pypsa | branch_loading | percentage_points | 6641/6641 | 8.5748102e-09 | 1.0829424e-09 | 2.060343e-10 | 1.0318586e-10 |
| pglib_opf_case3970_goc__api | matpower | veragrid | generator_power | MW | 0/383 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | veragrid | served_load | MW | 0/2744 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | generator_power | MW | 0/383 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | served_load | MW | 0/2744 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6641 | N/A | N/A | N/A | N/A |
| pglib_opf_case3970_goc__api | veragrid | pypsa | generator_power | MW | 383/383 | 7.8325456e-08 | 5.3479604e-08 | 2.9146008e-09 | 2.1720458e-09 |
| pglib_opf_case3970_goc__api | veragrid | pypsa | served_load | MW | 2744/2744 | 0 | 0 | 0 | 0 |
| pglib_opf_case3970_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6641/6641 | 4.7467097e-09 | 3.1127558e-10 | 4.7951643e-11 | 2.5249239e-11 |
| pglib_opf_case3970_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6641/6641 | 6.4592736e-08 | 1.0214191e-08 | 1.9379343e-09 | 9.1649215e-10 |
| pglib_opf_case39_epri | matpower | veragrid | generator_power | MW | 10/10 | 0.00029341293 | 0.00029341091 | 0.00029339277 | 5.8682585e-05 |
| pglib_opf_case39_epri | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri | matpower | veragrid | branch_angle_difference | degrees | 46/46 | 0.63850417 | 0.61287576 | 0.13195603 | 0.044560237 |
| pglib_opf_case39_epri | matpower | veragrid | branch_loading | percentage_points | 46/46 | 0.0037584711 | 0.0037584711 | 0.00059401705 | 0.00034797969 |
| pglib_opf_case39_epri | matpower | pypsa | generator_power | MW | 10/10 | 2.4751728e-08 | 2.3305067e-08 | 1.0285117e-08 | 4.9503033e-09 |
| pglib_opf_case39_epri | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri | matpower | pypsa | branch_angle_difference | degrees | 46/46 | 2.5237379e-10 | 2.3576442e-10 | 5.5324634e-11 | 3.3082516e-11 |
| pglib_opf_case39_epri | matpower | pypsa | branch_loading | percentage_points | 46/46 | 3.7650834e-09 | 3.3083803e-09 | 9.1081809e-10 | 5.0524585e-10 |
| pglib_opf_case39_epri | veragrid | pypsa | generator_power | MW | 10/10 | 0.00029338817 | 0.00029338817 | 0.00029338817 | 5.8677634e-05 |
| pglib_opf_case39_epri | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri | veragrid | pypsa | branch_angle_difference | degrees | 46/46 | 0.63850417 | 0.61287576 | 0.13195603 | 0.044560237 |
| pglib_opf_case39_epri | veragrid | pypsa | branch_loading | percentage_points | 46/46 | 0.0037584711 | 0.0037584711 | 0.00059401669 | 0.00034797947 |
| pglib_opf_case39_epri__api | matpower | veragrid | generator_power | MW | 10/10 | 0.13502355 | 0.12957502 | 0.080538269 | 0.027004716 |
| pglib_opf_case39_epri__api | matpower | veragrid | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri__api | matpower | veragrid | branch_angle_difference | degrees | 46/46 | 1.4988504 | 1.1253555 | 0.22501771 | 0.077991464 |
| pglib_opf_case39_epri__api | matpower | veragrid | branch_loading | percentage_points | 46/46 | 0.019295532 | 0.019295532 | 0.010089869 | 0.0042809452 |
| pglib_opf_case39_epri__api | matpower | pypsa | generator_power | MW | 10/10 | 2.3135044e-08 | 2.214307e-08 | 1.3215299e-08 | 7.0486257e-09 |
| pglib_opf_case39_epri__api | matpower | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri__api | matpower | pypsa | branch_angle_difference | degrees | 46/46 | 2.3336888e-10 | 2.1898878e-10 | 1.05147e-10 | 4.3378802e-11 |
| pglib_opf_case39_epri__api | matpower | pypsa | branch_loading | percentage_points | 46/46 | 3.4814747e-09 | 3.0715498e-09 | 1.0068097e-09 | 6.0905564e-10 |
| pglib_opf_case39_epri__api | veragrid | pypsa | generator_power | MW | 10/10 | 0.13502356 | 0.12957504 | 0.080538277 | 0.027004713 |
| pglib_opf_case39_epri__api | veragrid | pypsa | served_load | MW | 21/21 | 0 | 0 | 0 | 0 |
| pglib_opf_case39_epri__api | veragrid | pypsa | branch_angle_difference | degrees | 46/46 | 1.4988504 | 1.1253555 | 0.22501771 | 0.077991464 |
| pglib_opf_case39_epri__api | veragrid | pypsa | branch_loading | percentage_points | 46/46 | 0.019295532 | 0.019295532 | 0.010089868 | 0.0042809449 |
| pglib_opf_case3_lmbd | matpower | veragrid | generator_power | MW | 3/3 | 3.3284209e-08 | 3.3284209e-08 | 3.3284209e-08 | 2.2189473e-08 |
| pglib_opf_case3_lmbd | matpower | veragrid | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd | matpower | veragrid | branch_angle_difference | degrees | 3/3 | 1.0358527e-08 | 1.0264771e-08 | 9.4209668e-09 | 6.9056846e-09 |
| pglib_opf_case3_lmbd | matpower | veragrid | branch_loading | percentage_points | 3/3 | 2.6392755e-08 | 2.5869364e-08 | 2.1158843e-08 | 8.9208597e-09 |
| pglib_opf_case3_lmbd | matpower | pypsa | generator_power | MW | 3/3 | 3.3284209e-08 | 3.3284209e-08 | 3.3284203e-08 | 2.2189463e-08 |
| pglib_opf_case3_lmbd | matpower | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd | matpower | pypsa | branch_angle_difference | degrees | 3/3 | 1.0358525e-08 | 1.0264769e-08 | 9.4209661e-09 | 6.9056825e-09 |
| pglib_opf_case3_lmbd | matpower | pypsa | branch_loading | percentage_points | 3/3 | 2.6392755e-08 | 2.5869364e-08 | 2.1158843e-08 | 8.9208596e-09 |
| pglib_opf_case3_lmbd | veragrid | pypsa | generator_power | MW | 3/3 | 2.8421709e-14 | 2.7853275e-14 | 2.2737368e-14 | 9.4739031e-15 |
| pglib_opf_case3_lmbd | veragrid | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd | veragrid | pypsa | branch_angle_difference | degrees | 3/3 | 1.0658141e-14 | 1.0587087e-14 | 9.9475983e-15 | 6.8093679e-15 |
| pglib_opf_case3_lmbd | veragrid | pypsa | branch_loading | percentage_points | 3/3 | 1.2490009e-16 | 1.2462253e-16 | 1.2212453e-16 | 7.8640798e-17 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | generator_power | MW | 3/3 | 3.9650615e-08 | 3.9650615e-08 | 3.9650615e-08 | 2.6433743e-08 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | branch_angle_difference | degrees | 3/3 | 1.233985e-08 | 1.2228161e-08 | 1.1222958e-08 | 8.2265667e-09 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | branch_loading | percentage_points | 3/3 | 3.1441019e-08 | 3.0817516e-08 | 2.5205993e-08 | 1.0627194e-08 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | generator_power | MW | 3/3 | 3.9650615e-08 | 3.9650615e-08 | 3.965061e-08 | 2.6433734e-08 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | branch_angle_difference | degrees | 3/3 | 1.2339843e-08 | 1.2228154e-08 | 1.1222954e-08 | 8.226562e-09 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | branch_loading | percentage_points | 3/3 | 3.1441019e-08 | 3.0817516e-08 | 2.5205993e-08 | 1.0627194e-08 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | generator_power | MW | 3/3 | 2.8421709e-14 | 2.7853275e-14 | 2.2737368e-14 | 9.4739031e-15 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | branch_angle_difference | degrees | 3/3 | 1.4210855e-14 | 1.4068746e-14 | 1.2789769e-14 | 9.4739031e-15 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | branch_loading | percentage_points | 3/3 | 1.3877788e-16 | 1.3822277e-16 | 1.3322676e-16 | 8.3266727e-17 |
| pglib_opf_case4020_goc | matpower | veragrid | generator_power | MW | 352/352 | 7.8555001 | 3.0980758e-09 | 1.1952039e-10 | 0.044633523 |
| pglib_opf_case4020_goc | matpower | veragrid | served_load | MW | 2606/2606 | 0 | 0 | 0 | 0 |
| pglib_opf_case4020_goc | matpower | veragrid | branch_angle_difference | degrees | 6988/6988 | 0.10401932 | 0.054014882 | 0.02709552 | 0.0079073961 |
| pglib_opf_case4020_goc | matpower | veragrid | branch_loading | percentage_points | 6988/6988 | 2.655138 | 0.86116246 | 0.2973866 | 0.11762986 |
| pglib_opf_case4020_goc | matpower | pypsa | generator_power | MW | 352/352 | 7.8555001 | 3.0980758e-09 | 1.1952039e-10 | 0.044633523 |
| pglib_opf_case4020_goc | matpower | pypsa | served_load | MW | 2606/2606 | 0 | 0 | 0 | 0 |
| pglib_opf_case4020_goc | matpower | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.92992 | 0.79906616 | 0.098768621 | 0.055851125 |
| pglib_opf_case4020_goc | matpower | pypsa | branch_loading | percentage_points | 6988/6988 | 9.6156143e-08 | 5.3303539e-09 | 5.3803291e-10 | 3.5740823e-10 |
| pglib_opf_case4020_goc | veragrid | pypsa | generator_power | MW | 352/352 | 5.3426646e-08 | 4.2348347e-14 | 0 | 1.5178149e-10 |
| pglib_opf_case4020_goc | veragrid | pypsa | served_load | MW | 2606/2606 | 0 | 0 | 0 | 0 |
| pglib_opf_case4020_goc | veragrid | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.928116 | 0.80196536 | 0.10085535 | 0.060644255 |
| pglib_opf_case4020_goc | veragrid | pypsa | branch_loading | percentage_points | 6988/6988 | 2.655138 | 0.86116247 | 0.2973866 | 0.11762986 |
| pglib_opf_case4020_goc__api | matpower | veragrid | generator_power | MW | 0/352 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | veragrid | served_load | MW | 0/2606 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | generator_power | MW | 0/352 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | served_load | MW | 0/2606 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6988 | N/A | N/A | N/A | N/A |
| pglib_opf_case4020_goc__api | veragrid | pypsa | generator_power | MW | 352/352 | 776.44493 | 269.83772 | 4.9512584 | 10.782352 |
| pglib_opf_case4020_goc__api | veragrid | pypsa | served_load | MW | 2606/2606 | 0.95888789 | 0 | 0 | 0.00036795391 |
| pglib_opf_case4020_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6988/6988 | 5.8253087 | 1.1127067 | 0.22252079 | 0.099499627 |
| pglib_opf_case4020_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6988/6988 | 27.805276 | 10.016881 | 2.7749073 | 1.0729997 |
| pglib_opf_case4601_goc | matpower | veragrid | generator_power | MW | 408/408 | 1.2464767e-08 | 4.6369122e-10 | 1.3824675e-11 | 8.0408947e-11 |
| pglib_opf_case4601_goc | matpower | veragrid | served_load | MW | 3370/3370 | 0 | 0 | 0 | 0 |
| pglib_opf_case4601_goc | matpower | veragrid | branch_angle_difference | degrees | 7199/7199 | 5.403713e-10 | 4.1444852e-11 | 5.1289417e-12 | 2.919125e-12 |
| pglib_opf_case4601_goc | matpower | veragrid | branch_loading | percentage_points | 7199/7199 | 1.0326275e-08 | 9.2145008e-10 | 1.6512089e-10 | 7.893624e-11 |
| pglib_opf_case4601_goc | matpower | pypsa | generator_power | MW | 408/408 | 3.6984851e-09 | 4.6370443e-10 | 1.3824675e-11 | 3.5580056e-11 |
| pglib_opf_case4601_goc | matpower | pypsa | served_load | MW | 3370/3370 | 0 | 0 | 0 | 0 |
| pglib_opf_case4601_goc | matpower | pypsa | branch_angle_difference | degrees | 7199/7199 | 5.9024785e-11 | 5.3495874e-12 | 1.0630163e-12 | 4.7801073e-13 |
| pglib_opf_case4601_goc | matpower | pypsa | branch_loading | percentage_points | 7199/7199 | 1.0233348e-08 | 1.6688175e-09 | 2.470486e-10 | 1.1961516e-10 |
| pglib_opf_case4601_goc | veragrid | pypsa | generator_power | MW | 408/408 | 9.1604306e-09 | 2.8421709e-14 | 8.8817842e-16 | 4.4829987e-11 |
| pglib_opf_case4601_goc | veragrid | pypsa | served_load | MW | 3370/3370 | 0 | 0 | 0 | 0 |
| pglib_opf_case4601_goc | veragrid | pypsa | branch_angle_difference | degrees | 7199/7199 | 5.4223825e-10 | 4.0808732e-11 | 4.6538988e-12 | 2.7656821e-12 |
| pglib_opf_case4601_goc | veragrid | pypsa | branch_loading | percentage_points | 7199/7199 | 1.5679387e-08 | 1.8195218e-09 | 3.0970426e-10 | 1.4962304e-10 |
| pglib_opf_case4601_goc__api | matpower | veragrid | generator_power | MW | 0/408 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | veragrid | served_load | MW | 0/3370 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | generator_power | MW | 0/408 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | served_load | MW | 0/3370 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/7199 | N/A | N/A | N/A | N/A |
| pglib_opf_case4601_goc__api | veragrid | pypsa | generator_power | MW | 408/408 | 8.7349966e-07 | 1.0155825e-07 | 6.1137513e-10 | 5.2282584e-09 |
| pglib_opf_case4601_goc__api | veragrid | pypsa | served_load | MW | 3370/3370 | 0 | 0 | 0 | 0 |
| pglib_opf_case4601_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 7199/7199 | 1.2443016e-09 | 3.1929472e-10 | 6.1238925e-11 | 2.4662095e-11 |
| pglib_opf_case4601_goc__api | veragrid | pypsa | branch_loading | percentage_points | 7199/7199 | 4.5236985e-07 | 1.1393991e-08 | 2.8990961e-09 | 1.1513209e-09 |
| pglib_opf_case4619_goc | matpower | veragrid | generator_power | MW | 347/347 | 4.3371319e-08 | 1.7708649e-09 | 1.8758612e-10 | 2.4430278e-10 |
| pglib_opf_case4619_goc | matpower | veragrid | served_load | MW | 3129/3129 | 0 | 0 | 0 | 0 |
| pglib_opf_case4619_goc | matpower | veragrid | branch_angle_difference | degrees | 8150/8150 | 0.090402402 | 0.036856857 | 0.010382127 | 0.0039666028 |
| pglib_opf_case4619_goc | matpower | veragrid | branch_loading | percentage_points | 8150/8150 | 2.3042489 | 0.80010098 | 0.2620639 | 0.093978327 |
| pglib_opf_case4619_goc | matpower | pypsa | generator_power | MW | 347/347 | 1.0751986e-08 | 1.7708649e-09 | 1.8758897e-10 | 1.5029834e-10 |
| pglib_opf_case4619_goc | matpower | pypsa | served_load | MW | 3129/3129 | 0 | 0 | 0 | 0 |
| pglib_opf_case4619_goc | matpower | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2331153 | 1.4447466 | 0.17804657 | 0.08813975 |
| pglib_opf_case4619_goc | matpower | pypsa | branch_loading | percentage_points | 8150/8150 | 2.0472086e-09 | 2.682059e-10 | 6.3695582e-11 | 2.8323339e-11 |
| pglib_opf_case4619_goc | veragrid | pypsa | generator_power | MW | 347/347 | 3.2619333e-08 | 4.3769433e-14 | 0 | 9.4004997e-11 |
| pglib_opf_case4619_goc | veragrid | pypsa | served_load | MW | 3129/3129 | 0 | 0 | 0 | 0 |
| pglib_opf_case4619_goc | veragrid | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2330134 | 1.4489321 | 0.1798681 | 0.089531109 |
| pglib_opf_case4619_goc | veragrid | pypsa | branch_loading | percentage_points | 8150/8150 | 2.3042489 | 0.80010098 | 0.2620639 | 0.093978327 |
| pglib_opf_case4619_goc__api | matpower | veragrid | generator_power | MW | 0/347 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | veragrid | served_load | MW | 0/3129 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | generator_power | MW | 0/347 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | served_load | MW | 0/3129 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/8150 | N/A | N/A | N/A | N/A |
| pglib_opf_case4619_goc__api | veragrid | pypsa | generator_power | MW | 347/347 | 440.17974 | 229.57495 | 7.2183048 | 9.8172696 |
| pglib_opf_case4619_goc__api | veragrid | pypsa | served_load | MW | 3129/3129 | 0 | 0 | 0 | 0 |
| pglib_opf_case4619_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 8150/8150 | 9.2312962 | 1.6299904 | 0.26174852 | 0.12227447 |
| pglib_opf_case4619_goc__api | veragrid | pypsa | branch_loading | percentage_points | 8150/8150 | 86.632181 | 10.154282 | 2.195468 | 0.98214084 |
| pglib_opf_case4661_sdet | matpower | veragrid | generator_power | MW | 724/724 | 158.42216 | 17.93631 | 4.0120297e-10 | 0.84751201 |
| pglib_opf_case4661_sdet | matpower | veragrid | served_load | MW | 2683/2683 | 0 | 0 | 0 | 0 |
| pglib_opf_case4661_sdet | matpower | veragrid | branch_angle_difference | degrees | 5997/5997 | 2.5630792 | 0.23598943 | 0.047039035 | 0.018053488 |
| pglib_opf_case4661_sdet | matpower | veragrid | branch_loading | percentage_points | 5997/5997 | 38.916714 | 2.3088468 | 0.80856155 | 0.29674848 |
| pglib_opf_case4661_sdet | matpower | pypsa | generator_power | MW | 724/724 | 1.9704061e-08 | 1.7851366e-09 | 1.4142927e-10 | 1.4657924e-10 |
| pglib_opf_case4661_sdet | matpower | pypsa | served_load | MW | 2683/2683 | 0 | 0 | 0 | 0 |
| pglib_opf_case4661_sdet | matpower | pypsa | branch_angle_difference | degrees | 5997/5997 | 3.4261849e-10 | 3.7412469e-11 | 5.4735383e-12 | 2.6540079e-12 |
| pglib_opf_case4661_sdet | matpower | pypsa | branch_loading | percentage_points | 5997/5997 | 1.2472526e-08 | 8.5942322e-10 | 1.2723689e-10 | 6.5663599e-11 |
| pglib_opf_case4661_sdet | veragrid | pypsa | generator_power | MW | 724/724 | 158.42216 | 17.93631 | 5.6843419e-14 | 0.84751201 |
| pglib_opf_case4661_sdet | veragrid | pypsa | served_load | MW | 2683/2683 | 0 | 0 | 0 | 0 |
| pglib_opf_case4661_sdet | veragrid | pypsa | branch_angle_difference | degrees | 5997/5997 | 2.5630792 | 0.23598943 | 0.047039035 | 0.018053488 |
| pglib_opf_case4661_sdet | veragrid | pypsa | branch_loading | percentage_points | 5997/5997 | 38.916714 | 2.3088468 | 0.80856155 | 0.29674848 |
| pglib_opf_case4661_sdet__api | matpower | veragrid | generator_power | MW | 0/724 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | served_load | MW | 0/2683 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | veragrid | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | generator_power | MW | 0/724 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | served_load | MW | 0/2683 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | branch_loading | percentage_points | 0/5997 | N/A | N/A | N/A | N/A |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | generator_power | MW | 724/724 | 53.845277 | 19.607372 | 0.56375452 | 0.82964065 |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | served_load | MW | 2683/2683 | 0 | 0 | 0 | 0 |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 5997/5997 | 1.1664313 | 0.29704324 | 0.058601736 | 0.021590126 |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 5997/5997 | 22.943798 | 3.9293756 | 0.97043081 | 0.37387634 |
| pglib_opf_case4837_goc | matpower | veragrid | generator_power | MW | 332/332 | 18.887575 | 9.4437671 | 2.0292283e-10 | 0.21415457 |
| pglib_opf_case4837_goc | matpower | veragrid | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc | matpower | veragrid | branch_angle_difference | degrees | 7765/7765 | 0.035191864 | 0.0014720265 | 2.5182226e-05 | 7.2464376e-05 |
| pglib_opf_case4837_goc | matpower | veragrid | branch_loading | percentage_points | 7765/7765 | 0.29883895 | 0.013779669 | 0.00041919085 | 0.00062056818 |
| pglib_opf_case4837_goc | matpower | pypsa | generator_power | MW | 332/332 | 18.887534 | 9.4437671 | 2.0292301e-10 | 0.21401066 |
| pglib_opf_case4837_goc | matpower | pypsa | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc | matpower | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939655 | 0.32880025 | 0.019948159 | 0.017321155 |
| pglib_opf_case4837_goc | matpower | pypsa | branch_loading | percentage_points | 7765/7765 | 1.48983e-08 | 1.9758172e-09 | 2.6934401e-10 | 1.4330802e-10 |
| pglib_opf_case4837_goc | veragrid | pypsa | generator_power | MW | 332/332 | 0.015126898 | 0.006163204 | 1.7763568e-15 | 0.00014467428 |
| pglib_opf_case4837_goc | veragrid | pypsa | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc | veragrid | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939592 | 0.32468641 | 0.019935329 | 0.017261849 |
| pglib_opf_case4837_goc | veragrid | pypsa | branch_loading | percentage_points | 7765/7765 | 0.29883895 | 0.013779672 | 0.00041919102 | 0.00062056813 |
| pglib_opf_case4837_goc__api | matpower | veragrid | generator_power | MW | 332/332 | 397.5 | 147.05463 | 22.930533 | 9.4665588 |
| pglib_opf_case4837_goc__api | matpower | veragrid | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc__api | matpower | veragrid | branch_angle_difference | degrees | 7765/7765 | 22.326491 | 1.1666993 | 0.13684203 | 0.075217521 |
| pglib_opf_case4837_goc__api | matpower | veragrid | branch_loading | percentage_points | 7765/7765 | 59.176308 | 13.655433 | 2.6396252 | 1.0842746 |
| pglib_opf_case4837_goc__api | matpower | pypsa | generator_power | MW | 332/332 | 397.5 | 147.05463 | 22.930247 | 9.4362117 |
| pglib_opf_case4837_goc__api | matpower | pypsa | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc__api | matpower | pypsa | branch_angle_difference | degrees | 7765/7765 | 22.386545 | 1.4091154 | 0.16611557 | 0.086550085 |
| pglib_opf_case4837_goc__api | matpower | pypsa | branch_loading | percentage_points | 7765/7765 | 59.190332 | 13.719402 | 2.5992664 | 1.0786569 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | generator_power | MW | 332/332 | 3.0964669 | 0.94637376 | 0.00045504905 | 0.041593055 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | served_load | MW | 2753/2753 | 0 | 0 | 0 | 0 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 7765/7765 | 4.0939524 | 0.32025064 | 0.020967455 | 0.017387756 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | branch_loading | percentage_points | 7765/7765 | 1.0882622 | 0.17884564 | 0.023033283 | 0.011143788 |
| pglib_opf_case4917_goc | matpower | veragrid | generator_power | MW | 567/567 | 326.46175 | 110.32154 | 8.2487001 | 5.1312561 |
| pglib_opf_case4917_goc | matpower | veragrid | served_load | MW | 2619/2619 | 0 | 0 | 0 | 0 |
| pglib_opf_case4917_goc | matpower | veragrid | branch_angle_difference | degrees | 6726/6726 | 2.7103372 | 0.28185356 | 0.051994813 | 0.022027702 |
| pglib_opf_case4917_goc | matpower | veragrid | branch_loading | percentage_points | 6726/6726 | 39.958599 | 7.2336329 | 1.6202531 | 0.59882043 |
| pglib_opf_case4917_goc | matpower | pypsa | generator_power | MW | 567/567 | 29.95628 | 1.7132909e-07 | 5.8420857e-09 | 0.10566589 |
| pglib_opf_case4917_goc | matpower | pypsa | served_load | MW | 2619/2619 | 0 | 0 | 0 | 0 |
| pglib_opf_case4917_goc | matpower | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.390788 | 0.43561925 | 0.047776075 | 0.026544855 |
| pglib_opf_case4917_goc | matpower | pypsa | branch_loading | percentage_points | 6726/6726 | 11.982512 | 9.1270245e-09 | 1.20738e-09 | 0.0035630431 |
| pglib_opf_case4917_goc | veragrid | pypsa | generator_power | MW | 567/567 | 326.46175 | 110.32154 | 8.2487001 | 5.236922 |
| pglib_opf_case4917_goc | veragrid | pypsa | served_load | MW | 2619/2619 | 0 | 0 | 0 | 0 |
| pglib_opf_case4917_goc | veragrid | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.295776 | 0.50561458 | 0.086807835 | 0.03998271 |
| pglib_opf_case4917_goc | veragrid | pypsa | branch_loading | percentage_points | 6726/6726 | 39.958599 | 7.2336329 | 1.6202531 | 0.60238347 |
| pglib_opf_case4917_goc__api | matpower | veragrid | generator_power | MW | 0/567 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | veragrid | served_load | MW | 0/2619 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | generator_power | MW | 0/567 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | served_load | MW | 0/2619 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/6726 | N/A | N/A | N/A | N/A |
| pglib_opf_case4917_goc__api | veragrid | pypsa | generator_power | MW | 567/567 | 76.816191 | 60.431405 | 2.6280352 | 1.9803045 |
| pglib_opf_case4917_goc__api | veragrid | pypsa | served_load | MW | 2619/2619 | 0 | 0 | 0 | 0 |
| pglib_opf_case4917_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 6726/6726 | 15.433453 | 0.49391383 | 0.071999873 | 0.035516852 |
| pglib_opf_case4917_goc__api | veragrid | pypsa | branch_loading | percentage_points | 6726/6726 | 62.452188 | 4.4459146 | 0.49839381 | 0.27599559 |
| pglib_opf_case500_goc | matpower | veragrid | generator_power | MW | 171/171 | 6.2973846 | 1.7626941 | 2.9731346e-09 | 0.073653624 |
| pglib_opf_case500_goc | matpower | veragrid | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc | matpower | veragrid | branch_angle_difference | degrees | 728/728 | 0.4397861 | 0.25567281 | 0.039665213 | 0.019744347 |
| pglib_opf_case500_goc | matpower | veragrid | branch_loading | percentage_points | 728/728 | 1.6106578 | 0.94756749 | 0.34145727 | 0.13675267 |
| pglib_opf_case500_goc | matpower | pypsa | generator_power | MW | 171/171 | 5.2459649 | 1.7626941 | 2.9731346e-09 | 0.061356318 |
| pglib_opf_case500_goc | matpower | pypsa | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc | matpower | pypsa | branch_angle_difference | degrees | 728/728 | 3.2963929e-08 | 4.8767085e-10 | 1.4197492e-10 | 1.0308278e-10 |
| pglib_opf_case500_goc | matpower | pypsa | branch_loading | percentage_points | 728/728 | 3.9109042e-07 | 7.6287842e-09 | 2.2890754e-09 | 1.4621184e-09 |
| pglib_opf_case500_goc | veragrid | pypsa | generator_power | MW | 171/171 | 6.2973848 | 1.8892154 | 1.4210855e-14 | 0.073653624 |
| pglib_opf_case500_goc | veragrid | pypsa | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc | veragrid | pypsa | branch_angle_difference | degrees | 728/728 | 0.4397861 | 0.25567281 | 0.039665213 | 0.019744347 |
| pglib_opf_case500_goc | veragrid | pypsa | branch_loading | percentage_points | 728/728 | 1.6106578 | 0.94756749 | 0.34145727 | 0.13675267 |
| pglib_opf_case500_goc__api | matpower | veragrid | generator_power | MW | 171/171 | 719.29874 | 300.62778 | 46.572066 | 18.691364 |
| pglib_opf_case500_goc__api | matpower | veragrid | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc__api | matpower | veragrid | branch_angle_difference | degrees | 728/728 | 1.2517277 | 0.52534252 | 0.13478626 | 0.04979744 |
| pglib_opf_case500_goc__api | matpower | veragrid | branch_loading | percentage_points | 728/728 | 30.488277 | 6.2896911 | 1.1302256 | 0.58466398 |
| pglib_opf_case500_goc__api | matpower | pypsa | generator_power | MW | 171/171 | 719.29874 | 346.51978 | 46.572066 | 18.763 |
| pglib_opf_case500_goc__api | matpower | pypsa | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc__api | matpower | pypsa | branch_angle_difference | degrees | 728/728 | 4.3346306e-08 | 1.2072124e-08 | 1.3350671e-09 | 7.6758158e-10 |
| pglib_opf_case500_goc__api | matpower | pypsa | branch_loading | percentage_points | 728/728 | 1.327178e-06 | 4.0247664e-07 | 2.0175567e-08 | 1.6204477e-08 |
| pglib_opf_case500_goc__api | veragrid | pypsa | generator_power | MW | 171/171 | 79.692364 | 60.349312 | 0.956825 | 2.4036924 |
| pglib_opf_case500_goc__api | veragrid | pypsa | served_load | MW | 281/281 | 0 | 0 | 0 | 0 |
| pglib_opf_case500_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 728/728 | 1.2517277 | 0.52534254 | 0.13478626 | 0.049797441 |
| pglib_opf_case500_goc__api | veragrid | pypsa | branch_loading | percentage_points | 728/728 | 30.488279 | 6.2896914 | 1.1302256 | 0.58466399 |
| pglib_opf_case5658_epigrids | matpower | veragrid | generator_power | MW | 474/474 | 1.9032541e-08 | 3.2205563e-10 | 2.7063862e-11 | 6.3667002e-11 |
| pglib_opf_case5658_epigrids | matpower | veragrid | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids | matpower | veragrid | branch_angle_difference | degrees | 9072/9072 | 3.8624975e-10 | 5.0014494e-11 | 8.0293328e-12 | 3.6616511e-12 |
| pglib_opf_case5658_epigrids | matpower | veragrid | branch_loading | percentage_points | 9072/9072 | 2.8001892e-08 | 2.4302744e-09 | 3.7578545e-10 | 1.8626733e-10 |
| pglib_opf_case5658_epigrids | matpower | pypsa | generator_power | MW | 474/474 | 2.8970657e-09 | 3.2205563e-10 | 2.7068836e-11 | 2.6486942e-11 |
| pglib_opf_case5658_epigrids | matpower | pypsa | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids | matpower | pypsa | branch_angle_difference | degrees | 9072/9072 | 7.15219e-11 | 3.5315079e-12 | 7.0609976e-13 | 3.4303803e-13 |
| pglib_opf_case5658_epigrids | matpower | pypsa | branch_loading | percentage_points | 9072/9072 | 2.6138736e-09 | 2.1347805e-10 | 4.5020343e-11 | 2.0086567e-11 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | generator_power | MW | 474/474 | 1.7623222e-08 | 5.6843419e-14 | 4.4408921e-16 | 3.7181412e-11 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | branch_angle_difference | degrees | 9072/9072 | 3.8646245e-10 | 4.9370506e-11 | 8.0656329e-12 | 3.7030202e-12 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | branch_loading | percentage_points | 9072/9072 | 2.8084344e-08 | 2.4535046e-09 | 4.0130566e-10 | 1.9293302e-10 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | generator_power | MW | 474/474 | 2.2233493e-08 | 3.637366e-09 | 1.4195933e-10 | 2.1016381e-10 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | branch_angle_difference | degrees | 9072/9072 | 1.6132407e-10 | 2.3124169e-11 | 2.6782687e-12 | 1.4039241e-12 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | branch_loading | percentage_points | 9072/9072 | 6.4061498e-09 | 5.5710585e-10 | 1.1155841e-10 | 5.5071881e-11 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | generator_power | MW | 474/474 | 2.3680286e-08 | 3.4799967e-09 | 1.5512569e-10 | 2.0298328e-10 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | branch_angle_difference | degrees | 9072/9072 | 5.148415e-11 | 6.9259309e-12 | 1.3546941e-12 | 6.1198603e-13 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | branch_loading | percentage_points | 9072/9072 | 1.1319753e-08 | 1.1102779e-09 | 1.9785569e-10 | 9.3772697e-11 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | generator_power | MW | 474/474 | 1.5917777e-08 | 4.3051642e-09 | 1.7763568e-15 | 1.0878251e-10 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | served_load | MW | 4166/4166 | 0 | 0 | 0 | 0 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | branch_angle_difference | degrees | 9072/9072 | 1.6386781e-10 | 1.8843437e-11 | 2.4714453e-12 | 1.3202609e-12 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | branch_loading | percentage_points | 9072/9072 | 1.1244258e-08 | 1.527294e-09 | 2.5974778e-10 | 1.2161999e-10 |
| pglib_opf_case57_ieee | matpower | veragrid | generator_power | MW | 7/7 | 1.7047341e-09 | 1.6830849e-09 | 1.4882423e-09 | 5.9069211e-10 |
| pglib_opf_case57_ieee | matpower | veragrid | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee | matpower | veragrid | branch_angle_difference | degrees | 80/80 | 0.17565751 | 0.14223328 | 0.07993515 | 0.022091069 |
| pglib_opf_case57_ieee | matpower | veragrid | branch_loading | percentage_points | 80/80 | 0.66852178 | 0.53706227 | 0.1732204 | 0.073462511 |
| pglib_opf_case57_ieee | matpower | pypsa | generator_power | MW | 7/7 | 1.7048478e-09 | 1.6831918e-09 | 1.4882878e-09 | 5.9070429e-10 |
| pglib_opf_case57_ieee | matpower | pypsa | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee | matpower | pypsa | branch_angle_difference | degrees | 80/80 | 3.4983572e-11 | 3.3395011e-11 | 1.6033042e-11 | 5.8519662e-12 |
| pglib_opf_case57_ieee | matpower | pypsa | branch_loading | percentage_points | 80/80 | 2.111733e-10 | 2.0182156e-10 | 9.7123376e-11 | 3.6880508e-11 |
| pglib_opf_case57_ieee | veragrid | pypsa | generator_power | MW | 7/7 | 1.1368684e-13 | 1.0857093e-13 | 6.2527761e-14 | 2.0301221e-14 |
| pglib_opf_case57_ieee | veragrid | pypsa | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee | veragrid | pypsa | branch_angle_difference | degrees | 80/80 | 0.17565751 | 0.14223328 | 0.07993515 | 0.022091069 |
| pglib_opf_case57_ieee | veragrid | pypsa | branch_loading | percentage_points | 80/80 | 0.66852178 | 0.53706227 | 0.1732204 | 0.073462511 |
| pglib_opf_case57_ieee__api | matpower | veragrid | generator_power | MW | 7/7 | 0.2396829 | 0.23491638 | 0.19201762 | 0.06848083 |
| pglib_opf_case57_ieee__api | matpower | veragrid | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee__api | matpower | veragrid | branch_angle_difference | degrees | 80/80 | 0.27815519 | 0.2544731 | 0.095039398 | 0.033234099 |
| pglib_opf_case57_ieee__api | matpower | veragrid | branch_loading | percentage_points | 80/80 | 0.96691049 | 0.75172061 | 0.30857797 | 0.12491691 |
| pglib_opf_case57_ieee__api | matpower | pypsa | generator_power | MW | 7/7 | 1.8674342e-08 | 1.8260218e-08 | 1.45331e-08 | 5.684886e-09 |
| pglib_opf_case57_ieee__api | matpower | pypsa | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee__api | matpower | pypsa | branch_angle_difference | degrees | 80/80 | 5.0347282e-10 | 3.8766701e-10 | 1.980716e-10 | 6.4806532e-11 |
| pglib_opf_case57_ieee__api | matpower | pypsa | branch_loading | percentage_points | 80/80 | 3.0393892e-09 | 2.3477157e-09 | 1.243264e-09 | 4.0838436e-10 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | generator_power | MW | 7/7 | 0.23968289 | 0.23491636 | 0.1920176 | 0.068480825 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | served_load | MW | 42/42 | 0 | 0 | 0 | 0 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | branch_angle_difference | degrees | 80/80 | 0.27815519 | 0.2544731 | 0.095039398 | 0.033234099 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | branch_loading | percentage_points | 80/80 | 0.96691049 | 0.75172061 | 0.30857797 | 0.12491691 |
| pglib_opf_case588_sdet | matpower | veragrid | generator_power | MW | 95/95 | 27.578136 | 16.565139 | 0.065351669 | 0.95957008 |
| pglib_opf_case588_sdet | matpower | veragrid | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet | matpower | veragrid | branch_angle_difference | degrees | 686/686 | 0.73167569 | 0.41093459 | 0.066022464 | 0.027518665 |
| pglib_opf_case588_sdet | matpower | veragrid | branch_loading | percentage_points | 686/686 | 7.8684911 | 4.7281128 | 1.4325682 | 0.47414661 |
| pglib_opf_case588_sdet | matpower | pypsa | generator_power | MW | 95/95 | 3.8925862e-08 | 2.2233932e-08 | 3.474743e-09 | 1.6058352e-09 |
| pglib_opf_case588_sdet | matpower | pypsa | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet | matpower | pypsa | branch_angle_difference | degrees | 686/686 | 1.0055152e-09 | 5.2301843e-10 | 7.9952406e-11 | 3.3571896e-11 |
| pglib_opf_case588_sdet | matpower | pypsa | branch_loading | percentage_points | 686/686 | 9.9435482e-09 | 5.7975662e-09 | 2.1452435e-09 | 7.5978678e-10 |
| pglib_opf_case588_sdet | veragrid | pypsa | generator_power | MW | 95/95 | 27.578136 | 16.565139 | 0.065351665 | 0.95957008 |
| pglib_opf_case588_sdet | veragrid | pypsa | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet | veragrid | pypsa | branch_angle_difference | degrees | 686/686 | 0.73167569 | 0.41093459 | 0.066022464 | 0.027518665 |
| pglib_opf_case588_sdet | veragrid | pypsa | branch_loading | percentage_points | 686/686 | 7.8684911 | 4.7281128 | 1.4325682 | 0.47414661 |
| pglib_opf_case588_sdet__api | matpower | veragrid | generator_power | MW | 95/95 | 37.173837 | 24.405165 | 0.59915345 | 1.4202729 |
| pglib_opf_case588_sdet__api | matpower | veragrid | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet__api | matpower | veragrid | branch_angle_difference | degrees | 686/686 | 1.2458377 | 0.40845735 | 0.065238728 | 0.024859499 |
| pglib_opf_case588_sdet__api | matpower | veragrid | branch_loading | percentage_points | 686/686 | 23.233648 | 7.670197 | 1.7243805 | 0.59124267 |
| pglib_opf_case588_sdet__api | matpower | pypsa | generator_power | MW | 95/95 | 1.6712086e-08 | 1.0937288e-08 | 1.2982241e-09 | 7.3460188e-10 |
| pglib_opf_case588_sdet__api | matpower | pypsa | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet__api | matpower | pypsa | branch_angle_difference | degrees | 686/686 | 3.7801318e-10 | 3.2349534e-11 | 9.4138031e-12 | 3.6126339e-12 |
| pglib_opf_case588_sdet__api | matpower | pypsa | branch_loading | percentage_points | 686/686 | 6.6044095e-09 | 6.9400343e-10 | 2.3660363e-10 | 9.9128467e-11 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | generator_power | MW | 95/95 | 37.173837 | 24.405165 | 0.59915345 | 1.4202729 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | served_load | MW | 379/379 | 0 | 0 | 0 | 0 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | branch_angle_difference | degrees | 686/686 | 1.2458377 | 0.40845735 | 0.065238728 | 0.024859499 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | branch_loading | percentage_points | 686/686 | 23.233648 | 7.670197 | 1.7243805 | 0.59124267 |
| pglib_opf_case5_pjm | matpower | veragrid | generator_power | MW | 5/5 | 1.0367895e-06 | 1.0233874e-06 | 9.0276866e-07 | 4.2824329e-07 |
| pglib_opf_case5_pjm | matpower | veragrid | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm | matpower | veragrid | branch_angle_difference | degrees | 6/6 | 1.0595879e-08 | 1.0399453e-08 | 8.6316252e-09 | 3.7596196e-09 |
| pglib_opf_case5_pjm | matpower | veragrid | branch_loading | percentage_points | 6/6 | 1.4616665e-07 | 1.4403482e-07 | 1.2484827e-07 | 7.5387696e-08 |
| pglib_opf_case5_pjm | matpower | pypsa | generator_power | MW | 5/5 | 1.0367895e-06 | 1.0233874e-06 | 9.0276862e-07 | 4.2824326e-07 |
| pglib_opf_case5_pjm | matpower | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm | matpower | pypsa | branch_angle_difference | degrees | 6/6 | 1.0595866e-08 | 1.0399441e-08 | 8.6316141e-09 | 3.7596152e-09 |
| pglib_opf_case5_pjm | matpower | pypsa | branch_loading | percentage_points | 6/6 | 1.4616665e-07 | 1.4403481e-07 | 1.2484827e-07 | 7.5387696e-08 |
| pglib_opf_case5_pjm | veragrid | pypsa | generator_power | MW | 5/5 | 1.1368684e-13 | 1.114131e-13 | 9.094947e-14 | 3.4106051e-14 |
| pglib_opf_case5_pjm | veragrid | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm | veragrid | pypsa | branch_angle_difference | degrees | 6/6 | 1.2434498e-14 | 1.2301271e-14 | 1.110223e-14 | 4.5981737e-15 |
| pglib_opf_case5_pjm | veragrid | pypsa | branch_loading | percentage_points | 6/6 | 7.1054274e-15 | 7.0166095e-15 | 6.2172489e-15 | 2.0724163e-15 |
| pglib_opf_case5_pjm__api | matpower | veragrid | generator_power | MW | 5/5 | 2.3814465e-07 | 2.380085e-07 | 2.3678311e-07 | 1.0555871e-07 |
| pglib_opf_case5_pjm__api | matpower | veragrid | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm__api | matpower | veragrid | branch_angle_difference | degrees | 6/6 | 1.9371837e-10 | 1.912426e-10 | 1.6896062e-10 | 8.8606585e-11 |
| pglib_opf_case5_pjm__api | matpower | veragrid | branch_loading | percentage_points | 6/6 | 4.7432991e-09 | 4.6646242e-09 | 3.9565506e-09 | 2.0280823e-09 |
| pglib_opf_case5_pjm__api | matpower | pypsa | generator_power | MW | 5/5 | 2.3814488e-07 | 2.3800872e-07 | 2.3678325e-07 | 1.0555871e-07 |
| pglib_opf_case5_pjm__api | matpower | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm__api | matpower | pypsa | branch_angle_difference | degrees | 6/6 | 1.9371349e-10 | 1.9123765e-10 | 1.6895507e-10 | 8.8603939e-11 |
| pglib_opf_case5_pjm__api | matpower | pypsa | branch_loading | percentage_points | 6/6 | 4.7432422e-09 | 4.664571e-09 | 3.9565293e-09 | 2.0280622e-09 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | generator_power | MW | 5/5 | 2.2737368e-13 | 2.2737368e-13 | 2.2737368e-13 | 9.094947e-14 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | served_load | MW | 3/3 | 0 | 0 | 0 | 0 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | branch_angle_difference | degrees | 6/6 | 6.2172489e-15 | 6.1617378e-15 | 5.6621374e-15 | 3.4972025e-15 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | branch_loading | percentage_points | 6/6 | 5.6843419e-14 | 5.5777605e-14 | 4.6185278e-14 | 2.4868996e-14 |
| pglib_opf_case60_c | matpower | veragrid | generator_power | MW | 23/23 | 485.14279 | 479.34606 | 392.73758 | 94.446752 |
| pglib_opf_case60_c | matpower | veragrid | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c | matpower | veragrid | branch_angle_difference | degrees | 88/88 | 6.5080989 | 6.3588916 | 2.9035753 | 0.91772819 |
| pglib_opf_case60_c | matpower | veragrid | branch_loading | percentage_points | 88/88 | 70.21871 | 70.21871 | 26.694296 | 8.7312987 |
| pglib_opf_case60_c | matpower | pypsa | generator_power | MW | 23/23 | 699.84695 | 690.09479 | 374.32106 | 112.28914 |
| pglib_opf_case60_c | matpower | pypsa | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c | matpower | pypsa | branch_angle_difference | degrees | 88/88 | 9.3566064 | 8.5095744 | 3.0533915 | 1.0245317 |
| pglib_opf_case60_c | matpower | pypsa | branch_loading | percentage_points | 88/88 | 69.984695 | 54.200906 | 42.01937 | 9.6350075 |
| pglib_opf_case60_c | veragrid | pypsa | generator_power | MW | 23/23 | 890 | 850.4 | 235.43721 | 104.83582 |
| pglib_opf_case60_c | veragrid | pypsa | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c | veragrid | pypsa | branch_angle_difference | degrees | 88/88 | 7.6489866 | 7.6302938 | 2.3268547 | 0.86445111 |
| pglib_opf_case60_c | veragrid | pypsa | branch_loading | percentage_points | 88/88 | 89 | 88.7825 | 20.16951 | 8.1050813 |
| pglib_opf_case60_c__api | matpower | veragrid | generator_power | MW | 23/23 | 253.33234 | 244.58679 | 84.210095 | 28.17362 |
| pglib_opf_case60_c__api | matpower | veragrid | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c__api | matpower | veragrid | branch_angle_difference | degrees | 88/88 | 2.7215388 | 2.597254 | 0.70355425 | 0.24777449 |
| pglib_opf_case60_c__api | matpower | veragrid | branch_loading | percentage_points | 88/88 | 31.666542 | 30.220423 | 6.2067491 | 2.4829344 |
| pglib_opf_case60_c__api | matpower | pypsa | generator_power | MW | 23/23 | 253.33234 | 244.42442 | 84.166212 | 28.109441 |
| pglib_opf_case60_c__api | matpower | pypsa | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c__api | matpower | pypsa | branch_angle_difference | degrees | 88/88 | 2.7215388 | 2.597254 | 0.6836764 | 0.24001902 |
| pglib_opf_case60_c__api | matpower | pypsa | branch_loading | percentage_points | 88/88 | 31.666542 | 30.220423 | 5.996007 | 2.4035176 |
| pglib_opf_case60_c__api | veragrid | pypsa | generator_power | MW | 23/23 | 0.73806496 | 0.68944127 | 0.17585287 | 0.064179562 |
| pglib_opf_case60_c__api | veragrid | pypsa | served_load | MW | 22/22 | 0 | 0 | 0 | 0 |
| pglib_opf_case60_c__api | veragrid | pypsa | branch_angle_difference | degrees | 88/88 | 0.1286912 | 0.10616657 | 0.041812016 | 0.01013479 |
| pglib_opf_case60_c__api | veragrid | pypsa | branch_loading | percentage_points | 88/88 | 1.0117172 | 1.0117172 | 0.13185137 | 0.085937481 |
| pglib_opf_case6468_rte | matpower | veragrid | generator_power | MW | 399/399 | 4.2340288 | 0.00045484551 | 3.0698111e-10 | 0.021223202 |
| pglib_opf_case6468_rte | matpower | veragrid | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte | matpower | veragrid | branch_angle_difference | degrees | 9000/9000 | 0.7821313 | 0.29330945 | 0.041701789 | 0.017648827 |
| pglib_opf_case6468_rte | matpower | veragrid | branch_loading | percentage_points | 9000/9000 | 1.392454 | 0.44624112 | 0.12202487 | 0.042891158 |
| pglib_opf_case6468_rte | matpower | pypsa | generator_power | MW | 399/399 | 3.1187442e-08 | 2.7665371e-09 | 3.0464662e-10 | 2.7289626e-10 |
| pglib_opf_case6468_rte | matpower | pypsa | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte | matpower | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte | matpower | pypsa | branch_loading | percentage_points | 9000/9000 | 7.7467348e-09 | 2.2010134e-10 | 2.9551472e-11 | 1.8619757e-11 |
| pglib_opf_case6468_rte | veragrid | pypsa | generator_power | MW | 399/399 | 4.2340287 | 0.00045481495 | 0 | 0.021223202 |
| pglib_opf_case6468_rte | veragrid | pypsa | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte | veragrid | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.0467 | 0.65568677 | 0.1056309 | 0.057609657 |
| pglib_opf_case6468_rte | veragrid | pypsa | branch_loading | percentage_points | 9000/9000 | 1.392454 | 0.44624112 | 0.12202487 | 0.042891158 |
| pglib_opf_case6468_rte__api | matpower | veragrid | generator_power | MW | 399/399 | 35.733989 | 2.942556 | 7.7722007e-11 | 0.23524202 |
| pglib_opf_case6468_rte__api | matpower | veragrid | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9000/9000 | 2.1917865 | 0.27662176 | 0.045853308 | 0.020335918 |
| pglib_opf_case6468_rte__api | matpower | veragrid | branch_loading | percentage_points | 9000/9000 | 2.2147276 | 0.52614942 | 0.14189197 | 0.050517139 |
| pglib_opf_case6468_rte__api | matpower | pypsa | generator_power | MW | 399/399 | 7.2402253e-06 | 1.4195946e-06 | 7.7716322e-11 | 5.9097726e-08 |
| pglib_opf_case6468_rte__api | matpower | pypsa | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.040834 | 0.60559865 | 0.055708055 | 0.043676693 |
| pglib_opf_case6468_rte__api | matpower | pypsa | branch_loading | percentage_points | 9000/9000 | 8.1845173e-07 | 3.9445893e-08 | 3.7522241e-09 | 2.4669687e-09 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | generator_power | MW | 399/399 | 35.733984 | 2.9425562 | 0 | 0.23524197 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | served_load | MW | 3661/3661 | 0 | 0 | 0 | 0 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9000/9000 | 22.057567 | 0.77568837 | 0.10822148 | 0.059770118 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9000/9000 | 2.2147276 | 0.52614941 | 0.14189197 | 0.050517138 |
| pglib_opf_case6470_rte | matpower | veragrid | generator_power | MW | 761/761 | 32.621338 | 2.6905825 | 1.5926105e-10 | 0.14174771 |
| pglib_opf_case6470_rte | matpower | veragrid | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte | matpower | veragrid | branch_angle_difference | degrees | 9005/9005 | 2.7212172 | 0.38785987 | 0.052061631 | 0.022283358 |
| pglib_opf_case6470_rte | matpower | veragrid | branch_loading | percentage_points | 9005/9005 | 13.76064 | 0.71180623 | 0.17562069 | 0.069362797 |
| pglib_opf_case6470_rte | matpower | pypsa | generator_power | MW | 761/761 | 3.0373195e-08 | 2.9281003e-09 | 1.4680984e-10 | 1.8848264e-10 |
| pglib_opf_case6470_rte | matpower | pypsa | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte | matpower | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte | matpower | pypsa | branch_loading | percentage_points | 9005/9005 | 9.3456183e-09 | 4.409414e-10 | 4.8050453e-11 | 3.065509e-11 |
| pglib_opf_case6470_rte | veragrid | pypsa | generator_power | MW | 761/761 | 32.621338 | 2.6905825 | 0 | 0.14174771 |
| pglib_opf_case6470_rte | veragrid | pypsa | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte | veragrid | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.375982 | 0.63940158 | 0.10262462 | 0.051409715 |
| pglib_opf_case6470_rte | veragrid | pypsa | branch_loading | percentage_points | 9005/9005 | 13.76064 | 0.71180623 | 0.17562069 | 0.069362797 |
| pglib_opf_case6470_rte__api | matpower | veragrid | generator_power | MW | 761/761 | 73.461268 | 5.6364186 | 2.7557689e-10 | 0.25443364 |
| pglib_opf_case6470_rte__api | matpower | veragrid | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9005/9005 | 2.3252716 | 0.29063568 | 0.051418511 | 0.021964701 |
| pglib_opf_case6470_rte__api | matpower | veragrid | branch_loading | percentage_points | 9005/9005 | 4.9602477 | 0.6900652 | 0.21074182 | 0.074930666 |
| pglib_opf_case6470_rte__api | matpower | pypsa | generator_power | MW | 761/761 | 1.203955e-08 | 2.0520668e-09 | 2.504521e-10 | 1.7595475e-10 |
| pglib_opf_case6470_rte__api | matpower | pypsa | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.367325 | 0.47029769 | 0.038710964 | 0.032883311 |
| pglib_opf_case6470_rte__api | matpower | pypsa | branch_loading | percentage_points | 9005/9005 | 3.4549359e-09 | 1.9805128e-10 | 3.7035619e-11 | 1.7264323e-11 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | generator_power | MW | 761/761 | 73.461268 | 5.6364186 | 0 | 0.25443364 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | served_load | MW | 3670/3670 | 0 | 0 | 0 | 0 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9005/9005 | 15.377662 | 0.6642618 | 0.1036458 | 0.050963072 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9005/9005 | 4.9602477 | 0.6900652 | 0.21074182 | 0.074930666 |
| pglib_opf_case6495_rte | matpower | veragrid | generator_power | MW | 0/680 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | veragrid | served_load | MW | 0/3658 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | veragrid | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | veragrid | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | generator_power | MW | 0/680 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | served_load | MW | 0/3658 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | branch_angle_difference | degrees | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | branch_loading | percentage_points | 0/9019 | N/A | N/A | N/A | N/A |
| pglib_opf_case6495_rte | veragrid | pypsa | generator_power | MW | 680/680 | 139.82458 | 15.33728 | 8.8817842e-17 | 0.61959139 |
| pglib_opf_case6495_rte | veragrid | pypsa | served_load | MW | 3658/3658 | 0 | 0 | 0 | 0 |
| pglib_opf_case6495_rte | veragrid | pypsa | branch_angle_difference | degrees | 9019/9019 | 15.367439 | 0.7139667 | 0.12428018 | 0.062715742 |
| pglib_opf_case6495_rte | veragrid | pypsa | branch_loading | percentage_points | 9019/9019 | 31.893543 | 0.98705522 | 0.22710469 | 0.10228703 |
| pglib_opf_case6495_rte__api | matpower | veragrid | generator_power | MW | 680/680 | 99.055676 | 4.9833847 | 1.057858e-10 | 0.40773327 |
| pglib_opf_case6495_rte__api | matpower | veragrid | served_load | MW | 3658/3658 | 0 | 0 | 0 | 0 |
| pglib_opf_case6495_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9019/9019 | 3.0655256 | 0.45106393 | 0.059141036 | 0.026355114 |
| pglib_opf_case6495_rte__api | matpower | veragrid | branch_loading | percentage_points | 9019/9019 | 6.3263912 | 0.78083103 | 0.2301243 | 0.083026808 |
| pglib_opf_case6495_rte__api | matpower | pypsa | generator_power | MW | 680/680 | 4.1741259e-09 | 7.9974029e-10 | 8.4886271e-11 | 4.6982256e-11 |
| pglib_opf_case6495_rte__api | matpower | pypsa | served_load | MW | 3658/3658 | 0 | 0 | 0 | 0 |
| pglib_opf_case6495_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9019/9019 | 15.367439 | 0.56722517 | 0.052102237 | 0.03850972 |
| pglib_opf_case6495_rte__api | matpower | pypsa | branch_loading | percentage_points | 9019/9019 | 1.4204655e-09 | 8.8371399e-11 | 1.1309353e-11 | 6.0729884e-12 |
| pglib_opf_case6495_rte__api | veragrid | pypsa | generator_power | MW | 680/680 | 99.055676 | 4.9833847 | 2.8421709e-14 | 0.40773327 |
| pglib_opf_case6495_rte__api | veragrid | pypsa | served_load | MW | 3658/3658 | 0 | 0 | 0 | 0 |
| pglib_opf_case6495_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9019/9019 | 15.367439 | 0.77906585 | 0.11745747 | 0.060123128 |
| pglib_opf_case6495_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9019/9019 | 6.3263912 | 0.78083103 | 0.2301243 | 0.083026808 |
| pglib_opf_case6515_rte | matpower | veragrid | generator_power | MW | 684/684 | 92 | 15.899424 | 2.6459121e-11 | 0.50109175 |
| pglib_opf_case6515_rte | matpower | veragrid | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte | matpower | veragrid | branch_angle_difference | degrees | 9037/9037 | 7.0996257 | 0.50493416 | 0.065056688 | 0.027291093 |
| pglib_opf_case6515_rte | matpower | veragrid | branch_loading | percentage_points | 9037/9037 | 34.328358 | 1.0637009 | 0.24994462 | 0.10347645 |
| pglib_opf_case6515_rte | matpower | pypsa | generator_power | MW | 684/684 | 1.2889905e-07 | 4.9228794e-09 | 2.6421312e-11 | 5.1012694e-10 |
| pglib_opf_case6515_rte | matpower | pypsa | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte | matpower | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte | matpower | pypsa | branch_loading | percentage_points | 9037/9037 | 7.4941298e-08 | 5.4237938e-09 | 4.7017963e-10 | 3.0359281e-10 |
| pglib_opf_case6515_rte | veragrid | pypsa | generator_power | MW | 684/684 | 92 | 15.899424 | 8.8817842e-16 | 0.50109175 |
| pglib_opf_case6515_rte | veragrid | pypsa | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte | veragrid | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.64880455 | 0.10650521 | 0.055374375 |
| pglib_opf_case6515_rte | veragrid | pypsa | branch_loading | percentage_points | 9037/9037 | 34.328358 | 1.0637009 | 0.24994462 | 0.10347645 |
| pglib_opf_case6515_rte__api | matpower | veragrid | generator_power | MW | 684/684 | 142.82098 | 14.513645 | 9.1320417e-11 | 0.64231689 |
| pglib_opf_case6515_rte__api | matpower | veragrid | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte__api | matpower | veragrid | branch_angle_difference | degrees | 9037/9037 | 2.1461796 | 0.44008524 | 0.06052364 | 0.027028845 |
| pglib_opf_case6515_rte__api | matpower | veragrid | branch_loading | percentage_points | 9037/9037 | 12.866755 | 1.1680647 | 0.25040125 | 0.1019588 |
| pglib_opf_case6515_rte__api | matpower | pypsa | generator_power | MW | 684/684 | 3.9708539e-09 | 1.1195966e-09 | 8.2050825e-11 | 5.8827448e-11 |
| pglib_opf_case6515_rte__api | matpower | pypsa | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte__api | matpower | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.4699176 | 0.038376926 | 0.032748372 |
| pglib_opf_case6515_rte__api | matpower | pypsa | branch_loading | percentage_points | 9037/9037 | 9.4507691e-10 | 9.1092147e-11 | 1.5666934e-11 | 7.1866538e-12 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | generator_power | MW | 684/684 | 142.82098 | 14.513645 | 1.2079227e-14 | 0.64231689 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | served_load | MW | 3673/3673 | 0 | 0 | 0 | 0 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | branch_angle_difference | degrees | 9037/9037 | 15.367339 | 0.75769303 | 0.10945967 | 0.055828361 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | branch_loading | percentage_points | 9037/9037 | 12.866755 | 1.1680647 | 0.25040125 | 0.1019588 |
| pglib_opf_case7336_epigrids | matpower | veragrid | generator_power | MW | 684/684 | 0.005033382 | 8.9929415e-10 | 3.5765169e-11 | 1.4717504e-05 |
| pglib_opf_case7336_epigrids | matpower | veragrid | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids | matpower | veragrid | branch_angle_difference | degrees | 11519/11519 | 0.045335867 | 0.00074140435 | 1.909108e-05 | 5.7929023e-05 |
| pglib_opf_case7336_epigrids | matpower | veragrid | branch_loading | percentage_points | 11519/11519 | 3.5491045 | 0.045262019 | 0.00092352283 | 0.0030174324 |
| pglib_opf_case7336_epigrids | matpower | pypsa | generator_power | MW | 684/684 | 2.6756425e-08 | 8.9929415e-10 | 3.5765169e-11 | 1.1999648e-10 |
| pglib_opf_case7336_epigrids | matpower | pypsa | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids | matpower | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids | matpower | pypsa | branch_loading | percentage_points | 11519/11519 | 6.0708183e-09 | 4.6393062e-10 | 1.6317969e-10 | 6.0789072e-11 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | generator_power | MW | 684/684 | 0.0050334081 | 3.32534e-14 | 4.4408921e-16 | 1.4717539e-05 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.35783363 | 0.0058519629 | 0.000148222 | 0.00045612712 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | branch_loading | percentage_points | 11519/11519 | 3.5491045 | 0.04526202 | 0.00092352286 | 0.0030174325 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | generator_power | MW | 684/684 | 8.6352125 | 0.10355567 | 4.8349369e-11 | 0.048150534 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | branch_angle_difference | degrees | 11519/11519 | 0.052131636 | 0.0038278646 | 0.00022844189 | 0.00019835201 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | branch_loading | percentage_points | 11519/11519 | 4.7327534 | 0.26994933 | 0.01071976 | 0.013056889 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | generator_power | MW | 684/684 | 1.363604e-08 | 8.7540897e-10 | 4.536389e-11 | 7.7824047e-11 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.31249776 | 0.0051105585 | 0.00012997212 | 0.00039823609 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | branch_loading | percentage_points | 11519/11519 | 1.1918445e-08 | 7.1086767e-10 | 8.7530516e-11 | 5.1638327e-11 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | generator_power | MW | 684/684 | 8.6352125 | 0.10355567 | 3.5527137e-15 | 0.048150534 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | served_load | MW | 5252/5252 | 0 | 0 | 0 | 0 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | branch_angle_difference | degrees | 11519/11519 | 0.3646294 | 0.0076633506 | 0.00025313108 | 0.00054991514 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | branch_loading | percentage_points | 11519/11519 | 4.7327534 | 0.26994933 | 0.01071976 | 0.013056889 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | generator_power | MW | 99/99 | 49.123901 | 38.995339 | 1.1023076e-09 | 2.9720828 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | branch_angle_difference | degrees | 120/120 | 4.9064982 | 4.6965066 | 1.2204798 | 0.58509773 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | branch_loading | percentage_points | 120/120 | 36.100994 | 28.387707 | 6.4302395 | 3.7349774 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | generator_power | MW | 99/99 | 49.123901 | 49.123901 | 1.1023076e-09 | 3.6370997 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | branch_angle_difference | degrees | 120/120 | 7.2547171 | 6.5788591 | 1.4337467 | 0.58427078 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | branch_loading | percentage_points | 120/120 | 43.850632 | 38.07891 | 7.0230277 | 3.8730884 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | generator_power | MW | 99/99 | 75 | 75 | 0 | 2.6060606 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | branch_angle_difference | degrees | 120/120 | 6.2350811 | 6.1723183 | 1.4787839 | 0.7594067 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | branch_loading | percentage_points | 120/120 | 37.687513 | 37.308148 | 7.7131858 | 4.6463987 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | generator_power | MW | 99/99 | 362.57289 | 274.30065 | 108.91882 | 27.58219 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | branch_angle_difference | degrees | 120/120 | 0.33502545 | 0.307492 | 0.20251067 | 0.041485656 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | branch_loading | percentage_points | 120/120 | 0.43352234 | 0.35745122 | 0.23189267 | 0.093156017 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | generator_power | MW | 99/99 | 362.57289 | 274.30065 | 108.63748 | 27.564693 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | branch_angle_difference | degrees | 120/120 | 2.5848902e-08 | 2.3631529e-08 | 5.0531144e-09 | 2.1989701e-09 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | branch_loading | percentage_points | 120/120 | 9.1976094e-08 | 8.2377071e-08 | 3.695444e-08 | 1.5167467e-08 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | generator_power | MW | 99/99 | 1.3769154 | 0.86877654 | 2.8421709e-14 | 0.036475672 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | served_load | MW | 51/51 | 0 | 0 | 0 | 0 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | branch_angle_difference | degrees | 120/120 | 0.33502546 | 0.307492 | 0.20251067 | 0.041485654 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | branch_loading | percentage_points | 120/120 | 0.43352231 | 0.35745123 | 0.23189267 | 0.093156007 |
| pglib_opf_case793_goc | matpower | veragrid | generator_power | MW | 97/97 | 91.856368 | 49.714901 | 0.37364042 | 2.1060835 |
| pglib_opf_case793_goc | matpower | veragrid | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc | matpower | veragrid | branch_angle_difference | degrees | 913/913 | 0.69326952 | 0.24137222 | 0.032360254 | 0.013804211 |
| pglib_opf_case793_goc | matpower | veragrid | branch_loading | percentage_points | 913/913 | 8.1690153 | 3.6646631 | 0.97291967 | 0.31763381 |
| pglib_opf_case793_goc | matpower | pypsa | generator_power | MW | 97/97 | 2.3459904e-07 | 1.8421584e-07 | 5.7917687e-09 | 6.886258e-09 |
| pglib_opf_case793_goc | matpower | pypsa | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc | matpower | pypsa | branch_angle_difference | degrees | 913/913 | 1.8393713e-09 | 6.8297632e-10 | 9.7124087e-11 | 4.1429558e-11 |
| pglib_opf_case793_goc | matpower | pypsa | branch_loading | percentage_points | 913/913 | 2.1022075e-08 | 9.1585191e-09 | 2.9583504e-09 | 9.543215e-10 |
| pglib_opf_case793_goc | veragrid | pypsa | generator_power | MW | 97/97 | 91.856368 | 49.714901 | 0.37364042 | 2.1060835 |
| pglib_opf_case793_goc | veragrid | pypsa | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc | veragrid | pypsa | branch_angle_difference | degrees | 913/913 | 0.69326952 | 0.24137223 | 0.032360254 | 0.013804211 |
| pglib_opf_case793_goc | veragrid | pypsa | branch_loading | percentage_points | 913/913 | 8.1690153 | 3.6646632 | 0.97291968 | 0.31763381 |
| pglib_opf_case793_goc__api | matpower | veragrid | generator_power | MW | 97/97 | 4.7013096 | 1.9353407 | 0.31145867 | 0.15816597 |
| pglib_opf_case793_goc__api | matpower | veragrid | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc__api | matpower | veragrid | branch_angle_difference | degrees | 913/913 | 0.12794847 | 0.040483709 | 0.008149324 | 0.0030858577 |
| pglib_opf_case793_goc__api | matpower | veragrid | branch_loading | percentage_points | 913/913 | 1.0799531 | 0.59755928 | 0.22524081 | 0.075437762 |
| pglib_opf_case793_goc__api | matpower | pypsa | generator_power | MW | 97/97 | 5.7661964e-09 | 4.2703869e-09 | 1.5896235e-09 | 4.8769941e-10 |
| pglib_opf_case793_goc__api | matpower | pypsa | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc__api | matpower | pypsa | branch_angle_difference | degrees | 913/913 | 7.7454487e-11 | 3.7348986e-11 | 1.1963852e-11 | 4.0132909e-12 |
| pglib_opf_case793_goc__api | matpower | pypsa | branch_loading | percentage_points | 913/913 | 1.5219541e-09 | 1.0701264e-09 | 3.9305803e-10 | 1.3125815e-10 |
| pglib_opf_case793_goc__api | veragrid | pypsa | generator_power | MW | 97/97 | 4.7013096 | 1.9353407 | 0.31145867 | 0.15816597 |
| pglib_opf_case793_goc__api | veragrid | pypsa | served_load | MW | 507/507 | 0 | 0 | 0 | 0 |
| pglib_opf_case793_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 913/913 | 0.12794847 | 0.040483709 | 0.008149324 | 0.0030858577 |
| pglib_opf_case793_goc__api | veragrid | pypsa | branch_loading | percentage_points | 913/913 | 1.0799531 | 0.59755928 | 0.22524081 | 0.075437762 |
| pglib_opf_case8387_pegase | matpower | veragrid | generator_power | MW | 1865/1865 | 656.61905 | 226.7405 | 10.594102 | 9.0086019 |
| pglib_opf_case8387_pegase | matpower | veragrid | served_load | MW | 4669/4669 | 0 | 0 | 0 | 0 |
| pglib_opf_case8387_pegase | matpower | veragrid | branch_angle_difference | degrees | 14561/14561 | 28.040298 | 1.3683986 | 0.19224632 | 0.096390953 |
| pglib_opf_case8387_pegase | matpower | veragrid | branch_loading | percentage_points | 14561/14561 | 64.075783 | 8.0824263 | 1.5274745 | 0.65911248 |
| pglib_opf_case8387_pegase | matpower | pypsa | generator_power | MW | 1865/1865 | 228.29685 | 20.997215 | 0.028641891 | 1.2572756 |
| pglib_opf_case8387_pegase | matpower | pypsa | served_load | MW | 4669/4669 | 0 | 0 | 0 | 0 |
| pglib_opf_case8387_pegase | matpower | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.159044 | 2.2581887 | 0.19260647 | 0.12957838 |
| pglib_opf_case8387_pegase | matpower | pypsa | branch_loading | percentage_points | 14561/14561 | 20.995835 | 0.65503948 | 0.013255183 | 0.03678754 |
| pglib_opf_case8387_pegase | veragrid | pypsa | generator_power | MW | 1865/1865 | 661.01628 | 202.21532 | 10.082635 | 7.9179421 |
| pglib_opf_case8387_pegase | veragrid | pypsa | served_load | MW | 4669/4669 | 0 | 0 | 0 | 0 |
| pglib_opf_case8387_pegase | veragrid | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.138294 | 2.9935271 | 0.30775968 | 0.17683589 |
| pglib_opf_case8387_pegase | veragrid | pypsa | branch_loading | percentage_points | 14561/14561 | 64.313899 | 7.5875155 | 1.5090018 | 0.63435654 |
| pglib_opf_case8387_pegase__api | matpower | veragrid | generator_power | MW | 0/1865 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | veragrid | served_load | MW | 0/4669 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | veragrid | branch_loading | percentage_points | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | generator_power | MW | 0/1865 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | served_load | MW | 0/4669 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | branch_loading | percentage_points | 0/14561 | N/A | N/A | N/A | N/A |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | generator_power | MW | 1865/1865 | 1054.0377 | 96.869759 | 0.74974065 | 4.5020285 |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | served_load | MW | 4669/4669 | 0 | 0 | 0 | 0 |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 14561/14561 | 33.127686 | 2.4328674 | 0.36410746 | 0.18167086 |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 14561/14561 | 67.837437 | 9.3232058 | 1.702762 | 0.74146399 |
| pglib_opf_case89_pegase | matpower | veragrid | generator_power | MW | 12/12 | 30.697191 | 30.094295 | 22.694689 | 4.6594593 |
| pglib_opf_case89_pegase | matpower | veragrid | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase | matpower | veragrid | branch_angle_difference | degrees | 210/210 | 0.63203957 | 0.58687658 | 0.39250805 | 0.11395485 |
| pglib_opf_case89_pegase | matpower | veragrid | branch_loading | percentage_points | 210/210 | 2.509995 | 2.0751559 | 1.1826869 | 0.43378698 |
| pglib_opf_case89_pegase | matpower | pypsa | generator_power | MW | 12/12 | 5.9764602e-09 | 5.8222521e-09 | 4.4790221e-09 | 2.4803316e-09 |
| pglib_opf_case89_pegase | matpower | pypsa | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase | matpower | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13939198 | 1.9498397e-11 | 0.0036188 |
| pglib_opf_case89_pegase | matpower | pypsa | branch_loading | percentage_points | 210/210 | 3.7607961e-10 | 2.5002459e-10 | 1.4532233e-10 | 4.3583243e-11 |
| pglib_opf_case89_pegase | veragrid | pypsa | generator_power | MW | 12/12 | 30.697191 | 30.094295 | 22.694689 | 4.6594593 |
| pglib_opf_case89_pegase | veragrid | pypsa | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase | veragrid | pypsa | branch_angle_difference | degrees | 210/210 | 0.63203957 | 0.58687658 | 0.40123557 | 0.11755798 |
| pglib_opf_case89_pegase | veragrid | pypsa | branch_loading | percentage_points | 210/210 | 2.509995 | 2.0751559 | 1.1826869 | 0.43378698 |
| pglib_opf_case89_pegase__api | matpower | veragrid | generator_power | MW | 12/12 | 294.81078 | 294.20788 | 260.39692 | 48.67839 |
| pglib_opf_case89_pegase__api | matpower | veragrid | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 210/210 | 1.6861048 | 1.4786344 | 0.81242983 | 0.30976597 |
| pglib_opf_case89_pegase__api | matpower | veragrid | branch_loading | percentage_points | 210/210 | 20.544305 | 12.807868 | 5.7875541 | 2.1541122 |
| pglib_opf_case89_pegase__api | matpower | pypsa | generator_power | MW | 12/12 | 2.5082443e-09 | 2.4395482e-09 | 1.7940465e-09 | 8.0292587e-10 |
| pglib_opf_case89_pegase__api | matpower | pypsa | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 210/210 | 0.428189 | 0.13939198 | 5.7837735e-12 | 0.0036188 |
| pglib_opf_case89_pegase__api | matpower | pypsa | branch_loading | percentage_points | 210/210 | 1.2387069e-10 | 8.5118046e-11 | 3.611369e-11 | 1.3921399e-11 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | generator_power | MW | 12/12 | 294.81078 | 294.20788 | 260.39692 | 48.67839 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | served_load | MW | 35/35 | 0 | 0 | 0 | 0 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 210/210 | 1.6861048 | 1.4786344 | 0.81242983 | 0.3133691 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 210/210 | 20.544305 | 12.807868 | 5.7875541 | 2.1541122 |
| pglib_opf_case9241_pegase | matpower | veragrid | generator_power | MW | 1445/1445 | 466.0317 | 5.559737 | 1.0131235e-10 | 0.89668219 |
| pglib_opf_case9241_pegase | matpower | veragrid | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase | matpower | veragrid | branch_angle_difference | degrees | 16049/16049 | 2.1232637 | 0.43447166 | 0.12782359 | 0.04222115 |
| pglib_opf_case9241_pegase | matpower | veragrid | branch_loading | percentage_points | 16049/16049 | 19.336732 | 2.9054988 | 0.76293768 | 0.27904662 |
| pglib_opf_case9241_pegase | matpower | pypsa | generator_power | MW | 1445/1445 | 1.3969554e-08 | 1.0494898e-09 | 1.0070213e-10 | 9.0934746e-11 |
| pglib_opf_case9241_pegase | matpower | pypsa | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase | matpower | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.32255398 | 0.031215356 | 0.0031772365 | 0.0016812745 |
| pglib_opf_case9241_pegase | matpower | pypsa | branch_loading | percentage_points | 16049/16049 | 5.2329234e-09 | 3.1196592e-10 | 4.8316906e-11 | 2.5646184e-11 |
| pglib_opf_case9241_pegase | veragrid | pypsa | generator_power | MW | 1445/1445 | 466.0317 | 5.559737 | 0 | 0.89668219 |
| pglib_opf_case9241_pegase | veragrid | pypsa | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase | veragrid | pypsa | branch_angle_difference | degrees | 16049/16049 | 2.1251415 | 0.43473454 | 0.12885927 | 0.04237744 |
| pglib_opf_case9241_pegase | veragrid | pypsa | branch_loading | percentage_points | 16049/16049 | 19.336732 | 2.9054988 | 0.76293768 | 0.27904662 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | generator_power | MW | 1445/1445 | 253.17522 | 26.191809 | 2.8017269e-10 | 1.1232503 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | branch_angle_difference | degrees | 16049/16049 | 7.2549966 | 0.43140475 | 0.092038789 | 0.03832517 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | branch_loading | percentage_points | 16049/16049 | 42.367741 | 2.6141442 | 0.55290797 | 0.2435229 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | generator_power | MW | 1445/1445 | 1.4660245e-07 | 7.0553247e-09 | 2.6398221e-10 | 4.7040384e-10 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | branch_angle_difference | degrees | 16049/16049 | 0.32255398 | 0.031215356 | 0.0031772365 | 0.0016812745 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | branch_loading | percentage_points | 16049/16049 | 1.060841e-08 | 7.9891905e-10 | 1.5975417e-10 | 6.6517645e-11 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | generator_power | MW | 1445/1445 | 253.17522 | 26.191809 | 3.5527137e-15 | 1.1232503 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | served_load | MW | 4895/4895 | 0 | 0 | 0 | 0 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | branch_angle_difference | degrees | 16049/16049 | 7.2549959 | 0.43354564 | 0.093272458 | 0.038673045 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | branch_loading | percentage_points | 16049/16049 | 42.367741 | 2.6141442 | 0.55290797 | 0.2435229 |
| pglib_opf_case9591_goc | matpower | veragrid | generator_power | MW | 365/365 | 2.2215831e-05 | 5.6227066e-10 | 5.8813043e-11 | 6.0901057e-08 |
| pglib_opf_case9591_goc | matpower | veragrid | served_load | MW | 6659/6659 | 0 | 0 | 0 | 0 |
| pglib_opf_case9591_goc | matpower | veragrid | branch_angle_difference | degrees | 15915/15915 | 0.030649084 | 0.0004829364 | 7.6670419e-06 | 3.2253014e-05 |
| pglib_opf_case9591_goc | matpower | veragrid | branch_loading | percentage_points | 15915/15915 | 0.20057537 | 0.0061630726 | 0.00012665732 | 0.00032060214 |
| pglib_opf_case9591_goc | matpower | pypsa | generator_power | MW | 365/365 | 2.7001531e-07 | 5.6227066e-10 | 5.8813043e-11 | 7.7553527e-10 |
| pglib_opf_case9591_goc | matpower | pypsa | served_load | MW | 6659/6659 | 0 | 0 | 0 | 0 |
| pglib_opf_case9591_goc | matpower | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.0762565 | 0.19038092 | 0.010923474 | 0.010089528 |
| pglib_opf_case9591_goc | matpower | pypsa | branch_loading | percentage_points | 15915/15915 | 1.5123821e-07 | 5.5416362e-09 | 1.1439845e-09 | 5.2686884e-10 |
| pglib_opf_case9591_goc | veragrid | pypsa | generator_power | MW | 365/365 | 2.2485846e-05 | 3.8653525e-14 | 7.1054274e-15 | 6.1605059e-08 |
| pglib_opf_case9591_goc | veragrid | pypsa | served_load | MW | 6659/6659 | 0 | 0 | 0 | 0 |
| pglib_opf_case9591_goc | veragrid | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.0762556 | 0.19037258 | 0.010921637 | 0.01006751 |
| pglib_opf_case9591_goc | veragrid | pypsa | branch_loading | percentage_points | 15915/15915 | 0.20057537 | 0.0061630733 | 0.00012665826 | 0.00032060221 |
| pglib_opf_case9591_goc__api | matpower | veragrid | generator_power | MW | 0/365 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | veragrid | served_load | MW | 0/6659 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | veragrid | branch_angle_difference | degrees | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | veragrid | branch_loading | percentage_points | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | generator_power | MW | 0/365 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | served_load | MW | 0/6659 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | branch_angle_difference | degrees | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | branch_loading | percentage_points | 0/15915 | N/A | N/A | N/A | N/A |
| pglib_opf_case9591_goc__api | veragrid | pypsa | generator_power | MW | 365/365 | 0.15318942 | 0.026732027 | 4.4332242e-06 | 0.0011989585 |
| pglib_opf_case9591_goc__api | veragrid | pypsa | served_load | MW | 6659/6659 | 0 | 0 | 0 | 0 |
| pglib_opf_case9591_goc__api | veragrid | pypsa | branch_angle_difference | degrees | 15915/15915 | 4.076251 | 0.19035963 | 0.010948529 | 0.010083264 |
| pglib_opf_case9591_goc__api | veragrid | pypsa | branch_loading | percentage_points | 15915/15915 | 0.34808792 | 0.0038828059 | 0.00032270635 | 0.00041152156 |

## Per-grid total cost differences

Signed differences are second tool minus first tool, in source cost units; absolute differences are also included in [cost_differences_1a.csv](cost_differences_1a.csv). No percentiles are applied to scalar totals.

| Case | First | Second | Generation cost difference | System cost difference |
|---|---|---|---:|---:|
| pglib_opf_case118_ieee | matpower | veragrid | 19.697729 | 19.697729 |
| pglib_opf_case118_ieee | matpower | pypsa | -1.0424992e-07 | -1.0424992e-07 |
| pglib_opf_case118_ieee | veragrid | pypsa | -19.697729 | -19.697729 |
| pglib_opf_case118_ieee__api | matpower | veragrid | -3.486196 | -3.486196 |
| pglib_opf_case118_ieee__api | matpower | pypsa | -9.2637492e-08 | -9.2637492e-08 |
| pglib_opf_case118_ieee__api | veragrid | pypsa | 3.4861959 | 3.4861959 |
| pglib_opf_case1354_pegase | matpower | veragrid | -67.015981 | -67.015981 |
| pglib_opf_case1354_pegase | matpower | pypsa | -2.1513551e-07 | -2.1513551e-07 |
| pglib_opf_case1354_pegase | veragrid | pypsa | 67.015981 | 67.015981 |
| pglib_opf_case1354_pegase__api | matpower | veragrid | 400.50173 | 400.50173 |
| pglib_opf_case1354_pegase__api | matpower | pypsa | -1.0498334e-06 | -1.0498334e-06 |
| pglib_opf_case1354_pegase__api | veragrid | pypsa | -400.50173 | -400.50173 |
| pglib_opf_case14_ieee | matpower | veragrid | -8.9694367e-09 | -8.9694367e-09 |
| pglib_opf_case14_ieee | matpower | pypsa | -8.9730747e-09 | -8.9730747e-09 |
| pglib_opf_case14_ieee | veragrid | pypsa | -3.6379788e-12 | -3.6379788e-12 |
| pglib_opf_case14_ieee__api | matpower | veragrid | -1.56233e-08 | -1.56233e-08 |
| pglib_opf_case14_ieee__api | matpower | pypsa | -1.5632395e-08 | -1.5632395e-08 |
| pglib_opf_case14_ieee__api | veragrid | pypsa | -9.094947e-12 | -9.094947e-12 |
| pglib_opf_case162_ieee_dtc | matpower | veragrid | -95.869025 | -95.869025 |
| pglib_opf_case162_ieee_dtc | matpower | pypsa | -1.4068792e-07 | -1.4068792e-07 |
| pglib_opf_case162_ieee_dtc | veragrid | pypsa | 95.869025 | 95.869025 |
| pglib_opf_case162_ieee_dtc__api | matpower | veragrid | -260.30794 | -260.30794 |
| pglib_opf_case162_ieee_dtc__api | matpower | pypsa | -3.0311639e-08 | -3.0311639e-08 |
| pglib_opf_case162_ieee_dtc__api | veragrid | pypsa | 260.30794 | 260.30794 |
| pglib_opf_case179_goc | matpower | veragrid | -0.31616661 | -0.31616661 |
| pglib_opf_case179_goc | matpower | pypsa | -9.1909897e-07 | -9.1909897e-07 |
| pglib_opf_case179_goc | veragrid | pypsa | 0.31616569 | 0.31616569 |
| pglib_opf_case179_goc__api | matpower | veragrid | 5.3435382 | 5.3435382 |
| pglib_opf_case179_goc__api | matpower | pypsa | -2.081506e-06 | -2.081506e-06 |
| pglib_opf_case179_goc__api | veragrid | pypsa | -5.3435402 | -5.3435402 |
| pglib_opf_case1803_snem | matpower | veragrid | 72.169934 | 72.169934 |
| pglib_opf_case1803_snem | matpower | pypsa | -3.9392035e-08 | -3.9392035e-08 |
| pglib_opf_case1803_snem | veragrid | pypsa | -72.169934 | -72.169934 |
| pglib_opf_case1803_snem__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case1803_snem__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case1803_snem__api | veragrid | pypsa | N/A | N/A |
| pglib_opf_case1888_rte | matpower | veragrid | -2.9499643e-07 | -2.9499643e-07 |
| pglib_opf_case1888_rte | matpower | pypsa | -2.1979213e-07 | -2.1979213e-07 |
| pglib_opf_case1888_rte | veragrid | pypsa | 7.5204298e-08 | 7.5204298e-08 |
| pglib_opf_case1888_rte__api | matpower | veragrid | -0.2471981 | -0.2471981 |
| pglib_opf_case1888_rte__api | matpower | pypsa | -4.3911859e-07 | -4.3911859e-07 |
| pglib_opf_case1888_rte__api | veragrid | pypsa | 0.24719766 | 0.24719766 |
| pglib_opf_case1951_rte | matpower | veragrid | -1.8626451e-07 | -1.8673018e-07 |
| pglib_opf_case1951_rte | matpower | pypsa | -2.0116568e-07 | -2.0116568e-07 |
| pglib_opf_case1951_rte | veragrid | pypsa | -1.4901161e-08 | -1.44355e-08 |
| pglib_opf_case1951_rte__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case1951_rte__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case1951_rte__api | veragrid | pypsa | N/A | N/A |
| pglib_opf_case197_snem | matpower | veragrid | -6.8903629e-09 | -6.8903632e-09 |
| pglib_opf_case197_snem | matpower | pypsa | -6.8903621e-09 | -6.8903621e-09 |
| pglib_opf_case197_snem | veragrid | pypsa | 8.8817842e-16 | 1.110223e-15 |
| pglib_opf_case197_snem__api | matpower | veragrid | -5.4531483e-08 | -5.4535121e-08 |
| pglib_opf_case197_snem__api | matpower | pypsa | -5.4549673e-08 | -5.4549673e-08 |
| pglib_opf_case197_snem__api | veragrid | pypsa | -1.8189894e-11 | -1.4551915e-11 |
| pglib_opf_case2000_goc | matpower | veragrid | -2.4260252 | -129179.51 |
| pglib_opf_case2000_goc | matpower | pypsa | -5.5413693e-08 | -5.5413693e-08 |
| pglib_opf_case2000_goc | veragrid | pypsa | 2.4260252 | 129179.51 |
| pglib_opf_case2000_goc__api | matpower | veragrid | -23.654384 | -129200.74 |
| pglib_opf_case2000_goc__api | matpower | pypsa | -1.527369e-07 | -1.527369e-07 |
| pglib_opf_case2000_goc__api | veragrid | pypsa | 23.654384 | 129200.74 |
| pglib_opf_case200_activ | matpower | veragrid | -1.1329394e-07 | 1392973.6 |
| pglib_opf_case200_activ | matpower | pypsa | -1.1329394e-07 | -1.1329394e-07 |
| pglib_opf_case200_activ | veragrid | pypsa | 0 | -1392973.6 |
| pglib_opf_case200_activ__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case200_activ__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case200_activ__api | veragrid | pypsa | 1.3096724e-10 | -1392973.6 |
| pglib_opf_case2312_goc | matpower | veragrid | 23.901969 | 35614734 |
| pglib_opf_case2312_goc | matpower | pypsa | -8.8009983e-08 | -8.8009983e-08 |
| pglib_opf_case2312_goc | veragrid | pypsa | -23.901969 | -35614734 |
| pglib_opf_case2312_goc__api | matpower | veragrid | 257.80874 | 35614968 |
| pglib_opf_case2312_goc__api | matpower | pypsa | -1.413282e-07 | -1.413282e-07 |
| pglib_opf_case2312_goc__api | veragrid | pypsa | -257.80874 | -35614968 |
| pglib_opf_case2383wp_k | matpower | veragrid | 2710.1107 | 2710.1107 |
| pglib_opf_case2383wp_k | matpower | pypsa | -3.1292439e-07 | -3.1292439e-07 |
| pglib_opf_case2383wp_k | veragrid | pypsa | -2710.1107 | -2710.1107 |
| pglib_opf_case2383wp_k__api | matpower | veragrid | -6.4610504e-09 | -6.4028427e-09 |
| pglib_opf_case2383wp_k__api | matpower | pypsa | -6.4610504e-09 | -6.4610504e-09 |
| pglib_opf_case2383wp_k__api | veragrid | pypsa | 0 | -5.8207661e-11 |
| pglib_opf_case240_pserc | matpower | veragrid | -8.2375482e-07 | -8.2375482e-07 |
| pglib_opf_case240_pserc | matpower | pypsa | -8.2375482e-07 | -8.2375482e-07 |
| pglib_opf_case240_pserc | veragrid | pypsa | 0 | 0 |
| pglib_opf_case240_pserc__api | matpower | veragrid | -6.2957406e-07 | -6.2957406e-07 |
| pglib_opf_case240_pserc__api | matpower | pypsa | -6.2026083e-07 | -6.2026083e-07 |
| pglib_opf_case240_pserc__api | veragrid | pypsa | 9.3132257e-09 | 9.3132257e-09 |
| pglib_opf_case24_ieee_rts | matpower | veragrid | -1.107619e-07 | 1060443.8 |
| pglib_opf_case24_ieee_rts | matpower | pypsa | -1.1082011e-07 | -1.1082011e-07 |
| pglib_opf_case24_ieee_rts | veragrid | pypsa | -5.8207661e-11 | -1060443.8 |
| pglib_opf_case24_ieee_rts__api | matpower | veragrid | -44.321304 | 1060399.4 |
| pglib_opf_case24_ieee_rts__api | matpower | pypsa | -2.051238e-07 | -2.051238e-07 |
| pglib_opf_case24_ieee_rts__api | veragrid | pypsa | 44.321304 | -1060399.4 |
| pglib_opf_case2736sp_k | matpower | veragrid | -4.1443855e-08 | -4.0745363e-08 |
| pglib_opf_case2736sp_k | matpower | pypsa | -1.3969839e-08 | -1.3969839e-08 |
| pglib_opf_case2736sp_k | veragrid | pypsa | 2.7474016e-08 | 2.6775524e-08 |
| pglib_opf_case2736sp_k__api | matpower | veragrid | 154.66826 | 154.66826 |
| pglib_opf_case2736sp_k__api | matpower | pypsa | -4.9360096e-08 | -4.9360096e-08 |
| pglib_opf_case2736sp_k__api | veragrid | pypsa | -154.66826 | -154.66826 |
| pglib_opf_case2737sop_k | matpower | veragrid | 0.43047613 | 0.43047613 |
| pglib_opf_case2737sop_k | matpower | pypsa | -1.5483238e-08 | -1.5483238e-08 |
| pglib_opf_case2737sop_k | veragrid | pypsa | -0.43047615 | -0.43047615 |
| pglib_opf_case2737sop_k__api | matpower | veragrid | -48.82657 | -48.82657 |
| pglib_opf_case2737sop_k__api | matpower | pypsa | -9.0105459e-08 | -9.0105459e-08 |
| pglib_opf_case2737sop_k__api | veragrid | pypsa | 48.82657 | 48.82657 |
| pglib_opf_case2742_goc | matpower | veragrid | 3.7173571 | -915743.81 |
| pglib_opf_case2742_goc | matpower | pypsa | -8.4284693e-08 | -8.4284693e-08 |
| pglib_opf_case2742_goc | veragrid | pypsa | -3.7173572 | 915743.81 |
| pglib_opf_case2742_goc__api | matpower | veragrid | 7575.5708 | -908171.95 |
| pglib_opf_case2742_goc__api | matpower | pypsa | -3.2654498e-08 | -3.2654498e-08 |
| pglib_opf_case2742_goc__api | veragrid | pypsa | -7575.5708 | 908171.95 |
| pglib_opf_case2746wop_k | matpower | veragrid | 199.73156 | 199.73156 |
| pglib_opf_case2746wop_k | matpower | pypsa | 2.1886081e-08 | 2.1886081e-08 |
| pglib_opf_case2746wop_k | veragrid | pypsa | -199.73156 | -199.73156 |
| pglib_opf_case2746wop_k__api | matpower | veragrid | -5.9830836 | -5.9830836 |
| pglib_opf_case2746wop_k__api | matpower | pypsa | -5.7276338e-08 | -5.7276338e-08 |
| pglib_opf_case2746wop_k__api | veragrid | pypsa | 5.9830836 | 5.9830836 |
| pglib_opf_case2746wp_k | matpower | veragrid | -3.3760443e-08 | -3.4691766e-08 |
| pglib_opf_case2746wp_k | matpower | pypsa | 1.0593794e-07 | 1.0593794e-07 |
| pglib_opf_case2746wp_k | veragrid | pypsa | 1.3969839e-07 | 1.4062971e-07 |
| pglib_opf_case2746wp_k__api | matpower | veragrid | 0.25547638 | 0.25547638 |
| pglib_opf_case2746wp_k__api | matpower | pypsa | -4.5518391e-08 | -4.5518391e-08 |
| pglib_opf_case2746wp_k__api | veragrid | pypsa | -0.25547643 | -0.25547643 |
| pglib_opf_case2848_rte | matpower | veragrid | -1.5785918e-07 | -1.5832484e-07 |
| pglib_opf_case2848_rte | matpower | pypsa | -1.2456439e-07 | -1.2456439e-07 |
| pglib_opf_case2848_rte | veragrid | pypsa | 3.3294782e-08 | 3.3760443e-08 |
| pglib_opf_case2848_rte__api | matpower | veragrid | 97.943824 | 97.943824 |
| pglib_opf_case2848_rte__api | matpower | pypsa | -1.3015233e-07 | -1.3015233e-07 |
| pglib_opf_case2848_rte__api | veragrid | pypsa | -97.943824 | -97.943824 |
| pglib_opf_case2853_sdet | matpower | veragrid | -32.528448 | -32.528448 |
| pglib_opf_case2853_sdet | matpower | pypsa | -2.8638169e-07 | -2.8638169e-07 |
| pglib_opf_case2853_sdet | veragrid | pypsa | 32.528447 | 32.528447 |
| pglib_opf_case2853_sdet__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case2853_sdet__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case2853_sdet__api | veragrid | pypsa | -300.54062 | -300.54062 |
| pglib_opf_case2868_rte | matpower | veragrid | -4.9825758e-08 | -5.0291419e-08 |
| pglib_opf_case2868_rte | matpower | pypsa | 1.3667159e-07 | 1.3667159e-07 |
| pglib_opf_case2868_rte | veragrid | pypsa | 1.8649735e-07 | 1.8696301e-07 |
| pglib_opf_case2868_rte__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case2868_rte__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case2868_rte__api | veragrid | pypsa | N/A | N/A |
| pglib_opf_case2869_pegase | matpower | veragrid | 114.41585 | 114.41585 |
| pglib_opf_case2869_pegase | matpower | pypsa | -4.498288e-07 | -4.498288e-07 |
| pglib_opf_case2869_pegase | veragrid | pypsa | -114.41585 | -114.41585 |
| pglib_opf_case2869_pegase__api | matpower | veragrid | -83.265459 | -83.265459 |
| pglib_opf_case2869_pegase__api | matpower | pypsa | 1.9092113e-08 | 1.9092113e-08 |
| pglib_opf_case2869_pegase__api | veragrid | pypsa | 83.265459 | 83.265459 |
| pglib_opf_case300_ieee | matpower | veragrid | -270.88777 | -270.88777 |
| pglib_opf_case300_ieee | matpower | pypsa | -3.0716183e-07 | -3.0716183e-07 |
| pglib_opf_case300_ieee | veragrid | pypsa | 270.88777 | 270.88777 |
| pglib_opf_case300_ieee__api | matpower | veragrid | -22.804952 | -22.804952 |
| pglib_opf_case300_ieee__api | matpower | pypsa | -1.3760291e-07 | -1.3760291e-07 |
| pglib_opf_case300_ieee__api | veragrid | pypsa | 22.804952 | 22.804952 |
| pglib_opf_case3012wp_k | matpower | veragrid | -3.3349563 | -3.3349563 |
| pglib_opf_case3012wp_k | matpower | pypsa | -2.0070001e-07 | -2.0070001e-07 |
| pglib_opf_case3012wp_k | veragrid | pypsa | 3.3349561 | 3.3349561 |
| pglib_opf_case3012wp_k__api | matpower | veragrid | 1.6864157 | 1.6864157 |
| pglib_opf_case3012wp_k__api | matpower | pypsa | 9.8953024e-08 | 9.8953024e-08 |
| pglib_opf_case3012wp_k__api | veragrid | pypsa | -1.6864156 | -1.6864156 |
| pglib_opf_case3022_goc | matpower | veragrid | -43.554441 | 51119225 |
| pglib_opf_case3022_goc | matpower | pypsa | -2.4132896e-07 | -2.4132896e-07 |
| pglib_opf_case3022_goc | veragrid | pypsa | 43.554441 | -51119225 |
| pglib_opf_case3022_goc__api | matpower | veragrid | 215.32801 | 51119484 |
| pglib_opf_case3022_goc__api | matpower | pypsa | -2.8545037e-07 | -2.8545037e-07 |
| pglib_opf_case3022_goc__api | veragrid | pypsa | -215.32801 | -51119484 |
| pglib_opf_case30_as | matpower | veragrid | -1.0008648e-08 | -1.0008534e-08 |
| pglib_opf_case30_as | matpower | pypsa | -1.0007625e-08 | -1.0007625e-08 |
| pglib_opf_case30_as | veragrid | pypsa | 1.0231815e-12 | 9.094947e-13 |
| pglib_opf_case30_as__api | matpower | veragrid | -1.8497531e-08 | -1.8497531e-08 |
| pglib_opf_case30_as__api | matpower | pypsa | -1.8500145e-08 | -1.8500145e-08 |
| pglib_opf_case30_as__api | veragrid | pypsa | -2.6147973e-12 | -2.6147973e-12 |
| pglib_opf_case30_ieee | matpower | veragrid | 2.0368168 | 2.0368168 |
| pglib_opf_case30_ieee | matpower | pypsa | -1.9408617e-09 | -1.9408617e-09 |
| pglib_opf_case30_ieee | veragrid | pypsa | -2.0368168 | -2.0368168 |
| pglib_opf_case30_ieee__api | matpower | veragrid | 3.3402738 | 3.3402738 |
| pglib_opf_case30_ieee__api | matpower | pypsa | -5.7480065e-09 | -5.7480065e-09 |
| pglib_opf_case30_ieee__api | veragrid | pypsa | -3.3402738 | -3.3402738 |
| pglib_opf_case3120sp_k | matpower | veragrid | -53.402619 | -53.402619 |
| pglib_opf_case3120sp_k | matpower | pypsa | -1.9278377e-07 | -1.9278377e-07 |
| pglib_opf_case3120sp_k | veragrid | pypsa | 53.402619 | 53.402619 |
| pglib_opf_case3120sp_k__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case3120sp_k__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case3120sp_k__api | veragrid | pypsa | 4108.3109 | 4108.3109 |
| pglib_opf_case3375wp_k | matpower | veragrid | 572.2145 | 572.2145 |
| pglib_opf_case3375wp_k | matpower | pypsa | -1.3317913e-07 | -1.3317913e-07 |
| pglib_opf_case3375wp_k | veragrid | pypsa | -572.2145 | -572.2145 |
| pglib_opf_case3375wp_k__api | matpower | veragrid | -651.27303 | -651.27303 |
| pglib_opf_case3375wp_k__api | matpower | pypsa | -7.674098e-07 | -7.674098e-07 |
| pglib_opf_case3375wp_k__api | veragrid | pypsa | 651.27303 | 651.27303 |
| pglib_opf_case3970_goc | matpower | veragrid | -1.5686965e-06 | -1034139.2 |
| pglib_opf_case3970_goc | matpower | pypsa | 2.8405339e-08 | 2.8405339e-08 |
| pglib_opf_case3970_goc | veragrid | pypsa | 1.5971018e-06 | 1034139.2 |
| pglib_opf_case3970_goc__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case3970_goc__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case3970_goc__api | veragrid | pypsa | -4.3050386e-06 | 1034139.1 |
| pglib_opf_case39_epri | matpower | veragrid | -0.0009667546 | -0.0009667546 |
| pglib_opf_case39_epri | matpower | pypsa | -1.9822619e-07 | -1.9822619e-07 |
| pglib_opf_case39_epri | veragrid | pypsa | 0.00096655637 | 0.00096655637 |
| pglib_opf_case39_epri__api | matpower | veragrid | -0.25273553 | -0.25273553 |
| pglib_opf_case39_epri__api | matpower | pypsa | -2.0634616e-07 | -2.0634616e-07 |
| pglib_opf_case39_epri__api | veragrid | pypsa | 0.25273533 | 0.25273533 |
| pglib_opf_case3_lmbd | matpower | veragrid | -1.2648024e-07 | -1.2647979e-07 |
| pglib_opf_case3_lmbd | matpower | pypsa | -1.2647979e-07 | -1.2647979e-07 |
| pglib_opf_case3_lmbd | veragrid | pypsa | 4.5474735e-13 | 0 |
| pglib_opf_case3_lmbd__api | matpower | veragrid | -1.5067212e-07 | -1.5067235e-07 |
| pglib_opf_case3_lmbd__api | matpower | pypsa | -1.5067189e-07 | -1.5067189e-07 |
| pglib_opf_case3_lmbd__api | veragrid | pypsa | 2.2737368e-13 | 4.5474735e-13 |
| pglib_opf_case4020_goc | matpower | veragrid | -4.309928e-06 | -1655543.5 |
| pglib_opf_case4020_goc | matpower | pypsa | -2.7349452e-06 | -2.7349452e-06 |
| pglib_opf_case4020_goc | veragrid | pypsa | 1.5749829e-06 | 1655543.5 |
| pglib_opf_case4020_goc__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case4020_goc__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case4020_goc__api | veragrid | pypsa | 4882.7908 | 1650837.4 |
| pglib_opf_case4601_goc | matpower | veragrid | -1.6039703e-06 | -987009.8 |
| pglib_opf_case4601_goc | matpower | pypsa | -3.2945536e-07 | -3.2945536e-07 |
| pglib_opf_case4601_goc | veragrid | pypsa | 1.2745149e-06 | 987009.8 |
| pglib_opf_case4601_goc__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case4601_goc__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case4601_goc__api | veragrid | pypsa | -9.5593277e-06 | 987009.8 |
| pglib_opf_case4619_goc | matpower | veragrid | -8.6904038e-07 | -2647521.1 |
| pglib_opf_case4619_goc | matpower | pypsa | -1.504086e-07 | -1.504086e-07 |
| pglib_opf_case4619_goc | veragrid | pypsa | 7.1863178e-07 | 2647521.1 |
| pglib_opf_case4619_goc__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case4619_goc__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case4619_goc__api | veragrid | pypsa | -5555.8875 | 2641965.2 |
| pglib_opf_case4661_sdet | matpower | veragrid | -171.92236 | -171.92236 |
| pglib_opf_case4661_sdet | matpower | pypsa | -1.7601997e-07 | -1.7601997e-07 |
| pglib_opf_case4661_sdet | veragrid | pypsa | 171.92236 | 171.92236 |
| pglib_opf_case4661_sdet__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case4661_sdet__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case4661_sdet__api | veragrid | pypsa | 188.4781 | 188.4781 |
| pglib_opf_case4837_goc | matpower | veragrid | 0.035873581 | -2822185.7 |
| pglib_opf_case4837_goc | matpower | pypsa | -6.9837552e-07 | -6.9837552e-07 |
| pglib_opf_case4837_goc | veragrid | pypsa | -0.035874279 | 2822185.7 |
| pglib_opf_case4837_goc__api | matpower | veragrid | -1510.2933 | -2823696.1 |
| pglib_opf_case4837_goc__api | matpower | pypsa | -1533.0881 | -1533.0881 |
| pglib_opf_case4837_goc__api | veragrid | pypsa | -22.794827 | 2822163 |
| pglib_opf_case4917_goc | matpower | veragrid | 154.04027 | 1.1958022e+08 |
| pglib_opf_case4917_goc | matpower | pypsa | -1.0197982e-07 | -1.0197982e-07 |
| pglib_opf_case4917_goc | veragrid | pypsa | -154.04027 | -1.1958022e+08 |
| pglib_opf_case4917_goc__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case4917_goc__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case4917_goc__api | veragrid | pypsa | -577.76581 | -1.1958064e+08 |
| pglib_opf_case500_goc | matpower | veragrid | 8.4384951 | -69483.028 |
| pglib_opf_case500_goc | matpower | pypsa | -5.3178519e-07 | -5.3178519e-07 |
| pglib_opf_case500_goc | veragrid | pypsa | -8.4384957 | 69483.028 |
| pglib_opf_case500_goc__api | matpower | veragrid | -297.55905 | -69789.025 |
| pglib_opf_case500_goc__api | matpower | pypsa | -5.7008583e-07 | -5.7008583e-07 |
| pglib_opf_case500_goc__api | veragrid | pypsa | 297.55905 | 69789.025 |
| pglib_opf_case5658_epigrids | matpower | veragrid | 3.2922253e-07 | 3.2968819e-07 |
| pglib_opf_case5658_epigrids | matpower | pypsa | -1.5390106e-07 | -1.5390106e-07 |
| pglib_opf_case5658_epigrids | veragrid | pypsa | -4.8312359e-07 | -4.8358925e-07 |
| pglib_opf_case5658_epigrids__api | matpower | veragrid | -7.8813173e-07 | -7.8906305e-07 |
| pglib_opf_case5658_epigrids__api | matpower | pypsa | -3.5972334e-07 | -3.5972334e-07 |
| pglib_opf_case5658_epigrids__api | veragrid | pypsa | 4.2840838e-07 | 4.2933971e-07 |
| pglib_opf_case57_ieee | matpower | veragrid | -1.4675607e-08 | -1.4682882e-08 |
| pglib_opf_case57_ieee | matpower | pypsa | -1.4675607e-08 | -1.4675607e-08 |
| pglib_opf_case57_ieee | veragrid | pypsa | 0 | 7.2759576e-12 |
| pglib_opf_case57_ieee__api | matpower | veragrid | 0.010382326 | 0.010382326 |
| pglib_opf_case57_ieee__api | matpower | pypsa | -3.4560799e-08 | -3.4560799e-08 |
| pglib_opf_case57_ieee__api | veragrid | pypsa | -0.010382361 | -0.010382361 |
| pglib_opf_case588_sdet | matpower | veragrid | 24.728541 | 24.728541 |
| pglib_opf_case588_sdet | matpower | pypsa | -1.1327211e-07 | -1.1327211e-07 |
| pglib_opf_case588_sdet | veragrid | pypsa | -24.728541 | -24.728541 |
| pglib_opf_case588_sdet__api | matpower | veragrid | -1.6029372 | -1.6029372 |
| pglib_opf_case588_sdet__api | matpower | pypsa | -1.3277167e-07 | -1.3277167e-07 |
| pglib_opf_case588_sdet__api | veragrid | pypsa | 1.6029371 | 1.6029371 |
| pglib_opf_case5_pjm | matpower | veragrid | -1.6073682e-07 | -1.6073682e-07 |
| pglib_opf_case5_pjm | matpower | pypsa | -1.6073682e-07 | -1.6073682e-07 |
| pglib_opf_case5_pjm | veragrid | pypsa | 0 | 0 |
| pglib_opf_case5_pjm__api | matpower | veragrid | -9.3897688e-07 | -9.3897688e-07 |
| pglib_opf_case5_pjm__api | matpower | pypsa | -9.3897688e-07 | -9.3897688e-07 |
| pglib_opf_case5_pjm__api | veragrid | pypsa | 0 | 0 |
| pglib_opf_case60_c | matpower | veragrid | -1.2607779e-07 | -1.2607779e-07 |
| pglib_opf_case60_c | matpower | pypsa | -1.2623786e-07 | -1.2623786e-07 |
| pglib_opf_case60_c | veragrid | pypsa | -1.6007107e-10 | -1.6007107e-10 |
| pglib_opf_case60_c__api | matpower | veragrid | -319.83884 | -319.83884 |
| pglib_opf_case60_c__api | matpower | pypsa | -315.45052 | -315.45052 |
| pglib_opf_case60_c__api | veragrid | pypsa | 4.388317 | 4.388317 |
| pglib_opf_case6468_rte | matpower | veragrid | 11.9689 | 11.9689 |
| pglib_opf_case6468_rte | matpower | pypsa | -1.937151e-07 | -1.937151e-07 |
| pglib_opf_case6468_rte | veragrid | pypsa | -11.968901 | -11.968901 |
| pglib_opf_case6468_rte__api | matpower | veragrid | 44.812034 | 44.812034 |
| pglib_opf_case6468_rte__api | matpower | pypsa | -9.778887e-09 | -9.778887e-09 |
| pglib_opf_case6468_rte__api | veragrid | pypsa | -44.812034 | -44.812034 |
| pglib_opf_case6470_rte | matpower | veragrid | 147.10501 | 147.10501 |
| pglib_opf_case6470_rte | matpower | pypsa | -1.6437843e-07 | -1.6437843e-07 |
| pglib_opf_case6470_rte | veragrid | pypsa | -147.10501 | -147.10501 |
| pglib_opf_case6470_rte__api | matpower | veragrid | 1070.0489 | 1070.0489 |
| pglib_opf_case6470_rte__api | matpower | pypsa | -3.5716221e-07 | -3.5716221e-07 |
| pglib_opf_case6470_rte__api | veragrid | pypsa | -1070.0489 | -1070.0489 |
| pglib_opf_case6495_rte | matpower | veragrid | N/A | N/A |
| pglib_opf_case6495_rte | matpower | pypsa | N/A | N/A |
| pglib_opf_case6495_rte | veragrid | pypsa | -2486.6548 | -2486.6548 |
| pglib_opf_case6495_rte__api | matpower | veragrid | -198.56253 | -198.56253 |
| pglib_opf_case6495_rte__api | matpower | pypsa | -6.9849193e-09 | -6.9849193e-09 |
| pglib_opf_case6495_rte__api | veragrid | pypsa | 198.56253 | 198.56253 |
| pglib_opf_case6515_rte | matpower | veragrid | 5044.9179 | 5044.9179 |
| pglib_opf_case6515_rte | matpower | pypsa | 9.0133399e-06 | 9.0133399e-06 |
| pglib_opf_case6515_rte | veragrid | pypsa | -5044.9179 | -5044.9179 |
| pglib_opf_case6515_rte__api | matpower | veragrid | -96.397189 | -96.397189 |
| pglib_opf_case6515_rte__api | matpower | pypsa | -2.0302832e-07 | -2.0302832e-07 |
| pglib_opf_case6515_rte__api | veragrid | pypsa | 96.397188 | 96.397188 |
| pglib_opf_case7336_epigrids | matpower | veragrid | -0.00065076957 | -0.00065076677 |
| pglib_opf_case7336_epigrids | matpower | pypsa | -7.7299774e-08 | -7.7299774e-08 |
| pglib_opf_case7336_epigrids | veragrid | pypsa | 0.00065069227 | 0.00065068947 |
| pglib_opf_case7336_epigrids__api | matpower | veragrid | -95.074958 | -95.074958 |
| pglib_opf_case7336_epigrids__api | matpower | pypsa | 9.4994903e-08 | 9.4994903e-08 |
| pglib_opf_case7336_epigrids__api | veragrid | pypsa | 95.074958 | 95.074958 |
| pglib_opf_case73_ieee_rts | matpower | veragrid | -4.7165668e-07 | 3181331.3 |
| pglib_opf_case73_ieee_rts | matpower | pypsa | -4.7165668e-07 | -4.7165668e-07 |
| pglib_opf_case73_ieee_rts | veragrid | pypsa | 0 | -3181331.3 |
| pglib_opf_case73_ieee_rts__api | matpower | veragrid | 20.485037 | 3181351.8 |
| pglib_opf_case73_ieee_rts__api | matpower | pypsa | -5.2212272e-07 | -5.2212272e-07 |
| pglib_opf_case73_ieee_rts__api | veragrid | pypsa | -20.485038 | -3181351.8 |
| pglib_opf_case793_goc | matpower | veragrid | -21.382657 | 18379955 |
| pglib_opf_case793_goc | matpower | pypsa | -6.7666406e-08 | -6.7666406e-08 |
| pglib_opf_case793_goc | veragrid | pypsa | 21.382657 | -18379955 |
| pglib_opf_case793_goc__api | matpower | veragrid | -105.31639 | 18379871 |
| pglib_opf_case793_goc__api | matpower | pypsa | -1.5750993e-07 | -1.5750993e-07 |
| pglib_opf_case793_goc__api | veragrid | pypsa | 105.31639 | -18379871 |
| pglib_opf_case8387_pegase | matpower | veragrid | -454.21873 | -454.21873 |
| pglib_opf_case8387_pegase | matpower | pypsa | -5550.905 | -5550.905 |
| pglib_opf_case8387_pegase | veragrid | pypsa | -5096.6863 | -5096.6863 |
| pglib_opf_case8387_pegase__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case8387_pegase__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case8387_pegase__api | veragrid | pypsa | -2150.8048 | -2150.8048 |
| pglib_opf_case89_pegase | matpower | veragrid | 53.255198 | 53.255198 |
| pglib_opf_case89_pegase | matpower | pypsa | -1.9319123e-07 | -1.9319123e-07 |
| pglib_opf_case89_pegase | veragrid | pypsa | -53.255198 | -53.255198 |
| pglib_opf_case89_pegase__api | matpower | veragrid | 4222.3189 | 4222.3189 |
| pglib_opf_case89_pegase__api | matpower | pypsa | -5.7640136e-08 | -5.7640136e-08 |
| pglib_opf_case89_pegase__api | veragrid | pypsa | -4222.3189 | -4222.3189 |
| pglib_opf_case9241_pegase | matpower | veragrid | 368.62091 | 368.62091 |
| pglib_opf_case9241_pegase | matpower | pypsa | -3.4086406e-07 | -3.4086406e-07 |
| pglib_opf_case9241_pegase | veragrid | pypsa | -368.62091 | -368.62091 |
| pglib_opf_case9241_pegase__api | matpower | veragrid | -1275.7894 | -1275.7894 |
| pglib_opf_case9241_pegase__api | matpower | pypsa | -8.8568777e-07 | -8.8568777e-07 |
| pglib_opf_case9241_pegase__api | veragrid | pypsa | 1275.7894 | 1275.7894 |
| pglib_opf_case9591_goc | matpower | veragrid | 0.00062021625 | -3434183.3 |
| pglib_opf_case9591_goc | matpower | pypsa | -7.3637348e-06 | -7.3637348e-06 |
| pglib_opf_case9591_goc | veragrid | pypsa | -0.00062757998 | 3434183.3 |
| pglib_opf_case9591_goc__api | matpower | veragrid | N/A | N/A |
| pglib_opf_case9591_goc__api | matpower | pypsa | N/A | N/A |
| pglib_opf_case9591_goc__api | veragrid | pypsa | 0.091750365 | 3434183.4 |

## PyPSA and VeraGrid converged without a usable MATPOWER result

12 grids have accepted PyPSA and VeraGrid solutions but no accepted MATPOWER solution. Their pairwise comparison is retained independently of MATPOWER's status. Statistics below are absolute differences; signed costs are PyPSA minus VeraGrid. The same differences also appear in the full comparison tables.

[Component statistics](pypsa_veragrid_without_matpower_statistics_1a.csv) and [cost differences](pypsa_veragrid_without_matpower_costs_1a.csv).

| Case | Quantity | Units | Compared/total | Largest | P99 | P90 | Average |
|---|---|---|---:|---:|---:|---:|---:|
| pglib_opf_case200_activ__api | generator_power | MW | 38/38 | 150.49 | 119.3434 | 44.546 | 12.016316 |
| pglib_opf_case200_activ__api | served_load | MW | 108/108 | 0 | 0 | 0 | 0 |
| pglib_opf_case200_activ__api | branch_angle_difference | degrees | 245/245 | 9.5499223 | 7.2371051 | 1.1803836 | 0.57678253 |
| pglib_opf_case200_activ__api | branch_loading | percentage_points | 245/245 | 95.652174 | 91.340507 | 15.796536 | 6.5576298 |
| pglib_opf_case2853_sdet__api | generator_power | MW | 819/819 | 23.367218 | 9.9616662 | 9.1660013e-13 | 0.37250988 |
| pglib_opf_case2853_sdet__api | served_load | MW | 1614/1614 | 0 | 0 | 0 | 0 |
| pglib_opf_case2853_sdet__api | branch_angle_difference | degrees | 3921/3921 | 1.1301909 | 0.14024164 | 0.037344535 | 0.014324711 |
| pglib_opf_case2853_sdet__api | branch_loading | percentage_points | 3921/3921 | 36.576215 | 3.8154371 | 0.63695269 | 0.28999892 |
| pglib_opf_case3120sp_k__api | generator_power | MW | 298/298 | 44.79374 | 17.707457 | 0.63096466 | 0.74872584 |
| pglib_opf_case3120sp_k__api | served_load | MW | 2314/2314 | 0 | 0 | 0 | 0 |
| pglib_opf_case3120sp_k__api | branch_angle_difference | degrees | 3693/3693 | 0.49180297 | 0.20892095 | 0.033670441 | 0.013132814 |
| pglib_opf_case3120sp_k__api | branch_loading | percentage_points | 3693/3693 | 9.2270659 | 2.6655954 | 0.96424339 | 0.34266706 |
| pglib_opf_case3970_goc__api | generator_power | MW | 383/383 | 7.8325456e-08 | 5.3479604e-08 | 2.9146008e-09 | 2.1720458e-09 |
| pglib_opf_case3970_goc__api | served_load | MW | 2744/2744 | 0 | 0 | 0 | 0 |
| pglib_opf_case3970_goc__api | branch_angle_difference | degrees | 6641/6641 | 4.7467097e-09 | 3.1127558e-10 | 4.7951643e-11 | 2.5249239e-11 |
| pglib_opf_case3970_goc__api | branch_loading | percentage_points | 6641/6641 | 6.4592736e-08 | 1.0214191e-08 | 1.9379343e-09 | 9.1649215e-10 |
| pglib_opf_case4020_goc__api | generator_power | MW | 352/352 | 776.44493 | 269.83772 | 4.9512584 | 10.782352 |
| pglib_opf_case4020_goc__api | served_load | MW | 2606/2606 | 0.95888789 | 0 | 0 | 0.00036795391 |
| pglib_opf_case4020_goc__api | branch_angle_difference | degrees | 6988/6988 | 5.8253087 | 1.1127067 | 0.22252079 | 0.099499627 |
| pglib_opf_case4020_goc__api | branch_loading | percentage_points | 6988/6988 | 27.805276 | 10.016881 | 2.7749073 | 1.0729997 |
| pglib_opf_case4601_goc__api | generator_power | MW | 408/408 | 8.7349966e-07 | 1.0155825e-07 | 6.1137513e-10 | 5.2282584e-09 |
| pglib_opf_case4601_goc__api | served_load | MW | 3370/3370 | 0 | 0 | 0 | 0 |
| pglib_opf_case4601_goc__api | branch_angle_difference | degrees | 7199/7199 | 1.2443016e-09 | 3.1929472e-10 | 6.1238925e-11 | 2.4662095e-11 |
| pglib_opf_case4601_goc__api | branch_loading | percentage_points | 7199/7199 | 4.5236985e-07 | 1.1393991e-08 | 2.8990961e-09 | 1.1513209e-09 |
| pglib_opf_case4619_goc__api | generator_power | MW | 347/347 | 440.17974 | 229.57495 | 7.2183048 | 9.8172696 |
| pglib_opf_case4619_goc__api | served_load | MW | 3129/3129 | 0 | 0 | 0 | 0 |
| pglib_opf_case4619_goc__api | branch_angle_difference | degrees | 8150/8150 | 9.2312962 | 1.6299904 | 0.26174852 | 0.12227447 |
| pglib_opf_case4619_goc__api | branch_loading | percentage_points | 8150/8150 | 86.632181 | 10.154282 | 2.195468 | 0.98214084 |
| pglib_opf_case4661_sdet__api | generator_power | MW | 724/724 | 53.845277 | 19.607372 | 0.56375452 | 0.82964065 |
| pglib_opf_case4661_sdet__api | served_load | MW | 2683/2683 | 0 | 0 | 0 | 0 |
| pglib_opf_case4661_sdet__api | branch_angle_difference | degrees | 5997/5997 | 1.1664313 | 0.29704324 | 0.058601736 | 0.021590126 |
| pglib_opf_case4661_sdet__api | branch_loading | percentage_points | 5997/5997 | 22.943798 | 3.9293756 | 0.97043081 | 0.37387634 |
| pglib_opf_case4917_goc__api | generator_power | MW | 567/567 | 76.816191 | 60.431405 | 2.6280352 | 1.9803045 |
| pglib_opf_case4917_goc__api | served_load | MW | 2619/2619 | 0 | 0 | 0 | 0 |
| pglib_opf_case4917_goc__api | branch_angle_difference | degrees | 6726/6726 | 15.433453 | 0.49391383 | 0.071999873 | 0.035516852 |
| pglib_opf_case4917_goc__api | branch_loading | percentage_points | 6726/6726 | 62.452188 | 4.4459146 | 0.49839381 | 0.27599559 |
| pglib_opf_case6495_rte | generator_power | MW | 680/680 | 139.82458 | 15.33728 | 8.8817842e-17 | 0.61959139 |
| pglib_opf_case6495_rte | served_load | MW | 3658/3658 | 0 | 0 | 0 | 0 |
| pglib_opf_case6495_rte | branch_angle_difference | degrees | 9019/9019 | 15.367439 | 0.7139667 | 0.12428018 | 0.062715742 |
| pglib_opf_case6495_rte | branch_loading | percentage_points | 9019/9019 | 31.893543 | 0.98705522 | 0.22710469 | 0.10228703 |
| pglib_opf_case8387_pegase__api | generator_power | MW | 1865/1865 | 1054.0377 | 96.869759 | 0.74974065 | 4.5020285 |
| pglib_opf_case8387_pegase__api | served_load | MW | 4669/4669 | 0 | 0 | 0 | 0 |
| pglib_opf_case8387_pegase__api | branch_angle_difference | degrees | 14561/14561 | 33.127686 | 2.4328674 | 0.36410746 | 0.18167086 |
| pglib_opf_case8387_pegase__api | branch_loading | percentage_points | 14561/14561 | 67.837437 | 9.3232058 | 1.702762 | 0.74146399 |
| pglib_opf_case9591_goc__api | generator_power | MW | 365/365 | 0.15318942 | 0.026732027 | 4.4332242e-06 | 0.0011989585 |
| pglib_opf_case9591_goc__api | served_load | MW | 6659/6659 | 0 | 0 | 0 | 0 |
| pglib_opf_case9591_goc__api | branch_angle_difference | degrees | 15915/15915 | 4.076251 | 0.19035963 | 0.010948529 | 0.010083264 |
| pglib_opf_case9591_goc__api | branch_loading | percentage_points | 15915/15915 | 0.34808792 | 0.0038828059 | 0.00032270635 | 0.00041152156 |

| Case | MATPOWER status | Generation cost difference | System cost difference |
|---|---|---:|---:|
| pglib_opf_case200_activ__api | not_solved | 1.3096724e-10 | -1392973.6 |
| pglib_opf_case2853_sdet__api | not_solved | -300.54062 | -300.54062 |
| pglib_opf_case3120sp_k__api | not_solved | 4108.3109 | 4108.3109 |
| pglib_opf_case3970_goc__api | not_solved | -4.3050386e-06 | 1034139.1 |
| pglib_opf_case4020_goc__api | not_solved | 4882.7908 | 1650837.4 |
| pglib_opf_case4601_goc__api | not_solved | -9.5593277e-06 | 987009.8 |
| pglib_opf_case4619_goc__api | not_solved | -5555.8875 | 2641965.2 |
| pglib_opf_case4661_sdet__api | not_solved | 188.4781 | 188.4781 |
| pglib_opf_case4917_goc__api | not_solved | -577.76581 | -1.1958064e+08 |
| pglib_opf_case6495_rte | not_solved | -2486.6548 | -2486.6548 |
| pglib_opf_case8387_pegase__api | not_solved | -2150.8048 | -2150.8048 |
| pglib_opf_case9591_goc__api | not_solved | 0.091750365 | 3434183.4 |

[Focused branch loading and angle-difference report](BRANCH_COMPARISON_1a.md).


[Consolidated loading, generation, load, angle and generation-cost report](QUANTITY_COMPARISON_1a.md).
