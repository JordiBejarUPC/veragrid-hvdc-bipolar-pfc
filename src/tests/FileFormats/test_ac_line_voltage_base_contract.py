"""Qualify known-source AC Line references through real conversion owners."""

from pathlib import Path

import numpy as np
import pytest

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.data_logger import DataLogger
from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Branches.dc_line import DcLine
from VeraGridEngine.Devices.Branches.sequence_line_type import SequenceLineType
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.enumerations import CGMESVersions
from VeraGridEngine.IO.cim.cgmes.cgmes_circuit import CgmesCircuit
from VeraGridEngine.IO.cim.cgmes.cgmes_to_veragrid import get_gcdev_ac_lines
from VeraGridEngine.IO.cim.cgmes.veragrid_to_cgmes import get_cgmes_ac_line_segments, get_cgmes_operational_limit_types
from VeraGridEngine.IO.cim.cgmes.cgmes_v2_4_15.devices.ac_line_segment import ACLineSegment
from VeraGridEngine.IO.cim.cgmes.cgmes_v2_4_15.devices.base_voltage import BaseVoltage
from VeraGridEngine.IO.cim.cgmes.cgmes_v2_4_15.devices.terminal import Terminal
from VeraGridEngine.IO.cim.cgmes.cgmes_v2_4_15.devices.topological_node import TopologicalNode
from VeraGridEngine.IO.dgs.dgs_to_veragrid import convert_dgs_to_line
from VeraGridEngine.IO.dgs.veragrid_to_dgs import _build_sequence_line_type_from_branch
from VeraGridEngine.IO.dgs.dgs_objects import ElmLne, ElmLnesec, TypLne
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.IO.file_save import FileSave


@pytest.mark.parametrize("reverse", (False, True))
@pytest.mark.parametrize("source_voltage", (132.0, 128.04))
@pytest.mark.parametrize("dangling", (False, True))
def test_cgmes_line_known_reference_and_export(tmp_path: Path, reverse: bool,
                                              source_voltage: float, dangling: bool) -> None:
    """Retain imported SI impedance and conductance through native/export paths.

    :param tmp_path: Native round-trip directory.
    :param reverse: Reverse the ordered physical terminal voltages.
    :param source_voltage: Declared source BaseVoltage in kV.
    :param dangling: Resolve only one terminal and use the real boundary owner.
    :return: None.
    """
    grid: MultiCircuit = MultiCircuit(Sbase=100.0)
    source: CgmesCircuit = CgmesCircuit(cgmes_version=CGMESVersions.v2_4_15)
    base: BaseVoltage = BaseVoltage(rdfid="source-base")
    base.nominalVoltage = source_voltage
    acl: ACLineSegment = ACLineSegment(rdfid="source-line")
    acl.name = "Fixed SI"
    acl.BaseVoltage = base
    acl.r, acl.x, acl.gch, acl.bch = 2.22, 4.07, 3e-5, 4.44e-4
    acl.r0, acl.x0, acl.g0ch, acl.b0ch = 6.66, 12.21, 0.0, 2.22e-4
    acl.length = 3.7
    source.add(base)
    source.add(acl)
    node_f: TopologicalNode = TopologicalNode(rdfid="node-f")
    node_t: TopologicalNode = TopologicalNode(rdfid="node-t")
    node_f.BaseVoltage = base
    node_t.BaseVoltage = base
    terminal_f: Terminal = Terminal(rdfid="terminal-f")
    terminal_t: Terminal = Terminal(rdfid="terminal-t")
    terminal_f.sequenceNumber, terminal_t.sequenceNumber = 1, 2
    terminal_f.ConductingEquipment = acl
    terminal_t.ConductingEquipment = acl
    terminal_f.TopologicalNode = node_f
    terminal_t.TopologicalNode = node_t
    bus_f: Bus = grid.add_bus(Bus(idtag=node_f.uuid, Vnom=128.04 if reverse else 132.0))
    bus_mapping: dict[str, Bus] = dict(((node_f.uuid, bus_f),))
    if dangling:
        pass
    else:
        bus_t: Bus = grid.add_bus(Bus(idtag=node_t.uuid, Vnom=132.0 if reverse else 128.04))
        bus_mapping[node_t.uuid] = bus_t
    terminals: dict[str, list[Terminal]] = dict(((acl.uuid, list((terminal_f, terminal_t))),))
    logger: DataLogger = DataLogger()
    get_gcdev_ac_lines(source, grid, bus_mapping, terminals, logger, 100.0)
    assert len(grid.lines) == 1 and len(grid.transformers2w) == 0
    line: Line = grid.lines[0]
    zbase: float = line.bus_from.Vnom ** 2 / grid.Sbase
    np.testing.assert_allclose((line.R * zbase, line.X * zbase, line.G / zbase, line.B / zbase,
                               line.R0 * zbase, line.X0 * zbase, line.G0 / zbase, line.B0 / zbase),
                               (2.22, 4.07, 3e-5, 4.44e-4, 6.66, 12.21, 0.0, 2.22e-4), rtol=1e-12, atol=1e-14)
    path: Path = tmp_path / "known-line.veragrid"
    FileSave(circuit=grid, file_name=str(path)).save()
    restored: MultiCircuit = FileOpen(str(path)).open()
    assert restored.lines[0].idtag == line.idtag and restored.lines[0].rate == line.rate
    exported: CgmesCircuit = CgmesCircuit(cgmes_version=CGMESVersions.v2_4_15)
    # Metadata must exist before terminals, as in the complete public exporter.
    bus: Bus
    for bus in restored.buses:
        voltage: BaseVoltage = BaseVoltage(rdfid=bus.idtag + "-voltage")
        voltage.nominalVoltage = bus.Vnom
        exported.add(voltage)
        node: TopologicalNode = TopologicalNode(rdfid=bus.idtag)
        node.BaseVoltage = voltage
        exported.add(node)
    get_cgmes_ac_line_segments(restored, exported,
                              get_cgmes_operational_limit_types(exported, CGMESVersions.v2_4_15),
                              CGMESVersions.v2_4_15, DataLogger())
    result: ACLineSegment = exported.cgmes_assets.ACLineSegment_list[0]
    np.testing.assert_allclose((result.r, result.x, result.gch, result.bch,
                               result.r0, result.x0, result.g0ch, result.b0ch),
                               (acl.r, acl.x, acl.gch, acl.bch, acl.r0, acl.x0, acl.g0ch, acl.b0ch),
                               rtol=1e-12, atol=1e-14)


