# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import math
from typing import Dict, List, Optional, Set, Tuple

import VeraGridEngine.Devices as dev
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import WindingType
from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Templates.bus_templates import get_bus_emt_template
from VeraGridEngine.Templates.Emt.line.pi_line_emt_template import get_pi_line_emt_template
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from pscad_reader_plugin.pscad_parser import (
    PscadBusRecord,
    PscadComponentRecord,
    PscadProjectData,
    PscadTransmissionLineRecord,
    parse_pscad_file,
)
from pscad_reader_plugin.pscad_units import parse_pscad_float, parse_pscad_int
from pscad_reader_plugin.templates.pscad_template_registry import build_pscad_emt_template


def _short_defn_name(defn_ref: str) -> str:
    """
    Extract normalized lowercase short component name from a PSCAD ``defn`` reference.

    :param defn_ref: Definition string such as ``"master:xfmr_3p2w"``.
    :return: Normalized short name with hyphens converted to underscores.
    """
    raw: str = defn_ref.split(":", 1)[1] if ":" in defn_ref else defn_ref
    return raw.lower().replace("-", "_")


def _get_two_terminal_nodes(comp: PscadComponentRecord,
                            port_pairs: List[Tuple[str, str]]) -> Tuple[Optional[int], Optional[int]]:
    """
    Resolve a pair of terminal node indices from a component's ``port_nodes`` using candidate port pairs.

    :param comp: Parsed component record.
    :param port_pairs: Ordered list of ``(port_a, port_b)`` candidate names.
    :return: Tuple ``(node_a, node_b)`` or ``(None, None)``.
    """
    for pa, pb in port_pairs:
        na: Optional[int] = comp.port_nodes.get(pa, None)
        nb: Optional[int] = comp.port_nodes.get(pb, None)
        if na is not None and nb is not None:
            return na, nb
        else:
            pass
    return None, None


def _get_first_port_node(comp: PscadComponentRecord, candidates: List[str]) -> Optional[int]:
    """
    Return the first matching node index from ``comp.port_nodes`` for ``candidates``.

    :param comp: Parsed component record.
    :param candidates: Ordered list of port names.
    :return: Node index or ``None``.
    """
    for pname in candidates:
        nid: Optional[int] = comp.port_nodes.get(pname, None)
        if nid is not None:
            return nid
        else:
            pass
    return None


def _detect_base_frequency(project_data: PscadProjectData) -> float:
    """
    Detect system base frequency in Hz from PSCAD sources, transformers, or transmission lines.

    :param project_data: Parsed PSCAD project data.
    :return: Base frequency in Hz (defaults to ``60.0``).
    """
    subs: Dict[str, str] = project_data.substitutions
    for comp in project_data.components:
        sname: str = _short_defn_name(comp.defn)
        if sname in ("source_3", "source3", "source3r", "source_1", "source1", "xfmr_3p2w", "xfmr_3p3w", "xfmr_3p3w2"):
            raw_f: str = comp.params.get("f", comp.params.get("F", ""))
            if len(raw_f) > 0:
                f_val: float = parse_pscad_float(raw_f, default=0.0, target_unit="Hz", default_unit="Hz", substitutions=subs)
                if f_val > 1.0:
                    return f_val
                else:
                    pass
            else:
                pass
        else:
            pass

    for tl in project_data.tlines:
        raw_f = tl.params.get("Freq", "")
        if len(raw_f) > 0:
            f_val = parse_pscad_float(raw_f, default=0.0, target_unit="Hz", default_unit="Hz", substitutions=subs)
            if 10.0 <= f_val <= 120.0:
                return f_val
            else:
                pass
        else:
            pass

    return 60.0


def _add_voltage_edge(u: Optional[int],
                      v: Optional[int],
                      ground_nodes: Set[int],
                      adj: Dict[int, List[int]]) -> None:
    """
    Add an undirected adjacency edge between non-ground nodes for voltage propagation.

    :param u: First node id.
    :param v: Second node id.
    :param ground_nodes: Set of ground node ids.
    :param adj: Adjacency map to populate.
    """
    if u is not None and v is not None and u != v:
        if u not in ground_nodes and v not in ground_nodes:
            if u not in adj:
                adj[u] = list()
            else:
                pass
            if v not in adj:
                adj[v] = list()
            else:
                pass
            adj[u].append(v)
            adj[v].append(u)
        else:
            pass
    else:
        pass


