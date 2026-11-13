# Native ElmLod RMS validation fixtures

These unchanged PowerFactory exports and reference CSV traces were transferred
from the `codex/dgs-elmlod-validation` worktree. `manifest.json` records the
source settings, native command return codes, and DGS hashes for each case.

The cases cover static impedance, constant current/power, mixed ZIP and
static/dynamic shares, independent P/Q laws, lead-lag and frequency terms,
regulated loads, low-voltage adjustment, and absent type data.

Regression tests remain in `src/tests/FileFormats/PowerFactory/test_dgs_load_rms.py`.
The local numerical comparison tool is `../../compare_elmlod.py`. Successful
native command return codes alone do not establish trajectory parity: comparisons
must first establish that the recorded native disturbance changed the voltage.
