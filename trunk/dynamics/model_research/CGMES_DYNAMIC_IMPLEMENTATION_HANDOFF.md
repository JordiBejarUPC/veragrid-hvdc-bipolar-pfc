# CGMES dynamic implementation continuation

## Objective and constraints

Continue the CGMES dynamic-model implementation to its existing completion gates
in `src/VeraGridEngine/IO/cim/cgmes/modeling_issues/38_dynamic_model_implementation_plan.md`.
Implement sourced equations in the standalone CGMES catalog, map canonical RDF
parameters, and compose them with their canonical physical-device and signal
associations. Keep RDF schemas canonical. Do not edit
`src/VeraGridEngine/Templates/Rms`; adapt the CGMES importer to an RMS template
only when the equation topology and parameter semantics match. Keep abstract,
association-only, data-only, and proprietary classes explicitly classified;
do not invent missing equations or signal sources.

## Current inventory

The plan inventories 224 canonical CGMES Dynamics classes: 188 concrete
`DynamicsFunctionBlock` subclasses, the base class, and 35 support classes.
It records 158 equation builders across the common schema and the 2.4.15 wind
overlay. There are no equationless concrete equation-owner shells. Equation
coverage does not imply parameter, device association, signal wiring,
initialization, or trajectory coverage; those gates remain separately tracked
in the plan.

The five source/validation items explicitly left open by the latest plan audit
are induction-machine use of inherited S1/S12, nonzero synchronous-machine
Canay `tc`, the undefined `UnderexcLimIEEE2` zero-voltage characteristic,
ExcAC3A's missing continuation at zero exciter voltage, and the 2.4.15
`WindGenTurbineType3bIEC.fducw` curve whose canonical representation is absent.
ExcAC3A amplifier/field-voltage bounds and its nonnegative field-current domain
are now checked against the consistent-initialization candidate, including
after machine `IfdPu` port substitution. Its sourced `In > 1` behavior remains
`FEX=0`; no clamp was added. These are evidence/data/validation gates, not
empty equation-template shells.
The induction S1/S12 adapter has a focused regression confirming that both
inherited values survive conversion as canonical data events while remaining
outside the unsaturated induction equations; its equation-law gate is still
open for lack of an induction-specific source.
Check the plan before treating this list as exhaustive; association and
operating-point caveats are also recorded in the per-model rows and active notes.

## Completed in the current continuation

The `UnderexcLimX1` adapter now matches the local EA1293 topology: `Q−Ifd/K`
passes through the `Km/(1+sTm)` stage bounded from zero to `MELMAX`, then the
`Kf2*s/(1+s*Tf2)*Efd` path is subtracted to produce VUEL. The importer connects
Efd as well as Qg and Ifd, and seeds the filter memory, excitation margin,
bounded output, and VUEL from the machine operating point. Six composed
residual cases pass across lower/interior/upper output regions and both dynamic
and zero-time output stages. Simultaneous-limiter coordination and independent
trajectory comparison remain open.

`UnderexcLimX2` now seeds its bounded output from the machine P/Q/Vt values and
the EA1295 squared-radius characteristic. Its feedback washout memory is seeded
from VUEL, giving zero steady washout output. Six composed residual cases pass
across lower/interior/upper limiter regions with dynamic and zero-time output
stages. The equation's per-unit base reconciliation with equipment values and
coordination across simultaneous limiters remain open.

`ExcSEXS` now has the local EA1149 graph, exact scalar-event conversion, and a
machine/PSS composition path in `conversion.py`. When `tc > 0`, its PI state
integrates the lead-lag output and the PI plus proportional paths both carry
`Kc`, implementing the diagram's cascade
`Kc(1+sTc)/(sTc)`. The `tc = 0` branch removes that singular PI block. The
composed detailed-machine seed derives `UsRefPu`, the PI memory, and the
exciter state from solved machine voltage/Efd; Pss1 output binds to `UpssPu`.
The importer regression covers simplified-direct-axis, Type F, and Type J
machine equations. `SynchronousMachineSimplified` remains unsupported because
it has no field-voltage port.

Focused regressions in
`src/tests/FileFormats/CGMES/test_cgmes_dynamics_ac1a.py` check all ten SEXS
numeric fields, machine/PSS/exciter association and wiring, the nonzero-`tc`
equations, the zero-`tc` state reduction, and a composed zero-residual point
with nonzero P/Q. Last checked command:

```text
.venv/bin/pytest -q src/tests/FileFormats/CGMES/test_cgmes_dynamics_ac1a.py::test_exc_sexs_association_connects_to_detailed_generator src/tests/FileFormats/CGMES/test_cgmes_dynamics_ac1a.py::test_exc_sexs_pi_equations_follow_the_canonical_block_cascade
```

All seven cases passed (the importer regression runs at `tc=0` and `tc=0.5`
across three detailed-machine equation forms).
`conversion.py`, the SEXS template, and the test module also compiled with
`py_compile`. The inventory row was updated to record the equations and gates.

