# RLC Combo

<!-- veragrid-block-introduction:start -->
**RLC Combo** represents passive network physics through resistance, inductance, capacitance, coupling, or switching topology. Its equations enforce voltage-current constitutive relations and therefore affect energy storage, damping, propagation, fault current, or grounding behavior.

## Typical use

- Use it to reproduce the electrical path between sources, converters, machines, and loads.
- Keep phases, terminal orientation, connection type, and SI/per-unit parameter bases consistent.
<!-- veragrid-block-introduction:end -->

Combined EMT passive branch with configurable R, L, and C terms.

## Internal composition

RLC Combo is a composite phase-selective shunt. It can include any combination
of resistive, inductive, and capacitive child branches and builds one copy per
enabled phase. The branches share the same terminal voltage and their currents
are combined into the exported network injection.

General options control the R/L/C inclusion flags, phase mask, star connection,
and direct component values. Applying a structural change rebuilds the child
blocks while preserving surviving ports by semantic phase identity.

The default is a grounded-star, three-wire ABC block with R, L, and C enabled.

The `topology` option arranges the selected components in each phase (or
delta branch). `Parallel` is the default and keeps the original shunt
equations. `Series` connects the selected components one after the other, for
example R-L, R-C or R-L-C. A series block records its topology in the saved
model, so reopening it in the dynamic editor keeps the arrangement.

## Load-governed constant-impedance equivalent

A static Load can derive its EMT model from its own data instead of an
assigned template, like the built-in EMT load of PowerFactory ElmLod. Set the
Load property `emt_equivalent` (EMT category of the Load tables):

| Value | EMT model |
| --- | --- |
| `Template` (default) | The assigned EMT template, unchanged. |
| `Constant Z parallel` | Parallel R/L/C derived from the Load. |
| `Constant Z series` | Series R/L/C derived from the Load. |

With a constant-impedance option, every EMT run rebuilds the Load model from
its connection (all star types and Delta), active phases and per-phase P/Q,
sized at the solved power-flow voltage. The element kind is chosen per phase:
Q > 0 uses R-L, Q < 0 uses R-C and Q = 0 uses R, so one Load can mix them.
The EMT log reports the choice for each Load and phase.

As in PowerFactory and ParaEMT, the equivalent is a constant impedance fixed
at EMT initialization from the power-flow operating point. Changing P or Q
during the run, for example through a sign change of Q, does not switch the
elements; rebuild the EMT problem instead.

Only the selection is saved with the grid. The derived model is never saved,
nor are its R, L and C values, and it does not replace the Load's assigned
template or user EMT model. Returning to `Template` uses that model again
unchanged.

For an unbalanced Load, run a three-phase power flow: a balanced power flow
cannot supply the unbalanced operating point, so the EMT start would not be
periodic and the log warns about it. With a three-phase power flow, a floating
star uses the solved load neutral (`load_Vn`): each branch is sized at its
phase-to-neutral voltage, the neutral and branch states start from that
operating point, and the source is initialized with the power seen at the bus
terminal. Without a matching three-phase result the neutral starts at the mean
of the phase voltages, which is exact only for equal phase admittances. EMT rejects
a delta Load with fewer than two active phases and identifies the Load in the
topology error; opening it instead could invalidate the power-flow operating
point. NeutralStar is built through the same wrapper but is not yet verified,
because it needs a four-wire network.

With the per-phase voltage V and power S = P + jQ on the system base
(delta branches A-B, B-C, C-A use phases A, B, C):

$$
Z_{series} = \frac{V^2}{3\,\overline{S}}, \qquad
R_{par} = \frac{V^2}{3P}, \qquad
L_{par} = \frac{V^2}{3\,Q\,\omega}, \qquad
C_{par} = \frac{-3\,Q}{\omega V^2}
$$

The series branch inductance is Im Z / omega when Im Z > 0. When Im Z < 0, the
capacitance is -1/(omega Im Z). Inductor currents and capacitor voltages start
from the periodic power-flow phasor, so the run starts in steady state. The
delta branch voltage assumes 120-degree phase spacing.

Known limits:

* NeutralStar is not verified on a four-wire network.
* Delta sizing is exact only for 120-degree phase spacing.
* The derived model is held by the Load while a problem is built; build one
  EMT problem at a time for the same circuit.

## Interface table

| Category | Name | Meaning | Units |
| --- | --- | --- | --- |
| Terminal | `p` | Positive terminal | model-dependent |
| Terminal | `n` | Negative terminal | model-dependent |
| Parameter | `R` | Resistance | ohm |
| Parameter | `L` | Inductance | H |
| Parameter | `C` | Capacitance | F |

## Constitutive relations

$$
i_R = \frac{v}{R}, \qquad
\frac{di_L}{dt} = \frac{v}{L}, \qquad
i_C = C\frac{dv}{dt}
$$

Series topology:

$$
v = R\,i + L\frac{di}{dt} + v_C, \qquad \frac{dv_C}{dt} = \frac{i}{C}
$$

## How to use it

- Disable components that are not part of the physical shunt.
- Keep enabled component values inside their valid ranges.
- Match phases and connection type to the static topology before initialization.
