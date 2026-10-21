# Research and implementation log

## 2026-10-21 — priority restart

Baseline: 55 reviewed DYR bindings and 122 native catalogue entries. The previous
batch passed 1,839 broad regression tests plus two separate field-stop checks.
Those results do not validate this batch.

## Completed implementation

The first research batch reached **60/445** bindings and **124 native entries**.

- PSS2A/PSS2B: replaced the fixed generated realization with a typed shared
  ramp-tracking kernel; M/N allocate the actual denominator memories. Reviewed
  six-ICON/17-or-23-CON parsing, selected measurement connections, optional zero
  stages, raw input/output clipping and steady initialization. Existing three-port
  catalogue interfaces remain available; the import adapter selects two inputs.
- IEEEG1: replaced the generated realization with explicit speed compensation,
  valve rate/position stops, four steam stages and separate shaft outputs.
  Character header IDs preserve leading zeros. Import supports single-shaft
  records; unreviewed cross-compound operation inhibits both named machines.
- IEEEG1D: added a native asymmetric-deadband variant and reviewed the direct 35
  layout, including turbine-rating conversion. Older wrappers remain pending.
- LCFB1: added a native measured-power/frequency-biased outer load controller and
  connected it to a single-shaft IEEEG1 assembly. Electrical-power setpoint and
  mechanical valve reference are separate; nonunit stage fractions are handled
  explicitly. Power-disabled operation and other governor hosts remain pending.
- Added independent frequency-response, structural, limit/recovery, initialization,
  versioned parsing, connected assembly and persistence checks.

## Research archive

Downloaded 21 public specifications/reports/papers. SOURCES.md pins their URLs,
bytes, SHA-256 and retrieval timestamps. PRIORITIES.md ranks model families by
engineering impact. RENEWABLES.md, GOVERNORS.md and STABILIZERS.md record equations,
release boundaries and unresolved questions. No third-party implementation code
has been copied into native models.

## Validation evidence

- Multistage steam governor native tests: 40 passed.
- Steam-governor import/version checks: 32 passed.
- Load-controller, selected source conversion, catalogue and persistence checks:
  101 passed, 636 deselected. This is a focused selection, not the full suite.
- Broad RMS/PSSe/catalogue/symbolic regression: **2,105 passed in 319.17 s**.
  Command: `.venv/bin/python -m pytest -q src/tests/RMS
  src/tests/FileFormats/PSSe
  src/tests/DynamicCatalog/test_international_standards_catalog.py
  src/tests/Base/test_symbolic.py --tb=short` (one shell command).
- Two additional load-to-governor perturbation checks: **2 passed, 619 deselected**.
  Command: `.venv/bin/python -m pytest -q
  src/tests/FileFormats/PSSe/test_psse_auxiliary_conversion.py
  -k outer_load_correction --tb=short` (one shell command).
- Final focused rerun after test type annotations: **10 passed, 611 deselected**
  (`outer_load_correction or ramp_tracking_stabilizer_versioned_binding`).
- Archive checks: all 21 PDFs have valid PDF headers, matching documented bytes
  and SHA-256 hashes, and readable page counts through `pdfinfo`. All local links
  in the research Markdown resolve. Explicit binding registry count checked: 60.
- `git diff --check` and `git diff --cached --check` passed. New files staged;
  no commit created. Unrelated workspace files were excluded.

No source-simulator runtime comparison is available. Independent equations and
native tests establish implementation evidence, not vendor runtime equivalence.

## End-of-first-batch backlog (updated by continuation below)

Renewable REGC/REEC/REPC chains require a genuine converter/network host and a
review of moving LVPL limits and algebraic high-voltage management. Accel is a
network iteration aid, not an RMS time constant. GGOV1 requires replacement of
several existing control paths before a source binding is defensible; see
GOVERNORS.md. Remaining inventory: 385 identifiers, with scope restrictions on
some reviewed bindings as documented in the IO coverage table.


## 2026-10-21 — tracked fuel-governor continuation

Current coverage: **62/445 reviewed bindings**, **125 native catalogue entries**;
383 source identifiers remain pending. GGOV1 is a replacement of an existing
native implementation; GGOV1D is one new native catalogue entry.

Completed:

