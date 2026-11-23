# ST6B integral recovery: symbolic component check

Run from the repository root:

```sh
.venv/bin/python benchmarks/andes_rms/ST6B_integral/check_recovery.py
```

The script builds the actual VeraGrid ST6B template and evaluates its integral-state derivative while sweeping its unclipped PI output. It holds the voltage error at -0.1 pu, proportional and integral gains at 1, and PI bounds at ±1 pu. The integral state is chosen for each sample to produce the horizontal-axis PI value. At PI=1 the actual derivative is zero, while the separately plotted directional anti-windup reference allows an inward derivative of -0.1 pu/s. Assertions check that point and an interior point; the CSV and figure contain the full sweep.

The directional reference is a hypothetical policy, not an ANDES model or a claim about the governing ST6B specification. This isolated derivative evaluation does not establish whether a coupled simulation reaches the limit or how its initialization behaves. No network or `.veragrid` case is associated with it.