def _infer_node_voltages(project_data: PscadProjectData) -> Dict[int, float]:
    """
    Infer nominal line-to-line voltages (kV) for electrical nodes and propagate across branches.

    :param project_data: Parsed PSCAD project data.
    :return: Mapping from ``node_id`` to nominal voltage in kV.
    """
    subs: Dict[str, str] = project_data.substitutions
    node_kv: Dict[int, float] = dict()

    # 1. Explicit BusBaseKV values (prefer non-default values != 1.0 kV when available).
    for bus_rec in project_data.buses:
        if bus_rec.base_kv > 0.0 and bus_rec.node_id not in project_data.ground_nodes:
            if bus_rec.node_id not in node_kv or abs(bus_rec.base_kv - 1.0) > 1e-6:
                node_kv[bus_rec.node_id] = bus_rec.base_kv
            else:
                pass
        else:
            pass

    # 2. Seed voltages from sources, transformers, and fixed loads.
    adj: Dict[int, List[int]] = dict()

    for tl in project_data.tlines:
        _add_voltage_edge(tl.node_from, tl.node_to, project_data.ground_nodes, adj)

    for comp in project_data.components:
        sname: str = _short_defn_name(comp.defn)
        if sname in ("source_3", "source3", "source3r", "source_1", "source1"):
            port_candidates: List[str] = ["N", "NA", "NB", "NC"] if sname in ("source_3", "source_1") else ["N3", "A", "B", "C"]
            nid: Optional[int] = _get_first_port_node(comp, port_candidates)
            vm_kv: float = parse_pscad_float(
                comp.params.get("Vm", comp.params.get("Vbase", "0")),
                default=0.0,
                target_unit="kV",
                default_unit="kV",
                substitutions=subs,
            )
            if nid is not None and vm_kv > 0.0 and nid not in project_data.ground_nodes:
                node_kv[nid] = vm_kv
            else:
                pass
        elif sname == "fixed_load":
            nid = _get_first_port_node(comp, ["IA", "A"])
            vbo_lg: float = parse_pscad_float(
                comp.params.get("VBO", "0"),
                default=0.0,
                target_unit="kV",
                default_unit="kV",
                substitutions=subs,
            )
            if nid is not None and vbo_lg > 0.0 and nid not in project_data.ground_nodes:
                if nid not in node_kv:
                    node_kv[nid] = vbo_lg * math.sqrt(3.0)
                else:
                    pass
            else:
                pass
        elif sname in ("xfmr_3p2w", "xfmr_2w", "umec_xfmr_2w"):
            n1: Optional[int] = _get_first_port_node(comp, ["N1", "A1", "B1", "C1"])
            n2: Optional[int] = _get_first_port_node(comp, ["N2", "A2", "B2", "C2"])
            v1: float = parse_pscad_float(comp.params.get("V1", "0"), default=0.0, target_unit="kV", default_unit="kV", substitutions=subs)
            v2: float = parse_pscad_float(comp.params.get("V2", "0"), default=0.0, target_unit="kV", default_unit="kV", substitutions=subs)
            if n1 is not None and v1 > 0.0 and n1 not in project_data.ground_nodes:
                node_kv[n1] = v1
            else:
                pass
            if n2 is not None and v2 > 0.0 and n2 not in project_data.ground_nodes:
                node_kv[n2] = v2
            else:
                pass
        elif sname in ("xfmr_3p3w", "xfmr_3p3w2", "xfmr_3w", "xfmr_3w2", "umec_xfmr_3w2"):
            n1 = _get_first_port_node(comp, ["N1", "A1"])
            n2 = _get_first_port_node(comp, ["N2", "A2"])
            n3: Optional[int] = _get_first_port_node(comp, ["N3", "A3"])
            v1 = parse_pscad_float(comp.params.get("V1", "0"), default=0.0, target_unit="kV", default_unit="kV", substitutions=subs)
            v2 = parse_pscad_float(comp.params.get("V2", "0"), default=0.0, target_unit="kV", default_unit="kV", substitutions=subs)
            v3: float = parse_pscad_float(comp.params.get("V3", "0"), default=0.0, target_unit="kV", default_unit="kV", substitutions=subs)
            if n1 is not None and v1 > 0.0 and n1 not in project_data.ground_nodes:
                node_kv[n1] = v1
            else:
                pass
            if n2 is not None and v2 > 0.0 and n2 not in project_data.ground_nodes:
                node_kv[n2] = v2
            else:
                pass
            if n3 is not None and v3 > 0.0 and n3 not in project_data.ground_nodes:
                node_kv[n3] = v3
            else:
                pass
        elif sname in ("breaker3", "breaker1", "resistor", "inductor", "capacitor", "coupled_3lines", "coupled_2lines"):
            na, nb = _get_two_terminal_nodes(comp, [("N1", "N2"), ("A1", "A2"), ("A", "B"), ("a1", "a2")])
            _add_voltage_edge(na, nb, project_data.ground_nodes, adj)
        else:
            pass

    # 3. Propagate known voltages across non-transformer same-voltage branches via BFS.
    queue: List[int] = list(node_kv.keys())
    head: int = 0
    while head < len(queue):
        curr: int = queue[head]
        head += 1
        kv: float = node_kv[curr]
        neighbors: List[int] = adj.get(curr, list())
        for nbr in neighbors:
            if nbr not in node_kv or abs(node_kv[nbr] - 1.0) < 1e-6 and abs(kv - 1.0) > 1e-6:
                node_kv[nbr] = kv
                queue.append(nbr)
            else:
                pass

    return node_kv


