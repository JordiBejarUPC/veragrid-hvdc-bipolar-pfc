# Isolated native MMC validation case

Native PowerFactory project: `VeraGrid MMC isolated 20261110`.
The untouched DGS export and its provenance are recorded in `manifest.json`.
The project was copied from the offshore example, with wind machines and their
controllers disabled and a passive 100 MW / 10 MVAr offshore load added.
Both native MMC converter controllers remain present. Native balanced RMS
initialization returned zero; see `isolated_mmc_provenance.json`.

## VeraGrid startup checkpoint

`veragrid_initialization_audit.json` records the balanced RMS import and startup
with explicit initialization. Both converters are active, import gaps are empty,
the load flow converges, and the initial values and Jacobian are finite.
Algebraic projection now converges (maximum residual 9.783e-7), after correcting
the ownership of graphical `inc(iqref)=iq_ref`: the private helper must initialize
the actual PID output rather than remain a disconnected held parameter.

This is **not a validated steady initialization**. The largest state derivative
is still 5.620; DC bus capacitor and MMC energy derivatives remain nonzero.
The previous projection failed and had maximum state derivative 1097.344.

One identified remaining discrepancy is that the static VSC loss polynomial
uses constant alpha1, while the native MMC RMS no-load loss is proportional to
Ucap squared. At 0.974 pu, alpha1=0.03 changes by about 0.00154 system pu
(0.154 MW on this 100 MVA base). This requires a consistent static/RMS loss
contract; do not suppress the derivative or replace the native voltage-dependent
loss with a constant merely to obtain a flat trace.

A new native load-flow-versus-RMS reference probe is saved as
`../../pf_mmc_pc_reference.py`. It specifies the existing `PC` account and
`/engine`. The latest submission was blocked before uploading by DNS failure
resolving `DESKTOP-5D08EBM.local`; it produced no native reference result.
No long MMC event simulation has been accepted at this checkpoint.

## Regression evidence

After the graphical initialization and meter-binding corrections:

- Parser contracts, native initialization, native regressions, phase controls,
  current-meter units, bipolar power balance, and terminal-power assembly:
  **492 passed, 3 skipped** (`veragrid_regressions.txt`).
- Existing complete two-level VSC five-second baseline plus Q-reference pulse
  and recovery regression: **1 passed** (`two_level_event_regression.txt`).
- `git diff --check`: passed.

Commands (from the isolated worktree, with `PYTHONPATH=src` and the existing
VeraGrid virtual environment):

```sh
python -m pytest -q -o cache_dir=/tmp/veragrid-pytest src/tests/FileFormats/PowerFactory/test_dgs_dynamic_parser_contract.py src/tests/FileFormats/PowerFactory/test_dgs_initialization_contract_fixes.py src/tests/FileFormats/PowerFactory/test_dgs_native_regressions.py src/tests/FileFormats/PowerFactory/test_dgs_vsc_phase_controls.py src/tests/FileFormats/PowerFactory/test_dgs_current_meter_units.py src/tests/RMS/test_dgs_bipolar_vsc_power_balance.py src/tests/RMS/test_rms_terminal_power_assembly.py
python -m pytest -q -o cache_dir=/tmp/veragrid-pytest src/tests/RMS/test_dgs_vsc_event_response.py
```

Use `VERAGRID_JIT_CACHE_DIR` and `NUMBA_CACHE_DIR` pointing to writable temporary
folders when the checkout is read-only. The tests establish the covered import
and two-level event behavior; they do not establish MMC trajectory parity.
