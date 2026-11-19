# Induction-motor mechanical torque: symbolic sweep

Run from the repository root:

```sh
.venv/bin/python benchmarks/andes_rms/Induction_motor_torque/check_torque.py
```

The script constructs the actual shared VeraGrid induction-machine motor core and evaluates its load-torque residual at speeds `1-slip`. It uses unit nominal torque, VeraGrid A=0.2, B=0.3, D=0, and the stated ANDES coefficient mapping c1=0.5, c2=0.3, c3=0.2. The analytical ANDES expression is taken from `andes/models/motor/motorbase.py`: `c1+c2+c3 + (-c2-2*c3)*slip + c2*slip²`. Under this mapping the difference is `-0.1*slip²`; assertions verify it across the sweep and at slip 0.5 (0.700 versus 0.725 pu). CSV and plot retain the results.

The mapping is a comparison assumption, not proof of source parameter equivalence or a ruling on either implementation. This evaluates mechanical torque at prescribed slip; it does not execute ANDES, solve electrical states, compare initialization or simulate a motor. No network or `.veragrid` case is associated with this isolated component check.
