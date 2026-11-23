# Continuous-shunt reactive-power reporting

The original attachment contains generators, not shunts. Run the additional
shunt check with:

```bash
.venv/bin/python trunk/dynamics/bugs/continuous_shunt_q_reporting/check_shunt_q_reporting.py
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
