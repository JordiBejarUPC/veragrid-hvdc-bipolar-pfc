# Generator Q allocation after bus merging

Additional coverage beyond commit `98200aa26c`. The earlier examples contain no
ideal switches and therefore cannot expose a mismatch between original and
merged bus indices.

```bash
.venv/bin/python trunk/dynamics/bugs/merged_bus_q_allocation/reproduce_merged_bus_q_allocation.py
```

The four cases compare a direct connection with an electrically equivalent
closed-switch connection, first with only a load and then with a load plus a
Q-V droop shunt. Newton–Raphson runs with **reactive-limit control disabled** so
PV-to-PQ switching cannot explain a mismatch.

The local generator regulates 1.0 pu voltage. The load consumes 40 MW / 30 MVAr.
The optional shunt injects 4 MVAr at that voltage. All cases independently check:

```text
required gen_q = line terminal Q + load Q - shunt Q injection
```

The direct and switched versions must report the same generator Q. The load-only
case isolates gathering fixed contributions onto merged nodes. The droop case
also exercises rebinding the droop helper to the final topology.

Two `.veragrid` files are saved for GUI inspection. Open either and disable
reactive-limit control to match the script. The separate pytest regression in
`src/tests/PowerFlow/test_shunt_qv_droop.py` also covers a zero-Q generator limit;
that is combined coverage, whereas this reproducer isolates result allocation.

## Verified result on the current checkout

All four cases converge and balance. Direct and switched connections report
35.663028393 MVAr without droop and 31.663028393 MVAr with the 4 MVAr shunt
injection. The reproducer asserts both physical balance and topology equivalence.
