# Native PWM/Backward Euler boundary integration

The production native PWM scheduler advances retained gates only after the incoming continuous interval is accepted. During interval preparation the old gates remain active. Carrier half-period selection snaps only floating-point-near-integer clock values to avoid reopening an expired half-period. StructuralCompiled factors are invalidated when runtime parameters or the local step change, including at ordinary macro endpoints.

The change is wired into Symbolic, AD, StructuralVectorized and StructuralCompiled Backward Euler paths. Other integration methods retain their prior derivative-history semantics; extending trapezoidal event handling requires a separate right-limit derivative restart. Existing external/FMU providers without prepare_interval retain their update/resolve protocol. Rejected PWM intervals do not consume transitions. Startup and explicit standalone update calls remain immediate.

## Validation

The new production test drives native PWM through all four solver backends, with both dense and sparse factors. It integrates voltage-time area for narrow pulses over five carrier periods with unaligned macro steps, rejects/retries an edge, and replays 100 recursively computed half-period boundaries. Combined with alignment/rejection and procedural-logic tests, 136 tests pass in this checkout. The corresponding TenSyGrid run has 109 passing tests (the repositories have different existing suites).

The same 100 MVA three-bus AC/DC grid, 30 MW DC load, zero Q reference, 1 pu DC reference, 5 kHz native PWM, 10 us Backward Euler and 10 ms horizon was run using the default problem-owned boundary updater. Initialization and convergence passed. Minimum capacitor voltage is 0.999106 pu, final 0.999176 pu; peak absolute filtered Q is 0.00170048 pu, final -0.000817331 pu. See native_10ms/summary.json and trajectory.npz. No controller gains or filters were changed. The native_10ms_pre_clock_fix folder records the prior prepare/commit result before the clock snap.

The full grid was executed with the sibling TenSyGrid probe_upstream_initialization.py, passing --source to this checkout's src, --problem-owned, --duration .01 and --backend StructuralCompiled. summary.json records the imported engine path. The probe only selects/builds the grid and records outputs; it does not patch engine behavior. Existing unrelated staged work was preserved.

A 10 ms converged response is a finite-horizon validation, not an asymptotic stability guarantee. Algebraic outputs exactly at PWM edges use left limits; the following continuous solve resolves the new gate configuration.
