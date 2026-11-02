# Bind transformer windings to buses through their explicit terminal association

**Classification:** Conversion fidelity and association normalization. **Applies to:** Both versions.

## Problem and current workaround

Transformer ends are placed into slots using `endNumber`. Buses are collected independently from equipment terminals. The two-winding path takes the first two buses and the ordered winding voltages. The three-winding path greedily matches winding `ratedU` to bus nominal voltage because the two orders may disagree.

Voltage matching cannot identify winding ownership when two windings have equal or close voltages. It can also assign the wrong impedance or tap changer while still producing plausible voltage values. The generated schema already provides `TransformerEnd.Terminal`; its `phaseAngleClock` description explicitly warns that end number is not assumed to equal terminal sequence number.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `PowerTransformer`: `PowerTransformer.PowerTransformerEnd` | [PowerTransformer](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/power_transformer.py#L22) | [PowerTransformer](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_transformer.py#L17) |
| `PowerTransformerEnd`: `PowerTransformerEnd.PowerTransformer`, `PowerTransformerEnd.ratedU`, `PowerTransformerEnd.ratedS`, `PowerTransformerEnd.phaseAngleClock` | [PowerTransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/power_transformer_end.py#L16) | [PowerTransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_transformer_end.py#L16) |
| `TransformerEnd`: `TransformerEnd.endNumber`, `TransformerEnd.Terminal` | [TransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/transformer_end.py#L24) | [TransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/transformer_end.py#L24) |
| `Terminal`: `Terminal.TransformerEnd` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L34) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L33) |
| `ACDCTerminal`: `ACDCTerminal.sequenceNumber` | [ACDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_terminal.py#L20) | [ACDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_terminal.py#L18) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Winding sorting and voltage matching](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3547): `get_gcdev_ac_transformers()`.
- [End recovery](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L398): `get_power_transformer_ends()`.
- [Explicit association](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/transformer_end.py): `Terminal` and `endNumber`.
- [Ordering warning in schema](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_transformer_end.py): `phaseAngleClock` description.

## Request to ENTSO-e and acceptance criteria

Please provide an authoritative winding-to-terminal-to-node example with permuted terminal order and equal-voltage windings, and confirm how endNumber differs from sequenceNumber.

Resolve each end through its own Terminal to a normalized bus, and carry that association through impedance and tap conversion. Validate unique end numbers and supported end counts before indexing. Use voltage matching only as a declared approximation when explicit associations are unavailable.

Reordering terminal serialization must preserve winding-to-bus assignments. Equal-voltage windings with different impedances/taps must remain distinguishable. Duplicate or out-of-range end numbers must produce actionable diagnostics rather than overwrite a slot or fail indexing.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.1, 2.4, 2.7, and 2.11.
