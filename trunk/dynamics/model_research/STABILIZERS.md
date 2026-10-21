# Dual-input ramp-tracking stabilizers

## PSS2A and PSS2B reviewed equations

Source record authority: supplied ModelLibrary 35.2 sections 3.8/3.9 and MODELS
33.10 sections 3.8/3.9. Independent check: downloaded simulator block diagrams;
application context: downloaded WECC tuning guidelines.

Each input passes through its washouts and optional transducer. Let their
outputs be A and B, with KS2 included in B. Ramp tracking acts on A + KS3*B.
The supplementary signal before gain/phase compensation is

`R(s)*(A + KS3*B) - B`, where
`R(s) = [(1+s*T8)/(1+s*T9)^M]^N`.

The M*N denominator memories must be constructed from the requested orders,
not left at a catalogue default. Source constraints are nonnegative M/N and
M*N <= 8. M=0 forces N=0; N=0 bypasses ramp tracking exactly. For positive
M/N, each repeated stage has one lead numerator and M denominator lags.

PSS2A has two output lead-lags and output clipping. PSS2B additionally clips
both raw inputs and has a third output lead-lag. Both initialize washout
memories from the selected steady measurements, so nonzero power/voltage
inputs produce zero initial stabilizer output.

## Structural branches and measurement scope

- First washout times are reviewed as positive. A zero second washout time
  bypasses that washout, rather than zeroing its signal.
- Zero transducer times are exact algebraic identities.
- Zero lead/lag pairs bypass the associated phase stage.
- Both models have six ICONs: two selector/remote-bus pairs, then M and N.
  M/N must not be misread as a third measured signal.
- Initial measurement support reuses rotor-speed deviation, machine-base
  electrical power, local voltage and remote AC-bus voltage. Frequency,
  accelerating power and voltage differentiation stay explicitly unsupported
  until their measurements have a reviewed native realization.
- These diagrams do not have the voltage-supervision port used by IEEEST/
  IEE2ST. Do not accidentally overwrite the second input with supervision.

## Implemented validation

Independent two-input frequency responses, order-dependent state counts,
nonzero-measurement initialization, exact bypasses, independent input/output
clipping, JSON persistence and coupled machine/exciter template/runtime
initialization. Versioned parsing checks all six ICONs and exact CON counts.

The native kernel and both import bindings are implemented. Independent tests
cover the checks above, including all admissible M/N order products and separate
input transfer functions. The catalogue builders retain their original three-port
speed/reference/power interface; import explicitly selects two measured ports.
Previously serialized declarative graphs are not rewritten by this change.
