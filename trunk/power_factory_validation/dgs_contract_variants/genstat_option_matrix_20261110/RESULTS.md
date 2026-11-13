# Genstat / exported PPC option matrix

Native reference: PowerFactory 2024, exact DGS exports. Numerical completion and waveform agreement are separate results.

| Case | Native | VeraGrid | Q response RMSE (Mvar) | Q final difference (Mvar) |
|---|---|---|---:|---:|
| ppc_mode0_source0_delay0_vq1 | complete | complete | 0.00694162 | 0.0112411 |
| ppc_mode0_source1_delay0_vq1 | complete | complete | 0.00694162 | 0.0112411 |
| ppc_mode0_source1_delay1_vq1 | complete | complete | 0.00694162 | 0.0112411 |
| ppc_mode1_source0_delay0_vq1 | complete | complete | 0.00200547 | 0.00291026 |
| ppc_mode1_source1_delay0_vq1 | complete | complete | 0.00200547 | 0.00291026 |
| ppc_mode1_source1_delay1_vq1 | complete | complete | 0.00200547 | 0.00291026 |
| ppc_mode2_source0_delay0_vq1 | complete | complete | 0.0112738 | 0.015252 |
| ppc_mode2_source1_delay0_vq1 | complete | complete | 0.0112738 | 0.015252 |
| ppc_mode2_source1_delay1_vq1 | complete | complete | 0.0112738 | 0.015252 |
| ppc_mode3_source0_delay0_vq1 | complete | complete | 0.0104828 | 0.0131739 |
| ppc_mode3_source1_delay0_vq1 | complete | complete | 0.0104828 | 0.0131739 |
| ppc_mode3_source1_delay1_vq1 | complete | complete | 0.0104828 | 0.0131739 |
| ppc_mode0_source1_delay0_vq0 | complete | complete | 0.00693363 | 0.0110925 |

## Reference-step diagnostic

Both tools receive the same absolute final reference. Different initial operating points therefore produce different increments. The JSON also reports gain-normalized response errors as a separate diagnostic; it does not replace the raw comparison.

## Cases requiring investigation

