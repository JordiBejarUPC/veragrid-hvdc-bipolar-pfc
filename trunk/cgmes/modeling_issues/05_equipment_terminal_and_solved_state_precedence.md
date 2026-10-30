# Separate equipment service state, terminal connection, and solved switch state

**Classification:** State-model interpretation and conversion gap. **Applies to:** Both versions; `SvSwitch` precedence specifically affects 3.0.

## Problem and current workaround

`find_associated_buses()` removes terminals whose `connected` flag is false. Equipment activation separately uses `inService`, and switch activation follows `SvSwitch.open → Switch.open → normalOpen → False`. Thus a disconnected terminal may make an ordinary two-ended line appear to be a dangling boundary line, while a computed state can override the input switch state.

`SvStatus` is modeled in the schema, but the activation helper does not consult it. These are distinct state sources with different purposes; treating absent endpoints as boundary evidence risks repairing a deliberate outage.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `Equipment`: `Equipment.inService`, `Equipment.normallyInService` | [Equipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/equipment.py); not declared here: `inService`, `normallyInService` | [Equipment](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/equipment.py#L25) |
| `ACDCTerminal`: `ACDCTerminal.connected` | [ACDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/acdc_terminal.py#L22) | [ACDCTerminal](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/acdc_terminal.py#L22) |
| `Switch`: `Switch.open`, `Switch.normalOpen`, `Switch.SvSwitch` | [Switch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/switch.py#L16); not declared here: `SvSwitch` | [Switch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/switch.py#L21) |
| `SvSwitch`: `SvSwitch.open`, `SvSwitch.Switch` | Class not present in reviewed schema | [SvSwitch](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/sv_switch.py#L17) |
| `SvStatus`: `SvStatus.inService`, `SvStatus.ConductingEquipment` | [SvStatus](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/sv_status.py#L17) | [SvStatus](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/sv_status.py#L19) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Terminal filtering](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L590): `find_associated_buses()`.
- [Activation precedence](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L1009): `get_cgmes_equipment_active_state()`.
- [One-ended line repair](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L3077): `get_gcdev_ac_lines()`.
- [Solved equipment status](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/sv_status.py): `SvStatus`.

## Request to ENTSO-e and acceptance criteria

Please provide a precedence table for Equipment.inService, ACDCTerminal.connected, Switch.open/normalOpen, SvSwitch.open, and SvStatus.inService for input and solved snapshots.

Keep physical endpoint references when terminals are disconnected, and carry the connection state separately. Define input-state versus solved-state precedence for a selected study snapshot, including absent and contradictory values.

An intact line with one disconnected terminal must retain its physical identity and must not gain a fictitious external grid. Contradictory SSH/SV switch states should produce an explicit decision trace. Test missing flags separately from false flags and from missing node references.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7, 2.13, 2.18, and 2.21. State precedence is an implementation decision to reconcile with the relevant profile rules.
