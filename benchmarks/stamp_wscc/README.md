# STAMP WSCC small-signal benchmarks

These scripts compare VeraGrid with the six-bus WSCC SG/GFOR/GFOL case in
`STAMP_Public`. Both saved VeraGrid grids use the **nonlinear** GFOR and GFOL
models. The runners do not launch STAMP or MATLAB; they load committed fixtures
and compare newly computed VeraGrid modes with STAMP's exported CSV.

## Layout

| File | Purpose |
|---|---|
| `run_rms.py` | Loads the 88-state RMS grid, initializes its dynamic network from power flow, calculates eigenvalues, matches all STAMP RMS modes, and times the dense eigensolver. |
| `run_emt.py` | Loads the nonlinear EMT grid, solves one 50 Hz orbit (with optional Newton shooting), calculates Floquet exponents, and matches a selected rightmost subset with the STAMP RMS modes. |
| `plot_spectrum.py` | Plots the saved nonlinear EMT result against STAMP RMS with a full-mode panel and a rightmost-mode zoom. |
| `generate_fixtures.py` | Authoring script to export the grids into the neighboring `STAMP_Public/veragrid_stamp/data/`, copy them here, and copy the STAMP CSV. |
| `src/tests/data/stamp_wscc/` | Committed input grids, STAMP eigenvalue and runtime CSVs, and the corrected nonlinear EMT periodic state. This is input storage, not a pytest suite. |

## Run

From the VeraGrid repository root, in an environment with VeraGrid dependencies:

```bash
python3 benchmarks/stamp_wscc/run_rms.py
VERAGRID_EMT_INIT_CACHE_DIR=/tmp/veragrid-emt-init \
VERAGRID_JIT_CACHE_DIR=/tmp/veragrid-jit \
python3 benchmarks/stamp_wscc/run_emt.py --iterations 0
```

Set `MEASURE_TIME = True` near the top of `run_rms.py` to print initialization
plus matrix construction time and the median of 20 warmed dense eigenvalue
solves during a normal script run. The saved STAMP timing CSV contains 20 warmed `eig(A)` samples
from a one-core Multivac run, excluding STAMP setup. The runner prints its
median beside the local VeraGrid median. These samples were collected on
different machines unless the VeraGrid runner is run on that same node, so the
default output is **not a measured speed ratio**. For a controlled comparison,
run VeraGrid on the same node with one BLAS thread, using the same 88-state
eigenvalue task. The STAMP SSA routine and VeraGrid initialization times have
different scopes and are not directly compared here.

The EMT run is much more expensive: it integrates a cycle, builds the full
monodromy matrix, and computes its eigenvalues. The default uses the saved
nonlinear periodic state. Use `--iterations 3` and
`--save-periodic-state PATH` to refine and inspect the orbit. The runner
prints the periodic defect and modal distances; `--output PATH` writes the
computed EMT modes as CSV. Outputs are opt-in so a benchmark run does not alter
the committed reference data.

The recorded `results/nonlinear_emt_floquet_exponents.csv` was produced from
the corrected nonlinear grid and periodic state. Regenerate the documentation
figure with `python3 benchmarks/stamp_wscc/plot_spectrum.py` after replacing
that result CSV with a fresh `run_emt.py --output` run.

## Comparison contract

The RMS runner computes the complete 88-state spectrum. It uses a one-to-one
minimum-distance assignment in the complex plane and reports the median and
maximum absolute eigenvalue difference in `s^-1`. A `1e-5 s^-1` comparison
limit is printed as a diagnostic. The saved nonlinear fixture produced a
maximum difference of `2.24427e-8 s^-1` on 2026-10-20.

