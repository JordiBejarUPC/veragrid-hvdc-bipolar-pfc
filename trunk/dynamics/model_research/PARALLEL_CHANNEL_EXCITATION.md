# Parallel-channel static excitation

## Evidence and bounded-stage derivation

The supplied 33.10 section 6.59 and 35.2 section 6.77 define matching ST5B
records with eighteen CONs and no caller-supplied ICONs. Their full physical
diagrams show three parallel two-stage channels, high/low input gates and an
explicit channel selector. The archived NEPLAN exciter guide pages 143–144
provides independent physical context. The publisher's
[ST5B/ESST5B diagram](sources/powerworld_esst5b_st5b_diagram.pdf) is also archived;
the initially guessed ST5B page URL failed and is recorded in SOURCES.md.

The non-windup stage behavior is established by the mathematical block diagram
in supplied PAGV2 35.2 section 24.8, figures 24.37/24.38, printed page 536.
Only the mathematical diagrams were used; following implementation-program
examples were not consulted or copied. Native code is independently written.
For positive lead L and denominator time T:

`y=clip((L/T)*u+(1-L/T)*x,lower,upper)`

`dx/dt=(y-x)/L`.

Without clipping this reduces algebraically to `(1+s*L)/(1+s*T)`.
During clipping, memory follows the bounded output with time L. It is **not**
a regular unrestricted lag followed by an external limiter, and it is not a
conditional freeze of ordinary lead-lag memory. This resolves a previously
recorded ambiguity and is implemented once in ControlRealization.bounded_lead_lag.
Zero lead becomes a bounded ordinary lag; both zero times give a static limiter.
A positive lead with zero denominator is rejected as an improper transfer.

## Native channels, selection and field capability

Reference minus sensed voltage enters the UEL high gate, then the OEL low gate.
PSS adds after those gates. The resulting common input continuously drives all
three channel cascades, each with its own numerator/denominator times and each
stage bounded at VRMIN/KR and VRMAX/KR. The six memories continue evolving even
when their channel is inactive. Ordinary regulation selects channel 1; strict
UEL takeover selects channel 2; strict OEL takeover selects channel 3 and has
priority if both take-over requests conflict. Exact equality retains the
upstream channel.

KR scales selected demand before a separate VRMIN/VRMAX clip. KC*IFD subtracts
from that forcing before the final output lag. Its field capability is the
**actual terminal magnitude** times VRMIN/VRMAX, independently of compensated
sensed voltage. A final moving capability clip preserves available field during
terminal collapse while the lag memory retains continuous recovery dynamics.

With positive times there are eight states: sensing, six channel memories and
field-command memory. Zero compensation pairs remove memories exactly. At
steady state all channels start at `(EFD0+KC*IFD0)/KR`; reference includes actual
PSS bias. Initial field/current/sensed/terminal operating points are distinct.
Fresh templates expose seven inputs and six outputs, including both pre-gate
signals and all three channel outputs. Saved serialized graphs are not rewritten.

## Import boundary

Supplied 33/35 constant orders match; 34 inherits that contract and 36 remains
provisional. Source parameters are TR, TC1, TB1, TC2, TB2, KR, VRMAX, VRMIN, T1,
KC, TUC1, TUB1, TUC2, TUB2, TOC1, TOB1, TOC2, TOB2. KR must be positive, loading
and times nonnegative, capabilities ordered and each compensation pair proper.

Absent limiters connect to their exact moving pre-gate signals. An actual
compatible MNLEX controller connects to the high-gate input with its own
voltage-control units. A stored/cloned full-machine operating-point check with
nonzero PSS/UEL bias confirms that path. The earlier blanket refusal of actual
MNLEX take-over combinations was lifted; initial gate/capability feasibility
remains required, as for every limited controller. Source provenance and outcomes
remain in PsseCircuit.conversion_report rather than device attributes.

ST5C is now reviewed for the supplied 35.2 section 6.78: eighteen CONs and
OEL, UEL ICONs in that order, each one for signed reference summation or two
for takeover. Earlier profiles are not backfilled; 36 inherits provisionally.
The independent [MathWorks description](sources/mathworks_st5c_reference.html)
explains dedicated-channel switching at alternate takeover locations; the
[EMTP specification](https://emtp.com/documents/EMTP-Documentation/doc/toolboxes/exciters-governors/exciter-st5c.pdf) confirms the two physical
locations. These independently support the interpretation that summed signals
change common demand without selecting a limiter channel. Only a strict gate
winner selects its dedicated channel, with OEL priority when both win.

The shared native kernel retains all continuously evolving bounded memories.
Reference initialization subtracts actual summed limiter and supplementary
biases. Missing summed inputs are zero; missing gates follow moving pre-gate
demand. A compatible real MNLEX controller is wired for either UEL location.
Four independently calculated disturbed channel selections and eight stored/
cloned actual-machine equilibria cover all four location pairs. No additional
SCL port or undocumented source ICON is invented from broader implementations.

Similarly, resolving this elementary block does not establish the separate
AC6A/ESAC6A state-realization difference by itself.

## Focused evidence and limits

Checks independently verify the bounded stage's linear transfer for numerator
shorter/equal/longer than denominator, clipped-memory tracking and exact zero
reductions. Three-channel checks verify ordinary transfer, four take-over
combinations including conflicting requests, evolving inactive memories and
immediate terminal-capability collapse. Actual-machine checks cover early/modern
records, stored/cloned graphs, nonzero supplementary bias and moving absent-gate
bypass. A separate full-machine check connects an actual compatible minimum limiter. Catalogue
persistence and editor-safe interfaces are maintained with the new physical ports.
Vendor executable switching trajectories and exact tie/boundary comparisons
remain unverified; no blanket source-runtime equivalence is claimed.
