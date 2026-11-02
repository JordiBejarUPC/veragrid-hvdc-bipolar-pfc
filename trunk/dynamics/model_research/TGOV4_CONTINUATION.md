# TGOV4 continuation checkpoint — 2026-10-30

## Current implementation

- Native catalogue/editor entry and thermal template exist in
  `src/VeraGridEngine/Templates/Rms/international_standards/governors/tgov4.py`.
- CV/IV valve servo rates, travel bounds, source demand/flow characteristics,
  steam stages, boiler PI/fuel delays/drum storage, and governor speed paths
  are composed in the native model.
- PAGV2 Figure 18.11 corrected the boiler pressure relation to
  `Pboiler = Pdrum - Kb * mSHP`.
- PLU/EVA washout memories are the two rate-integrator states in the PSS/E
  state table; signed unbalance signals and comparator conjunctions are exposed.
  Generator current remains a
  host input; electrical power and reheat pressure are connected internally.
- The PAGV2 relay figure routes PLU to the CV timer bank and PLU OR EVA to the
  IV timer bank. While the PLU latch is set, the source also removes the load
  references and ramps the CV reference down to `MIN_LOAD_REFERENCE` at
  `LOAD_REFERENCE_RAMP_RATE`; this last reference path is not implemented, so
  relay wiring alone is not sufficient for a source binding.
- The PLU sustained-rate timer cancels on dropout; its latch sets when timer,
  rate, and unbalance conditions are simultaneously true and resets below the
  unbalance threshold. EVA uses its rate/unbalance conjunction. Relay outputs
  now drive per-valve close-start delay, fast closing, closed-time hold, and
  return to governor demand. A per-valve armed latch prevents sustained relay
  signals from retriggering immediately after release. Mode 1 is rejected
  because external switching inputs lack a native mapping.
- The tested native default catalogue instance is an 11-state, one-CV,
  one-IV, mode-0 example. The maximum four-CV/two-IV composition is 17 states,
  matching PSS/E: four CV, two IV, three steam, five boiler, one governor
  compensation, and two washout memories.

## Evidence and checks

- PSS/E 35.2 `ModelLibrary.pdf`, printed pages 410–412: 3 record ICONs, 52
  CONs, modes 0–3, 17 source states, and internal relay status/time variables.
- PSS/E 35.2 `PAGV2.pdf`, printed pages 263–270: boiler/steam diagrams, relay
  logic, sustained PLU rate timer, latch reset, close-start delays, individual
  closed times, and reopen behavior. The printed captions for Figures 18.11
  and 18.12 appear swapped relative to their graphics; use the page content.
- `sources/powerworld_block_diagrams_15.pdf`, PDF page 174: independent
  PLU/EVA topology, including the Timer → AND → LATCH and EVA AND → OR paths.
- Combined focused checks:
  `.venv/bin/pytest -q src/tests/RMS/test_tgov4_linear_valve.py src/tests/FileFormats/PSSe/test_psse_tgov4_schema.py src/tests/DynamicEditor/test_dynamic_procedural_logic_editor.py src/tests/EMT/test_procedural_logic.py src/tests/EMT/test_modes_procedural_logic.py --tb=short`
  Result: 83 passed, including fast-close, hold, and release behavior.
- Coverage check:
  `.venv/bin/python trunk/dynamics/model_research/update_coverage.py --check`
  Result: 188/445 reviewed bindings, 1 projection, 256 pending, 181 native
  catalogue entries.

## Remaining work

1. Verify the new sustained-rate timer/latch against a PSS/E reference case,
   including repeated pickups and timer dropout.
2. Compare close-start delays and relay pickup/release transitions against a
   PSS/E trajectory. Valve zero detection currently uses a small numeric
   threshold, and close-start delay updates on accepted procedural steps; hold
   expiry is scheduled through the forced-event interface.
3. Implement the PLU-latched load-reference removal and ramp to
   `MIN_LOAD_REFERENCE`, then expose a reviewed mode-1 user trigger only if its
   external control contract can be established from source documentation.
4. Derive generator-linked CV/IV operating-point positions and references,
   including machine base conversion, KCAL calibration, PRMAX operation, and
   low-load feasibility.
5. Map all 3 ICON and 52 CON fields from v33/v35 DYR records into settings.
   Keep unsupported selectors/release profiles visible and do not promote
   coverage until mapping and initialization residuals pass.
6. Compare trajectories against PSS/E if a compatible executable/license is
   available; clearly report if this remains unavailable.

## Scope guard

Do not edit any RMS solver/problem files. In particular, leave these files
untouched:

- `src/VeraGridEngine/Simulations/Rms/problems/rms_problem_dae.py`
- `src/VeraGridEngine/Simulations/Rms/problems/rms_problem_dae_full_vectorized.py`
- `src/VeraGridEngine/Simulations/Rms/problems/rms_problem_dae_vectorized.py`
- `src/VeraGridEngine/Simulations/Rms/problems/rms_problem_phasor.py`
- `src/VeraGridEngine/Simulations/Rms/problems/rms_problem_template.py`
- `src/VeraGridEngine/Simulations/Rms/problems/rms_runtime_parameters.py`

## Worktree note

The shared worktree contains broad unrelated staged CGMES and DYR changes.
Do not reset, stage, or rewrite them as part of continuing TGOV4.
