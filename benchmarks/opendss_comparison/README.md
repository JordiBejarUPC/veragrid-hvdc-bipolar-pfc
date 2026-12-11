# OpenDSS comparisons

Run all feeder and feature comparisons from the repository root:

```bash
.venv/bin/python benchmarks/opendss_comparison/benchmark.py
```

The runner uses the local OpenDSS-C executable by default. Supply `--opendss PATH`
to select another executable. Feeder results are in `results.csv`; harmonic and
protection results are in `feature_results.csv`. Paths in both files are relative
to this directory. Each case directory contains its inputs, report, CSV tables,
plots and `run.py` for running that case individually.

The feature suite currently compares three-phase third, fifth and seventh
harmonics; two overcurrent relays' coordination and switching; and a two-shot
recloser sequence. The reports describe the reference setup and limitations.
These are small, controlled benchmark cases and do not establish coverage of all
OpenDSS protection or harmonic models. `compared` means values were produced,
not that the results passed a tolerance. OpenDSS and VeraGrid event times are
reported without rounding away the OpenDSS duty-step interval.
