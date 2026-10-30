# Clarify allocation of generating-unit constraints to individual machines

**Classification:** Aggregation semantics and interoperability example request. **Applies to:** Both versions.

## Problem and current workaround

SynchronousMachine operating P/Q and reactive limits are on the machine hierarchy, while active operating limits and technology information are reached through GeneratingUnit. The importer drops a synchronous machine without a generating unit. For each surviving machine it copies the referenced unit's `minOperatingP` and `maxOperatingP` directly into the individual VeraGrid generator.

If several machines share a unit, copying an aggregate upper limit to every machine can multiply the available dispatch capacity. A missing unit also causes loss of an electrical injection whose P/Q and connection might otherwise be usable. Asynchronous machines follow a more permissive path and motor active power is forced negative.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `RotatingMachine`: `RotatingMachine.GeneratingUnit`, `RotatingMachine.p`, `RotatingMachine.q`, `RotatingMachine.ratedS` | [RotatingMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/rotating_machine.py#L18) | [RotatingMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/rotating_machine.py#L19) |
| `GeneratingUnit`: `GeneratingUnit.RotatingMachine`, `GeneratingUnit.minOperatingP`, `GeneratingUnit.maxOperatingP`, `GeneratingUnit.normalPF` | [GeneratingUnit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/generating_unit.py#L33) | [GeneratingUnit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/generating_unit.py#L35) |
| `SynchronousMachine`: `SynchronousMachine.minQ`, `SynchronousMachine.maxQ`, `SynchronousMachine.operatingMode` | [SynchronousMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/synchronous_machine.py#L24) | [SynchronousMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/synchronous_machine.py#L18) |
| `AsynchronousMachine`: `AsynchronousMachine.asynchronousMachineType` | [AsynchronousMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/asynchronous_machine.py#L22) | [AsynchronousMachine](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/asynchronous_machine.py#L22) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Unit dependency, limits, and sign mapping](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2801): `get_gcdev_generators()`.
- [Machine-to-unit relationship](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/rotating_machine.py).
- [Unit operating limits and machine association](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/generating_unit.py).

## Request to ENTSO-e and acceptance criteria

Provide an explicit mapping example for one generating unit serving multiple machines, distinguishing aggregate constraints from per-machine constraints and any participation allocation. State the required handling of missing associations and electrical versus administrative completeness.

For two machines sharing a 100 MW unit, the expected feasible combined dispatch must be stated; a consumer must not infer two independent 100 MW limits without justification. Include motor, generator, and synchronous-condenser cases with explicit signs and operating modes. The observed duplication is a VeraGrid mapping concern; the request is for an authoritative interoperable interpretation.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.2, 2.3, and 2.7.
