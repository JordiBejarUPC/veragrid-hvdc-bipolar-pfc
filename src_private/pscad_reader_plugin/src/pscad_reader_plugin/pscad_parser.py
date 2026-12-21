# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import os
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Set, Tuple

from VeraGridEngine.basic_structures import Logger
from pscad_reader_plugin.master_library import (
    PscadMasterDef,
    PscadPortDef,
    load_master_library,
    lookup_master_def,
)
from pscad_reader_plugin.pscad_units import parse_pscad_float, parse_pscad_int


_COND_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class PscadBusRecord:
    """
    Parsed PSCAD schematic bus bar (``<Wire classid="Bus">``).
    """

    __slots__ = ("comp_id", "name", "base_kv", "vm", "va", "node_id", "x", "y")

    def __init__(self,
                 comp_id: str,
                 name: str,
                 base_kv: float,
                 vm: float,
                 va: float,
                 node_id: int,
                 x: float,
                 y: float) -> None:
        """
        Initialize a PSCAD bus record.

        :param comp_id: PSCAD XML element id.
        :param name: Bus name.
        :param base_kv: Base line-to-line voltage in kV.
        :param vm: Voltage magnitude in pu.
        :param va: Voltage angle in degrees.
        :param node_id: Resolved electrical node index.
        :param x: Schematic X coordinate.
        :param y: Schematic Y coordinate.
        """
        self.comp_id: str = comp_id
        self.name: str = name
        self.base_kv: float = base_kv
        self.vm: float = vm
        self.va: float = va
        self.node_id: int = node_id
        self.x: float = x
        self.y: float = y


class PscadComponentRecord:
    """
    Parsed electrical component instance with resolved port-to-node mappings.
    """

    __slots__ = ("comp_id", "defn", "name", "page_path", "x", "y", "orient", "params", "port_nodes")

    def __init__(self,
                 comp_id: str,
                 defn: str,
                 name: str,
                 page_path: str,
                 x: float,
                 y: float,
                 orient: int,
                 params: Dict[str, str],
                 port_nodes: Dict[str, int]) -> None:
        """
        Initialize a PSCAD component record.

        :param comp_id: Component XML id.
        :param defn: Definition reference (e.g. ``"master:source_3"``).
        :param name: Component instance name.
        :param page_path: Hierarchical page path.
        :param x: Schematic X coordinate.
        :param y: Schematic Y coordinate.
        :param orient: Orientation index 0..7.
        :param params: Resolved parameter dictionary.
        :param port_nodes: Mapping from port name to resolved electrical node index.
        """
        self.comp_id: str = comp_id
        self.defn: str = defn
        self.name: str = name
        self.page_path: str = page_path
        self.x: float = x
        self.y: float = y
        self.orient: int = orient
        self.params: Dict[str, str] = params
        self.port_nodes: Dict[str, int] = port_nodes


class PscadTransmissionLineRecord:
    """
    Parsed PSCAD ``<Wire classid="TLine">`` or ``<Wire classid="Cable">`` element.
    """

    __slots__ = ("comp_id", "kind", "name", "page_path", "params", "node_from", "node_to", "x", "y")

    def __init__(self,
                 comp_id: str,
                 kind: str,
                 name: str,
                 page_path: str,
                 params: Dict[str, str],
                 node_from: int,
                 node_to: int,
                 x: float,
                 y: float) -> None:
        """
        Initialize a PSCAD transmission line or cable record.

        :param comp_id: XML id.
        :param kind: ``"TLine"`` or ``"Cable"``.
        :param name: Line or cable name.
        :param page_path: Hierarchical page path.
        :param params: Component parameters from inner ``<User>``.
        :param node_from: Electrical node index at start terminal.
        :param node_to: Electrical node index at end terminal.
        :param x: Schematic X coordinate.
        :param y: Schematic Y coordinate.
        """
        self.comp_id: str = comp_id
        self.kind: str = kind
        self.name: str = name
        self.page_path: str = page_path
        self.params: Dict[str, str] = params
        self.node_from: int = node_from
        self.node_to: int = node_to
        self.x: float = x
        self.y: float = y