The EMT runner converts one-period Floquet multipliers to exponents with
`log(mu)/T`, then folds STAMP RMS frequencies into the 50 Hz Floquet frequency
interval. It compares the **10 rightmost STAMP modes** by one-to-one complex
assignment against the full EMT spectrum. These 10 cover the modes through
approximately `-1.62 s^-1` in the STAMP reference. The nonlinear fixture's
corrected orbit closed within `9.8e-10` after three shooting iterations. The
maximum distance for these 10 modes is `0.00204335 s^-1`; the dominant mode
differs by `0.0001083 s^-1`. Modes farther left remain outside this comparison
because very small multipliers degrade exponent precision, and the EMT model
has additional states with no RMS counterpart.

The earlier `STAMP_Public/scripts/stamp_wscc_emt_floquet_exponents.csv` came
from the **linearized-deviation** converter wrapper used by
`solve_veragrid_stamp_wscc_emt_periodic.py`. A first nonlinear run showed a
much larger `0.0819 s^-1` gap over the same 10 modes. Its EMT wrapper had
omitted the synchronous generator's speed reference and used fixed `1.0 pu`
instead. Passing the generator speed to the wrapped nonlinear RMS equations
reduced that gap to the value above; the corrected fixture and periodic state
were then regenerated. The comparisons remain specific to this WSCC case and
solver configuration.

## Fixture provenance

The reference CSV is copied from
`STAMP_Public/STAMP/02_results/multivac/WSCC_SG_GFOR_GFOL_eigenvalues.csv`.
The STAMP runtime samples are copied from
`STAMP_Public/STAMP/02_results/comparison/benchmark_stamp_multivac.csv`,
generated by `STAMP_Public/STAMP/benchmark_wscc_stamp.m`. That script times
`eig(A)` on its assembled 88-state STAMP matrix; the VeraGrid runner times
`scipy.linalg.eigvals` on its assembled 88-state RMS matrix. The original
STAMP run used the linearized converter realization, while the saved VeraGrid
fixture uses nonlinear converters. Their small-signal spectra match closely,
but this difference in model realization remains part of the timing provenance.
The RMS grid is generated by `build_stamp_wscc_grid(dynamic_lines=True,
full_dynamic_network=True, nonlinear_converters=True)`; the EMT grid by
`build_stamp_wscc_emt_grid(nonlinear_converters=True)`.

The source `.veragrid` models and nonlinear periodic state are also saved in
`STAMP_Public/veragrid_stamp/data/`. The local `STAMP_Public` checkout was at commit
`f132f36e4787c469e009af00c7b8d5993e334163` when these fixtures were
exported. It had uncommitted model changes, so that commit alone does not
reconstruct the grids. The source SHA-256 values are:

| Source file | SHA-256 |
|---|---|
| `veragrid_stamp/wscc_case.py` | `1aea4a879f5a9d7d7aaabfedf06a3a793ee8556ebe7877f4f7507f07d336d96b` |
| `veragrid_stamp/emt_case.py` | `1af695c926105f0c3708602931e0c83349b0725dc15e1f1006766a0b6903ca85` |
| `veragrid_stamp/emt_nonlinear_converters.py` | `3a2ae31888824b84074209f861e16e242ad31e988305e72ee565f7857be10438` |
| STAMP eigenvalue CSV | `ffbff5ac13cef88ca6ec70baa32483fdc66f9c18d93560209c05fbdcc52ce092` |

The exporter sets `R0=R2=0`, `X0=X2=1e6` per generator. This supplies an
effectively open zero- and negative-sequence path for the current three-phase
power-flow initialization while retaining the balanced operating point. It
does not alter the reference STAMP CSV.

To refresh the grids from the sibling checkout, run from the VeraGrid root:

```bash
PYTHONPATH=src:../STAMP_Public python3 benchmarks/stamp_wscc/generate_fixtures.py
```

If the EMT model changes, rerun shooting and replace `emt_periodic_x0.csv`
only after checking its variable count, orbit defect, and modal comparison.

Related formulation context and plots are in
[`doc/md_source/dynamic_benchmarks.md`](../../doc/md_source/dynamic_benchmarks.md#3-stamp-comparison).
