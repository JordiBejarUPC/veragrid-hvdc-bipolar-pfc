# Handoff: versioned auxiliary-file import and native RMS dynamic models

**Snapshot: 21 October 2026. Read this document before changing anything.**

The working repository is `/home/santi/Git/eRoots/VeraGrid`. The long-running
objective is to implement and connect the documented dynamic-model inventory,
not merely parse its records or generate template-shaped placeholders. The user
wants the work carried forward continuously, with research, implementation,
conversion, evidence and documentation, toward all **445 inventory identifiers**.

At this checkpoint the live coverage generator reports:

- **118/445 reviewed source bindings**, with documented restrictions.
- **327 inventory identifiers pending**.
- **155 native catalogue entries**. This is a different count, with different
  membership. A catalogue entry is not evidence of reviewed import support.
- AC7C is implemented, wired, tested, documented and staged.
- The next investigation is **AC6C and AC6C2**. Their physical diagrams have been
  inspected and preserved, but no new implementation or binding was written for
  them at this checkpoint. The existing AC6C generated file remains unreviewed.

The ledger is [MODEL_COVERAGE.csv](MODEL_COVERAGE.csv). Its generator reads the
inventory in the IO Markdown document and the actual live binding/schema code.
Recompute rather than trusting an older chat's final message:

```bash
.venv/bin/python trunk/dynamics/model_research/update_coverage.py --check
```

## 1. The user's instructions and how this work got here

The relevant user inputs, in order and without requiring the old conversation:

1. Read the supplied PSS/E manuals to understand auxiliary formats. The initial
   mention of `.com` was corrected to **`.con`**. The original requested files
   were `.mon`, `.con`, `.sub`, `.dyr`.
2. Put parsers in `src/VeraGridEngine/IO/raw`, initially as separate Python
   modules, and inspect the existing RAW approach rather than replacing it.
3. Support PSS/E **33, 34 and 35** explicitly and make version-specific changes
   tractable for maintenance over decades. Versioned objects under
   `IO/raw/versioned` were explicitly requested.
4. Study ANDES at `/home/santi/Descargas/andes-master` as an architectural/reference
   comparison. This does not authorize copying model implementation code.
5. Add other useful auxiliary formats in the same style. SEQ, ROP, GCP and LOC
   are now part of the existing parsing/conversion work.
6. Own the parsed documents in `PsseCircuit` the same way as other circuit
   objects. Then convert applicable information into native `MultiCircuit`
   equipment, contingencies and dynamic models.
7. **Never add PSS/E-specific attributes to native devices or MultiCircuit.**
   The user explicitly rejected `self.psse_import_report` on MultiCircuit.
   Source documents and import outcomes belong on **PsseCircuit**, currently
   `PsseCircuit.conversion_report`, not on generators/buses/native templates.
8. Explain SUB/MON/CON together: SUB selects the study domain, CON defines or
   generates scenarios, and MON defines what the study checks. The converter
   must not equate an outage list with complete study execution.
9. Maintain an IO Markdown explanation of file purposes and parsing/conversion
   state, including the inventory of native library model identifiers.
10. Analyze whether the dynamic models can be implemented as native RMS templates,
    then implement them. The user wants the complete inventory, not a tiny
    demonstration subset.
11. New native model docstrings must explain physical behavior well, **without
    PSS/E/vendor/ANDES attribution**. Physical equations, units, ports, limits,
    initialization and structural cases belong there. Source mapping and research
    attribution belong in IO/research documentation. Do not promise a legal
    certification: the actual method is independent equation-based implementation
    from documented physical descriptions, without copying executable model code.
12. Where supplied sheets give insufficient equations, research the internet,
    vendor documentation and scientific papers. Download references into this
    research folder and document their use, limitations, URLs and exact hashes.
13. Add new task files to Git. **No request to commit was given to this agent.**
14. **Do not run the whole test suite after every model.** Work in useful batches;
    run focused new/affected-family checks and selected persistence/runtime/editor
    checks when justified. Do not rerun passed suites without a new reason.
15. The user repeatedly said to keep going, including asking why work stopped.
    Do not treat a completed small batch as permission to stop the overall task
    or repeatedly ask whether to continue.
16. The latest instruction is to save a detailed handoff here, including their
    inputs and where everything lives, so another chat can take over.

Research that ends in a real ambiguity must preserve that ambiguity and proceed
with other well-supported models. Do not fabricate equations or silently
substitute a similar model to improve a count.

## 2. Repository, Git and execution checkpoint

At handoff preparation, HEAD was `98540ca6d` (`added more pss/e dynamic models`).
The preceding visible commits were `03cfecb86` and `4859098eb`, also earlier model
batches. Those commits are already in repository history; this agent did not
create them during the current AC7C continuation. Do not amend/rewrite them.

The current staged diff on top of that HEAD contains the AC7C batch. It changes
21 files before the handoff/archive additions: shared circuit and supply code,
AC7B/AC7C builders, modern schema, conversion, GUI metadata, tests, coverage/docs,
and the EMTP AC7C PDF. The working-tree diff was empty immediately before writing
this handoff. Recheck `git status` because the user can commit between messages.

There are many unrelated untracked files elsewhere in the workspace: local
venvs, generated binaries, grids, reports and experiments. **Never `git add .`**,
reset the workspace, clean untracked files, or overwrite other work. Stage exact
new/changed task paths. Preserve the existing index.

