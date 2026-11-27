# J. Martí frequency-dependent EMT line

<!-- veragrid-block-introduction:start -->
**J. Martí frequency-dependent EMT line** represents passive network physics through resistance, inductance, capacitance, coupling, or switching topology. Its equations enforce voltage-current constitutive relations and therefore affect energy storage, damping, propagation, fault current, or grounding behavior.

## Typical use

- Use it to reproduce the electrical path between sources, converters, machines, and loads.
- Keep phases, terminal orientation, connection type, and SI/per-unit parameter bases consistent.
<!-- veragrid-block-introduction:end -->

The J. Martí line is a travelling-wave transmission-line model with
frequency-dependent modal propagation and characteristic admittance. It fits
rational functions to sampled line data and uses those fitted poles and
residues during the EMT simulation.

## Model workflow

1. Obtain frequency samples automatically from the line and its assigned tower
   or underground-cable template, or import compatible samples from an NPZ
   file.
2. Transform the phase-domain samples to modal coordinates.
3. Fit the characteristic admittance and propagation terms with vector fitting.
4. Evaluate sampled passivity-like checks on the fitted responses. These are
   diagnostics, not a passivity correction algorithm or a global certificate.
5. Keep the continuous fit with the physical line. Store discrete coefficients
   only when explicitly supplying a runtime override.

## Real physical realization

`build_jmarti_fit_bundle_from_frequency_samples(..., real_model=True)` selects
one real constant modal basis and real-system rational functions by default.
The reference frequency, sampling window and reciprocal relation
`Ti = Tv**(-T)` are retained. The current-transform columns are normalized and
rotated so that modal capacitance has zero imaginary diagonal (no artificial
modal conductance when phase conductance is zero); their real parts define
`Ti`, and `Tv` is derived from its inverse transpose. If modal capacitance is
zero, that rotation condition is vacuous and minimum-imaginary rotation is used.
This is still a constant-modal approximation, not a frequency-dependent phase
model or ULM.

The scalar Loewner pencil incorporates conjugate-mirrored interpolation data
and is expressed in real coordinates. Vector fitting uses real unknowns for
real poles and conjugate pole/residue pairs; direct and proportional terms are
real. Mirroring samples does not double the selected pole count: forced orders,
including odd orders, remain subject to the existing order/sample limits. A
rank-deficient real pencil or nonfinite extracted poles use stable real
frequency-grid starting poles with the same selected cardinality; a supplied
logger reports that initialization fallback. This does not promise recovery
from a nonfinite pencil before its SVD. Nonnegative grids retain their DC sample
in the data and pencil; only logarithmic starting poles use positive endpoints. This is an initial guess, not repair of source data,
passivity enforcement or modification of an already-declared model.

### Admissible construction of new propagation fits

This section describes the conservative all-pass-prefix construction. It is
no longer the physical default (see "Physical `Hres` construction"); it is
used explicitly through `contractive=True` and as the fallback when residue
correction cannot bound a fit. It constructs **new** `Hres` functions in a
conservative globally bounded scalar family. It does not change declared fits,
runtime overrides, discretization or dependencies. `Yc` retains its existing
real-system vector fit. A direct-term bound alone is insufficient: for example,
`2*a/(s+a)` has zero feedthrough but DC gain two.

For ordered negative real poles `-a_i`, each prefix product
`Q_k(s) = product((a_i-s)/(a_i+s), i=0..k-1)` is analytic on the right half-plane
and has modulus at most one there. The construction solves the original complex
least-squares objective for **signed real** weights in
`R(s) = w_0 + sum(w_k*Q_k(s))`, subject to `sum(abs(w)) <= 1`.
The resulting triangle bound holds throughout that half-plane, not just at
training frequencies. These atoms can have signed impulse responses; no
positive-kernel or complete-monotonicity premise is imposed on imported data.
This remains an explicit restricted approximation family, not a characterization
of every bounded-real function or a guarantee of a small approximation error.

The selected/forced number of pole/residue positions is retained. A real pole
grid spans the positive fitting band; a single-pole fit can reuse its real
Loewner location. The original VF pole identities are not retained in this
construction. Zero residues may reduce the **minimum effective degree**; no
artificial residues are inserted to hide that distinction. With the constant
term disabled, a common first low-pass section followed by all-pass sections
provides a strictly proper basis with the same sufficient bound. The
proportional term is necessarily zero, even when the general VF option allows
it. General VF settings still apply to the unconstrained mathematical path.

