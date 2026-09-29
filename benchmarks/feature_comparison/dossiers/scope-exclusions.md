# Scope exclusions and corrections

## ATP / ATPDraw

ATP and ATPDraw are widely used for EMT studies, but their licensing and distribution do not fit a simple
  open-source-solver population. Keep them in a separate licensed/freeware appendix.

## EMTP-RV

EMTP-RV is commercial software and should not be included in an open-source solver comparison.

## Why this separation matters

Wrappers, interfaces, commercial engines, general Modelica environments, and solver libraries can be compared
  later, but under separate licensing and capability dimensions.

## Strict topology criterion

For this comparison, “proper topology processing” means all five stages: reduce problematic branches, find
  simulatable islands, segment subcircuits, solve them independently, and reassemble results. Switch toggling,
  island detection alone, spatial clustering, or generic sparse-matrix simplification must not receive full
  credit.
