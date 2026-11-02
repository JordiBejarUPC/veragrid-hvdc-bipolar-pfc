# ST10C PSS/E 35.2 implementation

The source contract is PSS/E 35.2 Model Library §6.85: five ICONs
`PSS, OEL, UEL, SCL, SW1` followed by 25 CONs in the order registered in
`src/VeraGridEngine/IO/raw/versioned/v35/dyr.py`. Releases 33, 34 and 36 remain
unreviewed.

The native template implements the terminal-fed voltage source, rectifier
loading characteristic, AVR measurement lag, two cascaded AVR lead-lag stages,
regulator limits, bridge lag and field-voltage output. The source phasor is
formed from the PSS/E potential-source voltage/current coefficients and the
phase angle. The template exposes additive PSS/OEL/UEL/SCL summation signals.

The current DYR binding accepts only ICON `(1, 1, 1, 1, 1)`: all auxiliary
signals enter at the summation point and SW1 selects terminal-derived power.
Missing PSS/OEL/UEL/SCL records are held at zero. The alternate PSS path,
limiter takeover gates, independent supply, and composed external limiter
semantics remain unsupported and are rejected. The six limiter lead/lag
constants and PSS-only output limits are not active in this selector case.

References archived under `sources/`:

- `DOCS 35/ModelLibrary.pdf`, §6.85 (source layout, state/VAR notes, selector
  caveats and derived `MAX1`–`MAX4` bounds).
- `mathworks_st10c_reference.html` (IEEE 421.5-2016 component and port
  description).
- `powerworld_st10c_block_diagram.svg` (equation and selector routing diagram).
- `emtp_st10c_exciter.pdf` (implementation pin contract; it does not publish
  equations).

Focused tests cover the 35.2 schema, catalogue build, native state/port
structure and a connected GENROU import. No comparison against PSS/E runtime
trajectories has been performed. The current binding is restricted and does
not claim equivalence for any other selector combination.