class PscadProjectData:
    """
    Container for a parsed PSCAD project and its resolved electrical topology.
    """

    __slots__ = (
        "name",
        "version",
        "target",
        "description",
        "time_duration",
        "time_step",
        "substitutions",
        "buses",
        "components",
        "tlines",
        "ground_nodes",
        "node_count",
        "node_coords",
    )

    def __init__(self,
                 name: str,
                 version: str,
                 target: str,
                 description: str,
                 time_duration: float,
                 time_step: float,
                 substitutions: Dict[str, str]) -> None:
        """
        Initialize a parsed PSCAD project container.

        :param name: Project name.
        :param version: PSCAD version string.
        :param target: Project target (``"EMTDC"`` or ``"Library"``).
        :param description: Project description.
        :param time_duration: Simulation duration in seconds.
        :param time_step: Simulation time step in microseconds.
        :param substitutions: Global substitution dictionary.
        """
        self.name: str = name
        self.version: str = version
        self.target: str = target
        self.description: str = description
        self.time_duration: float = time_duration
        self.time_step: float = time_step
        self.substitutions: Dict[str, str] = substitutions
        self.buses: List[PscadBusRecord] = list()
        self.components: List[PscadComponentRecord] = list()
        self.tlines: List[PscadTransmissionLineRecord] = list()
        self.ground_nodes: Set[int] = set()
        self.node_count: int = 0
        self.node_coords: Dict[int, Tuple[float, float]] = dict()


class _UnionFind:
    """
    Disjoint-set union structure for merging schematic coordinates into electrical nodes.
    """

    __slots__ = ("parent",)

    def __init__(self, size: int) -> None:
        """
        Initialize union-find with ``size`` elements.

        :param size: Number of elements.
        """
        self.parent: List[int] = list(range(size))

    def add_node(self) -> int:
        """
        Allocate a new singleton node and return its index.

        :return: New node index.
        """
        idx: int = len(self.parent)
        self.parent.append(idx)
        return idx

    def find(self, idx: int) -> int:
        """
        Find the canonical representative of ``idx`` with path compression.

        :param idx: Node index.
        :return: Root node index.
        """
        root: int = idx
        while self.parent[root] != root:
            root = self.parent[root]
        curr: int = idx
        while curr != root:
            nxt: int = self.parent[curr]
            self.parent[curr] = root
            curr = nxt
        return root

    def union(self, a: int, b: int) -> int:
        """
        Merge sets containing ``a`` and ``b``.

        :param a: First node index.
        :param b: Second node index.
        :return: Resulting root node index.
        """
        ra: int = self.find(a)
        rb: int = self.find(b)
        if ra == rb:
            return ra
        else:
            if ra < rb:
                self.parent[rb] = ra
                return ra
            else:
                self.parent[ra] = rb
                return rb


def transform_port_offset(px: int, py: int, orient: int) -> Tuple[int, int]:
    """
    Transform a local port offset ``(px, py)`` by PSCAD orientation ``orient`` (0..7).

    :param px: Local X offset.
    :param py: Local Y offset.
    :param orient: PSCAD orientation code 0..7.
    :return: Transformed ``(dx, dy)`` offset in canvas coordinates.
    """
    if orient == 0:
        return px, py
    elif orient == 1:
        return -py, px
    elif orient == 2:
        return -px, -py
    elif orient == 3:
        return py, -px
    elif orient == 4:
        return -px, py
    elif orient == 5:
        return -py, -px
    elif orient == 6:
        return px, -py
    elif orient == 7:
        return py, px
    else:
        return px, py