The optimizer uses real absolute-sum-ball projections, a 20,000-update ceiling
and a machine-precision stationarity test. Its interior working radius is a
roundoff guard, not permission for gain above one or a scientific fit-error
threshold. Iteration/convergence diagnostics refer to this construction when
it is selected. Before returning, exact rational triangular recovery reconstructs the atom
weights from the **actual canonical pole/residue coefficients**, including
export rounding. Python's standard-library `fractions.Fraction` preserves the
binary64 inputs exactly and avoids the dependency inflation of interval back
substitution at higher orders. The absolute-sum budget is exact; its float return
is rounded upward when necessary, so an excess smaller than one float ULP cannot
be rounded into acceptance. This check runs during offline construction, not in
the EMT recurrence. Its cost depends on order and coefficient bit complexity.
An unestablished or excessive bound is an error; the constructor never rescales
or clips an already fitted/stored model to pass. The existing sampled-passivity
report remains a separate finite-band diagnostic.

### Physical `Hres` construction (default)

The physical coordinator now builds `Hres` the way Marti and Gustavsen do,
and no longer uses the all-pass-prefix construction above by default:

1. Vector Fitting with relocated real/conjugate poles and a **strictly
   proper** response (`strictly_proper=True`: no constant or proportional
   term), so `Hres` vanishes at infinite frequency instead of keeping an
   out-of-band feedthrough. An earlier real fit with a feedthrough near 18 was
   accurate in band but amplified near the digital Nyquist frequency.
2. Passivity enforcement by residue perturbation (Gustavsen and Semlyen
   2001). `find_jmarti_unit_gain_crossings_hz` finds every frequency where
   `|Hres(jw)|` reaches a given level from the purely imaginary eigenvalues of
   the bounded-real Hamiltonian matrix of the real state-space realization, so
   the check covers all frequencies, outside the fitted band too.
   `enforce_jmarti_hres_passivity` keeps the poles, linearizes the gain at the
   peak of every band above `1 - passivity_maximum_hres_gain_tolerance`, and
   finds the smallest change of the response over the fitted samples with a
   quadratic program solved exactly through its nonnegative dual. It iterates
   until no band remains, raises `"JMARTI passivity enforcement did not
   converge"` otherwise, and rejects a fit with a proportional term or
   `|D| >= 1` with `"JMARTI passivity enforcement requires a proper fit with
   |D| < 1"`.

Because the trapezoidal (bilinear) discretization maps the imaginary axis onto
the unit circle, `|Hres(jw)| <= 1` for all `w` also bounds the digital
response. This scalar bound is not a `Yc` positive-real certificate or a
full-network stability theorem; terminal and temporal reference validation
remain necessary. For unbalanced or untransposed lines a constant modal
transformation leaves a residual error; EMTP and PSCAD use a phase-domain
(ULM) model in that case. The all-pass-prefix construction remains available
through `contractive=True` at the scalar builder.

**Fitting range.** The fitting band must extend well beyond the frequencies of
interest, as ATP (9 decades by default) and Gustavsen recommend: above the last
sample the rational fit is unconstrained. On the open 100 km reference, samples
stopping at 1 MHz let relocated poles at 2-5 MHz produce out-of-band gains of
2-6, which no small residue correction can remove. Extending the same physical
samples to 100 MHz gave bounded fits without any correction. Against both
reference resolutions, on the three development grids, the maximum terminal
error fell from 10.3-15.0% to 3.14%, the median from 1.34-1.47% to
0.90-1.15% and the 95th percentile from 5.0-5.5% to 3.11-3.12%. In the 4 ms
transient the RMS error fell in every phase; the maximum error fell at 1 us
but rose slightly for phase B at 0.5 us (0.0094 V against 0.0085 V). If
correction still fails for a mode (for example with a narrow stored sweep),
that mode falls back to the conservative construction and the workflow logs
"JMARTI Hres passivity enforcement failed; conservative bounded construction
used". The automatic sweep therefore defaults to 0.1 Hz to
100 MHz with 181 logarithmic samples (20 per decade). Existing templates keep
their stored sweep values. The remaining ~3.1% maximum at low frequency matches
the constant modal transformation discrepancy of this untransposed line.

