# Define complete load-flow mappings for power-electronics generation and storage

**Classification:** Consumer coverage and conformance examples. **Applies to:** The represented CGMES 3.0 classes; no identical 2.4.15 class availability is assumed.

## Problem and current workaround

PowerElectronicsConnection carries network connection, P/Q, ratings, and reactive limits. Its associated PowerElectronicsUnit hierarchy distinguishes equipment such as photovoltaics and batteries. These are not the same object model as SynchronousMachine → GeneratingUnit or a transmission ACDCConverter.

The main generator import path iterates synchronous and asynchronous machines. The reviewed top-level conversion has no dedicated PowerElectronicsConnection/PowerElectronicsUnit conversion call. A schema-supported injection can therefore be parsed without becoming a numerical generator or storage device.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `PowerElectronicsConnection`: `PowerElectronicsConnection.PowerElectronicsUnit`, `PowerElectronicsConnection.p`, `PowerElectronicsConnection.q`, `PowerElectronicsConnection.ratedS`, `PowerElectronicsConnection.minQ`, `PowerElectronicsConnection.maxQ` | Class not present in reviewed schema | [PowerElectronicsConnection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_electronics_connection.py#L20) |
| `PowerElectronicsUnit`: `PowerElectronicsUnit.PowerElectronicsConnection`, `PowerElectronicsUnit.maxP`, `PowerElectronicsUnit.minP` | Class not present in reviewed schema | [PowerElectronicsUnit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_electronics_unit.py#L16) |
| `PhotoVoltaicUnit` | Class not present in reviewed schema | [PhotoVoltaicUnit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/photo_voltaic_unit.py) |
| `BatteryUnit`: `BatteryUnit.batteryState`, `BatteryUnit.ratedE`, `BatteryUnit.storedE` | Class not present in reviewed schema | [BatteryUnit](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/battery_unit.py#L14) |
| `RegulatingCondEq`: `RegulatingCondEq.RegulatingControl` | [RegulatingCondEq](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/regulating_cond_eq.py#L15) | [RegulatingCondEq](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_cond_eq.py#L16) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Generator class iteration](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2801): `get_gcdev_generators()`.
- [Complete conversion orchestration](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L5034): `cgmes_to_veragrid()`.
- [Connection quantities](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_electronics_connection.py).
- [Unit hierarchy](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/power_electronics_unit.py), [photovoltaics](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/photo_voltaic_unit.py), and [batteries](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/battery_unit.py).

## Request to ENTSO-e and acceptance criteria

Include explicit numerical mappings and conformance fixtures for inverter generation and storage, distinguishing the connection's net electrical quantities from unit-level ratings and stored energy. Define consumer capability reporting for classes outside its supported study model.

A photovoltaic connection must preserve its P/Q and voltage-control role. A battery must distinguish charging from discharging and preserve supplied energy information where the receiving model supports it. Unsupported classes must appear in a loss report. This draft documents a VeraGrid coverage gap and requests examples; it does not allege that the standard omits inverter objects.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.2 and 2.7; this is implementation evidence extending those themes.