def _eval_port_condition(cond: str, params: Dict[str, str], substitutions: Dict[str, str]) -> bool:
    """
    Evaluate a PSCAD port visibility/activation condition expression safely without ``eval``.

    :param cond: Condition expression such as ``"(View==1)"`` or ``"Grnd==0"``.
    :param params: Component parameter dictionary.
    :param substitutions: Global substitutions dictionary.
    :return: ``True`` if the port is active under ``params``.
    """
    text: str = cond.strip()
    if len(text) == 0 or text == "true" or text == "1":
        return True
    elif text == "false" or text == "0":
        return False
    else:
        # Replace C-style logical operators and evaluate simple comparisons conservatively.
        expr: str = text.replace("&&", " and ").replace("||", " or ").replace("!=", " __NEQ__ ")
        expr = expr.replace("!", " not ").replace(" __NEQ__ ", " != ")

        # Evaluate atomic comparisons first.
        or_parts: List[str] = expr.split(" or ")
        for or_part in or_parts:
            and_parts: List[str] = or_part.split(" and ")
            and_ok: bool = True
            for clause in and_parts:
                cl: str = clause.strip().strip("()")
                negated: bool = False
                if cl.startswith("not "):
                    negated = True
                    cl = cl[4:].strip().strip("()")
                else:
                    pass

                res: bool = False
                if "==" in cl:
                    lhs_s, rhs_s = cl.split("==", 1)
                    res = _eval_sum_expr(lhs_s, params, substitutions) == _eval_sum_expr(rhs_s, params, substitutions)
                elif "!=" in cl:
                    lhs_s, rhs_s = cl.split("!=", 1)
                    res = _eval_sum_expr(lhs_s, params, substitutions) != _eval_sum_expr(rhs_s, params, substitutions)
                elif ">=" in cl:
                    lhs_s, rhs_s = cl.split(">=", 1)
                    res = _eval_sum_expr(lhs_s, params, substitutions) >= _eval_sum_expr(rhs_s, params, substitutions)
                elif "<=" in cl:
                    lhs_s, rhs_s = cl.split("<=", 1)
                    res = _eval_sum_expr(lhs_s, params, substitutions) <= _eval_sum_expr(rhs_s, params, substitutions)
                elif ">" in cl:
                    lhs_s, rhs_s = cl.split(">", 1)
                    res = _eval_sum_expr(lhs_s, params, substitutions) > _eval_sum_expr(rhs_s, params, substitutions)
                elif "<" in cl:
                    lhs_s, rhs_s = cl.split("<", 1)
                    res = _eval_sum_expr(lhs_s, params, substitutions) < _eval_sum_expr(rhs_s, params, substitutions)
                else:
                    raw_tok: str = params.get(cl, "0")
                    res = parse_pscad_float(raw_tok, default=0.0, substitutions=substitutions) != 0.0

                if negated:
                    res = not res
                else:
                    pass

                if not res:
                    and_ok = False
                else:
                    pass

            if and_ok:
                return True
            else:
                pass
        return False


def _eval_sum_expr(expr_str: str, params: Dict[str, str], substitutions: Dict[str, str]) -> float:
    """
    Evaluate a simple additive expression like ``"MeasV+MeasP+MeasQ"`` or a literal number.

    :param expr_str: Expression string.
    :param params: Component parameter dictionary.
    :param substitutions: Global substitutions dictionary.
    :return: Numeric result.
    """
    parts: List[str] = expr_str.strip().split("+")
    total: float = 0.0
    for part in parts:
        tok: str = part.strip()
        if len(tok) == 0:
            pass
        elif _COND_TOKEN_RE.fullmatch(tok) is not None:
            raw: str = params.get(tok, "0")
            total += parse_pscad_float(raw, default=0.0, substitutions=substitutions)
        else:
            total += parse_pscad_float(tok, default=0.0, substitutions=substitutions)
    return total


def _extract_paramlist(elem: ET.Element) -> Dict[str, str]:
    """
    Extract ``<paramlist><param name="..." value="..."/></paramlist>`` into a dictionary.

    :param elem: Parent XML element containing ``paramlist`` children.
    :return: Dictionary of parameter names to string values.
    """
    params: Dict[str, str] = dict()
    for plist in elem.findall("paramlist"):
        for p in plist.findall("param"):
            pname: str = p.attrib.get("name", "")
            pval: str = p.attrib.get("value", "")
            if len(pname) > 0:
                params[pname] = pval
            else:
                pass
    return params


def _extract_definition_ports_and_defaults(defn_el: ET.Element) -> PscadMasterDef:
    """
    Build a ``PscadMasterDef`` from an XML ``<Definition>`` element.

    :param defn_el: XML ``<Definition>`` element.
    :return: ``PscadMasterDef`` instance.
    """
    name: str = defn_el.attrib.get("name", "")
    group: str = defn_el.attrib.get("group", "")
    ports: List[PscadPortDef] = list()
    svg_el: Optional[ET.Element] = defn_el.find("svg")
    if svg_el is not None:
        for p in svg_el.findall("port"):
            if p.attrib.get("model", "") == "Natural":
                ports.append(PscadPortDef(
                    name=p.attrib.get("name", ""),
                    x=int(float(p.attrib.get("x", "0"))),
                    y=int(float(p.attrib.get("y", "0"))),
                    dim=int(float(p.attrib.get("dim", "0"))),
                    port_type=p.attrib.get("type", ""),
                    internal=p.attrib.get("internal", "false") == "true",
                    cond=(p.text if p.text is not None else "true").strip(),
                ))
            else:
                pass
    else:
        pass

    defaults: Dict[str, str] = dict()
    for p in defn_el.findall(".//form//parameter"):
        pname: str = p.attrib.get("name", "")
        if len(pname) > 0:
            val_el: Optional[ET.Element] = p.find("value")
            if val_el is not None and val_el.text is not None:
                defaults[pname] = val_el.text.strip()
            else:
                defaults[pname] = ""
        else:
            pass

    return PscadMasterDef(name=name, group=group, ports=ports, defaults=defaults)


