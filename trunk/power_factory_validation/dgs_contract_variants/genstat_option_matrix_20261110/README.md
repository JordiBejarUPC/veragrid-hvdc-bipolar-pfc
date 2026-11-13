# ElmGenstat and exported PPC option coverage — 10 November 2026

## Updated static comparison

The static line and balanced transformer-clock corrections are now implemented.
See [the corrected matrix](../genstat_static_matrix_20261110/README.md), including
its explicit nominal-temperature benchmark contract. This directory preserves
the earlier 35 C reference and incomplete-line export evidence.

## Scope and reproducible evidence

Worktree: `/home/pablo/.codex/worktrees/genstat-option-coverage/VeraGrid`.
Branch: `codex/genstat-option-coverage`; base: `afea15ddab`.
Native job: `426361687a914ac984a83249d95cf275`, PowerFactory 24.0.2.0.

The batch copied the fixture project before modifying its generator/controller
parameters, and restored the previously active project and study case afterward.
Exact native DGS files, SHA-256 values, settings, event metadata and raw native
traces are in `native/`. The export collector is
`../pf_export_genstat_option_matrix.py`. The source project and original
repository's uncommitted edits were not modified.

Thirteen native exports cover the four actual selector branches of this PPC:

| MODO_Q | Exported selector input | Branch | Reference changed at 0.1 s |
|---:|---|---|---|
| 0 | QTOT_INV1 | Q–V | Vbase_VDPID, +0.002 pu |
| 1 | QTOT_INV2 | Voltage | SP_VPID, +0.002 pu |
| 2 | QTOT_INV3 | Power factor | SP_FPPID, -0.02 |
| 3 | QTOT_INV4 | Reactive power | SP_QPID, +0.03 pu |

For each mode, the batch exports `(iSimModel,iDelay) = (0,0), (1,0), (1,1)`
with `Tdelay=0.02 s` and `MODO_VQ=1`. The thirteenth case selects `MODO_VQ=0`
in Q–V mode with `(iSimModel,iDelay)=(1,0)`.

Every case has a no-event baseline and a disturbed run. All use a fixed 1 ms
RMS step, 0–1 s, and reference events rather than faults. VeraGrid uses
Backward Euler, Newton tolerance 1e-8 and maximum 100 corrections. The runtime
code verifies each DGS hash before importing. No fault shunts, manual meter
corrections or switch-flow initialization interventions are needed here.

The absolute final event value is the native initialized reference plus its
listed increment, and the identical absolute value is used in VeraGrid. Since
initial operating points differ slightly, the input increments are not always
identical. Both the raw results and a separately labelled normalization
diagnostic are retained. No normalization is applied to the simulated models.

## Results

- **13/13 native exports** succeed; all **26 native baseline/disturbance runs**
  return zero for load flow, initialization and simulation.
- All **26 corrected VeraGrid baseline/disturbance runs** initialize, converge,
  remain finite and reach 1 s.
- Exported option values are checked against the requested native settings.
- All 13 exports have identical block-definition equation signatures. PPC mode
  selection is imported generically from the DGS selector and parameter values;
  there is no model-name-specific production implementation.
- `veragrid/` retains the pre-fix traces. `veragrid_fixed/` contains the final
  traces; `coverage.json` and `RESULTS.md` report the final comparison.


For explicit current source, delay off, final Q differences are:

| Mode | Raw final Q difference (Mvar) | Final Q-response error after input-increment normalization (Mvar) |
|---|---:|---:|
| Q–V | 0.011241 | 0.0000206 |
| Voltage | 0.002910 | 0.0000995 |
| Power factor | 0.015252 | 0.002592 |
| Reactive power | 0.013174 | 0.00000771 |

The normalization helps separate input-size effects from response shape; power
factor control is nonlinear, so scaling its input increment does not guarantee
an exact response collapse. These results are not a declaration of full
waveform parity. The static operating-point discrepancy has now been traced primarily to the
line representation; see [static_diagnosis/README.md](static_diagnosis/README.md).
Its production repair remains open, and the
batch uses one network, one operating point and small reference steps. It does
not establish large-disturbance, clipping or protection equivalence for every mode.

## Parser gap found and corrected