The asynchronous governor residual matrix now includes `GovGAST1` and `GovGAST2`
at the existing 50 MW, nonzero-Q induction-machine operating point. That check
found and fixed a `GovGAST2` seed defect: its asynchronous PRef ignored solved
rotor speed, and its fuel inversion omitted the speed and `cf2` terms from the
equation-backed turbine power. The seed now reverses the exact turbine equation
and sets droop reference from solved speed. The focused command
`test_gov_gast2_equations_compose_at_constant_power` plus the asynchronous
matrix filtered to `GovGAST1`/`GovGAST2` passes (three cases).

`GovSteamIEEE1` is also in the asynchronous 50 MW/nonzero-Q residual matrix. Its
initializer seeds the valve and four steam-stage outputs from solved shaft
power, applies its speed deadband/droop correction to PRef, and the focused
machine/governor residual passes. The combined filtered validation for
`GovGAST1`, `GovGAST2`, and `GovSteamIEEE1` passes (three cases).

`GovSteamEU` has a sourced asynchronous steady-state limitation. The focused
`test_asynchronous_machine_composes_governor_at_nonzero_pq -k GovSteamEU` now
reaches the governor after fixing reference selection: `PRefPu` is seeded from
solved electrical MW, while `Pm0Pu` and its HP/LP stage starts use solved shaft
MW. This clears the machine speed and electrical power-error residuals. It
then fails at `gov.limIntegratorCv` with `dCV=-1.2570666222410676`. Inspection
of the sourced graph shows `PRefPu` feeds both the electrical power-error
controller and emergency boiler demand; the asynchronous machine's shaft and
electrical power differ at this solved point. IEC 61970-302:2023-06
§5.3.6.52 note 7 explicitly states GovSteamEU's steady-state equations assume
zero resistive and mechanical losses, so `Pe=Pm`. No loss-compensation input is
defined. The converter warns when the solved powers differ, and this case is a
strict expected failure for the zero-residual gate. Keep the canonical RDF
association and equations; do not change the RMS template or falsify either
power signal. Synchronous GovSteamEU mapping/composition residual checks still
pass (eight cases). Transient behavior for lossy asynchronous machines remains
unverified.

## ExcAC3A completion status

The ExcAC3A equation graph is complete from the local EA diagrams, and its
converter maps all 26 numeric RDF fields. The importer composes it through the
canonical synchronous-machine association, connects terminal voltage, field
current, optional speed, and Efd, then derives exciter-state, amplifier,
feedback, lead-lag, and reference seeds from the machine operating point. The
focused importer regression checks the composed initial residuals at a resolved
nonzero-P/Q point.

Do not add an import-time `Ve` clamp: the sourced rectifier equation determines
`Ve`, so clipping it invalidates that equation. The builder encodes `Vemin` and
the `Vfemax`-derived upper limit in the differential equation. It also exposes
two amplifier comparisons and the `Vemin` lower-state comparison, plus the
`Vfemax` upper-state comparison when that limit is enabled, through persisted
`Block.inequalities`; the focused equation test round-trips these comparisons
through `Block.to_dict`/`Block.parse`. Conversion precedes solved load-flow
values and must not warn from its template fallback seeds. During consistent
initialization, the RMS acceptance path compiles ExcAC3A's named comparisons
against the solved state, event, and constant arrays and rejects an out-of-range
candidate; Auto mode retains the prepared snapshot and reports the bound
failure. Focused initialization regressions pass for an interior candidate, an
upper-bound violation without candidate writeback, and an ordinary block
inequality that remains unaffected. The CGMES equation/mapping and
device-composition checks also pass. Other block inequalities are untouched.
The residual form preserves sourced directional anti-windup and does not clamp
`Ve`. The remaining feasibility gate is the rectifier characteristic domain
for arbitrary solved points and an independent transient comparison.

## MechLoad1 completion checkpoint

The prior inventory wording said synchronous-motor composition was open. That
is stale: canonical motor-mode association, negative solved-P validation,
machine/circuit base scaling, and the MechLoad1-to-machine torque sign are
implemented. Four direct-axis machine residual cases pass at 50 MW nonzero Q
with a 200 MVA machine on a 100 MVA circuit base; simplified-machine and
asynchronous-motor checks also pass. A positive-P motor fixture verifies that
the importer warns and retains the MechLoad1 and governor model records
separately. Do not compose both onto one torque port: the source does not define
that summation topology. Broader motor operating points and transients remain
open.

## ExcAVR5 residual completion

ExcAVR5 composition now passes its nonzero operating-point residual check at
Vm=1, Va=0, P=0.5, Q=0.2 pu. The root cause was that the detailed machine's Vm
is externally mapped and has no local `init_eqs` expression; the AVR4/AVR5
composer's AVR5 seed guard therefore skipped initialization and left the
standalone exciter's default 1 pu output. For AVR5 only, when no local Vm seed
exists the composer now uses the connected machine Vm input expression. The
power-flow initializer resolves that expression at the solved point, and the
reference seed becomes `Vm + (Efd + Rex*Ifd)/Ka`. Seeded operating-point
expressions are captured before connection substitutions. The standalone
simplified direct-axis residual now also passes after its fixture was completed
with `xDirectSubtrans`, `tppdo`, `statorLeakageReactance`, and
`statorResistance`. AVR4 association and direct-axis equilibrium regressions
pass alongside AVR5. Independent AVR5 transient comparison remains open.