def _point_on_segment(px: int, py: int, x1: int, y1: int, x2: int, y2: int) -> bool:
    """
    Check whether point ``(px, py)`` lies on the orthogonal segment ``(x1, y1)-(x2, y2)``.

    :param px: Point X.
    :param py: Point Y.
    :param x1: Segment start X.
    :param y1: Segment start Y.
    :param x2: Segment end X.
    :param y2: Segment end Y.
    :return: ``True`` if the point lies on the segment.
    """
    if x1 == x2 and px == x1:
        lo_y: int = min(y1, y2)
        hi_y: int = max(y1, y2)
        return lo_y <= py <= hi_y
    elif y1 == y2 and py == y1:
        lo_x: int = min(x1, x2)
        hi_x: int = max(x1, x2)
        return lo_x <= px <= hi_x
    else:
        return False


def _resolve_definition(defn_ref: str,
                        local_defs: Dict[str, PscadMasterDef],
                        ext_libs: Dict[str, Dict[str, PscadMasterDef]],
                        master_lib: Dict[str, PscadMasterDef]) -> Optional[PscadMasterDef]:
    """
    Resolve a component definition reference like ``"master:source_3"`` or ``"Case:SubPage"``.

    :param defn_ref: Definition reference string.
    :param local_defs: Definitions from the current project.
    :param ext_libs: Definitions from loaded external ``.pslx`` libraries.
    :param master_lib: Bundled master library definitions.
    :return: ``PscadMasterDef`` or ``None``.
    """
    if ":" in defn_ref:
        lib_name, comp_name = defn_ref.split(":", 1)
    else:
        lib_name = ""
        comp_name = defn_ref

    if lib_name == "master":
        return lookup_master_def(master_lib, comp_name)
    elif len(lib_name) > 0:
        lib_dict: Optional[Dict[str, PscadMasterDef]] = ext_libs.get(lib_name, None)
        if lib_dict is not None:
            found: Optional[PscadMasterDef] = lib_dict.get(comp_name, None)
            if found is not None:
                return found
            else:
                pass
        else:
            pass
        return local_defs.get(comp_name, None)
    else:
        return local_defs.get(comp_name, None)


def _get_or_create_coord_node(cx: int,
                               cy: int,
                               coord_to_node: Dict[Tuple[int, int], int],
                               uf: _UnionFind,
                               node_coords: Dict[int, Tuple[float, float]]) -> int:
    """
    Get or allocate a union-find node index for schematic coordinate ``(cx, cy)``.

    :param cx: Canvas X coordinate.
    :param cy: Canvas Y coordinate.
    :param coord_to_node: Coordinate-to-node lookup table.
    :param uf: Union-find instance.
    :param node_coords: Node-to-coordinate lookup table.
    :return: Node index.
    """
    key: Tuple[int, int] = (cx, cy)
    existing: Optional[int] = coord_to_node.get(key, None)
    if existing is not None:
        return existing
    else:
        nid: int = uf.add_node()
        coord_to_node[key] = nid
        node_coords[nid] = (float(cx), float(cy))
        return nid