Root `AGENTS.md` contains the commit policy. If a later user actually requests a
commit, every commit needs a concise subject and a non-empty body with blank-
separated `Why:`, `Scope:` or `What:`, `Validation:`, `Tests:`, `Risks:` paragraphs.
Do not invent evidence. This policy also applies when amending/cherry-picking.

Use `.venv/bin/python` for project commands. Existing dependencies are available;
adding dependencies is forbidden without explicit human validation. Current
native RMS checks run under that environment. `pdftotext`, `pdfinfo`,
`pdftoppm` and Inkscape are available for reference inspection.

Current coding rules are the eRoots rules plus Ponytail full: typed arguments,
returns and variables; RST docstrings; light slotted classes; complete local
import paths; explicit enum choices and explicit `else` branches; no globals or
modified environment variables, nested functions, dataclasses, Pydantic,
`getattr`/`setattr`/`hasattr`, lambdas, monkeypatching, argument `**` unpacking or
new dependencies. Reuse physical helpers and finish callers/exports/tests.
Current session instructions prohibit proactive sub-agents unless the user or
applicable instructions explicitly request delegation. No agents are running.

## 3. Durable map: read these in this order

All paths below are relative to the repository unless explicitly absolute.

| Path | Role |
| --- | --- |
| `src/VeraGridEngine/IO/raw/PSSE_FILE_FORMATS.md` | Main explanation of formats, conversion boundaries, reviewed bindings and the 445-name inventory. |
| `src/VeraGridEngine/IO/raw/versioned/auxiliary_formats.rst` | Release-specific auxiliary grammar/evidence notes. |
| `trunk/dynamics/model_research/README.md` | Research index and current counts. |
| `trunk/dynamics/model_research/MODEL_COVERAGE.csv` | Every inventory name, native availability, live binding and per-release layout. |
| `trunk/dynamics/model_research/update_coverage.py` | Reproducible ledger generator/checker. |
| `trunk/dynamics/model_research/SOURCES.md` | Archive manifest: URLs, timestamps, byte counts, SHA-256 and failed attempts. |
| `trunk/dynamics/model_research/sources/` | Original downloaded reference bytes. |
| `trunk/dynamics/model_research/PROGRESS.md` | Chronological implementation/test evidence. Older pending notes are historical; later entries supersede them. |
| `trunk/dynamics/model_research/PRIORITIES.md` | Impact-based priorities, especially missing renewable/network integration. |
| `trunk/dynamics/model_research/EXCITERS.md` | Earlier exciter families, evidence gaps and links to detailed family notes. |
| `trunk/dynamics/model_research/RENEWABLES.md` | Pending REGC/REEC/REPC network-host and control distinctions. |
| `trunk/dynamics/model_research/GOVERNORS.md` | Thermal governor and load-control research. |
| `trunk/dynamics/model_research/STABILIZERS.md` | Stabilizer equations, signal selection and release decisions. |
| `trunk/dynamics/model_research/LEGACY_WRAPPERS.md` | Exact legacy user-header contracts and cross-compound boundaries. |

Detailed recent family notes are `DELAYED_ENGINE_GOVERNORS.md`,
`FILTERED_COMPOUND_PI_EXCITATION.md`, `PID_BRUSHLESS_EXCITATION.md`,
`PARALLEL_CHANNEL_EXCITATION.md`, `RATIONAL_FILTER_CONTROLS.md`,
`COMPOUND_PID_EXCITATION.md`, `COMPOUND_COMMUTATOR_EXCITATION.md`,
`CURRENT_LIMITED_FIELD_EXCITATION.md`, `CASCADED_BRUSHLESS_EXCITATION.md`.
Older governor notes also include `GGOV1.md`, `DEADBAND_GOVERNORS.md` and
`HYDRAULIC_GOVERNORS.md`.

## 4. Supplied manuals and research method

Main local references:

- `trunk/File_formats_docs/PSSE docs/DOCS 33/MODELS.pdf` (33.10).
- `trunk/File_formats_docs/PSSE docs/DOCS 35/ModelLibrary.pdf` (35.2).
- `trunk/File_formats_docs/PSSE docs/DOCS 35/PAGV2.pdf` (mathematical block descriptions).
- Other supplied format/user/release manuals in the same tree; inspect them for
  exact grammar rather than inferring release support from a model name.
- `/home/santi/Descargas/andes-master` for architectural/reference comparison.

Convenient text caches currently exist as `/tmp/veragrid-models33.txt`,
`/tmp/veragrid-models35.txt`, `/tmp/veragrid-pag35.txt`. They are disposable and
must not be required to resume. Recreate with `pdftotext -layout` if missing.
Use form-feed page splits or `pdfinfo` to map printed page numbers to actual PDF
pages; printed page 160 is not necessarily PDF page 160. Rendering the wrong page
has happened during research, so verify the heading before deriving equations.

Follow primary sources for technical equations: the supplied manuals, official
vendor/standard-tool diagrams, WECC/EPRI/NERC documents and original papers. Web
search hits on aggregators are discovery aids, not sufficient primary evidence.
ANDES and generated code are not a substitute for the actual equation sheet.
Never infer behavior solely from a parameter list or a near-matching model name.

The archive contains original HTML/PDF/SVG, not rewritten snippets advertised as
originals. Record exact successful payload hashes/byte counts in SOURCES.md;
failed downloads go in failure notes, with no placeholder file or fake hash.
An accessible browser page may still reject direct downloading (for example a
MathWorks 403). Link the reviewed page and record the archive failure explicitly.
HTML and SVG have `-text -diff` rules in `sources/.gitattributes` so staged bytes
retain the manifest hash. Verify the Git index, not just the working file.