- Replaced the flawed GGOV1 helper with explicit typed physical settings and
  structural droop/fuel enums. Removed the unused duplicate helper.
- Implemented selected-command tracking, PID speed control, supervisory power
  reset, temperature/fuel measurement, turbine response, both signs of Dm,
  separate valve rate/travel stops and rate limits on the total load PI output.
- Added the asymmetric shaft-speed deadband variant and native/editor registry.
- Added explicit signed-ICON schema fields and direct-35 GGOV1D override without
  relaxing unrelated integer headers or aliasing legacy user-model records.
- Connected electrical measurements, mechanical operating point, power setpoint
  and turbine/machine/system base conversions. Unsupported delay, acceleration
  and degenerate load settings reject the entire assembly.
- Archived the public model-reference HTML alongside 21 existing PDFs. New
  GGOV1.md records the equation derivation, interfaces, provenance and limitations.

Checks so far: **244 passed, 771 deselected** in focused native/import/parser/
catalogue/persistence checks. Command: `.venv/bin/python -m pytest -q
src/tests/RMS/test_native_tracked_fuel_governor.py
src/tests/FileFormats/PSSe/test_psse_auxiliary_conversion.py
src/tests/FileFormats/PSSe/test_psse_versioned_auxiliary.py
src/tests/DynamicCatalog/test_international_standards_catalog.py
src/tests/RMS/test_native_control_persistence.py
-k 'fuel or deadbands or native_control_graph or catalog' --tb=short`
(one shell command).

Broad regression: **2,294 passed in 390.57 seconds**. Command:
`.venv/bin/python -m pytest -q src/tests/RMS src/tests/FileFormats/PSSe
src/tests/DynamicCatalog/test_international_standards_catalog.py
src/tests/Base/test_symbolic.py --tb=short` (one shell command).

Archive validation confirmed 21 readable PDFs and one HTML source snapshot,
matching recorded hashes/bytes and resolved local Markdown links. The HTML
artifact has local Git attributes disabling text conversion, and its staged hash
matches the exact downloaded bytes. Both working and staged whitespace checks
passed. All new files are staged; no commit was created.

Remaining model-specific work: source acceleration override, nonzero delay,
zero/degenerate source load gains, changing the fixed load cap during simulation,
older GGOV1DU wrappers and source-runtime comparisons. This is restricted reviewed
coverage, not a claim that every valid GGOV1 record can already be activated.


## 2026-10-21 — release-owned legacy wrapper contracts

Current coverage: **65/445 reviewed source identifiers**, **125 native entries**;
380 pending. This batch adds source bindings, not duplicate physical templates.

- Added exact 33.10 calling/allocation contracts for GGOV1DU, IEEEG1SDU and
  IEEEG3DU, with named ICON/CON payloads and explicit one/two-character IDs.
- Kept version 34/35/36 wrapper activation unreviewed; direct modern models
  retain their existing release-specific schemas. Original USRMDL keywords,
  subroutine names, allocation headers and source tokens are preserved.
- Connected all three to their existing physical kernels with explicit power
  bases. No native device/provenance properties were introduced.
- Corrected IC=11 LP bus/unit parsing and unsupported shared-governor inhibition.
  Leading zeros and named buses resolve to exact unit identities. Independent
  units at the same buses remain active; invalid late constants do not hide a
  valid parsed shared-machine reference.
- Documented inconsistent older diagrams/DBL text and the selected interpretation
  in LEGACY_WRAPPERS.md. Downloaded the primary PowerWorld legacy-import release
  note. An ERPC PDF retrieval failed with HTTP 403 and is recorded without a fake
  PDF artifact.

Initial new-module checks: 48 passed before adding cross-compound/identity cases.
The full PSSe suite then passed **1,071 tests in 85.31 seconds**. After the final
reviewed-machine-ID width check and readability cleanup, the complete PSSe suite
passed **1,078 tests in 81.79 seconds**. Command: `.venv/bin/python -m pytest -q
src/tests/FileFormats/PSSe --tb=short` (one shell command). Native physical equations did not change
in this batch; the prior 2,294-test broad regression remains historical evidence.


Archive checks confirm 21 readable PDFs and two HTML snapshots with recorded
hashes/bytes and resolved local research links. The newly archived HTML retains
its exact bytes in Git. The explicit binding registry has 65 identifiers. New
files are staged; no commit was created. Working/staged whitespace checks passed.