def _winding_type_from_yd(yd_val: int) -> WindingType:
    """
    Convert PSCAD winding configuration integer (0=Y, 1=Delta) to VeraGrid ``WindingType``.

    :param yd_val: PSCAD ``YD`` parameter integer.
    :return: ``WindingType`` enum value.
    """
    if yd_val == 1:
        return WindingType.Delta
    else:
        return WindingType.GroundedStar


def _ensure_bus(node_id: int,
                bus_by_node: Dict[int, dev.Bus],
                bus_rec_by_node: Dict[int, PscadBusRecord],
                node_kv: Dict[int, float],
                project_data: PscadProjectData,
                grid: dev.MultiCircuit) -> Optional[dev.Bus]:
    """
    Get or create a VeraGrid ``Bus`` for ``node_id`` if it is not a ground node.

    :param node_id: Canonical PSCAD electrical node id.
    :param bus_by_node: Cache of already created VeraGrid ``Bus`` objects.
    :param bus_rec_by_node: Map of explicit PSCAD ``Bus`` records by node id.
    :param node_kv: Inferred nominal voltage map in kV.
    :param project_data: Parsed PSCAD project data.
    :param grid: Target VeraGrid ``MultiCircuit``.
    :return: ``dev.Bus`` instance or ``None`` if ``node_id`` is grounded.
    """
    if node_id in project_data.ground_nodes:
        return None
    else:
        existing: Optional[dev.Bus] = bus_by_node.get(node_id, None)
        if existing is not None:
            return existing
        else:
            rec: Optional[PscadBusRecord] = bus_rec_by_node.get(node_id, None)
            vnom: float = node_kv.get(node_id, 10.0)
            if vnom <= 0.0:
                vnom = 10.0
            else:
                pass

            if rec is not None:
                bname: str = rec.name
                xpos: float = rec.x
                ypos: float = rec.y
                vm0: float = rec.vm if rec.vm > 0.0 else 1.0
                va0: float = math.radians(rec.va)
            else:
                bname = "Bus_" + str(node_id)
                coords: Tuple[float, float] = project_data.node_coords.get(node_id, (0.0, 0.0))
                xpos = coords[0]
                ypos = coords[1]
                vm0 = 1.0
                va0 = 0.0

            bus: dev.Bus = dev.Bus(
                name=bname,
                Vnom=vnom,
                xpos=xpos,
                ypos=ypos,
                Vm0=vm0,
                Va0=va0,
            )
            grid.add_bus(obj=bus)
            bus_by_node[node_id] = bus
            return bus


