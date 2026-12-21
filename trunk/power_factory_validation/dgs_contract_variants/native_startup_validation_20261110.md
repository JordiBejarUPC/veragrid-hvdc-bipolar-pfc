# Native DGS startup validation — 10 November 2026

Worktree: `/home/pablo/.codex/worktrees/dgs-native-validation/VeraGrid`  
Branch: `codex/dgs-native-validation`, based on `c2b722ef40`.

These are uncommitted implementation and validation changes in the separate
worktree. The main checkout was not modified by this work.

## Results

The final corpus contains 15 unchanged native PowerFactory 24.0.2.0 / ASCII
DGS 7.0 exports, including intermediate exports retained as negative evidence.
The staged machine-readable results are in `native_startup_audit_20261110.json`.
A complete result requires full active model coverage, finite initialization,
algebraic and state residuals at most 1e-6, and a converged finite 1 ms RMS step.

| Corpus / cases | Count | Result | Explanation |
|---|---:|---|---|
| `native_source_laws_pf2024`: automatic, current, voltage, impedance, constant power | 5 | Complete | New operating point, finite source impedance/losses and voltage-protection settings |
| `native_additional_pf2024`: Mag-A AVR, SCPT AVR, load-flow-only nine-bus case | 3 | Complete | All three machines retain native dynamics; AVR and initialization gaps fixed |
| `native_genstat_graph_pf2024`: reactive and voltage/reactive plant controllers | 2 | Complete | Full nested controllers and two stateful PLLs; 25 runtime states per case |
| `native_additional_pf2024`: original two Genstat exports | 2 | Initializes with gaps | Export omitted native P/Q meters and PLL rows; source-law fallback is explicitly reported |
| `native_genstat_complete_pf2024`: intermediate two Genstat exports | 2 | Fails startup | Meters are present, but missing graphical division/switch objects leave blank cable endpoints |
| `native_additional_pf2024`: empty excitation-comparison case | 1 | Invalid native source | PowerFactory itself reports no active grid; excluded from parser-failure conclusions |

Thus 10 cases pass complete startup validation. Four intentionally retained
incomplete exports and one invalid native case are not counted as successes.
The manifest hashes and pointer closure are checked separately: pointer closure
alone cannot detect an export that has already replaced a missing endpoint with
an empty pointer.

### Residual evidence

- Five source-law cases: zero state residual; algebraic residual about 1.67e-11.
- Nine-bus Mag-A: maximum state residual `4.04e-13`.
- Nine-bus SCPT: maximum state residual `7.11e-14`.
- Nine-bus load-flow-only: maximum state residual `2.65e-15`.
- Complete Genstat reactive controller: maximum state residual `1.36e-8`.
- Complete Genstat voltage/reactive controller: maximum state residual `4.76e-8`.

The initial validation had identified only the five source-law cases as complete.
The fixes below bring the three nine-bus cases and the two complete Genstat
re-exports through the same strict checks.

## Implementation changes

### Native equipment and machine initialization

- `dynamic_models/dynamic_model_import.py` constructs genuinely standalone
  `ElmSym` machines with their exact source/type parameters and initialized,
  held mechanical-power/excitation inputs. A source referenced by a failed
  composite retains that failure; it is not silently converted to an
  uncontrolled machine.
- `dynamic_models/dgs_native_model_workflow.py` holds the initialized excitation
  for an explicitly empty AVR slot with the exact `ve` cable.
- `dgs_to_blocks.py` resolves graphical parent initialization through event
  parameters as well as explicit initialization equations. Identity/bias macros
  inherit the exact enclosing output initializer. The SCPT child macro can
  capture `Ki1` from its enclosing occurrence's namespace. The isolated macro
  without that context remains unsupported rather than receiving a guessed value.

### Composite graphs and DSL

- `dgs_to_blocks.py` builds nested structural composite occurrences recursively,
  retains their exact boundary cables, rejects cycles, and preserves auxiliary
  algebraic equations written on graphical parents. The `Aux` equation in the
  native PQ controller was previously discarded.
- Explicitly empty optional slots retain their declared initialized values.
  Disabled DSL instances do not become executable children.
- Repeated `lapprox` knots now follow measured native endpoint/jump behavior.
  Interpolation is exact between the exported knots; it differs from the native
  denominator regularization by less than 3e-7 in the recorded probe.
- Interpreted DSL division replaces an exactly zero denominator with 1e-6,
  following PowerFactory 2024 User Manual §29.4.8. This is not a claim to emulate
  arbitrary compiled C/C++ model behavior.
- Native `BlkSwt` with three ordinary pins uses pin 0 as control, pin 1 when
  true, and pin 2 when false. The separate control/limit-pin representation
  remains supported. PowerFactory's initialized `SP_QFPPID`, `FP_CONV`, `yi`,
  `o2` and `E_QFP` were queried to verify the selected signal.

### Physical measurement binding

- `dyn_dgs_parser.py` calls the final physical measurement binding pass after
  standard equipment shells are prepared.