The physical coordinator compares its nonnegative affine-delay proposal with a
nonnegative sampled phase-limit proposal by the same relative-L2 fitting
objective. The chosen delay's affine-intercept phase RMS is recomputed on the
existing effective delay window. Neither proposal certifies the exact physical
wavefront. A nonnegative delay preserves the scalar bound in exact arithmetic;
so does bilinear composition. This is **not** a finite-precision runtime proof,
positivity-real certificate for `Yc`, full-terminal passivity or full-network
stability theorem. Terminal and temporal reference validation remain necessary.

The generic mathematical builders `build_jmarti_modal_samples`,
`build_jmarti_mode_loewner_seed` and `build_jmarti_mode_vector_fit` retain
`real_model=False` defaults. Opt into the real branch explicitly when composing
those steps manually. The physical coordinator propagates its selection to all
three stages and requests the strictly proper, passivity-enforced construction
only for physical `Hres`. At the scalar builder, `strictly_proper=True` and
the all-pass-prefix `contractive=True` (requiring `real_model=True`) are
explicit options; both default to `False`. `real_model=False` at the
coordinator explicitly requests the unchanged unconstrained complex workflow. Source-category metadata never selects an
algorithm. Existing complex fit bundles and runtime overrides remain readable
and usable unchanged; opening a circuit never refits them.

A small positive-frequency error from an unconstrained complex fit does not
necessarily describe the real-output system: its negative-frequency response
can differ from the conjugate of its positive-frequency response. Compare the
realized phase-port response, not just scalar fit residuals. Conversely, real
coefficients and a real basis establish conjugate consistency, **not** physical
accuracy, broadband passivity or closed-loop stability.