@pytest.mark.parametrize("reverse", (False, True))
def test_dgs_line_sections_and_export_reference(reverse: bool) -> None:
    """Aggregate known section losses and preserve their derated minimum rating.

    :param reverse: Reverse the unequal connected nominal voltages.
    :return: None.
    """
    buses: list[Bus] = list((Bus(Vnom=128.04 if reverse else 132.0), Bus(Vnom=132.0 if reverse else 128.04)))
    source: ElmLne = ElmLne()
    source.ID, source.loc_name, source.dline, source.fline = "source-line", "Sections", 3.7, 0.8
    template: SequenceLineType = SequenceLineType(Vnom=132.0, Imax=0.8, R=0.6, X=1.1,
                                                 R0=1.8, X0=3.3, B=120.0, B0=0.0, G=2.0, G0=0.0)
    first: ElmLnesec = ElmLnesec()
    first.typ_id, first.dline, first.fline = "known-type", 1.2, 0.9
    second: ElmLnesec = ElmLnesec()
    second.typ_id, second.dline, second.fline = "known-type", 2.5, 0.7
    line: Line | DcLine = convert_dgs_to_line(
        lne=source, buses=buses, stacubic_dict=dict(((source.ID, list((0, 1))),)),
        sequence_templates_dict=dict((("known-type", template),)), dc_cable_type_dict=dict(),
        source_line_type_dict=dict(), overhead_line_type_dict=dict(), underground_line_type_dict=dict(),
        line_type_by_line_id=dict(), line_sections_by_line_id=dict(((source.ID, list((first, second))),)),
        tower_template_by_line_id=dict(), freq=50.0, baseMVA=100.0, logger=Logger(),
        cubics_by_objid=dict(), bus_by_term_id=dict(), phase_map=dict())
    assert isinstance(line, Line)
    zbase: float = buses[0].Vnom ** 2 / 100.0
    np.testing.assert_allclose((line.R * zbase, line.X * zbase, line.B / zbase, line.G / zbase,
                               line.R0 * zbase, line.X0 * zbase, line.B0 / zbase, line.G0 / zbase),
                               (2.22, 4.07, 444e-6, 7.4e-6, 6.66, 12.21, 0.0, 0.0), rtol=1e-12, atol=1e-14)
    assert line.rate == pytest.approx(0.8 * 132.0 * np.sqrt(3.0) * 0.7 * 0.8)
    exported: TypLne = _build_sequence_line_type_from_branch(line, "derived-type", 100.0, None)
    np.testing.assert_allclose((exported.rline, exported.xline, exported.bline, exported.gline,
                               exported.rline0, exported.xline0, exported.bline0, exported.gline0),
                               (0.6, 1.1, 120.0, 2.0, 1.8, 3.3, 0.0, 0.0), rtol=1e-12, atol=1e-14)


def test_line_unknown_native_reference_preserved(tmp_path: Path) -> None:
    """Keep historical direct-pu numbers unchanged during native load and copy.

    :param tmp_path: Native-file output directory.
    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    source: Bus = grid.add_bus(Bus(Vnom=128.04))
    target: Bus = grid.add_bus(Bus(Vnom=132.0))
    line: Line = grid.add_line(Line(bus_from=source, bus_to=target,
                                   r=0.01, x=0.1, b=0.002, g=0.003, b0=0.0, g0=0.0))
    before: np.ndarray = np.array((line.R, line.X, line.B, line.G, line.B0, line.G0))
    path: Path = tmp_path / "unknown-reference.veragrid"
    FileSave(circuit=grid, file_name=str(path)).save()
    restored: MultiCircuit = FileOpen(str(path)).open()
    copied: MultiCircuit = restored.copy()
    circuit: MultiCircuit
    for circuit in (restored, copied):
        recovered: Line = circuit.lines[0]
        np.testing.assert_array_equal((recovered.R, recovered.X, recovered.B, recovered.G, recovered.B0, recovered.G0), before)
        assert recovered.bus_from is circuit.buses[0] and recovered.bus_to is circuit.buses[1]
        assert recovered.template is None