Inkscape is installed through Snap and cannot reliably read `/tmp` render inputs.
The working approach was original SVG in the workspace, preview PNG under a
unique `/home/santi/Descargas/codex_*.png`, inspect it, then remove only that owned
preview. Do not remove other Downloads content. All AC6C original SVGs inspected
just before this handoff have now been copied into the archive with hashes.

## 5. Auxiliary parsing and circuit ownership

The eight independent parser entry modules are:

```text
src/VeraGridEngine/IO/raw/sub_parser.py
src/VeraGridEngine/IO/raw/mon_parser.py
src/VeraGridEngine/IO/raw/con_parser.py
src/VeraGridEngine/IO/raw/dyr_parser.py
src/VeraGridEngine/IO/raw/seq_parser.py
src/VeraGridEngine/IO/raw/rop_parser.py
src/VeraGridEngine/IO/raw/gcp_parser.py
src/VeraGridEngine/IO/raw/loc_parser.py
```

Shared typed records/grammar live under `IO/raw/versioned/base`; owning concrete
profiles live under `versioned/v33`, `v34`, `v35`, `v36`. Public common types and
version resolution are in `psse_auxiliary.py`. Source text, source position,
invalid/unsupported records and diagnostics remain inspectable.

`psse_circuit.py` registers `sub_files`, `mon_files`, `con_files`, `dyr_files`,
`seq_files`, `rop_files`, `gcp_files`, `loc_files` as owned collections, while
keeping them out of RAWX network sections. Its relevant entry points are
`add_auxiliary`, `read_auxiliary_file`, `get_auxiliary_documents`. Version checks
use circuit **REV**, not an unrelated inherited RawObject version property.

`auxiliary_to_veragrid.py` resolves source objects against actual native network
identities and applies supported subsystem, sequence, capability, location,
monitor, contingency and OPF data. `raw_to_veragrid.py` invokes this conversion.
`psse_conversion_report.py` defines outcomes stored on PsseCircuit. Unsupported
operations do not silently become valid native equipment.

Important existing format boundaries are documented in PSSE_FILE_FORMATS.md:
SEQ has a 35.0/35.1 versus 35.2 minor-layout split, ROP field order changes across
releases, and LOC coordinate conventions cannot be guessed. Do not flatten these
into a generic field-count parser. RAW/RAWX network export does not serialize
these auxiliary documents; existing omission warnings are intentional.

SUB/MON/CON are a combined study definition. Current conversion creates supported
native contingencies and branch-monitor flags, but not full DFAX construction,
every interface/voltage/rating criterion, or complete source study execution.
The documentation explicitly calls this partial study conversion.

## 6. Version-aware DYR contracts

| File | Responsibility |
| --- | --- |
| `IO/raw/dyr_parser.py` | Public `parse_dyr`/`read_dyr` entry points and selected profile dispatch. |
| `IO/raw/versioned/base/dyr.py` | DyrRecord, DynamicModelSchema, UserDynamicModelSchema, framing and typed ICON/header rules. |
| `IO/raw/versioned/base/dyr_standard_schemas.py` | Explicit named CON order for reviewed common numeric layouts. |
| `IO/raw/versioned/v33/dyr.py` | Reviewed literal legacy user-wrapper allocations and release-owned layouts. |
| `IO/raw/versioned/v34/dyr.py` | Inherit only reviewed unchanged grammar; decline uncertain changed layouts/wrappers. |
| `IO/raw/versioned/v35/dyr.py` | Explicit modern direct-model contracts and changed orders. |
| `IO/raw/versioned/v36/dyr.py` | Provisional inheritance; do not claim vendor executable equivalence. |

Add common schemas only with matching earlier/later evidence. Modern-only models
belong in v35 overrides and must remain unreviewed in 33/34 without evidence.
RawDyrV34 deliberately declines **all inherited user-wrapper contracts**; 35/36
inherit that refusal while reviewing direct built-ins separately. A wrapper and
a built-in are not name aliases: IC/IT, NI/NC/NS/NV, signed/character ICONs and
calling convention matter. BUDCZT has a specific TA/TE order change and 34 is
unverified rather than guessed.

`named_parameter(record, name)` in `dyr_to_veragrid.py` retrieves source values
from the parser-selected schema. **DyrRecord does not have the assumed
`get_parameter` API**. Preserve source names where the sheet is odd and document
the mapping: DC4C's supplied integral label is `KJR`, distinct from potential KI.
ST6C explicitly names the repeated second VMMAX table entry VMMIN, supported by
an independent physical diagram.

The inventory includes headings that need careful interpretation. In particular,
the printed legacy `DEGOVIDU` heading differs from literal `DEGOV1DU`; the latter
has a real 33 wrapper contract, but no fake typo alias was added to inflate the
445 count. PSS1A's sheet describes using **IEEEST** with a parameter mapping,
not necessarily a literal PSS1A DYR record. Do not invent that record identifier.
AC7C's title says AC7CU1 but its direct example says **AC7C**; no user wrapper is
inferred from that title.

## 7. DYR conversion: all the places a model change must reach

`src/VeraGridEngine/IO/raw/dyr_to_veragrid.py` is the current main integration
point. Read existing nearby family branches before editing it.

1. `dynamic_binding`: explicit source identity to native model and role. Adding
   a binding is not just a documentation change: it can activate a full assembly.
   Ensure the InternationalStandardModel enum exists first. A missing enum value
   in this eagerly constructed registry can break unrelated model lookups.
2. `validate_dynamic_parameters`: source-domain, selector and reviewed-variant
   restrictions. Reject unreviewed calibration/modes at the trust boundary.
