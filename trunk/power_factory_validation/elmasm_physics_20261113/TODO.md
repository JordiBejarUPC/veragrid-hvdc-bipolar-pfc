# Remaining asynchronous-machine contracts

Architectural constraint: keep Generator properties, GeneratorData/NumericalCircuit structures and the core circuit compiler unchanged. Do not store physical circuit/model objects in GeneratorData.

## Implemented within that constraint

- Standard unsaturated three-phase single cage, AS electrical-power input, generator and motor orientation.
- ElmComp mechanical power/torque and speed feedback, plus single-cage `rradd` control.
- Unsaturated single-cage fixed-slip variable resistance (`idfig=2`, `iopt_slip=0`), including nonzero startup resistance and external control.
- Variable-resistance support is confined to native RMS initialization and dynamics. The existing Asynchronous type is retained; no enum, device or numerical-storage extension is introduced.

## Deferred

- Explicit multi-cage/current-displacement PF injection laws and their matching RMS equations.
- Consistent main-flux saturation in PF and RMS, including tabular curves.
- Other variable-resistance rotor/slip contracts, DFIG, PQ compensation and mechanical-input PF modes.
- Single-phase/startup, remaining electrical ports, controlled parallel machines and unequal voltage bases.
- Standalone variable-resistance PF, negative-sequence, short-circuit and external Gslv representations. Those paths are unchanged and outside the validated RMS contract; no new guards or model type are added.

Broader native files and old comparisons remain research evidence. Historical passing tests do not establish support in the constrained implementation.
