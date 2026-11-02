# PSS/E CIM5, CIM6 and CIMW load motors

## Source contract

PSS/E 35.2 Model Library §§9.2–9.4 defines one `IT` ICON and respectively
19, 23 and 21 ordered CON fields. `RA`, `XA`, `Xm`, `R1`, `X1`, `R2`, and
`X2` describe the stator, magnetizing branch and rotor cages. A single-cage
machine is selected only when both `R2` and `X2` are zero. `MBASE=0` means
`PMULT * MW load`; otherwise MBASE is the motor base. `H` and torque are on
that motor base. CIM5 has constant online torque initialized from the solved
operating point and `TNOM` only for starting. CIM6 takes `A`, `B`, `D`, `E`,
and `C0` directly. CIMW computes `C0` from its initialized speed and is not
valid for motor starting. All three records also define undervoltage pickup
(`VI`, `TI`) and breaker delay (`TB`) in cycles. The model suffix determines
the load scope (bus, owner, zone, area, or all loads).

The direct 35.2 record schemas exist in `src/VeraGridEngine/IO/raw/versioned/v35/dyr.py`.
The DYR-to-RMS binding is restricted to release 35.2; release 36 remains gated
pending matching equation and data-layout evidence.

## Equation mapping evidence

Archived OpenIPSL PSS/E source at commit
`9a595ebfe42696650108dbaa47b112cf7afb24e1` resolves the circuit mapping and
provides executable CIM5/CIM6 equations. The source files and BSD 3-Clause
license are in `sources/openipsl_psse_cim/`. Its Type A and Type B reductions
define `Ll=XA`, `Ls=XA+Xm`, and `Lp=XA+X1*Xm/(X1+Xm)`. For a double-cage Type A
motor:

```
Lpp = XA + X1*Xm*X2/(X1*X2 + X1*Xm + X2*Xm)
Tp0 = (X1 + Xm)/(2*pi*f*R1)
Tpp0 = (X2 + X1*Xm/(X1+Xm))/(2*pi*f*R2)
```

For Type B:

```
Lpp = XA + Xm*(X1+X2)/(X1+X2+Xm)
Tp0 = (X1+X2+Xm)/(2*pi*f*R2)
Tpp0 = ((X1+Xm)*X2/(X1+Xm+X2))/(2*pi*f*R1)
```

When both second-cage values are zero, both types use `Lpp=Lp`,
`Tp0=(X1+Xm)/(2*pi*f*R1)`, and the source's `Tpp0=1e-7` reduction. The same
source defines the five-state two-cage equations, two-point saturation curve,
motor-base `P/Q` conversion, and distinct CIM5/CIM6 torque laws. This is now
enough to implement the electrical and mechanical model without inferring the
PSS/E circuit from the generic induction-machine paper.

The PSS/E manual's §9.2–9.4 DYR layout is retained in
`../../File_formats_docs/PSSE docs/DOCS 35/ModelLibrary.pdf`. PowerWorld's public
CIM5 diagram independently documents the motor-base reduction and the
network-interface shunt used to reconcile initial Mvar; its CIM5 PDF and online
motor-starting note are archived as `sources/powerworld_cim5_load_characteristic.pdf`
and `sources/powerworld_motor_load_starting.html`.

## Implementation gaps

- A new PSS/E-specific RMS builder now implements Type A/Type B circuit
  reduction, the five-state saturated two-cage equations, CIM5/CIM6/CIMW
  torque laws, PSS/E cycle-based undervoltage timer/breaker sequencing, and
  motor/system base scaling. CIMW `C0` is calculated from the initialized
  speed with `calculate_cimw_c0`; CIM6 retains its independent `C0` input.
- The builder accepts a solved operating-point tuple and seeds the five
  electrical/speed states, online torque `To`, and Mvar-difference admittance
  from it. The release 35.2 adapter computes that tuple per matched load from
  RAW solved voltage/P/Q, resolves `MBASE` or `PMULT * PL`, derives CIMW `C0`,
  and stages templates before assignment.
- The adapter expands all five documented scope suffixes and explicit or
  wildcard load IDs to exact native load codes. It rejects missing/ambiguous
  matches and overlapping records, and records successful target IDs in the
  conversion ledger. Integration tests cover all 15 model/scope names and
  wildcard expansion.
- The model's undervoltage and delayed-breaker behavior is attached for
  `VI > 0`. PSS/E's reserved relay action/trip ICONs are not DYR fields; their
  simulator-specific actions are not claimed equivalent.
- Release 33/34/36 layouts and source runtime equivalence remain unreviewed.
  The nonlinear operating-point solve can reject a valid but difficult motor
  case when none of its speed-seed attempts converges; such records remain
  unresolved instead of receiving an uninitialized template.

## Next implementation step

Use PSS/E motor-starting documentation to separate online initialization from
starting-mode `TNOM`/`C0` behavior, then add source-trajectory comparisons if a
licensed PSS/E or equivalent reference runtime is available. Keep the release
35.2 scope explicit until matching evidence is reviewed for 33, 34 and 36.
