# Rational electrical-power damping and speed regulation

## Evidence and release contracts

IVOST and IVOGO each have twenty-one-CON direct records without ICONs in the
supplied 33.10 and 35.2 libraries. The matching order is K1, A1, A2, T1, T2,
MAX1, MIN1, K3, A3, A4, T3, T4, MAX3, MIN3, K5, A5, A6, T5, T6, MAX5, MIN5.
Profile 34 inherits that unchanged order; 36 remains provisional. Sources are
33.10 sections 3.4/7.28 and 35.2 sections 3.4/7.31. Their complete mathematical
figures distinguish bounded first/second stages from an external final limiter.
The archived NEPLAN stabilizer/governor guides provide independent parameter
context. Their identical CON count does not make these two controllers aliases.

Bounded positive-coefficient stages normalize to the elementary mathematical
lead-lag diagram in PAGV2 35.2 section 24.8. No implementation-program examples
or third-party model code were copied. The independent numerical reference
[Cui, Zhang, Milano and Li (2020)](sources/cui_2020_antiwindup_pi_numerics.pdf),
[arXiv:2005.05430v1](https://arxiv.org/abs/2005.05430v1), explains why conditional
PI limiting can chatter or deadlock depending on integration method and
convergence settings. It is numerical-analysis evidence, not a vendor model
specification or proof of source-runtime equivalence.

## Shared physical stages

Each stage has transfer `K*(A+s*L)/(B+s*T)`. Positive A/B normalize to gain
K*A/B, numerator time L/A and denominator time T/B. The first two stages use
bounded output-tracking recovery; the last clips an unrestricted linear filter.
This distinction preserves different saturated-memory trajectories.

A=0 with positive B is a washout. In a finite state coordinate,
`raw=K*L/T*u+z`. Output tracking uses `dz/dt=-B*y/T`, with y the bounded output;
an external limiter instead feeds back the unrestricted raw output. Actual
initial power is canceled by `z0=-K*L/T*u0`, giving zero steady washout output.
A pure integrating denominator B=0 requires guaranteed zero steady input.
A pure integral uses directional stops only for the tracked stages; the final
externally limited integrator remains free to wind up. Positive-lead PI tracking
and zero-origin constant cancellation are available as explicitly defined native
mathematical variants, without claiming undocumented source compatibility.

Signed gains, nonnegative A/B/time coefficients and limits straddling zero are
reviewed. Improper zero-denominator transfers and a denominator vanishing
identically are rejected. Exact zero/static stages add no artificial pole.
Structural zero/nonzero selections are made when building the graph; changing a
structural zero into a nonzero coefficient requires rebuilding that template.

### Source restrictions beyond native mathematical capability

The adapter explicitly declines three configurations until their source-specific
initialization or limiter convention is established:

- A=B=0 zero-origin cancellation, which can leave an unspecified source memory.
- Zero-gain free-integral source stages with an unspecified retained initial load.
- Integrating B=0, positive-lead PI degenerations in the first two bounded stages,
  where tracking and conditional anti-windup are different nonlinear models.

Those records remain typed and retained; the complete machine assembly is blocked.
Negative A/B/time coefficients and unbalanced nonzero steady integral input are
also outside the reviewed domain. Native mathematical capability is not silently
promoted to a source-compatible binding. Vendor switching-boundary/trajectory
comparisons remain unverified.

## IVOST: electrical-power damping

The single input is PELEC, and the single output is VOTHSG supplementary voltage.
The native host connection uses the machine bridge's system-base electrical
power directly, matching the supplied direct PELEC diagram; no implicit
machine-base gain is added. The supplied DEGOV1 figure explicitly shows the
SBASE/MBASE factor when such conversion is required. Initial electrical power is
frozen once from that same measurement, not updated as a live bias cancellation.

Washout chains start with zero auxiliary output. Stable finite-DC chains preserve
their actual nonzero steady auxiliary voltage. Subsequent integrating stages are
allowed only after an upstream structure guarantees zero steady input. Their
natural stabilizer initialization is zero stored output. The actual resulting
bias is included by the receiving exciter in its reference initialization.

## IVOGO: backward-balanced turbine power

Absolute shaft speed opposes an absolute speed/load reference. Equilibrium is
solved backward from actual turbine power: stable stage DC gains determine the
preceding demand; an integral stage stores the required load and forces zero
upstream input. A final washout without downstream load-holding integration
cannot sustain nonzero power and is declined. Multiple integrators and exact
static native reductions retain their own explicit initialization behavior.

Three frozen initial-demand parameters use the actual symbolic runtime
coefficients, so startup does not embed stale copies of gains. A proportional
chain gets its required steady reference offset. An integral chain holds load
without inventing a steady speed error. Capabilities must admit all intermediate
operating points. The source binding freezes turbine power from initial machine
torque times initial speed, divided by the machine/system MVA ratio.

Native outputs separate mechanical power and torque. Torque is power divided
by actual positive shaft speed. The importer connects that torque output to the
native machine torque port and applies MBASE/SBASE exactly once. This preserves
mechanical units off nominal speed instead of reusing a power signal as torque.
Positive shaft speed is part of this RMS model's domain.

## Validation

Independent analytic transfer products cover signed gains, stable stages,
washouts, pure integrators and native positive-lead PI variants. Checks preserve
nonzero DC auxiliary bias, distinguish tracked/external integral stops and reject
unbalanced startup. Governor tests place the balancing integrator in each stage,
check backward load balance, retain a native disabled integral's stored load and
verify power/torque separation off nominal speed. Source tests cover early/modern
layouts, stored/cloned complete machines and a loaded-network vectorized RMS run
with three deferred initial-demand parameters. Three explicit source-degeneration
rejection cases verify whole-machine inhibition. Catalogue persistence and editor
registration are checked separately. These are focused family checks, not a
whole-suite run or a vendor executable comparison.