## 2026-10-21 — whole deadband-governor family

Current coverage: **73/445 reviewed source bindings**, **129 native catalogue
entries**, 372 pending. Added four native family entries and eight explicit
source bindings: GASTD/GASTDU, IEESGOD/IEESGODU, HYGOVD/HYGOVDU and TGOV1D/TGOV1DU.

Replaced the incorrect HYGOV helper with the documented filtered PI governor and
nonlinear water column. Total desired-gate velocity/travel limits precede the
gate servo. Reference units, raw-speed damping and base conversions are explicit.
A common physical deadband stage preserves exact zero-band Jacobians. Source
header typos and the TGOV1D base-footnote inconsistency are recorded in the new
family research note. Four public reference pages were downloaded and hashed.

Created an executable coverage ledger for **all 445** distinct main/legacy
identifiers. It separates native-catalogue availability, reviewed source binding
and actual parser-profile layouts. All pending identifiers remain visible;
native existence and schema-only coverage do not count as reviewed import.

Checks: 40 independent native checks passed; 222 focused family/import/persistence/
catalogue checks passed. An initial existing regression selection passed 272
checks. Broad RMS/PSSe/catalogue/symbolic regression passed: **2,491 tests in 336.00 s**. Native HYGOV
reference units changed to match the physical speed/load reference; previously
saved declarative graphs are not rewritten.

## 2026-10-21 — PID rotating and compound-source excitation

Coverage reached **76/445 bindings** with **132 native catalogue entries**.
Added ESAC8B, EXST2A and ESST2A. Corrected EXST2 from multiplicative to additive
bridge forcing after reading the 33.10 figure and explicit PAGV2 35.2 section
17.5.13 distinction. The shared physical builder now selects an explicit coupling
enum, and the gated variant connects its pre-regulator minimum-excitation input
without folding it into an additive stabilizer bias.

ESAC8B has explicit parallel PID, integral windup behind the limited amplifier,
quadratic field losses and a nonnegative field stop. Proportional-only and
permitted zero-time stages have exact initializers/equations. Source zero KE or
VRMAX calibration is rejected pending an established model-specific rule.
Compound-source KI=0 with nonzero KP also requests unreviewed calibration and
now blocks activation; the documented KP=KI=0 unit supply remains supported.

Focused native/import/catalogue/persistence checks passed **211 tests**.
Separate stabilizer/minimum-excitation connection checks passed **6 tests**.
An initial connection fixture had six values for a five-CON stabilizer; the
fixture was corrected before those successful connection checks. The broad regression passed **2,596 tests in 384.52 s** before the subsequent
static-feedback/limited-PI additions. Four additional public reference pages were
archived with exact hashes, plus the next static-feedback reference; all 32
source payloads (21 PDFs, 11 HTML snapshots) pass hash/size/PDF-readability checks.
No source-simulator runtime equivalence is claimed.


## 2026-10-21 — static feedback and release-specific parallel PI excitation

Coverage is **78/445 source bindings**, **133 native catalogue entries**,
367 pending. Added BBSEX1 binding and replaced its earlier generated native
builder with explicit bounded feedback, both supplementary routes, actual
terminal-voltage field capability and correct frozen auxiliary initialization.
Fresh native port order changed and is documented in EXCITERS.md; old saved
graphs are not rewritten. Added a distinct native BUDCZT model and per-release
source schemas; the supplied 33/35 TA/TE ordering disagreement is explicit,
profile 34 remains unsupported for this model, and 36 inherits 35 provisionally.

Focused native/source/persistence/catalogue checks passed **188 tests**, including
independent transfer functions, zero-time stages, separate limiter recovery,
nonzero auxiliary bias, actual-machine equilibrium and explicit source time
identity checks. An initial duplicate catalogue registration was removed before
these successful checks; BBSEX1 was already a native catalogue identifier.
The ledger now records ordered field names, not just equal CON/ICON counts.

Downloaded the 186-page primary NEPLAN exciter guide and archived the static
feedback simulator reference. The guide independently corroborates the two
physical topologies; a differing public static-feedback diagram is explicitly
identified and not silently substituted. The archive now has 22 PDFs and 11 HTML
snapshots. No source-simulator runtime or native-export comparison was performed.


