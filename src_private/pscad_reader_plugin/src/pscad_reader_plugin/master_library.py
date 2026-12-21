# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import json
import os
from typing import Dict, List, Optional


class PscadPortDef:
    """
    Definition of an electrical or signal port on a PSCAD component.
    """

    __slots__ = ("name", "x", "y", "dim", "port_type", "internal", "cond")

    def __init__(self,
                 name: str,
                 x: int,
                 y: int,
                 dim: int,
                 port_type: str,
                 internal: bool,
                 cond: str) -> None:
        """
        Initialize a PSCAD port definition.

        :param name: Port name (e.g. ``"NA"``, ``"N1"``).
        :param x: Local X coordinate in schematic units.
        :param y: Local Y coordinate in schematic units.
        :param dim: Port phase dimension (0=auto, 1=single-phase, 3=three-phase).
        :param port_type: Port type (e.g. ``"NonRemovable"``, ``"Ground"``).
        :param internal: Whether the port is internal to the component.
        :param cond: Visibility/activation condition expression.
        """
        self.name: str = name
        self.x: int = x
        self.y: int = y
        self.dim: int = dim
        self.port_type: str = port_type
        self.internal: bool = internal
        self.cond: str = cond


class PscadMasterDef:
    """
    Lightweight definition of a PSCAD library component.
    """

    __slots__ = ("name", "group", "ports", "defaults")

    def __init__(self,
                 name: str,
                 group: str,
                 ports: List[PscadPortDef],
                 defaults: Dict[str, str]) -> None:
        """
        Initialize a PSCAD master definition.

        :param name: Component definition name.
        :param group: Component group name.
        :param ports: List of ``PscadPortDef`` objects.
        :param defaults: Default parameter values keyed by parameter name.
        """
        self.name: str = name
        self.group: str = group
        self.ports: List[PscadPortDef] = ports
        self.defaults: Dict[str, str] = defaults


def load_master_library() -> Dict[str, PscadMasterDef]:
    """
    Load the bundled PSCAD master library electrical port and default parameter definitions.

    :return: Dictionary mapping component name to ``PscadMasterDef``.
    """
    lib_path: str = os.path.join(os.path.dirname(__file__), "master_library.json")
    result: Dict[str, PscadMasterDef] = dict()
    if not os.path.exists(lib_path):
        return result
    else:
        with open(lib_path, "r", encoding="utf-8") as fh:
            raw_data: Dict[str, dict] = json.load(fh)

        for comp_name, entry in raw_data.items():
            ports: List[PscadPortDef] = list()
            raw_ports: List[dict] = entry.get("ports", list())
            for p in raw_ports:
                ports.append(PscadPortDef(
                    name=str(p.get("name", "")),
                    x=int(p.get("x", 0)),
                    y=int(p.get("y", 0)),
                    dim=int(p.get("dim", 0)),
                    port_type=str(p.get("type", "")),
                    internal=bool(p.get("internal", False)),
                    cond=str(p.get("cond", "true")),
                ))

            defaults: Dict[str, str] = dict()
            raw_defaults: Dict[str, str] = entry.get("defaults", dict())
            for k, v in raw_defaults.items():
                defaults[str(k)] = str(v)

            result[comp_name] = PscadMasterDef(
                name=comp_name,
                group=str(entry.get("group", "")),
                ports=ports,
                defaults=defaults,
            )
        return result


def lookup_master_def(master_lib: Dict[str, PscadMasterDef],
                      comp_name: str) -> Optional[PscadMasterDef]:
    """
    Look up a master library definition by name, normalizing hyphens and underscores.

    :param master_lib: Loaded master library dictionary.
    :param comp_name: Component name (without ``master:`` prefix).
    :return: Matching ``PscadMasterDef`` or ``None``.
    """
    direct: Optional[PscadMasterDef] = master_lib.get(comp_name, None)
    if direct is not None:
        return direct
    else:
        alt_hyphen: str = comp_name.replace("_", "-")
        found_h: Optional[PscadMasterDef] = master_lib.get(alt_hyphen, None)
        if found_h is not None:
            return found_h
        else:
            alt_under: str = comp_name.replace("-", "_")
            return master_lib.get(alt_under, None)