The constant-real-transform construction follows the documented FD-model
approach in EMTP's [Line Model function](https://emtp.com/documents/EMTP-Documentation/doc/line-const/model.pdf)
and [Transformation matrices and Q-error indicators](https://emtp.com/documents/EMTP-Documentation/doc/line-const/transformation-matrices-and-qerror.pdf).
These references describe the method; no EMTP installation or numerical
comparison is implied.

## Fit diagnostics and validity

Pass a caller-owned `Logger` to `build_jmarti_fit_bundle_from_frequency_samples`
to collect preparation and fit diagnostics without changing the fit:

```python
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_fit_workflow import (
    build_jmarti_fit_bundle_from_frequency_samples,
)

logger: Logger = Logger()
fit_bundle = build_jmarti_fit_bundle_from_frequency_samples(
    samples=samples, options=options, logger=logger,
)
# Inspect logger.entries and fit_bundle before installing the declaration on Line.
```

Adding or omitting a logger does not change the selected numerical policy;
there is no implicit console output, scientific acceptance threshold or repair
of declared coefficients. The lower-level
`build_jmarti_fit_bundle` and `estimate_jmarti_mode_delays` also accept the optional
logger. The log is not a second persisted model: the numerical diagnostics
remain in their existing fit-bundle records.

| Diagnostic | Interpretation |
| --- | --- |
| Fitted band and modal reference | Distinguishes the requested modal reference from its nearest actual frequency sample. Results outside the fitted band are not validated by the fit. |
| Modal decoupling | Reports the maximum residual coupling of Z and Y over the sampled band. Exceeding the existing configured warning tolerance (default `1e-2`) warns; it does not reject or change the model. |
| Rational fit | Reports relative RMS/maximum error, iterations, convergence and pole stability for each target and mode. No universal fit-error acceptance tolerance is assumed. A stable fit can still be inaccurate. |
| Delay window | If fewer than two samples fall inside the requested window, the existing estimator uses the full fitted band and records the fallback. |
| Sampled passivity-like checks | Reports the check band, sample count, configured workflow tolerances, extrema and failed checks. An absent report is explicitly marked not evaluated. |

The modal basis is constant across the fitted band. Residual off-diagonal terms
are an approximation, not evidence of exact decoupling at every frequency.
Non-convergence, unstable poles and failed sampled checks are warnings for the
caller to assess, not silent changes to the declared fit. Passing a finite set
of scalar checks does **not** prove broadband multiport passivity, physical
accuracy of the source data, or correctness outside the sampled band. The
only correction applied is the scalar `Hres` gain enforcement described in
"Physical `Hres` construction"; `Yc` and full multiport passivity are not
enforced.

For independent comparison, match physical matrices, units, terminal-current
orientation, excitation, initial conditions and numerical resolution first.
Compare the physical frequency-domain response, rational approximation and
time-domain discretization separately. Open-source tools are the current
comparison target; no EMTP/PSCAD numerical comparison or external certification
has been completed.

## Sample-source provenance

`get_sample_source()` on frequency samples, modal samples and the fit bundle
identifies the acquisition route actually used. Frequency subsetting and fitting
preserve this enum value without retaining another copy of the source model.

| `JMartiSampleSource` | What is known |
| --- | --- |
| `Unspecified` | Direct/manual samples or an older native fit without source metadata. Do not infer a physical source from fitted numbers. |
| `OverheadGeometrySweep` | Nonempty overhead conductor geometry was evaluated at each frequency using the existing Z/Y calculators. This does not certify that every high-frequency effect is represented. |
| `NominalPhaseRlgc` | A phase-matrix template without conductor geometry was extrapolated as constant RLGC from nominal data. |
| `SequenceRlgc` | Nominal sequence parameters were extrapolated into an ABC RLGC sweep. |
| `UndergroundSequenceRlgc` | Underground nominal sequence parameters were extrapolated; this is not a geometric broadband cable or sheath/grounding calculation. |
| `ImportedFrequencyMatrices` | Matrices were imported through the NPZ loader. Their underlying electromagnetic model is not known from the file's matrices alone. |

The enum is defined with the canonical records in
`VeraGridEngine.Devices.Branches.jmarti_line_data`. It records an acquisition
category, not a reproducibility recipe, input-data certificate or validation
status. In particular, a 60 Hz cable reference does not establish broadband
validity. Keep the original source assumptions and comparison evidence separate.

## Native line data

Each `Line` has its own `jmarti_data` owner. Its `fit_bundle` holds the continuous
fit and diagnostics; its `runtime_override` holds explicitly declared discrete
coefficients. `Line.copy()` makes an independent copy of both declarations.
Installing another line's owner, including when merging a circuit delta, also
copies its declarations: later edits to either line do not affect the other.
Copying a symbolic block does not copy the physical data, and assigning,
clearing or deleting a symbolic EMT template does not replace either declaration.
Scalar settings for building the symbolic model remain on the block. Edits do
not automatically refit, rescale or discard a declared source. If the physical
line changes, check that the declaration still applies and replace it explicitly
when needed.

**Attachment API change:** The former block-based helpers and properties have
been removed. Pass the physical `Line` to `set_jmarti_line_fit_bundle` or
`set_jmarti_line_runtime_data`, and use `get_jmarti_line_fit_bundle` or
`get_jmarti_line_runtime_data` to read the declared values. The four helpers
are available from both `JMARTI_Sim` and `JMARTI_Sim.jmarti_runtime`. Pass
`None` to either setter to clear only its own slot. Existing data-class import
paths remain compatible and refer to the same classes.

An explicit runtime override takes precedence over the continuous fit. A
runtime with the same time step uses the declared override directly; otherwise
it derives coefficients for its own time step without modifying the override
or falling back to the fit. With only a fit, discretization is also local to the
runtime. If neither source is declared, initialization reports:
`JMARTI line '<name>' requires a fit bundle or a runtime override on the physical line`.

JMARTI declarations are persisted only in native `.veragrid` archives. Legacy
SQLite and other legacy table exports omit `jmarti_data` and do not preserve
the fit or override. Reopening a native circuit restores these declarations
without the original NPZ or frequency samples. A reopened line can build its EMT runtime from those
declarations and its saved symbolic model; no reinjection is needed. Solver
histories, caches and automatically derived runtime coefficients are not saved
as declarations.

The native writer emits version **2**. The root still has exactly `version`,
`fit_bundle` and `runtime_override`; both data slots can independently be `null`.
A version-2 fit requires the serialized `sample_source` enum value. The reader
also accepts strict version-1 records without that field and restores their
source as `Unspecified`; saving them writes version 2 explicitly. Older
version-1-only readers cannot read version 2. Unknown source tokens, a missing
source in version 2, or an extra source field in version 1 are invalid, not
silently downgraded. A legacy line without `jmarti_data` opens with both slots empty. A present but invalid record
is rejected with a `ValueError`; parsing does not partially replace either slot,
recompute coefficients or enforce passivity. If the in-memory declaration is
structurally invalid, native saving rejects it before replacing the destination
archive and does not repair or alter the installed data.

| Record | Fields |
| --- | --- |
| `fit_bundle` | `frequency_hz`, `line_length_m`, `phase_labels`, `modal_transform`, `modal_transform_inv`, `reference_frequency_hz`, `decoupling_error_z`, `decoupling_error_y`, `mode_delays`, `yc_fits`, `hres_fits`, `passivity_report`, `sample_source` (version 2 only) |
| Mode delay | `mode_index`, `tau_s`, `rms_phase_error_rad` |
| Rational fit (`yc_fits` / `hres_fits`) | `mode_index`, `target_name`, `poles_s`, `residues`, `constant_term`, `proportional_term`, `fit_error_rms`, `max_relative_error`, `iterations_completed`, `converged`, `stable` |
| `passivity_report` (nullable) | `frequency_hz`, `mode_reports` (ordered by the original declaration, including entries for both targets) |
| Passivity entry | `mode_index`, `target_name`, `minimum_real_part`, `maximum_gain`, `minimum_real_frequency_hz`, `maximum_gain_frequency_hz`, `passes_real_part_check`, `passes_gain_check` |
| `runtime_override` | `time_step_s`, `line_length_m`, `phase_labels`, `modal_transform`, `modal_transform_inv`, `reference_frequency_hz`, `mode_data`, `discretization` (`Zero-order hold` or `Trapezoidal`) |
| Runtime mode | `mode_index`, `tau_s`, `delay_step_count`, `residual_delay_s`; for each of `yc_` and `hres_`: `poles_s`, `residues`, `constant_term`, `proportional_term`, `alpha`, `beta` |

Complex scalars and arrays use separate `real` and `imag` fields; the array
components must have the same shape. Real and complex components use finite
JSON numbers or the exact nonfinite tokens `"nan"`, `"+inf"` and `"-inf"`;
versions, counts and indices require JSON integers. Bare JSON `NaN` and
`Infinity`, booleans in numeric fields, missing or unexpected fields, and
inconsistent mode counts, indices or array shapes are invalid.

## Characteristic relations

JMARTI freezes the voltage basis $T_v$ from the right eigenvectors of $ZY$ at
one reference frequency. The reciprocal current basis is $T_i=T_v^{-T}$
(ordinary transpose, not conjugate transpose). Thus $V=T_v V_m$,
$I=T_i I_m$, and $V^T I=V_m^T I_m$. The phase impedance and admittance
samples are projected as $Z_m=T_v^{-1}ZT_i$ and $Y_m=T_v^T YT_v$.

For each nondegenerate mode, the forward propagation constant is the
principal root $\gamma=\sqrt{Z_mY_m}$. The sign of the characteristic
admittance $Y_c=\pm\sqrt{Y_m/Z_m}$ is chosen so that $Z_mY_c=\gamma$;
independent principal roots need not satisfy this identity in a complex basis.

In each mode, with both terminal currents oriented into the line, the
outgoing voltage waves $a_f,a_t$ satisfy

$$
V_{m,f}=a_f+H a_t,\qquad V_{m,t}=a_t+H a_f,
$$

$$
I_{m,f}=Y_c(a_f-H a_t),\qquad I_{m,t}=Y_c(a_t-H a_f).
$$

Here $H$ includes the modal propagation delay. In the phase-domain runtime,
voltage-wave propagation uses $T_v\operatorname{diag}(H)T_v^{-1}$, whereas
characteristic admittance uses $T_i\operatorname{diag}(Y_c)T_v^{-1}$.
For an orthonormal real basis $T_i=T_v$; in general, the two bases differ.

## Special settings

The Special settings tab contains the complete former creation-dialogue
configuration: phases, sample source, nominal and sweep frequencies, imported
sample path, vector-fitting orders and tolerances, iteration limits, weighting,
stability enforcement, delay handling, and passivity tolerances. Applying the
dialogue reconstructs the model from these values.

## Interface table

| Category | Name | Meaning | Units |
| --- | --- | --- | --- |
| Input | `vf_X` | From-terminal phase voltage | V or p.u. |
| Input | `vt_X` | To-terminal phase voltage | V or p.u. |
| Output | `net_conn_if_X` | From-terminal network current | A or p.u. |
| Output | `net_conn_it_X` | To-terminal network current | A or p.u. |

The default topology is ABC without neutral. Enable neutral only when the
connected network and line data both provide a neutral conductor.