## 2026-10-21 — cascaded/PID hydraulic families and narrower verification

Added HYGOV2/HYGOV2D/HYGOV2DU and PIDGOV/PIDGOVD/PIDGOVDU: coverage is now
**84/445 bindings**, **137 native catalogue entries**, 361 pending. Separate
physical kernels retain distinct PI/PID loops, droop-feedback placement,
linear water dynamics, gate motion and curve-based turbine behavior. Legacy
calling/allocation contracts and direct deadband feedback ICONs remain explicit.
The PID curve endpoint convention and lack of runtime confirmation are recorded
in HYDRAULIC_GOVERNORS.md, alongside source/version/base restrictions.

The prior full regression passed **2,681 tests in 373.09 s** before this batch.
Cascaded-hydro focused checks passed **168 tests in 6.98 s**. Hydraulic-PID new
family checks passed 58 tests initially; four assertions used a nonexistent
header-property spelling. Correcting the fixture produced **12 passing targeted
contract checks**, with the already-passing native/import cases retained.

The user explicitly requested stopping full-suite runs for each model and
increasing implementation throughput. No broad regression was launched for
these additions; future per-family verification stays focused. Added the
99-page NEPLAN turbine-governor and 41-page stabilizer guides, plus two public
hydraulic family reference pages, to the exact-byte source archive.


## 2026-10-21 — four-phase/quadratic stabilizers and terminal-fed excitation

Added PSS2C, PSS3B and ESST1A source bindings: **87/445 reviewed identifiers**,
**138 native catalogue entries**, 358 pending. Replaced the generated PSS2C and
PSS3B native builders with explicit shared ramp/polynomial realizations; removed
about 1,400 generated lines. Current fresh-construction port contracts and
hysteresis/measurement restrictions are documented in STABILIZERS.md.

ESST1A preserves all six UEL/stabilizer insertion combinations, dual phase
compensation, delivered-field feedback, current limiting and terminal-fed
capability. Initialization uses actual field current and independent auxiliary
biases. The native crossed-bound priority is explicit and remains unverified
against the source runtime; see EXCITERS.md.

Only focused checks were run: **204 new/affected stabilizer checks passed in
5.33 s**, then **48 terminal-fed excitation checks passed in 6.59 s**. The prior
2,681-case broad regression is historical evidence only. Three more public
reference pages were archived; the archive now contains **24 PDFs and 16 HTML
snapshots**, all verified against their recorded byte counts and SHA-256 hashes.


## 2026-10-21 — classical compound-transformer excitation pair

Added IEEET3 and IEEEX3 with one shared physical kernel and explicit distinct
forcing-capability locations. Coverage is **89/445 reviewed source bindings**,
**140 native catalogue entries**, 356 pending. The native loaded-voltage formula
uses a direct safe radicand instead of normalized division at zero potential.
Source KI=0 automatic design calibration is rejected; supplied positive gain,
actual machine phasors/current bases and auxiliary initialization are explicit.

**30 focused new-family tests passed in 4.96 s**. No broad regression was rerun.
Two additional public reference pages were archived with exact hashes/bytes;
the archive now contains **24 PDFs and 18 HTML snapshots**. All new files remain
staged as requested; no commit has been created.


## 2026-10-21 — selected excitation gates and motor-operated field control

Added DC1C/DC2C, AC4C and DC3A with distinct native builders and reviewed release
contracts. Coverage is **93/445 reviewed bindings**, **143 native catalogue
entries**, 352 pending. DC1C replaces an existing generated catalogue builder;
the other three add native entries. Shared physical kernels preserve separate
regulator/field stops, high-then-low takeover priority, supply scaling and exact
rheostat threshold behavior. New docstrings describe physical equations and
ports without source-platform attribution. Earlier release contracts are only
inherited where supplied early/modern sheets agree.

Following the user's throughput instruction, checks are restricted to changed
families. The bounded rotating additions passed 43 checks, with 16 additional
checks restricted to their shared-kernel kinds. Controlled-bridge additions and
the affected bridge family passed 43 checks. No full regression was rerun.
Three public reference pages were archived with exact bytes/SHA hashes; they
include extra options and an additive OEL sign difference, documented explicitly
rather than treated as source equivalence. Archive: 24 PDFs and 21 HTML snapshots.


