# Distinguish external injection, voltage reference, and network equivalent semantics

**Classification:** Multiple-class mapping and numerical fidelity. **Applies to:** Both versions where each source class is present.

## Problem and current workaround

EquivalentInjection, ExternalNetworkInjection, and EnergySource share one conversion routine to VeraGrid ExternalGrid. It chooses PQ or voltage/angle mode from regulation capability, control enablement, voltage magnitude, or reference priority, and obtains P/Q from different property names.

The constructor receives P/Q without the negation used for synchronous generators. It does not receive EnergySource.voltageAngle or the source/equivalent impedances. Control-enabled external injections are treated through their target without the same full mode/location logic as the shared regulating-control helper. These differences require an explicit class-specific electrical contract.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `EquivalentInjection`: `EquivalentInjection.p`, `EquivalentInjection.q`, `EquivalentInjection.regulationCapability`, `EquivalentInjection.regulationStatus`, `EquivalentInjection.regulationTarget`, `EquivalentInjection.r`, `EquivalentInjection.x` | [EquivalentInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/equivalent_injection.py#L30) | [EquivalentInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/equivalent_injection.py#L30) |
| `ExternalNetworkInjection`: `ExternalNetworkInjection.p`, `ExternalNetworkInjection.q`, `ExternalNetworkInjection.referencePriority`, `ExternalNetworkInjection.maxInitialSymShCCurrent` | [ExternalNetworkInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/external_network_injection.py#L29) | [ExternalNetworkInjection](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/external_network_injection.py#L29) |
| `EnergySource`: `EnergySource.activePower`, `EnergySource.reactivePower`, `EnergySource.voltageMagnitude`, `EnergySource.voltageAngle`, `EnergySource.r`, `EnergySource.x` | [EnergySource](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/energy_source.py#L27) | [EnergySource](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/energy_source.py#L28) |
| `RegulatingCondEq`: `RegulatingCondEq.RegulatingControl`, `RegulatingCondEq.controlEnabled` | [RegulatingCondEq](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/regulating_cond_eq.py#L15) | [RegulatingCondEq](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/regulating_cond_eq.py#L16) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [Shared external-device conversion](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2952): `get_gcdev_external_grids()`.
- [Generator sign conversion for comparison](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2801).
- [EquivalentInjection fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/equivalent_injection.py), [external-network fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/external_network_injection.py), and [EnergySource fields](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/energy_source.py).

## Request to ENTSO-e and acceptance criteria

Supply class-specific reference mappings with power direction, angle units, voltage-control location, short-circuit equivalent, and the distinction between angle reference and reactive-voltage regulation. State the required loss report when a receiving ExternalGrid cannot represent these differences.

Use importing and exporting boundary power cases, a nonzero EnergySource angle, and a finite-impedance equivalent. Expected terminal injections and constraints must be explicit. The sign concern needs a numerical reproduction against VeraGrid's receiving-device convention before claiming a defect; the code comparison alone is not proof.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7, 2.13, and 2.15.
