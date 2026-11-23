# GENQEC damper time constants: symbolic component check

Run from the repository root:

```sh
.venv/bin/python benchmarks/andes_rms/GENQEC_damper_time/check_time.py
```

The script constructs the polar, v2, references and phasor VeraGrid GENQEC blocks, plus the `generation_tensygrid_ml.py` GENQEC in normal and multilinear modes. For each q- and d-axis damper-state derivative, it verifies that neither declared subtransient time variable occurs in the expression and evaluates a prescribed instantaneous residual of 0.1 pu. All twelve evaluated derivatives are 0.1. The plot shows that value against the analytical ANDES-form `residual/time` relationship, with a separately prescribed identical residual. The source of the latter is ANDES `andes/models/synchronous/genrou.py` damper equations; this script does not execute ANDES.

The comparison holds all other state and algebraic variables fixed. It is not a coupled simulation, does not prove the two models' residuals or state coordinates are equivalent, and cannot determine indirect effects through other equations or initialization. CSV files and the plot retain the inputs and outputs. No network or `.veragrid` file is associated with this isolated component check.