## 2026-10-21 — bounded terminal-fed PID excitation

Added DC4B with explicit matching 33/35 source contracts and native physical
builder. Coverage is **94/445 reviewed bindings**, **144 native catalogue
entries**, 351 pending. Shared PID/rotating-field stages retain ESAC8B's unlimited
integral behavior while DC4B stops outward integral motion at total PID bounds,
uses terminal-powered amplification and adds delivered-field rate feedback.
All limiter selections and actual terminal-voltage initialization are explicit.

46 focused new/affected native/source checks passed in 4.81 s; six selected
catalogue persistence checks passed in 2.63 s. DC3A's 13 affected shared-kernel
checks and nine additional source/field-stop checks also passed. One combined
independent reference page was downloaded with exact bytes/hash; alternate
parameter order and platform autocorrection are not silently imported. Archive:
24 PDFs plus 22 HTML snapshots. No full regression was rerun.

The affected existing ESAC8B source adapter passed 18 checks in 4.66 s after
the shared-stage extraction; no unrelated test families were run.

One additional DC4B zero-time reduction and field-stop recovery check passed
in 2.71 s. The ledger and all 46 archived-source hashes were verified; new
model, source, documentation and focused-check files are staged without a commit.


## 2026-10-21 — selectable brushless excitation and shaped field feedback

Added AC1C/AC2C/AC5C with explicit release-35 layouts and provisional 36 support.
Coverage: **97/445 reviewed bindings**, **146 native catalogue entries**,
348 pending. AC1C replaces an existing generated builder; AC2C and AC5C add
catalogue entries. The winding, rectifier and current-ceiling stages are reused;
limiter insertion, inner feedback and the AC5C feedback sensor/phase placement
remain explicit. Positive physical source-domain restrictions are enforced.

26 focused AC1C/AC2C source checks and 13 AC5C source checks passed. Ten native
selection/current-stop checks passed after correcting test initialization and
preserving explicit signal-equation form. Three catalogue persistence checks
passed in 2.69 s. Independent feedback-transfer checks cover the distinct
forward/inner/feedback arrangements. No full regression was run.

Three primary public references were downloaded with exact hashes; archive now
contains 24 PDFs and 25 HTML snapshots. AC3C remains unreviewed because the
supplied table specifies 28 constants while its record example specifies 22;
this conflict is documented rather than resolved by guessing.


## 2026-10-21 — independent static limiter routing and output-feedback excitation

Added ST1C, ST7B and ST7C reviewed source bindings. Coverage is now
**100/445 reviewed bindings**, **146 native catalogue entries**, 345 pending.
These three replace existing generated native builders, so catalogue size does
not increase. Physical docstrings document actual ports, states, units,
initialization and limiter order without source-platform attribution.

ST1C passed 61 focused checks in 8.69 s; the affected existing ESST1A family
passed 48 checks in 6.74 s. ST7B/ST7C passed 64 checks in 7.37 s, two zero-stage
checks in 2.65 s and two nonzero stabilizer-bias checks in 2.97 s. Three selected
persistence checks passed in 2.70 s. Distinct low/high gate order, actual terminal
capability and ST7C firing memory are explicit. No full regression was run.

Two public references were archived with exact hashes; ST7B download failure is
recorded without a fake snapshot. Archive: 24 PDFs and 27 HTML snapshots.
AC6A/ESAC6A remain unreviewed: the supplied documentation explicitly identifies
a non-windup difference, so they are not aliased. AC6A also prints J+20 in its
record example despite listing through J+22. ST5B/ST5C remain pending because
bounded phase-channel selection must be established before activating a binding.


## 2026-10-21 — compound-source cascaded voltage/field PI excitation

Added ESST4B with a reviewed binding to the native ST4B physical controller.
Coverage: **101/445 reviewed bindings**, **146 native catalogue entries**,
344 pending. The existing generated ST4B builder was replaced, preserving saved
declarative graphs. Separate total-PI antiwindup, compound transformer phase and
leakage, live-current rectification, exact inner proportional feedback and
actual operating-point biases are explicit. Potential-only source KI=0 is
supported without inheriting unrelated source calibration rules.

