# TGOV1 single-machine comparison

This study compares a two-second VeraGrid RAW+DYR simulation with the published
[BabelGrid load-variation trajectory](https://github.com/ALSETLab/NYPAModelTransformation/blob/1a52a8bcf4f90e7d338c525c7b6c774ad88ce123/CSVVerification/PSSE/LoadVariation/TurbineGovernors/TGOV1.csv).
The [RAW](data/smib_tgov1.raw), [DYR](data/smib_tgov1.dyr) and
[reference CSV](data/reference.csv) are included in `data/`, copied from the
[BabelGrid source case](https://github.com/ALSETLab/NYPAModelTransformation/tree/1a52a8bcf4f90e7d338c525c7b6c774ad88ce123/ModelTransf-Tool/Prototype/examples/smib/TurbineGovernors/TGOV1)
and the reference trajectory linked above.

From `src`, run:

```sh
../.venv/bin/python ../benchmarks/babelgrid_smib_tgov1/run_comparison.py
```

Optional positional arguments override the included RAW, DYR and reference CSV.
All three DYR records are imported. The reference network uses a baseline 50 MW,
10 MVAr load whose active power varies with voltage and reactive power with its
square, normalized at the solved voltage. The event at 0.5 s adds a constant
100 MW and 20 MVAr. The script constructs this voltage-dependent characteristic
using a native symbolic RMS block and event parameters. Its voltage-breakpoint
behavior is not needed here because the simulated voltage stays above 0.7 pu.
The 50 Hz case uses the vectorized power-balance solver, explicit initialization,
and adaptive BDF with samples at 5 ms. The CSV's reference channels are linearly
interpolated onto the VeraGrid sample times; the event sample retains its
pre-event value. The comparison is limited to 0–2 s and to generator speed
and load-bus voltage; it does not establish model equivalence for all scenarios.

The included run converged, with maximum absolute differences of 8.11e-5 pu in
speed deviation and 2.75e-4 pu in load-bus voltage. The plotted and tabulated
curves are derived comparison results.

![VeraGrid and reference responses to the SMIB load step](results/trajectory_comparison.png)

The [trajectory CSV](results/trajectory_comparison.csv) contains both sampled
curves. The [summary CSV](results/summary.csv) records the errors, study
settings and SHA-256 hashes of all three inputs. Repeated timestamps in the
reference are retained; interpolation uses their supplied order.
