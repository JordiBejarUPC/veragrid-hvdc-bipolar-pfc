# HYGOVR1 source review

## Source contract

PSS/E 35.2 Model Library §7.20 (printed pp. 351–352) defines 26 constants in
this order: `DB1, ERR, TD, T1..T8, KP, R, TT, KG, TP, VELOPEN, VELCLOSE,
PMAX, PMIN, DB2, TW, AT, DTURB, QNL, TRATE`. It states that `R`, `PMAX` and
`PMIN` use turbine MW base when `TRATE > 0`, otherwise generator MVA base. The
schema is enabled only for release 35.2; 33.10, 34 and 36 are unsupported.

The PSS/E datasheet gives variable/state descriptions but its repeated `T3`
state label is inconsistent with the four lead-lag stages. WRPC Annex IV p. 238
and PowerWorld Block Diagrams 18 p. 168 independently show the ten-stage/state
signal path. The diagram maps to one input filter, four lead-lag memories, one
governor integrator, one valve-speed lag, one gate integrator, one flow state
and one Pelec feedback lag. The last state is retained as a constant unused
state when `TT = 0`.

## Implemented equations

- The speed error is `1 - omega`, with `DB1` converted from Hz and `ERR` used
  as per-unit hysteresis; it passes through `1/(1+s*TD)` and four
  `(1+s*Tlead)/(1+s*Tlag)` stages.
- Governor output integrates `KP * (Pref + speed_path - R*feedback)`, bounded
  by the source gate limits. For `TT > 0`, feedback is filtered electrical
  power; for `TT = 0`, it is the effective gate after `DB2`.
- The gate actuator is `KG/(1+s*TP)` after `CV - gate`; its output is limited
  by `VELOPEN/VELCLOSE`, integrated between `PMIN/PMAX`, then passed through
  the positive branch of the `DB2` MW deadband.
- The hydro path uses `H = (q/Pgv)^2`, `qdot = (1-H)/TW`, and
  `Pm = AT*(q-QNL)*H + DTURB*Gv*(1-omega)`, with `H0 = 1` from the diagram.
- The PSS/E DYR has no `N_GV` curve points. The implementation therefore uses
  `Pgv = Gv` (identity). This is an inference from the PSS/E input contract,
  not a separate HYGOVR1 curve declaration. PowerWorld's compatible HYGOVR
  page exposes curve points as optional simulator inputs, highlighting the
  limit of the PSS/E DYR contract. A nonidentity turbine gate curve cannot be
  represented by the current DYR binding.

## Restrictions and verification

The native realization rejects `PMIN <= DB2/(2*base)` because the source
hydraulic ratio divides by effective gate. It initializes flow from actual
mechanical power and maps `TRATE`/machine base for the connected machine.
Focused native and PSS/E integration tests cover the two feedback selectors,
both turbine-base choices, template and runtime initialization, and damping
direction. No PSS/E runtime trajectory comparison is available. The identity
curve inference and source-internal response-limit defaults remain compatibility
risks; do not claim equivalence for cases with custom gate curves.

## Archived references

- `sources/wrpc_hydro_governor_modeling_guideline.pdf`, Annex IV p. 238.
- `sources/powerworld_block_diagrams_18.pdf`, p. 168.
- `sources/argonne_2013_hydroelectric_turbine_governor_models.pdf`, independent
  turbine/governor context.