def pscad_project_to_veragrid(project_data: PscadProjectData, logger: Logger) -> dev.MultiCircuit:
    """
    Convert a parsed ``PscadProjectData`` structure into a VeraGrid ``MultiCircuit``.

    :param project_data: Parsed PSCAD project data.
    :param logger: VeraGrid ``Logger`` for diagnostics.
    :return: Populated ``MultiCircuit``.
    """
    f_base: float = _detect_base_frequency(project_data)
    s_base: float = 100.0
    omega: float = 2.0 * math.pi * f_base
    subs: Dict[str, str] = project_data.substitutions

    grid: dev.MultiCircuit = dev.MultiCircuit(
        name=project_data.name,
        Sbase=s_base,
        fbase=f_base,
    )
    if len(project_data.description) > 0:
        grid.comments = project_data.description
    else:
        pass

    node_kv: Dict[int, float] = _infer_node_voltages(project_data)
    bus_rec_by_node: Dict[int, PscadBusRecord] = dict()
    for bus_rec in project_data.buses:
        if bus_rec.node_id not in bus_rec_by_node:
            bus_rec_by_node[bus_rec.node_id] = bus_rec
        else:
            pass

    bus_by_node: Dict[int, dev.Bus] = dict()
    pending_emt_models: List[Tuple[object, str, Dict[str, str], str]] = list()
    pending_line_emt: List[Tuple[dev.Line, str]] = list()

    # Create explicit PSCAD Bus bars first.
    for bus_rec in project_data.buses:
        _ensure_bus(bus_rec.node_id, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)

    # Convert Transmission Lines and Cables (<Wire classid="TLine"> / <Wire classid="Cable">).
    for tl in project_data.tlines:
        b_from: Optional[dev.Bus] = _ensure_bus(tl.node_from, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
        b_to: Optional[dev.Bus] = _ensure_bus(tl.node_to, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
        if b_from is not None and b_to is not None:
            length_km: float = parse_pscad_float(
                tl.params.get("Length", "1.0"),
                default=1.0,
                target_unit="km",
                default_unit="km",
                substitutions=subs,
            )
            if length_km <= 0.0:
                length_km = 1.0
            else:
                pass
            # Typical overhead/cable positive-sequence per-km defaults when tower geometry is used.
            v_kv: float = b_from.Vnom if b_from.Vnom > 0.0 else 10.0
            z_base: float = (v_kv * v_kv) / s_base
            r_ohm_km: float = 0.05 if tl.kind == "TLine" else 0.04
            x_ohm_km: float = 0.35 if tl.kind == "TLine" else 0.12
            b_uS_km: float = 3.0 if tl.kind == "TLine" else 30.0
            r_pu: float = (r_ohm_km * length_km) / z_base
            x_pu: float = (x_ohm_km * length_km) / z_base
            b_pu: float = (b_uS_km * 1e-6 * length_km) * z_base
            line: dev.Line = dev.Line(
                bus_from=b_from,
                bus_to=b_to,
                name=tl.name,
                r=r_pu,
                x=max(x_pu, 1e-5),
                b=b_pu,
                length=length_km,
            )
            grid.add_line(obj=line)
            pending_line_emt.append((line, tl.name))
        else:
            pass

    slack_assigned: bool = False

    # Convert electrical User components.
    for comp in project_data.components:
        sname: str = _short_defn_name(comp.defn)
        cname: str = comp.name if len(comp.name) > 0 else sname + "_" + comp.comp_id

        if sname in ("source_3", "source3", "source3r", "source_1", "source1"):
            src_ports: List[str] = ["N", "NA", "NB", "NC"] if sname in ("source_3", "source_1") else ["N3", "A", "B", "C"]
            nid: Optional[int] = _get_first_port_node(comp, src_ports)
            if nid is not None:
                bus = _ensure_bus(nid, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                if bus is not None:
                    if not slack_assigned:
                        bus.is_slack = True
                        slack_assigned = True
                    else:
                        pass
                    vpu: float = parse_pscad_float(comp.params.get("Vpu", "1.0"), default=1.0, substitutions=subs)
                    snom: float = parse_pscad_float(
                        comp.params.get("Sbase", comp.params.get("MVA", "100.0")),
                        default=100.0,
                        target_unit="MVA",
                        default_unit="MVA",
                        substitutions=subs,
                    )
                    p_init: float = parse_pscad_float(comp.params.get("Pinit", "0.0"), default=0.0, target_unit="MW", default_unit="MW", substitutions=subs)
                    q_init: float = parse_pscad_float(comp.params.get("Qinit", "0.0"), default=0.0, target_unit="var", default_unit="Mvar", substitutions=subs) / 1e6
                    gen: dev.Generator = dev.Generator(
                        name=cname,
                        P=p_init,
                        Q=q_init,
                        vset=vpu if vpu > 0.0 else 1.0,
                        Snom=snom if snom > 0.0 else 100.0,
                        freq=f_base,
                    )
                    grid.add_generator(bus=bus, api_obj=gen)
                    pending_emt_models.append((gen, comp.defn, comp.params, cname))
                else:
                    pass
            else:
                pass

        elif sname in ("sync_machine", "ind_machine", "wound_rotor_im", "pm_machine", "wind_turbine", "windturb", "photovoltaic_source", "battery"):
            nid = _get_first_port_node(comp, ["NS", "NA", "NB", "NC", "N", "N3", "A", "B", "C"])
            if nid is not None:
                bus = _ensure_bus(nid, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                if bus is not None:
                    snom = parse_pscad_float(comp.params.get("Smva", comp.params.get("MVA", "100.0")), default=100.0, target_unit="MVA", default_unit="MVA", substitutions=subs)
                    gen = dev.Generator(
                        name=cname,
                        P=0.0,
                        vset=1.0,
                        Snom=snom if snom > 0.0 else 100.0,
                        freq=f_base,
                    )
                    grid.add_generator(bus=bus, api_obj=gen)
                    pending_emt_models.append((gen, comp.defn, comp.params, cname))
                else:
                    pass
            else:
                pass

        elif sname in ("cfilter", "arrester", "svc400", "tpflt", "tfaultn"):
            nid = _get_first_port_node(comp, ["A", "N", "N1", "NA"])
            if nid is not None:
                bus = _ensure_bus(nid, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                if bus is not None:
                    shunt_dev: dev.Shunt = dev.Shunt(name=cname, G=0.0, B=0.0)
                    grid.add_shunt(bus=bus, api_obj=shunt_dev)
                    pending_emt_models.append((shunt_dev, comp.defn, comp.params, cname))
                else:
                    pass
            else:
                pass

        elif sname in ("fixed_load", "fixed_load1"):
            nid = _get_first_port_node(comp, ["IA", "NA", "A"])
            if nid is not None:
                bus = _ensure_bus(nid, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                if bus is not None:
                    phase_mult: float = 3.0 if sname == "fixed_load" else 1.0
                    p_mw: float = phase_mult * parse_pscad_float(
                        comp.params.get("PO", "0.0"),
                        default=0.0,
                        target_unit="W",
                        default_unit="MW",
                        substitutions=subs,
                    ) / 1e6
                    q_mvar: float = phase_mult * parse_pscad_float(
                        comp.params.get("QO", "0.0"),
                        default=0.0,
                        target_unit="var",
                        default_unit="Mvar",
                        substitutions=subs,
                    ) / 1e6
                    load: dev.Load = dev.Load(name=cname, P=p_mw, Q=q_mvar)
                    grid.add_load(bus=bus, api_obj=load)
                    pending_emt_models.append((load, comp.defn, comp.params, cname))
                else:
                    pass
            else:
                pass

        elif sname in ("xfmr_3p2w", "xfmr_2w", "umec_xfmr_2w"):
            n1 = _get_first_port_node(comp, ["N1", "A1", "B1", "C1"])
            n2 = _get_first_port_node(comp, ["N2", "A2", "B2", "C2"])
            if n1 is not None and n2 is not None:
                b1: Optional[dev.Bus] = _ensure_bus(n1, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                b2: Optional[dev.Bus] = _ensure_bus(n2, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                if b1 is not None and b2 is not None:
                    tmva: float = parse_pscad_float(comp.params.get("Tmva", "100.0"), default=100.0, target_unit="MVA", default_unit="MVA", substitutions=subs)
                    v1_kv: float = parse_pscad_float(comp.params.get("V1", str(b1.Vnom)), default=b1.Vnom, target_unit="kV", default_unit="kV", substitutions=subs)
                    v2_kv: float = parse_pscad_float(comp.params.get("V2", str(b2.Vnom)), default=b2.Vnom, target_unit="kV", default_unit="kV", substitutions=subs)
                    xl_pu: float = parse_pscad_float(comp.params.get("Xl", "0.1"), default=0.1, substitutions=subs)
                    cul_pu: float = parse_pscad_float(comp.params.get("CuL", "0.0"), default=0.0, substitutions=subs)
                    nll_pu: float = parse_pscad_float(comp.params.get("NLL", "0.0"), default=0.0, substitutions=subs)
                    yd1: int = parse_pscad_int(comp.params.get("YD1", "0"), default=0, substitutions=subs)
                    yd2: int = parse_pscad_int(comp.params.get("YD2", "1"), default=1, substitutions=subs)
                    # Convert transformer-base pu to system Sbase=100 MVA pu.
                    scale: float = s_base / max(tmva, 1e-3)
                    r_sys: float = max(cul_pu * scale, 1e-20)
                    x_sys: float = max(xl_pu * scale, 1e-5)
                    xfmr: dev.Transformer2W = dev.Transformer2W(
                        bus_from=b1,
                        bus_to=b2,
                        name=cname,
                        HV=max(v1_kv, v2_kv),
                        LV=min(v1_kv, v2_kv),
                        nominal_power=tmva,
                        copper_losses=cul_pu * tmva * 1000.0,
                        iron_losses=nll_pu * tmva * 1000.0,
                        short_circuit_voltage=xl_pu * 100.0,
                        r=r_sys,
                        x=x_sys,
                        rate=tmva,
                        conn_f=_winding_type_from_yd(yd1),
                        conn_t=_winding_type_from_yd(yd2),
                    )
                    grid.add_transformer2w(obj=xfmr)
                    pending_emt_models.append((xfmr, comp.defn, comp.params, cname))
                else:
                    pass
            else:
                pass

        elif sname in ("xfmr_3p3w", "xfmr_3p3w2", "xfmr_3w", "xfmr_3w2", "umec_xfmr_3w2"):
            n1 = _get_first_port_node(comp, ["N1", "A1"])
            n2 = _get_first_port_node(comp, ["N2", "A2"])
            n3 = _get_first_port_node(comp, ["N3", "A3"])
            if n1 is not None and n2 is not None and n3 is not None:
                b1 = _ensure_bus(n1, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                b2 = _ensure_bus(n2, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                b3: Optional[dev.Bus] = _ensure_bus(n3, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                if b1 is not None and b2 is not None and b3 is not None:
                    tmva = parse_pscad_float(comp.params.get("Tmva", "100.0"), default=100.0, target_unit="MVA", default_unit="MVA", substitutions=subs)
                    v1_kv = parse_pscad_float(comp.params.get("V1", str(b1.Vnom)), default=b1.Vnom, target_unit="kV", default_unit="kV", substitutions=subs)
                    v2_kv = parse_pscad_float(comp.params.get("V2", str(b2.Vnom)), default=b2.Vnom, target_unit="kV", default_unit="kV", substitutions=subs)
                    v3_kv: float = parse_pscad_float(comp.params.get("V3", str(b3.Vnom)), default=b3.Vnom, target_unit="kV", default_unit="kV", substitutions=subs)
                    xl12: float = parse_pscad_float(comp.params.get("Xl12", "0.1"), default=0.1, substitutions=subs)
                    xl13: float = parse_pscad_float(comp.params.get("Xl13", "0.1"), default=0.1, substitutions=subs)
                    xl23: float = parse_pscad_float(comp.params.get("Xl23", "0.1"), default=0.1, substitutions=subs)
                    scale = s_base / max(tmva, 1e-3)
                    xfmr3: dev.Transformer3W = dev.Transformer3W(
                        bus1=b1,
                        bus2=b2,
                        bus3=b3,
                        name=cname,
                        V1=v1_kv,
                        V2=v2_kv,
                        V3=v3_kv,
                        r12=1e-20,
                        r23=1e-20,
                        r31=1e-20,
                        x12=max(xl12 * scale, 1e-5),
                        x23=max(xl23 * scale, 1e-5),
                        x31=max(xl13 * scale, 1e-5),
                        rate12=tmva,
                        rate23=tmva,
                        rate31=tmva,
                    )
                    grid.add_transformer3w(obj=xfmr3)
                else:
                    pass
            else:
                pass

        elif sname in ("breaker3", "breaker1"):
            na, nb = _get_two_terminal_nodes(comp, [("N1", "N2"), ("A1", "A2"), ("A", "B")])
            if na is not None and nb is not None:
                ba: Optional[dev.Bus] = _ensure_bus(na, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                bb: Optional[dev.Bus] = _ensure_bus(nb, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                if ba is not None and bb is not None:
                    b_open: int = parse_pscad_int(comp.params.get("BOpen", "0"), default=0, substitutions=subs)
                    sw: dev.Switch = dev.Switch(
                        bus_from=ba,
                        bus_to=bb,
                        name=cname,
                        active=(b_open == 0),
                    )
                    grid.add_switch(obj=sw)
                else:
                    pass
            else:
                pass

        elif sname in ("resistor", "inductor", "capacitor"):
            na, nb = _get_two_terminal_nodes(comp, [("A", "B")])
            if na is not None and nb is not None:
                na_gnd: bool = na in project_data.ground_nodes
                nb_gnd: bool = nb in project_data.ground_nodes
                if na_gnd != nb_gnd:
                    # Shunt element connected between a bus and ground.
                    bus_nid: int = nb if na_gnd else na
                    bus = _ensure_bus(bus_nid, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                    if bus is not None:
                        v_kv = bus.Vnom if bus.Vnom > 0.0 else 10.0
                        g_mw: float = 0.0
                        b_mvar: float = 0.0
                        if sname == "resistor":
                            r_ohm: float = parse_pscad_float(comp.params.get("R", "1.0"), default=1.0, target_unit="ohm", default_unit="ohm", substitutions=subs)
                            if r_ohm > 0.0:
                                g_mw = (v_kv * v_kv) / r_ohm
                            else:
                                pass
                        elif sname == "inductor":
                            l_h: float = parse_pscad_float(comp.params.get("L", "0.1"), default=0.1, target_unit="H", default_unit="H", substitutions=subs)
                            if l_h > 0.0:
                                b_mvar = -(v_kv * v_kv) / (omega * l_h)
                            else:
                                pass
                        else:
                            c_f: float = parse_pscad_float(comp.params.get("C", "1.0"), default=1.0, target_unit="F", default_unit="uF", substitutions=subs)
                            b_mvar = (v_kv * v_kv) * (omega * c_f)
                        shunt: dev.Shunt = dev.Shunt(name=cname, G=g_mw, B=b_mvar)
                        grid.add_shunt(bus=bus, api_obj=shunt)
                        pending_emt_models.append((shunt, comp.defn, comp.params, cname))
                    else:
                        pass
                elif not na_gnd and not nb_gnd and na != nb:
                    # Series element between two buses.
                    ba = _ensure_bus(na, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                    bb = _ensure_bus(nb, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                    if ba is not None and bb is not None:
                        v_kv = ba.Vnom if ba.Vnom > 0.0 else 10.0
                        z_base = (v_kv * v_kv) / s_base
                        r_pu = 1e-20
                        x_pu = 1e-5
                        if sname == "resistor":
                            r_ohm = parse_pscad_float(comp.params.get("R", "1.0"), default=1.0, target_unit="ohm", default_unit="ohm", substitutions=subs)
                            r_pu = max(r_ohm / z_base, 1e-20)
                        elif sname == "inductor":
                            l_h = parse_pscad_float(comp.params.get("L", "0.1"), default=0.1, target_unit="H", default_unit="H", substitutions=subs)
                            x_pu = max((omega * l_h) / z_base, 1e-5)
                        else:
                            c_f = parse_pscad_float(comp.params.get("C", "1.0"), default=1.0, target_unit="F", default_unit="uF", substitutions=subs)
                            if c_f > 0.0:
                                x_pu = -1.0 / (omega * c_f * z_base)
                            else:
                                pass
                        line = dev.Line(bus_from=ba, bus_to=bb, name=cname, r=r_pu, x=x_pu, b=1e-20)
                        grid.add_line(obj=line)
                        pending_line_emt.append((line, cname))
                    else:
                        pass
                else:
                    pass
            else:
                pass

        elif sname in ("coupled_3lines", "coupled_2lines"):
            na, nb = _get_two_terminal_nodes(comp, [("N1", "N2"), ("a1", "a2")])
            if na is not None and nb is not None:
                ba = _ensure_bus(na, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                bb = _ensure_bus(nb, bus_by_node, bus_rec_by_node, node_kv, project_data, grid)
                if ba is not None and bb is not None:
                    v_kv = ba.Vnom if ba.Vnom > 0.0 else 10.0
                    z_base = (v_kv * v_kv) / s_base
                    ra_ohm: float = parse_pscad_float(comp.params.get("Ra", "0.01"), default=0.01, target_unit="ohm", default_unit="ohm", substitutions=subs)
                    la_h: float = parse_pscad_float(comp.params.get("La", "0.01"), default=0.01, target_unit="H", default_unit="H", substitutions=subs)
                    line = dev.Line(
                        bus_from=ba,
                        bus_to=bb,
                        name=cname,
                        r=max(ra_ohm / z_base, 1e-20),
                        x=max((omega * la_h) / z_base, 1e-5),
                        b=1e-20,
                    )
                    grid.add_line(obj=line)
                    pending_line_emt.append((line, cname))
                else:
                    pass
            else:
                pass
        else:
            pass

    if len(grid.buses) == 0:
        logger.add_warning("No electrical buses were extracted from PSCAD file", value=project_data.name)
    else:
        for bus_obj in grid.buses:
            get_bus_emt_template(grid=grid, bus=bus_obj, logger=logger)
        for line_obj, line_name in pending_line_emt:
            set_emt_model(
                device=line_obj,
                model=get_pi_line_emt_template(vf=grid.var_factory, name=line_name).block,
                var_factory=grid.var_factory,
            )
        for dev_obj, comp_defn, comp_params, comp_name in pending_emt_models:
            emt_tmpl: Optional[EmtModelTemplate] = build_pscad_emt_template(
                comp_defn, grid.var_factory, comp_params, freq_hz=f_base, substitutions=subs, name=comp_name
            )
            if emt_tmpl is not None:
                set_emt_model(device=dev_obj, model=emt_tmpl.block, var_factory=grid.var_factory)
            else:
                pass

    return grid


def pscad_to_veragrid(file_name: str,
                      logger: Optional[Logger] = None,
                      extra_library_paths: Optional[List[str]] = None) -> dev.MultiCircuit:
    """
    Parse a PSCAD ``.pscx``, ``.pslx``, or ``.pswx`` file and convert it into a VeraGrid ``MultiCircuit``.

    :param file_name: Path to PSCAD file.
    :param logger: Optional VeraGrid ``Logger``.
    :param extra_library_paths: Optional list of extra ``.pslx`` library file paths.
    :return: Converted ``MultiCircuit``.
    """
    log: Logger = logger if logger is not None else Logger()
    project_data: PscadProjectData = parse_pscad_file(
        file_name, logger=log, extra_library_paths=extra_library_paths
    )
    return pscad_project_to_veragrid(project_data, logger=log)
