# Investigation of OpenDSS short-circuit differences

These experiments use OpenDSS-C 10.0.0.1 and the VeraGrid phase-domain solver
with a three-phase prefault power flow. Inputs and raw exports are retained in
the case folders. `veragrid_phases.csv` is the VeraGrid result from the
corresponding feeder benchmark; currents are kA and angles are degrees.

From the repository root, regenerate the OpenDSS exports with:

```bash
.venv/bin/python benchmarks/opendss_comparison/investigations/short_circuit/run.py --opendss /path/to/OpenDSSC
```

The runner executes the copied DSS scripts and overwrites their output CSVs;
it does not run VeraGrid. The OpenDSS tests use saved references and do not
require the executable. Do not mix the resulting numbers with an IEC 60909
calculation: these are specific power-flow and fault-study models.

## Four-bus Y-Y case: fault-study state

At bus n4, after the original constant-PQ power flow, OpenDSS's first
`mode=faultstudy` solve reports 4.638 kA for the maximum three-phase fault
current. Repeating `solve` in the same fault-study mode reports 4.841 kA on
both the second and third solves. VeraGrid reports 4.841 kA. An explicit
three-phase 0.0001 Ω fault in OpenDSS snapshot mode gives phase currents
4.43927, 4.84036 and 4.37951 kA; VeraGrid gives 4.43985, 4.84086 and
4.37978 kA with a near-bolted phase fault.

| Load configuration | OpenDSS first fault study, max 3-phase (kA) | OpenDSS explicit fault, max phase (kA) | VeraGrid max phase (kA) |
| --- | ---: | ---: | ---: |
| Original constant P/Q | 4.638 | 4.84036 | 4.84086 |
| Constant impedance | 4.841 | 4.84036 | 4.84086 |
| Disabled | 4.841 | 4.84051 | 4.84086 |

The explicit fault uses 0.0001 Ω, while the VeraGrid three-phase benchmark
requests 1e-8 Ω and applies its 1e-8 pu minimum. The small impedance difference
and export precision matter when comparing the last digits.

This demonstrates a state-dependent difference between the first and later
OpenDSS fault-study solves for this case; it does not identify a confirmed
defect in a particular OpenDSS function. In this example the explicit fault
and the repeated study support the VeraGrid three-phase result. The original
benchmark's first-solve comparison is not a like-for-like validation.

For unbalanced faults, load response also matters. With the original load,
the explicit OpenDSS phase-A ground fault is 3.33033 kA versus 3.42861 kA in
VeraGrid. With the load changed to constant impedance, the same comparison
is 3.33951 versus 3.33797 kA. OpenDSS snapshot power-flow applies its load
voltage limits during the fault; VeraGrid's fault study linearizes constant-PQ
loads at the prefault voltage. These are different models, not evidence that
either answer is a more accurate representation of a real load.

## IEEE 13-bus: controls and fault-study state

The original master executes a `solve` with regulators enabled before the
benchmark disables controls. The importer does not execute the controls, so
the imported regulator taps remain at their initial settings. At bus 680:

| Setup | OpenDSS first / second three-phase (kA) | VeraGrid (kA) | Maximum power-flow voltage difference (pu) |
| --- | ---: | ---: | ---: |
| Original master | 4.498 / 4.510 | 4.27021 | 0.06441 |
| Controls disabled before the master's first solve | 4.253 / 4.282 | 4.27021 | 0.00879 |

The fixed-control variant changes only control mode before the active solves.
It reduces the first-study three-phase difference from 5.1% to 0.4%, and the
second-study difference to 0.3%. Other import and model differences remain.
For the fixed-control variant, OpenDSS's explicit phase-B ground fault is
2.33298 kA; VeraGrid gives 2.36856 kA. This remaining 1.5% difference needs
further isolation before assigning it to either solver.

## IEEE 37-bus: reference rounding

At bus 799r the OpenDSS first / second fault studies report 3.445 / 3.459 kA
for the maximum three-phase fault, versus 3.45941 kA in VeraGrid. The fault
study exports only whole amperes: its ground-fault value is printed as 2 A.
Explicit OpenDSS phase-to-ground faults export 2.19144, 2.26952 and 2.25703 A.
The corresponding VeraGrid maximum is 2.25569 A, about 0.6% below the
explicit OpenDSS maximum. The former 12.8% figure was dominated by the
rounded 2 A reference, not a 12.8% demonstrated error.