3. `build_controller`: construct a parameterized native component from named
   source values and actual physical enum selections.
4. `attach_controller`: connect the component to its real machine/other
   controllers, actual sensing, phasors and initialization expressions.
5. The `controller_reference_initial` capture list in `attach_controller` must
   include new controllers that need their own symbolic reference initializer.
   Capture it **before input init equations are removed/replaced**.
6. `convert_dynamics`: roles, machine identity/base, full-assembly validation,
   assignment and reporting. Unsupported controllers cause the **whole affected
   machine assembly** to remain unactivated, with the source retained. Do not
   silently drop a controller and attach an approximate machine anyway.

The circuit-to-native report is PsseCircuit.conversion_report. There must be no
source-report metadata added to MultiCircuit, generators or RMS device classes.

## 8. Native template catalogue and GUI integration

Physical builders live under:

```text
src/VeraGridEngine/Templates/Rms/international_standards/
    excitation_systems/
    governors/
    power_system_stabilizers/
```

Reusable physical kernels and realizations live in `Templates/Rms/`, for example:

- `control_realization.py`: typed symbolic stage construction and exact zero-time
  reductions, bounded states, washout, lead-lag and bounded output tracking.
- `compound_excitation_supply.py`: loaded potential circuit; the caller supplies
  the correct physical current-equivalent load.
- `cascaded_brushless_circuit.py`: physical AC7C power and limiter choices.
- `pid_rotating_exciter.py`: explicit independent/terminal/compound arrangements.
- `self_feedback_exciter.py`, `dc_exciter.py`, `rational_controller.py`: other
  shared physical families, enums and domains.

When adding a genuinely new catalogue entry, update **InternationalStandardModel**
in `src/VeraGridEngine/enumerations.py`, the builder factory in
`Templates/Rms/international_standards/__init__.py`, explicit root exports in
`Templates/Rms/__init__.py`, and GUI description/category metadata in
`src/VeraGrid/Gui/DynamicModelEditor/Editor/DynamicLibrary/dynamic_editor_library.py`.
Some model names also occur in other enums earlier in enumerations.py. Modify
the actual InternationalStandardModel, not the first textual match.

A generated native file or existing enum does not establish physical correctness.
Several recent models replace generated graphs and thus do not increase native
catalogue count. Saved user graphs are not rewritten. Document changed fresh
builder interfaces and test persistence/editor symbol validity.

## 9. Physical and initialization pitfalls already discovered

### Bases, power, torque and signals

- In the reviewed network-facing machine contract, `machine.in_vars[0]` is
  terminal magnitude, `[1]` angle, `[2]` **mechanical torque**, `[3]` field voltage.
- `machine.out_vars[0]` is electrical power on the system base; `[3]` is the
  field-current signal used by these exciters.
- `terminal_phasor_signals(machine, base_ratio)` gives Vr, Vi, Ir, Ii with the
  current on machine base, using rotor-frame current outputs and dividing by
  MBASE/SBASE. Reuse it rather than divide complex power by voltage at collapse.
- Mechanical power is torque times absolute per-unit speed. New delayed-engine
  governors and IVOGO expose power/torque distinctly and convert speed/base once.
  Do not opportunistically change every older governor without its own audit.
- IVOST intentionally uses the reviewed direct electrical-power signal without
  an implicit machine-base multiplier; see RATIONAL_FILTER_CONTROLS.md.
- Freeze actual initial EFD, IFD, sensed/terminal voltage and auxiliary biases.
  A default 1 pu current/field or zero PSS bias does not initialize a real case.
- Sensed/compensated voltage and actual terminal magnitude are different signals.

### Symbolic model semantics

- `sym.safe_divide(a, b, 1.)` uses 1 as a nonzero denominator replacement. It is
  **not** an output fallback of 1.
- `_quadratic_saturation_coefficients` from
  `ieeex1_ieeest_rms_template.py` takes four voltage/factor samples. The similarly
  named machine helper elsewhere has a different contract. Do not mix them.
- Delivered brushless field is not internal rotating VE. Use
  `initial_internal_exciter_voltage` for loaded diode inversion, then balance
  winding resistance, saturation and demagnetization.
- Rounded diode-commutation region boundaries retain small discontinuities.
  Open-region transfer/initialization checks are not proof of exact vendor tie
  behavior at rounded boundaries.
- Moving output clipping, conditional integral stops, external static clipping
  and output-tracking bounded lead-lag are different state realizations.
  A parameter list alone does not establish which one a source model uses.
- Absent takeover inputs should follow their own moving pre-gate output. Do not
  replace them with arbitrary huge constants. Absent signed sums should be zero.
- An actual limiter must be wired at its documented point; it is not safe to
  freeze or ignore it. Initial gate/capability feasibility still matters.
- Constructor-selected exact zero paths require rebuilding when activated later.
  Do not replace a zero time constant with an invented tiny time.

### Bounded lead-lag already reviewed

The mathematical reference is supplied PAGV2 35.2 section 24.8, figures 24.37/
24.38, printed page 536 (PDF page 562 at the earlier inspection). Only the
mathematical diagrams were used, not the subsequent implementation listing.
For positive lead L and lag T:

```text
d = L/T
y = clip(d*u + (1-d)*x, lower, upper)
dx/dt = (y-x)/L
```

Unclipped, this is `(1+s*L)/(1+s*T)`. Its clipped memory is not an unrestricted
lag followed by an output limiter and not a frozen ordinary lag. Zero lead gives
a bounded first-order lag; both zero times give a static limiter; positive lead
with zero lag is improper and rejected. Use ControlRealization.bounded_lead_lag.

