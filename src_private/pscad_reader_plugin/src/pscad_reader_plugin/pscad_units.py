# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import math
import re
from typing import Dict, Optional, Tuple


_SI_PREFIXES: Dict[str, float] = {
    "y": 1e-24,
    "z": 1e-21,
    "a": 1e-18,
    "f": 1e-15,
    "p": 1e-12,
    "n": 1e-9,
    "u": 1e-6,
    "\u00b5": 1e-6,
    "\u03bc": 1e-6,
    "m": 1e-3,
    "c": 1e-2,
    "d": 1e-1,
    "da": 1e1,
    "D": 1e1,
    "h": 1e2,
    "k": 1e3,
    "M": 1e6,
    "G": 1e9,
    "T": 1e12,
    "P": 1e15,
    "E": 1e18,
    "Z": 1e21,
    "Y": 1e24,
}

_BASE_UNIT_FACTORS: Dict[str, Tuple[str, float]] = {
    "V": ("V", 1.0),
    "A": ("A", 1.0),
    "W": ("W", 1.0),
    "VA": ("VA", 1.0),
    "var": ("var", 1.0),
    "VAR": ("var", 1.0),
    "VAr": ("var", 1.0),
    "Hz": ("Hz", 1.0),
    "ohm": ("ohm", 1.0),
    "Ohm": ("ohm", 1.0),
    "\u03a9": ("ohm", 1.0),
    "H": ("H", 1.0),
    "F": ("F", 1.0),
    "S": ("S", 1.0),
    "m": ("m", 1.0),
    "s": ("s", 1.0),
    "deg": ("deg", 1.0),
    "rad": ("deg", 180.0 / math.pi),
    "pu": ("pu", 1.0),
    "mi": ("m", 1609.344),
    "ft": ("m", 0.3048),
}

_PARAM_UNIT_RE = re.compile(r"^\s*([^\[\]]+?)\s*(?:\[\s*([^\[\]]+?)\s*\])?\s*$")
_SUB_RE = re.compile(r"\$\(([^)]+)\)")


def resolve_substitutions(raw_value: str, substitutions: Dict[str, str]) -> str:
    """
    Resolve PSCAD global substitution placeholders such as ``$(Vbase)``.

    :param raw_value: Raw parameter string from XML.
    :param substitutions: Mapping of substitution names to string values.
    :return: String with known substitutions replaced.
    """
    text: str = raw_value.strip()
    if "$" not in text or len(substitutions) == 0:
        return text
    else:
        resolved: str = text
        matches = _SUB_RE.findall(resolved)
        for key in matches:
            sub_val: Optional[str] = substitutions.get(key, None)
            if sub_val is not None:
                resolved = resolved.replace("$(" + key + ")", sub_val)
            else:
                pass
        return resolved


def parse_value_and_unit(raw_value: str, substitutions: Optional[Dict[str, str]] = None) -> Tuple[Optional[float], str]:
    """
    Parse a PSCAD parameter string into a numeric float and an optional unit string.

    :param raw_value: Raw parameter value such as ``"230.0 [kV]"`` or ``"0.1"``.
    :param substitutions: Optional global substitution mapping.
    :return: Tuple ``(numeric_value, unit_string)``. ``numeric_value`` is ``None`` if non-numeric.
    """
    if raw_value is None:
        return None, ""
    else:
        text: str = raw_value.strip()
        if substitutions is not None:
            text = resolve_substitutions(text, substitutions)
        else:
            pass

        if len(text) == 0 or text == "#NaN" or text.lower() == "nan":
            return None, ""
        else:
            match = _PARAM_UNIT_RE.match(text)
            if match is None:
                return None, ""
            else:
                num_str: str = match.group(1).strip()
                unit_str: str = match.group(2).strip() if match.group(2) is not None else ""
                try:
                    val: float = float(num_str)
                except ValueError:
                    return None, unit_str
                if math.isnan(val) or math.isinf(val):
                    return None, unit_str
                else:
                    return val, unit_str


def _split_si_unit(unit_str: str) -> Tuple[float, str]:
    """
    Split a PSCAD unit string into an SI multiplier and canonical base unit.

    :param unit_str: Unit string such as ``"kV"``, ``"uF"``, ``"MVA"``, ``"km"``.
    :return: Tuple ``(multiplier_to_base, canonical_base_unit)``.
    """
    if len(unit_str) == 0:
        return 1.0, ""
    else:
        exact = _BASE_UNIT_FACTORS.get(unit_str, None)
        if exact is not None:
            return exact[1], exact[0]
        else:
            # Try two-character prefix first ("da"), then single-character prefix.
            if len(unit_str) > 2 and unit_str.startswith("da"):
                rest2: str = unit_str[2:]
                base2 = _BASE_UNIT_FACTORS.get(rest2, None)
                if base2 is not None:
                    return 10.0 * base2[1], base2[0]
                else:
                    pass
            else:
                pass

            if len(unit_str) > 1:
                prefix: str = unit_str[0]
                rest1: str = unit_str[1:]
                pref_factor: Optional[float] = _SI_PREFIXES.get(prefix, None)
                base1 = _BASE_UNIT_FACTORS.get(rest1, None)
                if pref_factor is not None and base1 is not None:
                    return pref_factor * base1[1], base1[0]
                else:
                    pass
            else:
                pass

            return 1.0, unit_str


def parse_pscad_float(raw_value: str,
                      default: float = 0.0,
                      target_unit: str = "",
                      default_unit: str = "",
                      substitutions: Optional[Dict[str, str]] = None) -> float:
    """
    Parse a PSCAD numeric parameter and convert it to ``target_unit`` when possible.

    :param raw_value: Raw parameter string from PSCAD XML.
    :param default: Fallback value when ``raw_value`` is empty or non-numeric.
    :param target_unit: Desired output unit (e.g. ``"kV"``, ``"MVA"``, ``"H"``, ``"F"``, ``"km"``).
    :param default_unit: Assumed unit when the parameter string has no explicit ``[unit]``.
    :param substitutions: Optional global substitution mapping.
    :return: Converted float value.
    """
    val, unit_str = parse_value_and_unit(raw_value, substitutions=substitutions)
    if val is None:
        return default
    else:
        effective_unit: str = unit_str if len(unit_str) > 0 else default_unit
        if len(target_unit) == 0 or len(effective_unit) == 0:
            return val
        else:
            src_mult, src_base = _split_si_unit(effective_unit)
            dst_mult, dst_base = _split_si_unit(target_unit)
            if src_base == dst_base and dst_mult != 0.0:
                return val * (src_mult / dst_mult)
            else:
                return val


def parse_pscad_int(raw_value: str,
                    default: int = 0,
                    substitutions: Optional[Dict[str, str]] = None) -> int:
    """
    Parse a PSCAD integer parameter string.

    :param raw_value: Raw parameter string from PSCAD XML.
    :param default: Fallback integer value.
    :param substitutions: Optional global substitution mapping.
    :return: Parsed integer value.
    """
    val, _ = parse_value_and_unit(raw_value, substitutions=substitutions)
    if val is None:
        return default
    else:
        return int(round(val))