17 focused checks passed in 4.32 s; three pure-integral checks in 3.00 s; one
potential-only source check in 2.96 s; two transformer-phasor/stop-recovery
checks in 2.80 s; one selected persistence check in 2.73 s. No full suite was run.
The public reference snapshot was added with exact bytes/hash. Archive now
contains 24 PDFs plus 28 HTML snapshots; unsuccessful ST7B retrieval remains
recorded separately. Package exports for new exciter builders were checked by
constructing native models through the package interface.


## 2026-10-21 — biased rotating excitation and bidirectional controlled bridge

Added IEET1B and EXNI with matching supplied 33/35 source layouts and two new
native physical builders. Coverage: **103/445 reviewed bindings**, **148 native
catalogue entries**, 342 pending. IEET1B preserves current-magnitude compensation,
initially frozen bias and source-specific feedback-switch semantics; a reversed
switch-label table in another platform is documented. Automatic KE/capability
calibration remains unsupported. EXNI is reviewed for bidirectional R=0 only;
nonzero reverse-current resistance is explicitly rejected, not discarded.

IEET1B passed 18 focused checks in 4.42 s and persistence in 2.85 s. EXNI passed
17 initial focused checks and the corrected external-windup/recovery check in
2.76 s; persistence passed in 2.61 s. The ST1C additive-OEL operating-point seed
also passed its narrow check in 2.86 s. No full regression was run.
One public IEET1B reference was downloaded; EXNI retrieval failure was recorded
without a fake source. Archive: 24 PDFs plus 29 HTML snapshots. New files are
staged as requested; no commit has been created.


## 2026-10-21 — PI/compound-source excitation and exact field bypass

Added EXPIC1 with twenty-four ordered constants and a native physical builder.
Coverage: **104/445 reviewed bindings**, **149 native catalogue entries**,
341 pending. Independent PI, regulator and field-forcing limits are preserved.
The explicit unit-supply and TE=0 field-bypass cases are supported, as are proper
zero-pole reductions. PSS/UEL initialization and stator-current bases reuse the
reviewed host assembly.

23 focused checks passed in 4.54 s, an independent-limit check in 2.84 s, and
selected persistence in 2.89 s. No full regression was run. One independent
reference was archived with exact bytes/hash; archive now has 24 PDFs and 30
HTML snapshots. EMAC1T remains pending because its printed custom rectifier
coefficients are inconsistent; no substitute curve is guessed.

## 2026-10-21 — delayed engine governors and release-owned deadband wrappers

Coverage is **107/445 reviewed inventory bindings**, **152 native catalogue
entries**, 338 pending. Added DEGOV, DEGOV1 and DEGOV1D native builders and
conversion, plus the explicitly allocated 33-only DEGOV1DU wrapper. The 33
heading spelling DEGOVIDU remains pending instead of being invented as a callable
alias. Five physical controller/actuator memories, external throttle saturation,
transport history, both droop measurements, asymmetric speed deadband and
machine/turbine/network bases are explicit. Native torque and power outputs are
separate. No source metadata was added to circuit-device classes.

The existing accepted-boundary transport-delay primitive is reused. A loaded
network driver test exposed the importance of seeding its retained mode from the
actual initialized torque, rather than the standalone default. Both mode default
and initialization now reference that physical operating point. The importer
captures the reference before removing standalone port initializers. Source
layouts distinguish direct 35 deadband records from the explicit 33 USRMDL
contract; later wrapper payloads remain unreviewed.

Focused family validation: **45 passed in 5.29 s** across the new native and source
family files. This includes independent transfer responses, limit/deadband
behavior, compiled/interpreted delay history, three catalogue JSON round trips,
source rejection, stored/cloned machine equilibria and a loaded-network vectorized
RMS-driver run over three delay intervals. Two selected catalogue coverage/path
checks passed in 2.74 s. No full regression suite was run.

Archived a primary marine-diesel modeling article, an independent simulator
reference and a two-page governor diagram, with exact byte/hash evidence. Next
research includes the distinct filtered inner-loop static exciter ST4C; its public
diagram is downloaded. The requested doctoral thesis download failed and that
failure is recorded. See DELAYED_ENGINE_GOVERNORS.md for equations, release
contracts, held-history numerical resolution and unverified vendor transient
comparisons.


