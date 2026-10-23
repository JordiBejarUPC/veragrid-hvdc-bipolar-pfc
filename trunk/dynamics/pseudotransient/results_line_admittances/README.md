# Static versus EMT terminal admittances

50 Hz, 100 MVA base; full 6×6 ABC terminal matrices. Both currents enter the line.

Coincidence threshold: relative Frobenius error ≤ 1e-05. This is not a time-series tolerance.

| Case | EMT model | Step (us) | PF3 mismatch (%) | Balanced PF mismatch (%) | PF3 / balanced match |
| --- | --- | ---: | ---: | ---: | --- |
| plain | pi_continuous | continuous | 5.15297e-14 | 1.63437e-14 | True / True |
| plain | pi_trapezoidal | 10 | 8.17114e-05 | 8.17088e-05 | True / True |
| plain | pi_trapezoidal | 5 | 2.04278e-05 | 2.04272e-05 | True / True |
| plain | bergeron | 10 | 0.0413352 | 0.0399863 | False / False |
| plain | bergeron | 5 | 0.0417963 | 0.0404802 | False / False |
| plain | jmarti_nominal_rlgc | 10 | 0.0413004 | 0.0399729 | False / False |
| plain | jmarti_nominal_rlgc | 5 | 0.0415896 | 0.0402823 | False / False |
| tower | pi_continuous | continuous | 5.4557e-14 | 0.16427 | True / False |
| tower | pi_trapezoidal | 10 | 8.08978e-05 | 0.164191 | True / False |
| tower | pi_trapezoidal | 5 | 2.02244e-05 | 0.164251 | True / False |
| tower | bergeron | 10 | 0.0101879 | 0.168228 | False / False |
| tower | bergeron | 5 | 0.00213819 | 0.166231 | False / False |
| tower | jmarti_nominal_rlgc | 10 | 5.16526 | 0.261059 | False / False |
| tower | jmarti_nominal_rlgc | 5 | 5.1653 | 0.259753 | False / False |
| tower | jmarti_geometry | 10 | ERROR | ERROR | JMARTI series impedance samples must be finite |
| tower | jmarti_geometry | 5 | ERROR | ERROR | JMARTI series impedance samples must be finite |

PI uses the engine R/L/C/G parameter mapping and its terminal equations, with zero numerical damping.
The discrete PI result assumes trapezoidal integration. Bergeron and JMarti include their implemented delays and filters.
JMarti nominal RLGC and geometry fitting are separate cases. Fitting errors are reported, never counted as matches.
Tower balanced results compare only the positive-sequence projection; that projection cannot validate phase coupling.
This audit tests operator agreement, not passivity, physical correctness or initialization trajectories.
matrices.npz stores every evaluated complex EMT matrix and both static references.
