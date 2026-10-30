# Provide an explicit mapping of winding connection and grounding to sequence networks

**Classification:** Study-specific numerical fidelity and consumer coverage. **Applies to:** Both versions where short-circuit data is provided.

## Problem and current workaround

PowerTransformerEnd supplies sequence impedance, winding connection, and phase-angle clock; TransformerEnd supplies grounded state and neutral impedance. Terminal also carries phase information. These fields determine different aspects of electrical behavior and cannot be reduced to scalar R0/X0 alone.

The reviewed transformer converter copies positive/zero-sequence parameter values into VeraGrid transformers/windings, but does not transfer connectionKind, phaseAngleClock, grounded, rground, or xground. Generator conversion likewise does not transfer the represented synchronous-machine short-circuit quantities. A load-flow import can therefore appear numerically complete while remaining incomplete for fault studies.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `TransformerEnd`: `TransformerEnd.Terminal`, `TransformerEnd.grounded`, `TransformerEnd.rground`, `TransformerEnd.xground` | [TransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/transformer_end.py#L20) | [TransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/transformer_end.py#L23) |
| `PowerTransformerEnd`: `PowerTransformerEnd.connectionKind`, `PowerTransformerEnd.phaseAngleClock`, `PowerTransformerEnd.r0`, `PowerTransformerEnd.x0`, `PowerTransformerEnd.g0`, `PowerTransformerEnd.b0` | [PowerTransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/power_transformer_end.py#L18) | [PowerTransformerEnd](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_transformer_end.py#L18) |
| `Terminal`: `Terminal.phases` | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/terminal.py#L28) | [Terminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/terminal.py#L31) |
| `SynchronousMachine`: `SynchronousMachine.earthing`, `SynchronousMachine.earthingStarPointR`, `SynchronousMachine.earthingStarPointX`, `SynchronousMachine.r0`, `SynchronousMachine.x0`, `SynchronousMachine.satDirectSubtransX` | [SynchronousMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/synchronous_machine.py#L19) | [SynchronousMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/synchronous_machine.py#L21) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Transformer construction](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3547): `get_gcdev_ac_transformers()`.
- [Sequence impedance conversion](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_utils.py#L531): `get_pu_values_power_transformer_end()`.
- [Winding connection and clock](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_transformer_end.py), [neutral grounding](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/transformer_end.py), and [machine fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/synchronous_machine.py).

## Request to ENTSO-e and acceptance criteria

Publish reference sequence-network mappings and fault cases for representative winding groups and grounding configurations. Distinguish load-flow conformance from short-circuit completeness and require consumers to state which source fields reach their study model.

Delta versus grounded-wye windings must yield the specified zero-sequence transfer/blocking behavior. Changing neutral impedance must change the relevant fault result. Clock displacement must remain attached to the correct winding independently of terminal order. These are consumer mapping gaps; the source attributes already exist in CGMES.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.4, 2.7, and 2.18. This issue extends the paper's numerical-integrity theme to represented short-circuit data.