## 2026-10-21 — filtered cascaded PI static excitation

Coverage: **108/445 reviewed inventory bindings**, **152 native catalogue entries**,
337 pending. Replaced the generated ST4C graph with a physical two-PI realization,
a separate bounded firing lag and capped filtered bridge feedback. Terminal and
independent KP potential sources retain loaded rectification. The modern layout
is release-owned; earlier profiles and actual unreviewed take-over MNLEX
assemblies remain blocked. Source SCL signals are explicitly unused by the supplied
sheet and are not silently connected to other native signals.

Initial new-family run: **34 passed in 4.21 s**. Twelve additional disturbed-gate
checks passed; a corrected stop-recovery fixture and selected catalogue persistence
then passed together (**2 passed in 2.70 s**). A further check verifies rejection
of an unreviewed take-over-controller assembly. The engine-family editor contract
passed in 2.72 s after updating the stale AC1C port expectation to its new physical
interface and adding the three engine governors. No broad regression was run.

Two independent ST4C specification artifacts were archived with exact bytes/hashes.
The UCD doctoral thesis could not be downloaded from either institutional URL;
failures are recorded and no payload was counted. Physical equation/diagram
references were used without copying third-party implementation code.


## 2026-10-21 — bounded PID brushless excitation

Coverage: **109/445 reviewed inventory bindings**, **152 native catalogue entries**,
336 pending. AC8B now has physical PID/amplifier capability separation, rotating
winding saturation/demagnetization, current-dependent upper stop and loaded diode
rectification. An analytic initial inverse preserves all three conducting regions.
It is not aliased to the separate ESAC8B DC-field model. Supplied 33/35 layouts
match; source-specific provenance remains in IO.

**20 new-family checks passed in 3.07 s**. Magnetic-sample, independent-stop and
selected catalogue persistence checks then passed (**5 passed in 2.86 s**). The
editor contract was expanded for the fresh AC8B/ST4C interfaces. No broad suite
was run. Exact rounded commutation transition/gap cases and vendor executable
trajectories remain unverified; they are explicitly documented in the family note.

Archived the independent AC8B reference and the RTE ST6C physical SVG diagram.
ST6B/ST6C remain pending due to unresolved source-specific supply/diagram detail;
their uncertainties are documented in EXCITERS.md rather than guessed.


## 2026-10-21 — bounded lead-lag tracking and parallel-channel excitation

Coverage: **110/445 reviewed inventory bindings**, **152 native catalogue entries**,
335 pending. ST5B now preserves all three continuously evolving compensation
channels, actual high/low take-over selection and terminal-dependent field
capability. Bounded-stage memory follows clipped output through numerator time;
this is derived from supplied mathematical block diagrams without copying
implementation-program examples. The shared primitive also handles exact
zero-time reductions.

**20 focused family checks passed in 3.27 s**. Static compensation reduction,
unreviewed take-over rejection and selected catalogue persistence then passed
(**3 passed in 2.79 s**). No broad regression suite was run. The fresh native
editor contract now includes ST5B's physical seven-input/six-output surface.
Exact source switching-boundary trajectories remain unverified. ST5C additive
channel-activity rules and AC6A/ESAC6A's distinct state conventions remain pending.


## 2026-10-21 — rational damping/governor families and compatible take-over wiring

Coverage: **112/445 reviewed inventory bindings**, **154 native catalogue entries**,
333 pending. Added independent IVOST and IVOGO native builders around typed
rational stages. The first two bounded stages track output, while the last uses
external clipping. IVOST preserves actual electrical power and steady auxiliary
bias. IVOGO solves initial load backward, stores load in integral memories and
separates mechanical power from positive-speed shaft torque. Source-specific
zero-origin, zero-gain free-integral and bounded positive-lead PI degenerations
remain declined instead of being silently assigned a native convention.

IVOST: **27 focused checks passed in 3.69 s**. IVOGO: **20 passed in 3.60 s**.
A real loaded-network RMS-driver check plus the affected shared stabilizer
transfer/limiting checks passed (**13 passed in 4.55 s**). Three source-degeneration
whole-machine rejection cases passed in 2.58 s. Selected native catalogue
persistence passed (**2 passed in 2.82 s**), and coverage/path/editor contracts
passed (**3 passed in 3.07 s**). No broad regression suite was run.