### Transport delay already reviewed

Delayed engine governors reuse `delay` from
`VeraGridEngine.Utils.procedural_logic`. Their accepted-boundary history is
zero-order held, not interpolated or approximated by Pade. Seed both output init
and mode/history prehistory from the actual equilibrium torque. Delay resolution
depends on accepted solver step size. Zero native delay is algebraic; reviewed
source variants may require positive TD. See DELAYED_ENGINE_GOVERNORS.md.

## 10. Recent implemented families: what their distinguishing equations are

This is an orientation table, not a replacement for family notes or the ledger.

| Family | Critical distinction |
| --- | --- |
| DEGOV / DEGOV1 / DEGOV1D / literal 33 DEGOV1DU wrapper | Two-state electronic filter, three-state actuator, external throttle saturation, true transport history, physical torque/power distinction, explicit throttle versus electrical droop. |
| ST4C | Cascaded bounded PI loops, separate firing lag, KG*VA feedback before supply multiplication, feedback cap, compound potential, explicit PSS/limiter positions. |
| AC8B | Bounded total PID plus separately bounded amplifier, rotating winding and loaded output diode; distinct from ESAC8B. |
| ST5B / ST5C | Three continuously evolving pairs of bounded lead-lags. Only strict takeover gates select limiter channels; a summed limiter never selects its channel. OEL priority on simultaneous takeovers. |
| IVOST | Three rational stages on electrical-power input, first two output-tracking bounded stages and last output-only. Preserve nonzero auxiliary bias and washout zero equilibrium. |
| IVOGO | Rational-stage speed governor with backward load balance and separately exposed P and torque. Explicit source-degeneration restrictions. |
| AC8C | Loaded potential or independent supply multiplied after amplifier; source bridge loads on winding VFE, output bridge on generator IFD. Input/post-PID gates and both PSS locations. |
| DC4C | PID bounds VR/KA, post-PID gates, fixed amplifier bounds, loaded VFE supply after amplifier, delivered-field washout, lower field stop with no invented upper field ceiling. Additive maximum opposes reference. |
| ST6C | Live outer PID ceiling min(VAMAX,max(VRMIN,KLR*(KCI*ILR-IFD))). Inner feedforward/feedback with feedback measuring firing command before supply. Four limiter locations and separate firing bounds. |
| AC7B | Bounded outer PID and inner PI, KF1*EFD and KF2*VFE inner feedback, KF3 washout of VFE, KP=0 unity-supply bypass, separate lower forcing floor -KL*VFE. |
| AC7C | AC7B physical kernel extended with loaded compound/independent supply or KR*live EFD, five takeover points, two PSS positions. Modern source KP=0 rectified-potential convention explicitly declined. |

Earlier reviewed families include PSS2A/B/C, IEEEG1/1D, LCFB1, restricted GGOV1/D,
multiple hydraulic/deadband governors, compensators, stabilizers and rotating/
static exciters. Consult the CSV and family notes for actual profiles and limits;
this table is intentionally not a hand-maintained duplicate of all 118 bindings.

## 11. Exact latest AC7C checkpoint

Implemented/staged paths especially relevant to this continuation:

```text
src/VeraGridEngine/Templates/Rms/cascaded_brushless_circuit.py
src/VeraGridEngine/Templates/Rms/compound_excitation_supply.py
src/VeraGridEngine/Templates/Rms/international_standards/excitation_systems/ac7b.py
src/VeraGridEngine/Templates/Rms/international_standards/excitation_systems/ac7c.py
src/VeraGridEngine/IO/raw/dyr_to_veragrid.py
src/VeraGridEngine/IO/raw/versioned/v35/dyr.py
src/tests/RMS/test_native_selectable_cascaded_brushless.py
src/tests/FileFormats/PSSe/test_psse_selectable_cascaded_brushless.py
src/tests/FileFormats/PSSe/test_psse_loaded_compound_exciters.py
src/tests/RMS/test_native_control_persistence.py
src/tests/DynamicCatalog/test_international_standards_catalog.py
```

`build_ac7b_template` remains a public wrapper; shared equations are now
`build_cascaded_brushless_exciter` in ac7b.py. `build_ac7c_template` adds a typed
CascadedBrushlessCircuit. This separates source selectors from native physics.
CascadedLimiterLocation has ERROR_SUM=1, ERROR_GATE=2,
VOLTAGE_OUTPUT_GATE=3, FIELD_OUTPUT_GATE=4; UEL cannot use 4. The power enum
selects RECTIFIED_POTENTIAL=1 or SELF_EXCITED=2. PSS location reuses the existing
CompoundSupplementLocation enum. The shared supply helper accepts an optional
already-declared `voltage_gain` to avoid a second KP symbol.

Modern schema: 33 CONs, ICON order OEL, UEL, SCL, PSS, SW1, SW2. OEL accepts
1–4, UEL/SCL 1–3, PSS/SW1/SW2 1–2. The source says SCL signals are unused;
actual unreviewed SCL controller assemblies still remain unsupported.

Native interface: 10 inputs (sensed, reference, PSS, Vr, Vi, Ir, Ii, IFD, UEL,
OEL) and 6 outputs (field and five pre-gate demands). In attach_controller,
absent OEL flag 4 follows output 5. OEL flag 3 follows output 4, input flag 2
follows output 2; absent UEL flag 3 follows voltage-PID output 3. Do not collapse
these into a single generic bypass port.

