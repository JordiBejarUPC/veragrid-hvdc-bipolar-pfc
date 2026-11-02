# CMLD composite-load implementation handoff

## Reviewed source boundary

PSS/E 35.2 Model Library §9.6, printed pages 462–467, defines the ordinary
`CMLDBLU2`, `CMLDOWU2`, `CMLDZNU2`, `CMLDARU2`, and `CMLDALU2` records. Each has
133 ordered CONs, a scope identifier `I`, and a load identifier `LID` that may
be explicit or `*`. The suffix selects bus, owner, zone, area, or all-load
scope. The actual DYR form is a `USRLOD` wrapper, with `IC=12`, scope-specific
`IT=1..5`, two zero-valued internal-storage ICONs, 133 CONs, `NS=27`, `NV=146`
and a reserved ICON allocation of 48. The separate `ACMTxxU1` wrapper has
`IC=12`, the same scope selector, zero ICONs, 35 CONs, `NS=9`, `NV=29` and a
reserved ICON allocation of 16. These exact user-load contracts are now
parsed in the 35.2 profile; ACMT is still unbound.

The documented composition contains feeder and substation shunts, a transformer
and optional LTC, static voltage/frequency-sensitive load, electronic load,
three three-phase CIM6 motors (A/B/C), and one single-phase air-conditioner
motor (D). The sheet assigns the CIM6 and ACMT motor states separately and
includes undervoltage trips, restart timers, compressor stall behavior and
thermal protection. The implementation must retain the solved load point and
convert the internal load MVA base to system base for every component.

The ACMT algebraic P/Q characteristic and one thermal-protection channel are
now native internal components. The P/Q component
implements the two running voltage sections, the stalled `R+jX` impedance, and
the documented frequency multipliers in per-unit on the motor MVA base. Its
`Running`, voltage and frequency inputs are host ports. It does not implement
the full nine-state model, contactors, timers, UV relay, initial winding heat,
motor MVA-base calculation or CMLD power allocation, so no ACMT catalogue entry
or DYR binding is claimed. The thermal channel implements the two temperature
filters' state equation and the source linear trip-fraction curve; its host
must provide `I²Rstall` and the solved initial temperature.
The measurement-filter component implements the voltage and absolute-frequency
lags, exposing frequency deviation as `f_filtered - 1`. Positive source time
constants produce the two documented states; zero times reduce algebraically.
Its bus voltage/frequency ports still need wiring by the composite host.

For the host continuation, PSS/E 35.2 §9.1 (printed pp. 448–454) is the record
authority. It allocates filtered voltage/frequency, two temperatures, two UV
timers, A/B stall timers and B restart timer. The archived WECC April 2021
specification (pp. 11–17) confirms the A/B population split, persistent stall
for A, voltage-and-time restart for B, UV-trip fraction and temperature-based
thermal fractions. It describes generic CMPLDW UV timing as inverse-time,
whereas the PSS/E ACMT sheet labels its UV thresholds definite-time; keep the
PSS/E behavior for an ACMT binding until Siemens behavior resolves that
difference. See `sources/wecc_composite_load_model_specification_2021.pdf` and
`SOURCES.md`.

The 35.2 DGU2 names appear in the chapter overview, but their model sheets and
record allocation are inconsistent or absent in the supplied library; they
remain unsupported. Profiles 33.10, 34 and 36 have no reviewed layout here.

## Current implementation and next gates

- The 35.2 DYR parser recognizes the real CMLD `USRLOD` wrapper, validates its
  full allocation including reserved ICON count, preserves all 133 named
  constants and two internal ICONs, and retains the scope selector and
  explicit/wildcard `LID`. The restricted binding uses this wrapper path.
- A restricted 35.2 binding now attaches the native static branch for all five
  scope suffixes. It accepts only records with zero motor and electronic
  fractions, zero shunt/feeder/transformer terms, fixed unity transformer taps,
  disabled LTC and zero frequency coefficients. The source `PFS` must match the
  RAW load power factor, and the RAW bus must have positive solved voltage.
  Explicit and wildcard load IDs expand to exact RAW load identities; overlap,
  missing targets and existing load RMS models are rejected before attachment.
- The native static branch implements the documented P1/P2 and Q1/Q2 voltage
  curves. The accepted subset has zero frequency terms, although the component
  itself retains the frequency inputs for later supported configurations.
- The ACMT run/stall P/Q kernel, two measurement filters and thermal relay
  channel have focused equation tests. Host-owned running state, bus frequency,
  `I²Rstall` heat, timer/protection logic and A/B channel assembly are not yet
  connected. ACMT source records remain pending.
- This is not complete CMLD support. Records using any motor, electronic,
  feeder, transformer, LTC or frequency behavior remain unsupported. The
  composite host, feeder/transformer, electronic-load, three CIM6 motor and
  single-phase AC motor D branches, protections/timers, fraction allocation,
  and PSS/E load MVA-base semantics still need implementation and evidence.
- Next continuation: implement and initialize the ACMT states and protections,
  then connect the three CIM6 motors, static branch, and ACMT component through
  a full composite host. Add feeder/transformer/LTC and electronic branches,
  load MVA-base allocation, and source-accurate protections before broadening
  the DYR binding. DGU2 variants and profiles 33/34/36 remain unsupported.
