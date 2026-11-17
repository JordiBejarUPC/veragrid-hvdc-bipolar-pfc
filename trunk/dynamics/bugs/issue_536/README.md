# Issue #536: unconstrained PF reactive-power reporting

Issue: https://github.com/eRoots-Analytics/VeraGrid/issues/536

Run from the repository root:

```bash
.venv/bin/python trunk/dynamics/bugs/issue_536/reproduce_unconstrained_q_reporting.py
```

The script builds two buses connected by one line. The remote PV bus has a
10 MW generator, a 0 MW battery and a 40 MW / 30 MVAr load. Both local controllers
request 1.1 pu voltage. The reference bus requests 1.0 pu.

It explicitly uses Newton–Raphson with `control_q=False`. It compares an ample
capability case (200 MVAr per controller) with a limited case (20 MVAr each).
It saves the limited case as `unconstrained_q_reporting.veragrid` for the GUI.
When opening that grid, disable reactive-limit control to reproduce the options.

## What is checked

- `results.converged`: numerical PF convergence.
- `results.Sbus[1].imag + load.Q`: total device Q required at the PV bus.
- `results.gen_q[1] + results.battery_q[0]`: total allocated device Q.
- `results.St[0].imag`: power leaving the PV bus through the line.
- Physical mismatch: `St.imag - (gen_q + battery_q - load.Q)`.

Issue #536 occurs when allocation clips device Q to their limits despite the
unconstrained network solution, leaving part of the solved Q unallocated.

## Observed on this checkout

Both cases converge and balance. The required output is 143.778515 MVAr,
allocated as 71.889257 MVAr to each local controller. The net bus and line
terminal powers are both +113.778515 MVAr, after the 30 MVAr load.

In the limited case, the reported device Q exceeds each 20 MVAr limit. That is
consistent with disabling reactive-limit control. The script does not force
clipping or emulate old code: issue #536 does not reproduce on this checkout.
An affected revision should print an unallocated-Q mismatch instead.

This case is separate from the parent folder's `control_q=True` local-load bug.

## Exact attached script and shunt extension

The original `reproduce_veragrid_unconstrained_q_reporting.py` supplied in
Downloads was run unchanged against this checkout. All three unconstrained
scenarios reconstruct Qbus = 52.547620127 MVAr with zero mismatch. Its final
assertion fails because it expects the historical mismatch to occur. The
`control_q=True` scenario also balances, within 4.5e-9 MVAr.

The original attachment contains generators, not shunts. Run the additional
shunt check with:

```bash
.venv/bin/python trunk/dynamics/bugs/issue_536/check_shunt_q_reporting.py
```

With reactive-limit control disabled:

| Shunt mode | Required Q injection (MVAr) | Reported Q injection (MVAr) | Missing Q (MVAr) |
| --- | ---: | ---: | ---: |
| Locked | 19.379472598 | 19.379472596 | approximately zero |
| QV droop | 19.379472598 | 19.379472596 | approximately zero |
| Continuous voltage control | 145.207200878 | 24.200000000 | 121.007200878 |

All three PF runs report convergence. Shunt results use consumption-positive
signs, so the table negates `results.shunt_q[0]`. The required injection is
independently calculated as line terminal Q plus the local load consumption.

The continuous case holds 1.1 pu voltage but reports only the original
susceptance contribution, 20 * 1.1^2 = 24.2 MVAr. Its actual voltage-controller
contribution is not reconstructed in the shunt result. This is a distinct
shunt reporting gap; the generator-only conclusion above does not cover it.
The saved `continuous_shunt_q_reporting.veragrid` contains that example.