The self-derived supply is **KR*live EFD**, multiplying field PI before the
negative forcing floor. A frequency-response check independently includes the
incremental supply feedback; treating it as a frozen constant fails that check.
Source SW2=1 with KP=0 is declined, even if current potential KI is nonzero,
because the inherited source note does not resolve the modern bypass convention.
Self-excitation requires positive KR and feasible nonzero initial supply.

Latest actual test evidence (all passed; overlapping checks must not be added
into a misleading unique total):

- AC7B native regression after sharing: **16 passed, 2.82 s**.
- Initial AC7C native batch: **26 passed, 2.79 s** (24 location/power equilibria,
  2 independent transfers).
- AC7C source batch: **58 passed, 9.51 s** (48 signal/power choices, 6 actual
  MNLEX cases, 2 release schemas and 2 rejection boundaries).
- Selected routing/persistence/editor/compiled-runtime batch: **28 passed,
  167 deselected, 5.00 s**. Includes 24 independently calculated disturbed gate
  routes, both compiled power arrangements, AC7C persistence and editor ports.
- At handoff preparation: ledger check **118/445**, **327 pending**, **155 native**;
  source working/staged-byte audits passed for 81 references before adding the
  AC6C handoff archive. The handoff archive adds evidence only, not bindings.

No whole project suite or executable vendor trajectory comparison was run.
These startup/transfer checks are not a claim about all severe-fault trajectories.

## 12. Resume here: AC6C and AC6C2 research checkpoint

**No new implementation for these two models has been written yet.** Do not
report them as done. AC6C already has an old generated native file/enum; that
presence is not reviewed physics. AC6C2 does not currently have a matching
InternationalStandardModel entry; verify again before adding it.

The supplied 35.2 sections are **6.7 AC6C** and **6.8 AC6C2**, printed pages
144–147. AC6C has 25 CONs and OEL/UEL ICONs. AC6C2 has the same 25 CONs and one
additional voltage-dependency ICON: 1 terminal-dependent VR limits, 0 fixed.
Do not infer earlier profile support without an earlier sheet. The source
states, in order:

```text
TR KA TA TK TB TC VAMAX VAMIN VRMAX VRMIN TE VFELIM KH VHmax TH TJ
KC KD KE E1 SE1 E2 SE2 VFEMAX VEMIN
```

Use a consistent named spelling for the VHmax value and explicitly map it;
source spelling is not a license to silently reorder fields.

References just inspected and archived:

- `sources/powerworld_ac6c_diagram_1.svg`: actual control and feedback routing.
- `sources/powerworld_ac6c_diagram_2.svg`: rotating-field/output diode details.
- `sources/powerworld_ac6c_reference.html`, if its download succeeded; inspect
  SOURCES.md for the exact success/failure record.
- `sources/emtp_ac6c_reference.pdf`, if its download succeeded; likewise use the
  manifest rather than assuming a path exists.
- Primary page: `https://www.powerworld.com/WebHelp/Content/TransientModels_HTML/Exciter%20AC6C.htm`.

Important observations from the rendered primary diagram, to be rechecked before
implementation and verified independently:

1. Sensing lag TR, error/reference/PSS/limiter sums, KA, an **unbounded**
   `(1+s*TK)/(1+s*TA)` stage, then a **bounded output-tracking**
   `(1+s*TC)/(1+s*TB)` stage with VAMIN/VAMAX. The first stage is not an
   independently bounded amplifier.
2. UEL high and OEL low takeover gates follow that second stage, in that order.
   Limiter flag 1 uses the error sum; flag 2 uses its gate. The primary parameter
   page says additive OEL subtracts from error; check/record this convention
   explicitly rather than assuming every exciter has the same sign.
3. Winding-current feedback is subtracted **after the takeover gates**, before
   the final forcing clip. The final VRMIN/VRMAX capability is multiplied by
   actual terminal magnitude for AC6C. AC6C2's additional selector chooses the
   same terminal dependence or fixed limits. This selector changes capability,
   not an extra field supply multiplier.
4. Feedback path starts from `KH*(VFE-VFELIM)`, **clipped to [0,VHMAX] before**
   a `(1+s*TJ)/(1+s*TH)` lead-lag. It is not a capped output after that lag:
   lead action can transiently exceed the static input cap. The feedback memory
   and its clipping order must remain explicit.
5. Winding balance and output diode are the same physical rotating-field pattern
   already reviewed elsewhere: VFE=KE*VE+magnetic loss+KD*IFD; TE integrates
   forcing minus VFE; VEMIN and current-equivalent VFEMAX give directional stops;
   delivered EFD comes from the loaded diode bridge.
6. Initialization should invert the diode bridge and calculate VFE0, then
   `H0=clip(KH*(VFE0-VFELIM),0,VHMAX)`. Required pre-gate regulator demand is
   `VFE0+H0`; reference offset is that demand divided by KA, with actual summed
   auxiliary biases accounted for. Seed both lead-lag memories and feedback
   memory at their actual equilibria. Feasibility against VAMIN/MAX and final
   fixed/terminal limits must be checked, not corrected by enlarging limits.
7. Five positive-time/full-path states are expected: sensing, first lead-lag,
   bounded second lead-lag, winding and feedback. Structural zero paths must be
   exact; KH=0 or VHMAX=0 can remove the feedback path. Do not use a tiny lag for
   TA/TB=0; positive corresponding lead with zero lag is improper.
8. Use a **limit-dependency enum**, or a correctly matching existing physical
   enum. The nearby `BridgeExcitationSupply` enum in exni.py has TERMINAL=0 and
   INDEPENDENT=1 and describes supply, so it is not a direct mapping for AC6C2's
   reversed 1/0 **limit-dependency** selector.