The electrical equipment uses external `cosref/sinref` from a connected phase
measurement. Native PowerFactory's P/Q trajectories are exactly unchanged by
turning the **internal** reference delay on in this configuration, in all four
PPC modes. Before this change, VeraGrid also lagged externally supplied
references, creating two extra differential states and a maximum paired Q
change of approximately 0.000161 Mvar in this batch.

`build_dgs_elmgenstat_block()` now adds the lag only when an internal reference
is used. External references feed the current transformation directly. Internal
reference lag remains supported and covered by the pre-existing analytic test.
The corrected native and VeraGrid delay-on/off P/Q pairs are independently
bit-for-bit equal within each tool. `delay_pair_checks.json` retains all four
before/after pair comparisons. This addresses this specific option interaction;
it does not establish every possible reference-input contract.

## Coverage matrix: what the evidence does and does not establish

| Option / model family | Evidence available | Remaining work |
|---|---|---|
| This PPC: Q–V / voltage / PF / Q selection | Native reference-step comparisons in all four modes | Other operating points, larger steps and saturation/recovery |
| This PPC: MODO_VQ 0/1 | Both variants exported and compared in Q–V mode | Larger voltage excursions to excite their difference |
| ElmGenstat automatic vs explicit current source with external references | Native comparisons in all four PPC modes | Other input-presence combinations and absent references |
| Internal reference delay while external references are connected | Native paired trajectories; bypass fixed and regression-tested | Other external-reference contracts |
| Internal reference delay without external references | Existing analytic derivative test | New native phase disturbance with internal reference |
| Voltage-source electrical model, uk/Pcu | Existing standalone native exports and startup tests | Controlled voltage-input native trajectories |
| Constant-impedance / constant-power electrical models | Existing native source-law exports and startup tests | New native voltage-disturbance comparisons |
| umin, reconnection voltage and delay | Existing parser/RMS protection tests | Native threshold-crossing and reconnection trajectories |
| Parallel-unit scaling | Existing native aggregate and startup tests | Disturbance comparisons across parallel counts |
| Reference-machine ip_ctrl=1 | Explicitly unsupported in standalone fallback | Native benchmark and implementation |
| Unbalanced / phase-specific behavior | Not exercised by this balanced RMS matrix | Separate phase-domain scope and benchmarks |
| PowerFactory integration-method hint | Not a promise of identical native integrators | Numerical-method comparison if required |

The modes in the first rows belong to this exported PPC, not intrinsically to
ElmGenstat. Other custom DSL controllers can define entirely different options.
This is coverage of an explicit known matrix, not an exhaustive inventory of
every PowerFactory version, library controller or valid input combination.

## Regression evidence

Focused option/provenance and electrical source-law regressions:

```text
PYTHONPATH=src python -m pytest -q \
  src/tests/FileFormats/PowerFactory/test_dgs_genstat_option_matrix.py \
  src/tests/FileFormats/PowerFactory/test_dgs_native_regressions.py
50 passed in 9.89 s
```

Full established gate after the fix:

```text
PYTHONPATH=src python -m pytest -q src/tests/FileFormats/PowerFactory \
  src/tests/RMS/test_dgs_native_initialization.py src/tests/RMS/test_dgs_v2_runtime.py
501 passed, 4 skipped in 82.66 s
```

`git diff --check` passes. The focused tests verify option values in each exact
export, executable controller assembly, identical source equations across modes,
and direct external-reference current transformation with internal lag enabled
and disabled. The existing internal-lag analytic test remains passing.

## Reproduce the local comparisons

Use the project's Python environment, `PYTHONPATH=src`, and a writable
`NUMBA_CACHE_DIR` as needed:

```sh
python trunk/power_factory_validation/dgs_contract_variants/compare_genstat_trajectories.py \
  --native trunk/power_factory_validation/dgs_contract_variants/genstat_option_matrix_20261110/native \
  --output trunk/power_factory_validation/dgs_contract_variants/genstat_option_matrix_20261110/veragrid_fixed \
  --step .001
python trunk/power_factory_validation/dgs_contract_variants/summarize_genstat_option_matrix.py \
  trunk/power_factory_validation/dgs_contract_variants/genstat_option_matrix_20261110
```

`--case` accepts any exact native manifest label to run one case in a separate
output directory. Running a single case overwrites that output directory's
comparison manifest; use a fresh directory to retain the complete matrix.