## IEEE UEL1 stabilizer input wiring

The UEL1 importer now resolves the PSS associated through the canonical
`ExcitationSystemDynamics.PowerSystemStabilizerDynamics` association and passes
its template to the UEL1 composer. When the PSS `VsPu` output is already in the
generator's composed graph, it replaces UEL1 `VfPu`; when no associated output
is available, `VfPu` remains an explicit root input. This follows IEEE 421.5's
stabilizing signal semantics without inventing a new RDF association. Focused
composition checks cover both paths. Nonzero operating-point residual and
transient validation remain open.

## ExcAVR7 composed initialization

The focused AVR7 DAE residual exposed that its initializer looked up machine
Efd/Vm seeds after connecting the machine ports. Port substitution renames the
machine Efd symbol, so AVR7's reverse-gain initialization branch was skipped
and the standalone 1 pu template seed remained. The composer now captures the
machine operating-point expressions before substitution and uses the live
connected Vm input when the detailed machine has no local Vm seed. A focused
test with non-default gains, nonzero machine Efd, and all three stages inside
their bounds now passes the full initial DAE residual. Zero-gain/singular stage
cases, active stage limits, full imported-machine operating points, and
independent transients remain open.

## ExcDC2A zero-Ke initialization

The local EA `EA1213.htm` says `Ke=0` requests an effective Ke that makes the
initial regulator output `Vr` zero, while the RDF value itself remains zero.
The machine/exciter composer now captures Efd/Vm before port substitution,
sets the initial regulator output to zero, seeds the field and feedback states
from the machine point, and initializes the composite KE event expression to
the negative saturation value at that field state. This makes the sourced
field derivative zero at the operating point. The canonical source value
remains unchanged in the parsed object and standalone CGMES template. A
nonzero-field composed DAE residual check passes. Full imported-machine
initialization now passes at Vm=1.0, Va=0, P=0.5 pu, Q=0.1 pu with `Ks=0.2`
and `Ke=0`; active-limit and transient checks remain open.

## ExcDC1A operating-point initialization

The shared DC-exciter composer now seeds DC1A's internal field state from
machine Efd corrected for the `1 + Ks*(omega-1)` output multiplier. It derives
the required regulator output from the sourced `Ke + Se(Efd)` field equation,
seeds the feedback filter at the exciter state, and adjusts the voltage
reference for that regulator output. Machine Efd/Vm expressions are captured
before connection substitutions. The imported detailed-machine + DC1A fixture
passes its initial DAE residual at Vm=1.0, Va=0, P=0.5 pu, Q=0.1 pu with
nonzero `Ks`. Active limits and independent transient validation remain open.

## ExcDC3A1 operating-point initialization

The detailed-machine composer captures machine Vm, terminal current magnitude,
field current, and Efd before substituting the exciter ports. It evaluates the
source-defined potential bridge at those seeds, derives the regulator output
needed to balance `Ke*Efd`, and initializes the feedback and voltage reference
for zero steady-state error. A residual check on the imported machine/exciter
graph passes at Vm=1.0, Va=0, P=0.5 pu, Q=0.1 pu. This evidence covers the
unsaturated fixture operating point; active limits, broader operating points,
and independent transient validation remain open.

## Next work

1. Continue the plan inventory class by class, comparing each equation builder,
   parser conversion, canonical association path, and composed device signals
   against the referenced source and focused existing regressions.
2. Close sourced initialization gaps where machine/load-flow data provides the
   required values. Do not treat unresolved canonical host signals as wired.
3. Continue the asynchronous governor matrix for equation-backed governors that
still lack a nonzero-P/Q residual in their inventory rows. The focused matrix
now covers 28 cases, including GAST1, GAST2, and SteamIEEE1; GovSteamEU is the
strict expected failure for the sourced zero-loss equilibrium limitation
documented above.
4. Investigate the remaining evidence/data gates above. For ExcAC3A, determine
   the sourced valid domain of the rectifier characteristic at arbitrary solved
   machine inputs; amplifier and `Ve` state bounds are now enforced at candidate
   acceptance. Do not clip `Ve` or broaden rejection to unrelated block
   inequalities.
5. Continue MechLoad1 across broader motor operating points and transients;
   keep MechLoad1 plus governor as separate imported records until a sourced
   combined torque topology exists.
6. Add an independent transient comparison for ExcAVR5; its sourced equations,
   RDF mapping, device association, and nonzero-P/Q composed initialization now
   pass the focused residual gate.
7. Keep the plan synchronized with code and evidence. Run focused tests for
   touched models; avoid unrelated broad suites until the user requests them.

## Worktree care

The repository already contains extensive staged CGMES work, unrelated staged
and unstaged changes, and many unrelated untracked files. Preserve all of them;
do not reset, clean, or stage the whole worktree. The new handoff file itself
can be staged independently.