9. Preserve the separate unresolved AC6A/ESAC6A non-windup implementations. A
   modern AC6C realization does not prove either legacy realization equivalent.

A sensible implementation sequence is a typed shared physical family plus rich
AC6C and AC6C2 wrappers; explicit modern schemas; native catalogue wiring for the
new C2 enum; complete source build/attach/domain branches; focused tests for
independent transfer, feedback clipping order, actual gate placement, winding
stops and terminal-collapse/fixed-limit difference; actual-machine initialization
with feedback inactive and active; persistence/editor checks for the changed
interfaces; then update docs/coverage and stage exact paths. These are proposed
next steps, not already completed work or permission requests.

## 13. Larger pending work and traps not to forget

### Renewables and load hosts

The restricted 35.2 REGCA1/REECA1 direct records and 33.10 REGCAU1/REECAU1
wrappers now attach as a network-facing current source; local REPCA1/REPCAU1
P/Q control is optional. This does not attach a synchronous rotor as a proxy.
Activation requires polar RMS, REGCA1 KHV=0, local REECA1 direct-power and
constant-Q selectors, and REPCA1 local Q-control with frequency response off.
Remote measurements, remaining selectors, REPCTA1/REPCTAU1, and PSS/E's nonzero
KHV network-iteration behavior remain pending. The current-source phasor base
mapping also remains unresolved; do not edit the solver path to work around it.
Coverage is 137/445, with these six renewable identifiers marked
reviewed-with-restrictions. See `RENEWABLES.md` and the restricted import tests.

REGC_A's high-voltage reactive-current logic includes network-iteration details;
Accel is not a physical time constant. Do not convert it to a guessed state.
There is no established live bus-frequency mapping in the current research;
a nominal-frequency parameter is not a replacement for active frequency control.

Dynamic loads such as IEEL scopes need proper bus/owner/zone/area/all identity
resolution and replacement of all appropriate ZIP components without double
counting. Current DYR assembly is predominantly machine-oriented. Frequency-
dependent load coefficients need actual bus frequency. Do not claim load support
by parsing a record under a machine identity.

### Specific unresolved models/conventions

- AC3C: supplied modern table has 28 CONs while the record example indicates 22.
- AC6A: supplied table runs through J+22 but literal record stops at J+20.
  ESAC6A's 23-CON record is separate, with a distinct non-windup realization
  explicitly called out by the vendor. Do not blindly alias them.
- EMAC1T: printed custom FEX coefficients have discontinuity/negative-region
  questions; do not substitute another brushless model without evidence.
- ST6B: its sixteen-CON sheet leaves VB externally defined. A modified
  CIM/CGMES/NEPLAN figure has extra source options not present in that record.
  Do not assume VB=VT or 1 merely to produce a binding.
- WESGOV/WESGOVD and vendor outer loops can require actual sampled-control
  semantics; a continuous PI is not a faithful substitute.
- AC8BBU2 includes an outer remote-bus controller/update period beyond AC8C;
  do not ignore it when enabled or invent its sampling semantics.
- TGOV2/TGOV3 fast valving has event-time/intercept-valve behavior, not just
  different TGOV1 gains. TGOV3 exposes the source `TI` VAR as a runtime event
  (default 9999 seconds); it is not a DYR constant.
- CSVGN/CSTATT and other nonrotating devices need a correct native network host.
  Parsing their constants is not sufficient to attach them to a rotor model.
- Many exciters allow source KE=0/VRMAX=0 automatic calibration. Unless separately
  reviewed, those are explicitly declined; arbitrary replacement gains are wrong.
- Actual unsupported OEL/SCL/protection/controller records must still block the
  affected machine assembly. Do not silently retain them only in a report while
  activating the rest as if the dynamics were complete.

## 14. How to extend and test without wasting time

Read callers first with `rg`; inspect the physical diagram, source layout and
existing helpers before writing a new class. Search first for the same physical
stage in ControlRealization and nearby reviewed kernels. Native reuse does not
mean source aliasing: keep source parameter order/selectors/version evidence
explicit in IO. The selected physical state realization matters under limits.

Useful focused commands already exercised in this workspace:

```bash
.venv/bin/python -m pytest -q src/tests/RMS/test_native_selectable_cascaded_brushless.py
.venv/bin/python -m pytest -q src/tests/FileFormats/PSSe/test_psse_selectable_cascaded_brushless.py
.venv/bin/python -m pytest -q src/tests/RMS/test_native_control_persistence.py -k AC7C
.venv/bin/python -m pytest -q src/tests/FileFormats/PSSe/test_psse_loaded_compound_exciters.py -k AC7C
.venv/bin/python -m pytest -q src/tests/DynamicCatalog/test_international_standards_catalog.py -k 'covers_every_model_once or paths_match_model_packages or editor_safe'
```

These are available checks, not an instruction to rerun them all unchanged.
Run the new/affected checks once per meaningful batch. Broaden only for a new
failure, shared-kernel change or unresolved concern. Do not run the full suite
per model. Record actual commands/results without inventing test evidence.

Test helpers:

- `tests/RMS/test_native_turbine_governors.py`: `initialized_values`,
  `linearized_response`, `evaluate_controller`. They evaluate the actual symbolic
  graph; frequency-response expectations should be independently derived.