- `dgs_rms_measurement_binding.py` visits nested composite slots, resolves their
  exact physical FIDs, and binds a shared PLL once across its multiple slots.
  Equipment-internal commands retain their exact early output UIDs after being
  removed from public input lists. Only connected PLL outputs are exposed as
  public ports; the remaining PLL algebraic variables remain internal.
- Custom reactive aliases ending in `_Q`, including `MX_Q`, map to reactive
  power rather than falling through to active power.
- Native `StaPqmea.i_mode` selects MW/Mvar, connected equipment rating, or the
  user-defined `Snom`. Orientation accounts for injection versus branch signs.
  A parallel Genstat uses its total rating `sgn * ngnum`.
- At an ideal-switch terminal with exactly one other active branch and no
  injections, KCL relays that neighboring branch's terminal power. This avoids
  initializing a plant reference from the zero switch flow left by load-flow
  topology reduction. Ambiguous junctions do not receive this relay.

### Static/RMS consistency

- `dgs_to_veragrid.py` aggregates a composite-controlled parallel Genstat into
  one physical host, preserving its total P/Q and rating. Explicitly exported
  solved P/Q are used when native dispatch differs from raw `pgini/qgini`.
  The source DGS rows are not mutated.
- `ElmVac.itype == 0` imports as an existing RMS voltage-source model, with
  `usetp`, `phisetp`, and optional series `R1/X1` converted from ohms to system
  per unit. A separate internal bus represents voltage behind impedance.
  This uses the existing RMS source implementation and its existing limits.
- Discrete `ElmShnt` banks include an explicit OFF step, preserve the connected
  unit count, initialize coherent B/G values, and respect the native switching
  enable setting. An OFF bank retains the rated increments for later steps.
- `Compilers/circuit_to_data.py` no longer allows an inactive external grid to
  set a slack/PV voltage control. The native inactive fault source had otherwise
  clamped the wrong bus during load flow.

## Native exports and evidence

The current `export_native_complete_genstat.py` explicitly includes native
`StaPqmea`, `ElmPhi__pll`, `BlkDiv`, `BlkSwt`, source impedance and solved Genstat
P/Q. Merely exporting an `ElmComp.pelm` list is insufficient when referenced
classes are missing from the definition.

| Artifact | API job |
|---|---|
| Five source-law files | `34d4e8165a6240b3bbdc9699bc3a9582` |
| Six additional study cases | `c9a7ba19b9b24dd5813025476a567cf1` |
| Intermediate meter-complete Genstat export | `fe2cd1bd64f841a481a9f6a818493f84` |
| Full graphical Genstat export | `a83f199c04cc4731ab787419874a53be` |
| Native switch/controller probe | `df5fcb417eb5434c875d244348308f87` |
| Native power-meter settings probe | `858320a8471342bc892da1ce1e42cec4` |
| Native repeated-knot lookup probe | `e265758889f64095b059aafbe5b4a6b8` |

`native_measurement_evidence_20261110/` contains the three numerical probe
results and their reproducible PowerFactory scripts. The export manifests retain
native load-flow/initialization codes, warnings and SHA-256 hashes. Raw DGS bytes
were not edited to make tests pass.

## Reproduction and limits

From this worktree, with the existing project Python environment:

```bash
NUMBA_CACHE_DIR=/tmp/veragrid-dgs-worktree-numba PYTHONPATH=src \
  /home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python \
  trunk/power_factory_validation/dgs_contract_variants/audit_dgs_runtime.py \
  src/tests/data/grids/DGS/native_source_laws_pf2024 \
  src/tests/data/grids/DGS/native_additional_pf2024 \
  src/tests/data/grids/DGS/native_genstat_complete_pf2024 \
  src/tests/data/grids/DGS/native_genstat_graph_pf2024 \
  --step --output /tmp/native-startup-audit.json
```

Each audit worker has a 180-second bound. The result identifies the fixture
corpus, distinguishes missing coverage from numerical failure, and counts the
finalized device runtime states, including the physically bound PLLs.

Regression command:

```bash
NUMBA_CACHE_DIR=/tmp/veragrid-dgs-worktree-numba PYTHONPATH=src \
  /home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python -m pytest -q \
  src/tests/FileFormats/PowerFactory \
  src/tests/RMS/test_dgs_native_initialization.py \
  src/tests/RMS/test_dgs_v2_runtime.py
```

Final result: **468 passed, 4 skipped** in 107.15 seconds. `git diff --check`
is clean. The existing HVDC V2 first-step gate is included. Tests cover native fixture integrity,
source laws, machines/AVRs, nested controllers and PLLs, power-meter units and
orientation, source impedance, OFF/connected shunt steps, inactive external
sources, graphical switches, repeated lookup knots and zero-denominator DSL.

These results establish DGS import and RMS startup consistency at the imported
operating points. They do not establish PowerFactory disturbance-trajectory
equivalence, every manufacturer model, or every possible toggle combination.
