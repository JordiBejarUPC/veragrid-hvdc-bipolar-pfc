# Reactive-limit handling with a local load

Run from the repository root:

```bash
.venv/bin/python trunk/dynamics/bugs/pv_q_limit_local_load/reproduce_pv_q_limit_local_load.py
```

The script creates two buses, one line, a reference generator, a PV generator
and a local load. It saves the loaded case as `pv_q_limit_local_load.veragrid`.

The PV generator requests 1.1 pu voltage and has Q limits of -10 to +20 MVAr.
Its active output is 10 MW; the load consumes 40 MW and 30 MVAr.
The script explicitly selects Newton–Raphson with reactive-limit control enabled.
For GUI reproduction, open the saved grid and select those same PF options.

At the upper Q limit, the expected net injection at the loaded bus is:

```text
Qgenerator - Qload = 20 - 30 = -10 MVAr
```

On the affected code, PF reports convergence but the line terminal and reported
bus injection are +20 MVAr. Device powers therefore leave a 30 MVAr mismatch.
The zero-reactive-load control case balances correctly.

The script compares the line terminal flow with device powers independently of
the reported aggregate bus power. After a fix, both cases should print BALANCED.
This example establishes the local-load/limit bug; it does not establish the
cause of every reactive-power discrepancy in the GB model or issue #536.

## Recheck after the GB changes

The zero-reactive-load case balances. The 30 MVAr load case still reproduces
its full 30 MVAr mismatch on the basic PF path. The recent GB correction was
made in the full AC/DC formulation; this no-droop example exercises a different
solver path and remains a separate outstanding case.
