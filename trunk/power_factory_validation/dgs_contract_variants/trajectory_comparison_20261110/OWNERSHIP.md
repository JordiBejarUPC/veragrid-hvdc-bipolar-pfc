# Cross-model signal ownership audit — 10 November 2026

## Scope and method

59 native DGS fixtures were imported: native export directories (including
protection benchmark files) and HVDC V1/V2/V3. The audit replayed the former
`_promote_meter_dependent_startup_inputs()` helper from base HEAD on the current
import graph and recorded ownership conflicts immediately before the current
final cleanup. It then inspected each finalized device model.

This is a structural exposure audit. It does not replay an entire historical
revision, establish that every conflict came from that helper alone, or prove
that an affected model's trajectory was wrong in every operating condition.

## Confirmed exposure

| Fixture family | Signals with both held and solved ownership before cleanup |
|---|---|
| Genstat reactive and voltage/reactive controllers (intermediate and complete exports) | `PTOT_INV`, `QTOT_INV`, `VRT_FLAG_1`, `diq` |
| Coupled BESS converter | `Dw3`, `grid_alive`, and `yo` signals on affected blocks |
| HVDC VSC V3 | `u1r_poc2`, `u1i_poc2` |

Six fixture files showed conflicts: four Genstat export versions, one BESS
variant and one HVDC V3 fixture. No other checked fixture showed the conflict
at that inspection point. There were no import exceptions. Existing import gaps
and empty/inactive models are retained in the JSON and cannot establish model
coverage merely by lacking ownership conflicts.

After the current canonical ownership cleanup, **no held-versus-solved conflict
was found in any assembled device model across the 59 imports**, even with the
former promotion helper replayed. The checked AVR variants showed no conflict
of this particular kind; this is not a blanket statement about AVR dynamics.

`ownership_legacy_promoter.json` contains the file list, held declarations,
defining equations, import-gap diagnostics and post-cleanup checks. The original
trace can contain repeated pre-cleanup observations while iterating multiple
models; file/signal findings here use unique identities rather than treating
repeated observations as additional defects. The current audit script records
each finalized model once.

## Protection and limits

The correction operates on signal ownership, not equipment names. Initializers
are retained for startup, while a defining equation or state owns the runtime
signal. Explicit regressions cover the coupled BESS and HVDC V3 fixtures as
well as Genstat P/Q commands, ride-through flags and reference events.

The existing full regression gate passed 471 tests with 4 skipped before the
two additional cross-model regression cases. Their focused result is recorded
in the task's final response. This audit covers DGS imports; other import paths
have not been audited for analogous bugs. Disturbance testing is still needed
for BESS/HVDC V3. The Genstat voltage-dip trajectory has a separate remaining
response discrepancy documented in README.md.

## Reproduction

```bash
NUMBA_CACHE_DIR=/tmp/veragrid-dgs-worktree-numba PYTHONPATH=src \
  /home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python \
  trunk/power_factory_validation/dgs_contract_variants/audit_signal_ownership.py \
  --legacy-promoter \
  --output /tmp/native-signal-ownership.json
```

Omit `--legacy-promoter` to inspect the current promoter before/after cleanup.