def _parse_schematic_recursive(defn_el: ET.Element,
                               page_path: str,
                               project_name: str,
                               local_xml_defs: Dict[str, ET.Element],
                               local_defs: Dict[str, PscadMasterDef],
                               ext_libs: Dict[str, Dict[str, PscadMasterDef]],
                               master_lib: Dict[str, PscadMasterDef],
                               uf: _UnionFind,
                               project_data: PscadProjectData,
                               parent_port_nodes: Optional[Dict[str, int]],
                               visited_pages: Set[str]) -> None:
    """
    Parse a PSCAD ``<Definition>`` schematic, connecting wires, buses, components, and sub-pages.

    :param defn_el: XML ``<Definition>`` element.
    :param page_path: Hierarchical page path string.
    :param project_name: Current project name.
    :param local_xml_defs: Map of local definition name to XML element.
    :param local_defs: Map of local definition name to ``PscadMasterDef``.
    :param ext_libs: External library definitions.
    :param master_lib: Bundled master library definitions.
    :param uf: Global union-find structure.
    :param project_data: Output project data container.
    :param parent_port_nodes: Mapping from subpage port name to parent node index.
    :param visited_pages: Set of visited definition names to prevent recursion cycles.
    """
    sch: Optional[ET.Element] = defn_el.find("schematic")
    if sch is None:
        return
    else:
        pass

    coord_to_node: Dict[Tuple[int, int], int] = dict()
    segments: List[Tuple[int, int, int, int, int]] = list()

    # 1. Process all Wire elements (WireOrthogonal, Bus, TLine, Cable, WireBranch).
    for wire in sch.findall("Wire"):
        if wire.attrib.get("disable", "false") == "true":
            pass
        else:
            cid: str = wire.attrib.get("classid", "")
            wx: int = int(float(wire.attrib.get("x", "0")))
            wy: int = int(float(wire.attrib.get("y", "0")))
            verts: List[Tuple[int, int]] = list()
            for v in wire.findall("vertex"):
                vx: int = wx + int(float(v.attrib.get("x", "0")))
                vy: int = wy + int(float(v.attrib.get("y", "0")))
                verts.append((vx, vy))

            if cid in ("WireOrthogonal", "Bus"):
                if len(verts) == 0:
                    verts.append((wx, wy))
                    ww: int = int(float(wire.attrib.get("w", "0")))
                    wh: int = int(float(wire.attrib.get("h", "0")))
                    if ww != 0 or wh != 0:
                        verts.append((wx + ww, wy + wh))
                    else:
                        pass
                else:
                    pass

                first_node: int = _get_or_create_coord_node(
                    verts[0][0], verts[0][1], coord_to_node, uf, project_data.node_coords
                )
                for idx in range(1, len(verts)):
                    p_prev: Tuple[int, int] = verts[idx - 1]
                    p_curr: Tuple[int, int] = verts[idx]
                    n_curr: int = _get_or_create_coord_node(
                        p_curr[0], p_curr[1], coord_to_node, uf, project_data.node_coords
                    )
                    first_node = uf.union(first_node, n_curr)
                    segments.append((p_prev[0], p_prev[1], p_curr[0], p_curr[1], first_node))

                if cid == "Bus":
                    bparams: Dict[str, str] = _extract_paramlist(wire)
                    bname: str = bparams.get("Name", "")
                    if len(bname) == 0:
                        bname = wire.attrib.get("name", "Bus_" + wire.attrib.get("id", ""))
                    else:
                        pass
                    base_kv: float = parse_pscad_float(
                        bparams.get("BaseKV", "1.0"),
                        default=1.0,
                        target_unit="kV",
                        default_unit="kV",
                        substitutions=project_data.substitutions,
                    )
                    vm: float = parse_pscad_float(
                        bparams.get("VM", "1.0"),
                        default=1.0,
                        substitutions=project_data.substitutions,
                    )
                    va: float = parse_pscad_float(
                        bparams.get("VA", "0.0"),
                        default=0.0,
                        target_unit="deg",
                        default_unit="deg",
                        substitutions=project_data.substitutions,
                    )
                    project_data.buses.append(PscadBusRecord(
                        comp_id=wire.attrib.get("id", ""),
                        name=bname,
                        base_kv=base_kv,
                        vm=vm,
                        va=va,
                        node_id=first_node,
                        x=float(wx),
                        y=float(wy),
                    ))
                else:
                    pass

            elif cid in ("TLine", "Cable"):
                if len(verts) >= 2:
                    n_from: int = _get_or_create_coord_node(
                        verts[0][0], verts[0][1], coord_to_node, uf, project_data.node_coords
                    )
                    n_to: int = _get_or_create_coord_node(
                        verts[-1][0], verts[-1][1], coord_to_node, uf, project_data.node_coords
                    )
                    inner_user: Optional[ET.Element] = wire.find("User")
                    tparams: Dict[str, str] = _extract_paramlist(inner_user) if inner_user is not None else _extract_paramlist(wire)
                    tname: str = tparams.get("Name", wire.attrib.get("name", cid))
                    project_data.tlines.append(PscadTransmissionLineRecord(
                        comp_id=wire.attrib.get("id", ""),
                        kind=cid,
                        name=tname,
                        page_path=page_path,
                        params=tparams,
                        node_from=n_from,
                        node_to=n_to,
                        x=float(wx),
                        y=float(wy),
                    ))
                else:
                    pass

            elif cid == "WireBranch":
                sub_defn_name: str = wire.attrib.get("defn", "")
                sub_el: Optional[ET.Element] = local_xml_defs.get(sub_defn_name, None)
                if sub_el is not None and sub_defn_name not in visited_pages:
                    visited_pages.add(sub_defn_name)
                    _parse_schematic_recursive(
                        defn_el=sub_el,
                        page_path=page_path + "/" + sub_defn_name,
                        project_name=project_name,
                        local_xml_defs=local_xml_defs,
                        local_defs=local_defs,
                        ext_libs=ext_libs,
                        master_lib=master_lib,
                        uf=uf,
                        project_data=project_data,
                        parent_port_nodes=None,
                        visited_pages=visited_pages,
                    )
                else:
                    pass
            else:
                pass

    # 2. Process all User component instances on this schematic.
    named_xnodes: Dict[str, int] = dict()
    user_elements: List[ET.Element] = sch.findall("User")
    subpage_calls: List[Tuple[ET.Element, str, Dict[str, int]]] = list()

    for user in user_elements:
        if user.attrib.get("disable", "false") == "true":
            pass
        else:
            defn_ref: str = user.attrib.get("defn", "")
            comp_def: Optional[PscadMasterDef] = _resolve_definition(defn_ref, local_defs, ext_libs, master_lib)
            if comp_def is None:
                pass
            else:
                ux: int = int(float(user.attrib.get("x", "0")))
                uy: int = int(float(user.attrib.get("y", "0")))
                orient: int = int(float(user.attrib.get("orient", "0")))

                # Merge default parameters with instance overrides.
                merged_params: Dict[str, str] = dict(comp_def.defaults)
                inst_params: Dict[str, str] = _extract_paramlist(user)
                for pk, pv in inst_params.items():
                    merged_params[pk] = pv

                port_nodes: Dict[str, int] = dict()
                for port in comp_def.ports:
                    if port.internal:
                        pass
                    else:
                        active: bool = _eval_port_condition(port.cond, merged_params, project_data.substitutions)
                        if active:
                            dx, dy = transform_port_offset(port.x, port.y, orient)
                            nid: int = _get_or_create_coord_node(
                                ux + dx, uy + dy, coord_to_node, uf, project_data.node_coords
                            )
                            port_nodes[port.name] = nid
                            if port.port_type == "Ground":
                                project_data.ground_nodes.add(nid)
                            else:
                                pass
                        else:
                            pass

                # Handle special topology-merging master components.
                short_name: str = defn_ref.split(":", 1)[1] if ":" in defn_ref else defn_ref
                if defn_ref == "master:ground":
                    g_nid: Optional[int] = port_nodes.get("A", None)
                    if g_nid is not None:
                        project_data.ground_nodes.add(g_nid)
                    else:
                        pass
                elif defn_ref in ("master:multimeter", "master:ammeter"):
                    p_a: Optional[int] = port_nodes.get("A", port_nodes.get("N1", None))
                    p_b: Optional[int] = port_nodes.get("B", port_nodes.get("N2", None))
                    if p_a is not None and p_b is not None:
                        uf.union(p_a, p_b)
                    else:
                        pass
                elif defn_ref in ("master:xnode", "master:nodelabel"):
                    xname: str = merged_params.get("Name", "")
                    xnid: Optional[int] = port_nodes.get("N", port_nodes.get("A", None))
                    if xnid is not None and len(xname) > 0:
                        prev_x: Optional[int] = named_xnodes.get(xname, None)
                        if prev_x is not None:
                            uf.union(prev_x, xnid)
                        else:
                            named_xnodes[xname] = xnid
                        if parent_port_nodes is not None:
                            p_node: Optional[int] = parent_port_nodes.get(xname, None)
                            if p_node is not None:
                                uf.union(p_node, xnid)
                            else:
                                pass
                        else:
                            pass
                    else:
                        pass
                elif defn_ref == "master:pin":
                    pin_name: str = merged_params.get("Name", user.attrib.get("name", ""))
                    pnid: Optional[int] = port_nodes.get("N", None)
                    if pnid is not None and parent_port_nodes is not None:
                        if len(pin_name) > 0 and pin_name in parent_port_nodes:
                            uf.union(parent_port_nodes[pin_name], pnid)
                        elif len(parent_port_nodes) == 1:
                            only_node: int = next(iter(parent_port_nodes.values()))
                            uf.union(only_node, pnid)
                        else:
                            pass
                    else:
                        pass
                else:
                    # Check if this User is a call to a local sub-page definition.
                    is_local_subpage: bool = False
                    if ":" not in defn_ref or defn_ref.startswith(project_name + ":"):
                        sub_el_xml: Optional[ET.Element] = local_xml_defs.get(short_name, None)
                        if sub_el_xml is not None and sub_el_xml.find("schematic") is not None:
                            is_local_subpage = True
                            subpage_calls.append((sub_el_xml, short_name, port_nodes))
                        else:
                            pass
                    else:
                        pass

                    if not is_local_subpage:
                        cname: str = merged_params.get("Name", merged_params.get("NAME", user.attrib.get("name", "")))
                        project_data.components.append(PscadComponentRecord(
                            comp_id=user.attrib.get("id", ""),
                            defn=defn_ref,
                            name=cname,
                            page_path=page_path,
                            x=float(ux),
                            y=float(uy),
                            orient=orient,
                            params=merged_params,
                            port_nodes=port_nodes,
                        ))
                    else:
                        pass

    # 3. Connect any coordinate points that lie on orthogonal Wire/Bus segments (T-junctions).
    for (cx, cy), nid in coord_to_node.items():
        for (x1, y1, x2, y2, seg_nid) in segments:
            if _point_on_segment(cx, cy, x1, y1, x2, y2):
                uf.union(nid, seg_nid)
            else:
                pass

    # 4. Recurse into any local sub-page User calls.
    for (sub_el_xml, short_name, p_nodes) in subpage_calls:
        if short_name not in visited_pages:
            visited_pages.add(short_name)
            _parse_schematic_recursive(
                defn_el=sub_el_xml,
                page_path=page_path + "/" + short_name,
                project_name=project_name,
                local_xml_defs=local_xml_defs,
                local_defs=local_defs,
                ext_libs=ext_libs,
                master_lib=master_lib,
                uf=uf,
                project_data=project_data,
                parent_port_nodes=p_nodes,
                visited_pages=visited_pages,
            )
        else:
            pass


