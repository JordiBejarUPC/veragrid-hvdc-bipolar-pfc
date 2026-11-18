# Genstat / exported PPC option matrix

Native reference: PowerFactory 2024, exact DGS exports. Numerical completion and waveform agreement are separate results.

| Case | Native | VeraGrid | Q response RMSE (Mvar) | Q final difference (Mvar) |
|---|---|---|---:|---:|
| ppc_mode0_source0_delay0_vq1 | complete | complete | 1.55454e-05 | -8.0243e-06 |
| ppc_mode0_source1_delay0_vq1 | complete | complete | 1.55454e-05 | -8.0243e-06 |
| ppc_mode0_source1_delay1_vq1 | complete | complete | 1.55454e-05 | -8.0243e-06 |
| ppc_mode1_source0_delay0_vq1 | complete | complete | 0.000168558 | 0.00010402 |
| ppc_mode1_source1_delay0_vq1 | complete | complete | 0.000168558 | 0.00010402 |
| ppc_mode1_source1_delay1_vq1 | complete | complete | 0.000168558 | 0.00010402 |
| ppc_mode2_source0_delay0_vq1 | complete | complete | 0.000384088 | 7.39662e-06 |
| ppc_mode2_source1_delay0_vq1 | complete | complete | 0.000384088 | 7.39662e-06 |
| ppc_mode2_source1_delay1_vq1 | complete | complete | 0.000384088 | 7.39662e-06 |
| ppc_mode3_source0_delay0_vq1 | complete | complete | 0.000740957 | 2.36333e-05 |
| ppc_mode3_source1_delay0_vq1 | complete | complete | 0.000740957 | 2.36333e-05 |
| ppc_mode3_source1_delay1_vq1 | complete | complete | 0.000740957 | 2.36333e-05 |
| ppc_mode0_source1_delay0_vq0 | complete | complete | 1.59378e-05 | -1.30737e-06 |

## Reference-step diagnostic

Both tools receive the same absolute final reference. Different initial operating points therefore produce different increments. The JSON also reports gain-normalized response errors as a separate diagnostic; it does not replace the raw comparison.

## Cases requiring investigation

