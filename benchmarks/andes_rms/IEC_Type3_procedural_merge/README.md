# IEC Type 3 composite procedural-entry check

Run `.venv/bin/python benchmarks/andes_rms/IEC_Type3_procedural_merge/check_merge.py` from the repository root. The script constructs the default Type 3 active and reactive controller components and their composite. The components contain four and three procedural entries respectively; the constructed merged composite has zero entries and no child blocks. It also checks which composite inputs occur in its state or algebraic equations. In this default graph, `PwtRefPu` and `FreezePu` occur in neither class of equation.

The lost entries include active-reference/power/torque ramps and Q-control sampling/delay logic. The script saves counts, input dependencies and a plot. It checks the materialized graph rather than running a solver or ANDES. Different parameter-selected branches, host-added logic and initialization still need connected tests. No `.veragrid` network fixture applies to this isolated graph check.

The same check also constructs the default WT2 active-stall chain. That chain retains one `TimedPulseLogic` entry because its builder explicitly appends the stall component's procedural logic after merging. This is a useful contrast, not evidence that every WT2 event behaves correctly or that other merge callers are unaffected.
