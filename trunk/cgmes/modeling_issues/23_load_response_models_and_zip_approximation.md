# Define when load-response model reduction is acceptable

**Classification:** Numerical-model compatibility and approximation reporting. **Applies to:** Both versions.

## Problem and current workaround

EnergyConsumer P/Q is combined with a separate LoadResponseCharacteristic. For ZIP models the importer multiplies P and Q by the respective constant-power/current/impedance fractions. For exponential models it approximates each voltage exponent by interpolation between exponents 0, 1, and 2, clamping exponents outside that interval.

An exponent of 0.5 becomes a mixture of constant power and current; that polynomial is not the same function as V^0.5 away from nominal voltage. The converter warns about approximation, but does not map frequency exponents. Missing or inconsistent ZIP coefficients also require validation before multiplication.

## CGMES objects and attributes

The following are the exact declaring classes and property names in the reviewed implementation. Inherited properties are listed under their declaring class. The version links identify implementation evidence, not a claim that every generated declaration is normative.

| CGMES class and properties | 2.4.15 definition | 3.0.0 definition |
| --- | --- | --- |
| `EnergyConsumer`: `EnergyConsumer.p`, `EnergyConsumer.q`, `EnergyConsumer.LoadResponse` | [EnergyConsumer](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/energy_consumer.py#L23) | [EnergyConsumer](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/energy_consumer.py#L24) |
| `LoadResponseCharacteristic`: `LoadResponseCharacteristic.exponentModel`, `LoadResponseCharacteristic.pConstantPower`, `LoadResponseCharacteristic.pConstantCurrent`, `LoadResponseCharacteristic.pConstantImpedance`, `LoadResponseCharacteristic.qConstantPower`, `LoadResponseCharacteristic.qConstantCurrent`, `LoadResponseCharacteristic.qConstantImpedance`, `LoadResponseCharacteristic.pVoltageExponent`, `LoadResponseCharacteristic.qVoltageExponent`, `LoadResponseCharacteristic.pFrequencyExponent`, `LoadResponseCharacteristic.qFrequencyExponent` | [LoadResponseCharacteristic](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v2_4_15/devices/load_response_characteristic.py#L17) | [LoadResponseCharacteristic](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/load_response_characteristic.py#L17) |

**ENTSO-E reference artifacts:** [CGMES 2.4 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes2.4/CGMES) and [CGMES 3.0 archive](https://github.com/entsoe/application-profiles-library/tree/cgmes3.0/CGMES), published through the [ENTSO-E CGMES Library](https://www.entsoe.eu/data/cim/cim-for-grid-models-exchange/). Exact normative clause/constraint identifiers are not asserted here; this submission asks ENTSO-e to confirm or clarify the rules for the named objects.

## Evidence

Review basis: source inspection at VeraGrid commit `22543dec9d6240e9b803e9f81a5500f6101acb6a`. The acceptance examples below are proposed checks; no new runtime reproduction or normative conformance certification is claimed.

- [ZIP conversion and exponent approximation](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_to_veragrid.py#L2682): `get_gcdev_loads()`.
- [Voltage/frequency exponents and ZIP fractions](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/load_response_characteristic.py).
- [P/Q and response association](https://github.com/eRoots-Analytics/VeraGrid/blob/22543dec9d6240e9b803e9f81a5500f6101acb6a/src/VeraGridEngine/IO/cim/cgmes/cgmes_v3_0_0/devices/energy_consumer.py).

## Request to ENTSO-e and acceptance criteria

Provide reference P(V,f)/Q(V,f) evaluations and a capability contract for consumers supporting only ZIP models. Define the reference operating point, coefficient validity, and whether any approximation is allowed for a declared exchange purpose. Require the original response model and approximation error to remain identifiable.

Evaluate constant-power/current/impedance and non-integer exponent cases at 0.9, 1.0, and 1.1 p.u. Include frequency dependence and malformed coefficient sums. Consumers must either match the specified function or declare the reduction. The approximation is a VeraGrid choice, not a CGMES requirement.

## Paper connection

Source: Santiago Peñate Vera, [*Re-thinking the Common Grid Model Exchange Standard (CGMES)*](https://github.com/SanPen/Rethinking-CGMES/blob/7db16266b9203c78ccfaae45775f6645c44fad32/rethinking_cgmes.pdf), 31 May 2026. Section references below refer to that paper.

§§2.7 and 2.18.
