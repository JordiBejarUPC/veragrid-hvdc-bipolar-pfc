# Native ElmVscmono RMS option matrix

PowerFactory 2024 generated these DGS 7 exports and RMS CSV traces on 20
November 2026. VM100 job `a5ca8b0968f74626a8de5a5afcff0f83` ran
`export_native_modes.py` on a copy of `VeraGrid DGS Fixtures bess 20261109`.
The original project was not edited. `manifest.json` records each selector,
native return code, sample count, SHA-256, and the separate AC/DC source
impedances. The DGS files are unedited PowerFactory exports.

The matrix crosses `iVIsource=1` (independent AC/DC sources) and `0` (coupled
converter) with one change at a time to `i_ctrl`, `i_mod`, `iVacMax`, or
`vsctype`. It contains 14 DGS files. Thirteen have a 202-sample RMS CSV with
an `ElmBattery.uset=1.02` step at 0.1 s and simulation to 0.2 s. All cases
converged in native load flow and initialization. The coupled converter with
`i_ctrl=1` returned code 1 from native `ComSim`, so it has no valid trace.

The export script restores `i_acdc=0` for every case. PowerFactory changed
that field as a side effect while setting other options in an earlier run;
those confounded files were discarded. Comparing DGS tables by object path
confirms that each independent variant changes exactly its named field, and
each coupled variant changes only that field relative to `coupled.dgs`.
With this wiring, `i_ctrl=1` and `i_mod=1/2` leave the independent-source
trace unchanged; the modulation limit changes it. These observations apply
to this exported controller and event, not to every possible input family.

The baseline independent source has `Rac=0.00001 Ω`, `Lac=0.0001 mH`,
`Rdc=0.004 Ω`, and `Ldc=40 mH`. These are distinct from the coupled converter's
series reactor. The AC side receives `id_ref`, `iq_ref`, `cosref`, and `sinref`;
the DC voltage and current command inputs are unwired. Its native DC terminal
voltage and battery current response show the effect of the 40 mH source
inductance. The imported independent-source equipment block models this
specific balanced RMS current-source AC and R/L voltage-source DC contract.
The same source model is selected for the independent-mode `i_ctrl`, `i_mod`,
and `vsctype` variants. Their native traces and the independent-source
reference support treating those converter settings as inactive for this
wired input family.
Other AC/DC source input families still require native wiring fixtures.

`probe_native_sync_init.py` produced `sync_initialization.json` through VM100
job `6e58d74fdca54680b1ad6a7ca5bf6a5e`. After native RMS initialization,
the synchronization controller reports `w2=xw=9.5690013644` and
`Dw3=8.5690013644`. These are the solved values, not the literal `inc(w2)`
guess of `2π·50` in the DSL text. VeraGrid currently starts that wired output
at `2π·50` while its internal `1/2Hs__xw` state starts at zero. This evidence
rules out simply copying the literal `inc(w2)` guess into the internal state.

Run `compare_independent_source.py` with `PYTHONPATH=src` and the repository
Python environment. It replaces the imported full plant controller with the
same independent-source equipment block, holds the AC commands at their
load-flow seeds, and executes the battery step. The isolated equipment run
initialized and converged for 201 samples. At 0.2 s its DC voltage differs
from PowerFactory by `4.45e-7` p.u. and battery current by `8.19e-5` kA.
Both start at zero battery current before the step. The script asserts these
endpoint and initial conditions and writes
`base_independent_veragrid_equipment.csv`.
Run `plot_independent_comparison.py` to rebuild
`independent_source_comparison.png` from the two CSV files.

The full imported BESS controller still fails VeraGrid RMS initialization,
including for the pre-existing coupled mode. The equipment comparison is
therefore a component validation, not a full-controller trajectory parity
claim. Native traces include time-step-dependent RMS ripple around the event;
the endpoint check does not fit that ripple. The active modulation limit and
coupled MMC topologies are not yet ported for `ElmVscmono`; the importer keeps
those combinations inactive rather than applying the unrestricted two-level
equations. Coupled `i_mod=2` and coupled `i_ctrl=1` remain unsupported.