Revisited actual MNLEX take-over wiring at ST4C/ST5B. Their native gate interfaces
accept compatible voltage-control signals, so a blanket model-name refusal was
unnecessary. Actual limiter/PSS operating-point checks across all ST4C UEL
locations and the ST5B high gate passed (**14 passed in 3.89 s**). The guard was
lifted; genuine initial gate/capability feasibility remains required. Historical
entries describe the earlier restricted state; current family notes are updated.

Archived Cui, Zhang, Milano and Li's 2020 anti-windup PI numerical-analysis
paper with exact hash/bytes. It informs numerical review rather than supplying
third-party implementation code or establishing vendor-runtime conformance.

## Selectable three-channel excitation — 113/445

Replaced the generated ST5C graph with the shared physical three-channel kernel,
explicit sum/gate choices and bias-aware initialization. Added only the reviewed
35 schema (36 provisional), without backfilling 33/34. Archived two independent
primary references with exact bytes and hashes. All four selector pairs pass
independent disturbed channel tests and stored/cloned machine equilibrium with
actual MNLEX and supplementary bias. The combined new/affected ST5B/ST5C batch
passed 36 tests in 4.20 seconds. No broad suite or executable vendor comparison.

## Compound-fed PID rotating excitation — 114/445

Replaced the generated AC8C graph with an explicit compound circuit around the
reviewed AC8B kernel. Both source options, all three limiter locations and both
PSS locations are implemented. Source bridge loading uses exciter VFE; output
bridge loading remains generator IFD. Added only the documented modern schema.
Archived primary HTML/PDF and two original SVG diagrams with exact hashes.
57 new focused checks, 23 AC8B regressions and 44 selected affected-family/
nonlinear/persistence/editor checks passed. No broad suite or vendor trajectory
comparison was run. Coverage: 114/445 reviewed, 331 pending, 154 native entries.

AC8C follow-up: all six stored/cloned real-MNLEX checks passed (3.63 s);
35/36 schema checks passed (2.53 s). Exact staged-byte audit verified 67
archived payloads. The catalogue remains 154 native entries because ST5C and
AC8C replace prior generated graphs rather than adding duplicate names.

## Loaded commutator and current-limited static excitation — 116/445

Added DC4C and ST6C reviewed modern bindings with explicit release contracts,
physical docstrings, actual auxiliary routing and source-retention guards.
DC4C adds the native catalogue entry; ST6C replaces its generated graph. Native
size is 155. A shared loaded-supply calculation now serves DC4C and AC8C.
DC4C: 24 native/shared checks and 20 full-machine conversion checks passed.
ST6C: 18 native and 70 conversion checks passed; 16 disturbed routing checks
also passed. Selected catalogue/persistence/invalid-source/sign checks passed
10 tests. The AC8C shared-helper/metadata selected batch passed 78 checks.
Both new controllers passed compiled loaded-network RMS runs (2 checks, 4.44 s).
No broad test suite or executable vendor comparison was run.

## Cascaded voltage/field brushless excitation — 117/445

Replaced the generated AC7B graph with two independently bounded PID/PI loops,
mixed field/current feedback, winding-current rate feedback, exact KP=0 supply
bypass and negative forcing floor. Both saturation-sample orders are supported.
Added matching supplied 33/35 source contracts and actual PSS/MNLEX initialization.
13 native and 36 conversion checks passed; 3 additional native checks and the
selected metadata/persistence/runtime batch passed (8 checks, 4.62 s). The shared
DC4B regression passed 33 checks. Coverage: 117 reviewed, 328 pending, 155 native
entries. AC7C primary diagrams are archived for the next separate implementation.

## Selectable cascaded brushless excitation — 118/445

Continued directly into AC7C with shared AC7B physics, explicit modern schema,
compound or live-EFD self-excitation, five takeover points and proper auxiliary
bias initialization. Source KP=0 rectified-potential semantics remain explicitly
unreviewed. 26 native and 58 source checks passed. The 28-check disturbed-routing/
metadata/persistence/compiled-runtime batch passed, including both power choices;
16 affected AC7B native checks also passed. Native catalogue stays 155 because
AC7C replaces its generated graph. No broad suite or vendor trajectory comparison.
