# Source-level corrections to case diagnostics

## case24_7_jb: incomplete AC/DC conversion

The original file is a MatACDC three-zone case. It contains `mpc.dcbus`
(7 buses), `mpc.dcconv` (7 converters), and `mpc.dcbranch` (7 branches),
in addition to the AC matrices. The canonical MAT file retains these fields,
but the current benchmark's numeric adapters build only the AC bus, generator,
and branch matrices. Standard `rundcopf` is also not a MatACDC converter model.

The apparent isolated two-bus zone with 140 MW minimum generation is therefore
an artifact of the incomplete benchmark model. Its infeasibility must not be
reported as proof that the original AC/DC case is infeasible. All current
case24_7_jb results require this qualification until the DC/converter subsystem
is represented consistently in all compared tools.

## pglib_opf_case1803_snem: zero reactance is in the source

The original `mpc.branch` matrix contains the following active branches:

| Original buses | R (p.u.) | X (p.u.) | Source file line |
|---|---:|---:|---:|
| 101–10008 | 8.02335494106e-06 | 0.0 | 4813 |
| 101–10009 | 0.000996808510195 | 0.0 | 4816 |

Their canonical zero-based branch rows are 2498 and 2501. Internal bus
renumbering changes endpoint IDs to 97–1704 and 97–1705, respectively, but does
not change reactance. The observed PyPSA error is in angle reconstruction
(`numpy.linalg.pinv`, SVD did not converge). Zero reactance is a supported
leading explanation from the input, not a conversion-introduced zero; a
controlled treatment of those branches is still needed to prove causality.