def _load_library_definitions(file_path: str, logger: Logger) -> Tuple[str, Dict[str, PscadMasterDef]]:
    """
    Load ``<Definition>`` entries from an external ``.pslx`` library file.

    :param file_path: Path to ``.pslx`` file.
    :param logger: Logger instance.
    :return: Tuple ``(library_name, definitions_dict)``.
    """
    defs: Dict[str, PscadMasterDef] = dict()
    if not os.path.exists(file_path):
        logger.add_warning("PSCAD library file not found", value=file_path)
        return "", defs
    else:
        tree = ET.parse(file_path)
        root: ET.Element = tree.getroot()
        lib_name: str = root.attrib.get("name", os.path.splitext(os.path.basename(file_path))[0])
        defs_el: Optional[ET.Element] = root.find("definitions")
        if defs_el is not None:
            for d in defs_el.findall("Definition"):
                mdef: PscadMasterDef = _extract_definition_ports_and_defaults(d)
                if len(mdef.name) > 0:
                    defs[mdef.name] = mdef
                else:
                    pass
        else:
            pass
        return lib_name, defs


def parse_pscad_file(file_path: str,
                     logger: Optional[Logger] = None,
                     extra_library_paths: Optional[List[str]] = None) -> PscadProjectData:
    """
    Parse a PSCAD ``.pscx``, ``.pslx``, or ``.pswx`` file into a ``PscadProjectData`` object.

    :param file_path: Path to the PSCAD file.
    :param logger: Optional VeraGrid ``Logger``.
    :param extra_library_paths: Optional list of extra ``.pslx`` library file paths.
    :return: Parsed ``PscadProjectData`` with resolved electrical node indices.
    """
    log: Logger = logger if logger is not None else Logger()
    ext: str = os.path.splitext(file_path)[1].lower()
    ext_libs: Dict[str, Dict[str, PscadMasterDef]] = dict()
    if extra_library_paths is not None:
        for lib_fp in extra_library_paths:
            if os.path.exists(lib_fp):
                lname, ldefs = _load_library_definitions(lib_fp, log)
                if len(lname) > 0:
                    ext_libs[lname] = ldefs
                else:
                    pass
            else:
                pass
    else:
        pass
    case_path: str = file_path

    if ext == ".pswx":
        wtree = ET.parse(file_path)
        wroot: ET.Element = wtree.getroot()
        base_dir: str = os.path.dirname(file_path)
        found_case: str = ""
        for proj_el in wroot.findall(".//project"):
            ptype: str = proj_el.attrib.get("type", "")
            rel_fp: str = proj_el.attrib.get("filepath", "").replace("\\", os.sep)
            abs_fp: str = os.path.normpath(os.path.join(base_dir, rel_fp))
            if ptype == "Library" and os.path.exists(abs_fp):
                lname, ldefs = _load_library_definitions(abs_fp, log)
                if len(lname) > 0:
                    ext_libs[lname] = ldefs
                else:
                    pass
            elif ptype == "Case" and len(found_case) == 0 and os.path.exists(abs_fp):
                found_case = abs_fp
            else:
                pass
        if len(found_case) == 0:
            raise ValueError("No Case (.pscx) project found in PSCAD workspace: " + file_path)
        else:
            case_path = found_case
    else:
        pass

    tree = ET.parse(case_path)
    root: ET.Element = tree.getroot()
    proj_name: str = root.attrib.get("name", os.path.splitext(os.path.basename(case_path))[0])
    version: str = root.attrib.get("version", "")
    target: str = root.attrib.get("Target", "EMTDC")

    settings: Dict[str, str] = _extract_paramlist(root)
    description: str = settings.get("description", "")
    time_duration: float = parse_pscad_float(settings.get("time_duration", "0.5"), default=0.5)
    time_step: float = parse_pscad_float(settings.get("time_step", "50.0"), default=50.0)

    substitutions: Dict[str, str] = dict()
    glob_el: Optional[ET.Element] = root.find("GlobalSubstitutions")
    if glob_el is not None:
        substitutions = _extract_paramlist(glob_el)
    else:
        pass

    project_data: PscadProjectData = PscadProjectData(
        name=proj_name,
        version=version,
        target=target,
        description=description,
        time_duration=time_duration,
        time_step=time_step,
        substitutions=substitutions,
    )

    local_xml_defs: Dict[str, ET.Element] = dict()
    local_defs: Dict[str, PscadMasterDef] = dict()
    defs_el: Optional[ET.Element] = root.find("definitions")
    if defs_el is not None:
        for d in defs_el.findall("Definition"):
            dname: str = d.attrib.get("name", "")
            if len(dname) > 0:
                local_xml_defs[dname] = d
                local_defs[dname] = _extract_definition_ports_and_defaults(d)
            else:
                pass
    else:
        pass

    master_lib: Dict[str, PscadMasterDef] = load_master_library()
    uf: _UnionFind = _UnionFind(0)

    # Start from Main when available (Station only holds the top-level Main call and canvas settings).
    entry_name: str = "Main" if "Main" in local_xml_defs else ("Station" if "Station" in local_xml_defs else "")
    if len(entry_name) > 0:
        visited: Set[str] = set()
        visited.add(entry_name)
        _parse_schematic_recursive(
            defn_el=local_xml_defs[entry_name],
            page_path=entry_name,
            project_name=proj_name,
            local_xml_defs=local_xml_defs,
            local_defs=local_defs,
            ext_libs=ext_libs,
            master_lib=master_lib,
            uf=uf,
            project_data=project_data,
            parent_port_nodes=None,
            visited_pages=visited,
        )
    else:
        log.add_warning("No Station or Main definition found in PSCAD file", value=case_path)

    # Normalize all node indices to canonical union-find roots.
    root_remap: Dict[int, int] = dict()
    for b in project_data.buses:
        b.node_id = _normalize_node_id(b.node_id, uf, root_remap)

    for c in project_data.components:
        new_ports: Dict[str, int] = dict()
        for pname, pnid in c.port_nodes.items():
            new_ports[pname] = _normalize_node_id(pnid, uf, root_remap)
        c.port_nodes = new_ports

    for tl in project_data.tlines:
        tl.node_from = _normalize_node_id(tl.node_from, uf, root_remap)
        tl.node_to = _normalize_node_id(tl.node_to, uf, root_remap)

    new_gnd: Set[int] = set()
    for gn in project_data.ground_nodes:
        new_gnd.add(_normalize_node_id(gn, uf, root_remap))
    project_data.ground_nodes = new_gnd

    new_coords: Dict[int, Tuple[float, float]] = dict()
    for raw_nid, xy in project_data.node_coords.items():
        norm_id: int = _normalize_node_id(raw_nid, uf, root_remap)
        if norm_id not in new_coords:
            new_coords[norm_id] = xy
        else:
            pass
    project_data.node_coords = new_coords
    project_data.node_count = len(root_remap)

    return project_data


def _normalize_node_id(raw_nid: int, uf: _UnionFind, root_remap: Dict[int, int]) -> int:
    """
    Map a raw union-find node id to a dense canonical integer index.

    :param raw_nid: Raw union-find node id.
    :param uf: Union-find structure.
    :param root_remap: Canonical root-to-index mapping.
    :return: Dense canonical node index.
    """
    r: int = uf.find(raw_nid)
    mapped: Optional[int] = root_remap.get(r, None)
    if mapped is not None:
        return mapped
    else:
        new_id: int = len(root_remap)
        root_remap[r] = new_id
        return new_id
