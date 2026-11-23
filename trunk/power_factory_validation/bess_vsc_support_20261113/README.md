# BESS/VSC support follow-up — 13 November 2026

Worktree: `/home/pablo/.codex/worktrees/dgs-bess-vsc-support/VeraGrid`.
Branch: `codex/dgs-bess-vsc-support`, based on `65923ff1c3`.

## Implemented

- **Concrete DSL slot connectors:** the BESS capability slot declares one vector, while its attached DSL definition and the native cable ordinals address fourteen scalar inputs. When scalar names/order match exactly and an actual cable proves that the declared layout cannot be used, the binding follows the concrete DSL port layout. This connects `vdneg/vqneg` to the exported `u2d/u2q` measurements; it does not replace them with zero or invent a producer.
- **Finite exact-zero angle Jacobian:** `atan2` uses the existing `safe_divide` primitive for its Jacobian at an exactly zero phasor. The derivative does not exist mathematically at that point; the numerical convention is a zero Newton slope. All nonzero arguments retain the analytical derivative, including small arguments. This removes NaN Jacobian entries without changing the angle equation or setting an unresolved sequence measurement to zero.
- **Coupled positive-sequence monopolar current controller:** implemented the native dq PI equations `Pm = z + K*(i_ref-i)`, `dz/dt = K/T*(i_ref-i)`. With an integration time of zero the axis instead enforces `i=i_ref`; modulation remains solved from the physical bridge voltage equations. The bridge impedance, copper losses and coupled DC power law remain in place. Negative/zero-sequence command families, independent-source mode and modulation-limited current-control contracts remain unsupported. The saved full BESS PI case includes negative-sequence commands and is not declared supported by this balanced realization.
- **Missing DC battery:** native inventory proved that the existing export profile omitted an actual `ElmBattery`. A copied export definition now includes its configured `Unom`, `uset`, `Ri` and `Li`. The parser retains those fields. The importer creates the voltage source and physical series resistance for load flow and reuses the existing current-state R–L DC-line template for RMS. Ohms/mH are converted using the terminal voltage and system power bases. The native sample has `Ri=0.00625 ohm` and `Li=0.0125 mH`; its RMS inductance is `0.00125 s` on the 100 MVA, 1 kV system base. An ideal R=L=0 source attaches directly. R=0/L>0 currently reports an unsupported topology rather than manufacturing a resistance.
- **Regression compatibility:** updated a stale SVC cubicle-breaker test call to supply the current required `use_dynamic_information=False` argument; no SVC production equations changed.
- **Round-trip registry:** removed the duplicate `General` class registration which wrote duplicate FIDs when saving and reopening the complete native battery case.

## Native evidence

`PROVENANCE.json` identifies the API jobs and hashes. All jobs used copied projects and restored the previously active project/case; no existing PowerFactory process was terminated.

`native/` contains three fresh source/controller selections and their native references. The coupling-hold and independent-source cases complete native load flow, initialization and simulation. The integrated-PI case has native load-flow/init return codes zero but simulation return code one; it is a failed reference, not a passing trajectory oracle.

`native_complete/` contains fresh coupled and independent cases with the actual `ElmBattery` included, plus their baseline and 1-ohm three-phase fault references. The original missing-battery DGS files were not manually patched. `native_battery_inventory.json` records the native class/field discovery.

## Validation scope and remaining work

The electrical current-step tests import the complete native grid and its battery, then isolate the new current-controller electrical realization from the custom plant controller. Both PI and zero-integration-time branches initialize, finish a real current-reference step and preserve AC/DC terminal power balance. They use the imported battery; no synthetic DC supply is added. This is electrical-contract validation, not a native waveform-parity claim for the complete manufacturer controller.

The complete custom BESS plant **still fails local initialization**. `complete_diagnosis/validation.json` records the initial residuals: the synchronization output `w2` starts at `2*pi*f1` while its mapped integrator state starts at zero. Its capability/current-limit initialization also leaves inconsistent values and Newton corrections can reach an invalid square-root domain. These source initialization and constraint-priority issues remain to be resolved against native internal startup values. A matching native startup probe (`native_initialization_probe.json`, unbalanced load flow/RMS, tstart=0) confirms that native startup values differ from literal exported seeds: its synchronization `w2/xw` are approximately 1.9616, and all four output-current filter states are zero. The local explicit startup instead pins the integrator to zero and seeds current filters near one. These are diagnostic observations, not values copied into the importer. Tolerances were not relaxed and the offending equations were not clamped or removed.

Independent AC/DC source equations, full unbalanced/negative-sequence converter behavior, zero-resistance inductive battery topology, and external battery `uset` wiring remain open. No full BESS trajectory parity is claimed.

## Reproduction

Use the existing repository virtual environment with this worktree as the working directory:

```sh
/home/pablo/Desktop/eroots/VeraGrid/.venv/bin/python -m pytest -q src/tests/FileFormats/PowerFactory/test_dgs_bess_concrete_ports.py src/tests/FileFormats/PowerFactory/test_dgs_native_battery.py src/tests/Base/test_symbolic_atan2_boundary.py src/tests/RMS/test_dgs_vsc_current_controller.py
```

**Final regression gate: 1,397 passed, 9 skipped, 1 deselected, 190.82 s.** The same large GB controller-opening test is excluded. The physical battery/current-step gate passed 4 tests in 28.49 s. `TEST_RESULTS.json` records the exact commands and scope. No dependencies were added.
