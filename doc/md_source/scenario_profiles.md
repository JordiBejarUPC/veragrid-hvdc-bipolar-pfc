# Scenario-aware profiles

## Purpose

VeraGrid profiles represent values indexed by time.  Stochastic studies need
one value trajectory per scenario, so the logical profile shape is
`(time, scenario)`.

## Ownership and invariants

`MultiCircuit` owns the ordered scenario collection.  A `StochasticScenario` supplies
metadata such as an identifier, name, probability and, in a later tree-aware
extension, its parent.  It does not own profile data.

Adding or removing a scenario is exclusively a `MultiCircuit` operation.
`MultiCircuit` walks its complete asset collection and delegates the data
change to `EditableDevice`, which applies it to every profile owned by that
device.  Removing a scenario removes the matching column, including a middle
column; it is not a resize/truncation operation.  A circuit always retains one
deterministic scenario.

Every profile in a circuit must have the same scenario count as the circuit,
and every initialized profile must have the same time count as the circuit
time index.  Circuit-level operations must validate these dimensions before
changing any profile; a profile is never allowed to grow a private scenario
axis.

The deterministic circuit is the normal case with exactly one scenario.  Its
existing one-dimensional public array representation is retained for file
format and caller compatibility.  A profile with more than one scenario
exports a two-dimensional array whose rows are time steps and columns are
scenarios.

## Profile API

The profile layer exposes explicit scenario operations:

```text
n_cols        number of scenario columns
shape                 (time_count, n_cols)
at(t, s)              read one value
set_at(t, s, value)   write one value
set_n_cols(n) synchronize the scenario dimension
```

An integer-only profile index remains valid only for the deterministic
one-scenario state.  Multi-scenario callers must use `at()` and `set_at()`;
selecting scenario zero implicitly would hide stochastic-study defects.

Changing a deterministic profile from one scenario to several replicates its
sole trajectory.  This preserves the deterministic meaning until scenario
data is explicitly replaced.  New columns added to an already
multi-scenario profile use the profile default value.

## Storage

Every concrete profile type keeps its scenario logic locally and remains
strongly typed. Dense data uses a NumPy matrix with shape `(time, scenario)`.
Sparse data uses one existing typed sparse array per scenario column; it does
not flatten scenario and time into an untyped index. This makes a scenario
resize, deletion, device-reference rebind and sparse lookup explicit.

The file codec has two intentionally distinct compatibility paths. Legacy
one-scenario profiles retain their one-dimensional dense or sparse payload.
Current multi-scenario profiles persist with ``size`` time rows and ``cols``
scenario columns as a complete two-dimensional matrix,
including profiles whose in-memory storage is sparse, so no sparse scenario
column can be omitted on save/load.

## Integration order

1. Establish and test the profile contract, preserving deterministic use.
2. Add `StochasticScenario` and circuit-level transactional synchronization.
3. Pass `scenario_idx` explicitly through device accessors and
   `compile_numerical_circuit_at`.
4. Upgrade stochastic power flow and its IO path as the first end-to-end
   consumer.
5. Extend other simulations, results, editors and formats.

No mutable active-scenario state is permitted on the circuit.  Explicit
scenario indices keep nested, parallel and GUI-driven studies deterministic.
