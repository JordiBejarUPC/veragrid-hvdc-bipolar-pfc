# RMS and EMT initialization units follow up

## Current focus

Internal engineering note. The active work remains RMS/EMT initialization.
The existing `static_parameter_mapping_unified.py` behavior is retained for now;
the unit interface below is deferred work, not implemented functionality or
official user documentation.

## Common model unit interface

The eventual unit interface must apply to **all models**, not only loads or
RMS/EMT. Users should choose preferred units in application Settings, while
models and numerical methods retain stable internal units and reference bases.
Changing the preferred unit must not require changes to individual model
equations, parameter mappings or solver code.

The intended separation is:

- A common typed model interface declares physical dimensions, internal units,
  compatible external units and required reference bases.
- Settings and editors select units by quantity and supply configuration
  independent of GUI types.
- Shared conversion in `VeraGridEngine.Utils` reuses existing unit definitions,
  normalizes inputs at the model boundary and converts outputs for presentation.
  It must cover scalar values, arrays, profiles, events and results.

Equivalent physical inputs, such as 10 MW and 10,000 kW, must produce the same
internal value and numerical result. Preferences must not reinterpret stored or
imported data, change per-unit reference bases, or alter injection signs and
device activity. Dimensionless controls keep their declared meaning.

## RMS and EMT initialization review

Before migrating the current mapping, review these specific boundaries:

- Balanced AC P/Q currently uses source-unit and initial-activity handling that
  phase and DC mappings do not share. Document and validate each contract before
  generalizing that behavior.
- RMS and DC load templates place the consumption sign differently. Unit
  conversion must remain separate from those electrical conventions.
- Keep static initial-value resolution shared where its meaning is common;
  model equations, network assembly and runtime events retain their own owners.
- Review the shared mapper's dependency on `Templates.Emt.line_matrix_conversion`
  and its EMT-specific diagnostic labels when called from RMS.

Future validation must preserve explicit model overrides, event-capable initial
values, caller seeds and physical source data, and check equivalent-unit inputs,
conversion round-trips and existing-file/API compatibility. Detailed interfaces,
supported choices and migration steps remain pending. This follow-up does not
expand the current implementation beyond RMS/EMT initialization.