- `tests/FileFormats/PSSe/test_psse_auxiliary_conversion.py`:
  `make_raw_case` and `test_adapter_initializes_at_a_real_power_flow_equilibrium`,
  imported under a non-test alias such as `check_equilibrium`. It checks actual
  frozen power-flow signals, all states/algebraics, stored and cloned graphs.
- `test_native_control_persistence.py`: native declarative JSON round trip.
- `test_international_standards_catalog.py`: enum/factory path coverage and
  editor-safe public ports/symbol names.

The loaded-network runtime fixture adds a 10 MW/2 Mvar load, initializes the
second bus/line/load RMS models, solves power flow, then runs the vectorized
RMS problem with explicit initialization for 0.03 s at 0.001 s steps. It requires
an actual **RmsEventsGroup**, even for baseline, otherwise there may be no result
group. Use `results.get_vars_data` and the actual selected controller's output;
do not assume the last child is a governor when an exciter is attached. Current
fixture has no governor and the final child is its exciter. This checks 31 finite,
constant startup field samples, not a disturbance benchmark.

The delayed-engine loaded test's mechanical output is on the governor machine
base: with MBASE=50 and SBASE=100 a 10 MW network load is around 0.2 pu mechanical
power, not 0.1. Do not call a correct base conversion a production bug because of
a mistaken fixture expectation.

## 15. Durable archive and coverage checks

There are convenience scripts under `/tmp/check_dynamic_research_archive.py`,
`/tmp/check_staged_research_bytes.py` and `/tmp/stage_dynamic_work.py` in the
current session. They are not permanent project dependencies. The staging script
only handles particular scopes and can miss newly added native root/stabilizer
files or DynamicCatalog edits. Prefer exact explicit Git paths for new work.

The archive-check scripts' behavior is simple enough to reproduce if /tmp is gone:
for every manifest table row, read the `sources/...` payload, compare byte count
and SHA-256, validate PDF header and `pdfinfo`; then `git show :<repo-relative-path>`
and compare the index payload hash as well. Include SVG in the count. The old
script's printed summary lists PDF/HTML counts but still verifies SVG rows.

The following read-only self-check is portable to the next chat without any /tmp
script (run from the repository root):

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import hashlib
import re
import subprocess
root = Path.cwd()
research = root / 'trunk/dynamics/model_research'
count = 0
for line in (research / 'SOURCES.md').read_text().splitlines():
    match = re.search(r'\]\((sources/[^)]+)\).*?\| (\d+) \| `([0-9a-f]{64})`', line)
    if match is not None:
        path = research / match.group(1)
        payload = path.read_bytes()
        assert len(payload) == int(match.group(2)), path
        assert hashlib.sha256(payload).hexdigest() == match.group(3), path
        if path.suffix == '.pdf':
            assert payload.startswith(b'%PDF-'), path
            subprocess.run(['pdfinfo', str(path)], check=True, stdout=subprocess.DEVNULL)
        else:
            pass
        staged = subprocess.check_output(['git', 'show', ':' + str(path.relative_to(root))])
        assert hashlib.sha256(staged).hexdigest() == match.group(3), path
        count += 1
    else:
        pass
print('Verified working and indexed payloads:', count)
PY
```

That index check assumes newly archived files have already been staged; a new
unstaged reference will intentionally fail it. A missing/unavailable download
should instead have a failure note and no success table row.

After adding a real reviewed binding, move the exact identifier from pending to
reviewed in the existing IO inventory table without changing its 445 membership,
update the reviewed-model description, appropriate family notes, PROGRESS and
README count, then run:

```bash
.venv/bin/python trunk/dynamics/model_research/update_coverage.py
.venv/bin/python trunk/dynamics/model_research/update_coverage.py --check
git diff --check
git diff --cached --check
```

Do not add a fake binding to make the CSV greener. The inventory is 407 names in
the supplied 35.2 main snapshot plus 38 additional 33.10 names. Supplied vendor
libraries are documented separately; do not silently change the denominator.

## 16. What to do immediately in the next chat

1. Read this handoff, actual `AGENTS.md`, `git status`, current HEAD and the live
   coverage ledger. Preserve the staged AC7C work and unrelated workspace files.
2. Do not redo completed AC7C research or ask whether the user wants continuation.
   The user already does. AC7C tests and its remaining restricted case are listed
   above; rerun only if a change or concern warrants it.
3. Resume AC6C/AC6C2 at section 12: inspect the archived diagrams and supplied
   sections 6.7/6.8, implement the shared physical family and explicit release
   variants, connect them to actual machines, verify selected physical behavior.
4. Keep the long-term priority on useful integrated models, especially the
   renewable chain, rather than manufacturing unconnected placeholders to count.
5. Continue researching other documented models when an individual source is
   blocked. Record real uncertainty. Maintain physical docstrings, traceable
   version contracts, actual source/native boundaries and focused checks.
6. Stage exact task files and update this handoff or PROGRESS when the checkpoint
   materially changes. Do not create a commit unless the user asks for one.

The central invariant is **documented physical behavior + explicit release layout
+ correct native connection + actual initialization + honest validation**. Merely
having one of those is not model support.

## Final handoff audit

After preserving the AC6C research payloads, **85 archived sources** were verified
against both working files and Git index: 34 PDFs, 40 HTML snapshots and 11 SVGs.
Coverage remained **118/445 reviewed, 327 pending, 155 native**. The handoff, README
link, manifest and new AC6C references are staged alongside the AC7C batch. No
commit was created and no model implementation changed for this handoff request.
Local documentation links, explicit Python paths, Markdown fence balance and the
portable archive-check snippet syntax were checked. No model tests were rerun
for the documentation-only checkpoint.
