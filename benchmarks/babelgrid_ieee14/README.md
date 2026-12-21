# BabelGrid IEEE 14-bus import benchmark

This benchmark imports BabelGrid's IEEE 14-bus RAW and DYR case, records dynamic-model assignments and conversion outcomes, and runs an RMS load-step study. It does not compare trajectories with an external simulator.

The recorded run converted all 14 DYR records and assigned dynamic models to all five generators. The records comprise five GENROU, five IEEET1, two PSS2A and two TGOV1 models.

![Import coverage by DYR model and generator](results/import_coverage.png)

![Imported network topology with dynamic generator buses highlighted](results/network_topology.png)

The network figure uses a schematic graph layout; its positions are not geographic. The results are available as [record-level conversions](results/dyr_records.csv), [generator assignments](results/generators.csv), [branch connectivity](results/branches.csv), and a [summary with input hashes](results/summary.csv).

## Reproduce

The included [RAW](data/ieee14.raw) and [DYR](data/ieee14.dyr) inputs are copied from BabelGrid's [RAW](https://github.com/ALSETLab/NYPAModelTransformation/blob/1a52a8bcf4f90e7d338c525c7b6c774ad88ce123/ModelTransf-Tool/Prototype/examples/bus-14/ieee14.raw) and [DYR](https://github.com/ALSETLab/NYPAModelTransformation/blob/1a52a8bcf4f90e7d338c525c7b6c774ad88ce123/ModelTransf-Tool/Prototype/examples/bus-14/ieee14.dyr) files. From VeraGrid's `src` directory, run:

```bash
../.venv/bin/python ../benchmarks/babelgrid_ieee14/run_import.py
```

The script writes CSV files and both figures to `results/`; pass `--output` to choose another directory. Optional positional arguments override the included RAW and DYR files. It exits with a nonzero status if a DYR record is not converted or a generator lacks a dynamic model. Compare the input hashes in `summary.csv` with the recorded results to confirm the same files were used.

## RMS load-step study

The study starts from the solved power flow, runs an undisturbed baseline, and increases the constant-power load at bus 14 from 20 MW to 22 MW at 0.2 s, holding reactive demand at 7 MVAr. The AC load injection therefore changes from −0.20 to −0.22 pu on the 100 MVA system base. Both scenarios run to 2 s with 5 ms output spacing, adaptive BDF1–5, absolute tolerance 1e-8 and relative tolerance 1e-6. All five imported machines and their assigned controls remain active; the case's nominal frequency is 50 Hz.

The power-flow mismatch was 2.06e-9, both RMS scenarios initialized and converged, and the maximum baseline drift across the plotted voltages, rotor speeds and load injection was 1.10e-9 pu. In the disturbed run, bus 14 voltage fell from 1.01474 pu to 1.01030 pu at 2 s; the minimum rotor speed deviation over the run was −0.03243 Hz. These are simulation results for this specified disturbance, not an external validation of the imported model trajectories.

![Baseline and load-step voltages and rotor speeds](results/dynamics/load_step.png)

The [trajectory CSV](results/dynamics/trajectories.csv) includes baseline and step voltages, all five rotor speeds, and the load injection on the generation-positive system base. The [summary](results/dynamics/summary.csv) records the source hashes, settings and outcome.

For a numerical cross-check, backward Euler at 5 ms also initialized and converged to 2 s. Against the BDF result at all 401 output times, the maximum difference was 1.65e-5 pu in the two plotted bus voltages and 4.87e-6 pu (0.0002435 Hz) across the five rotor speeds. This compares two VeraGrid numerical methods and does not establish agreement with an independent simulator.

Run the study with the same source files:

```bash
../.venv/bin/python ../benchmarks/babelgrid_ieee14/run_dynamics.py
```

The script validates conversion, power flow, initialization, convergence, baseline drift and the applied load step before writing into `results/dynamics/`. Use `--output /path/to/output` for another directory, or add `--method backward-euler` to reproduce the cross-check without replacing the BDF files.
