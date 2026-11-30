"""Exercise SAV extraction, RAW mapping and the plugin's GUI workflow."""

from pathlib import Path
from copy import deepcopy
import sys
import numpy as np
import pytest
from PySide6 import QtCore, QtWidgets
from VeraGrid.Gui.general_dialogues import LogsDialogue
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.raw.raw_parser_writer import read_raw
from VeraGridEngine.enumerations import LccControlType, GeneratorControlMode, GeneratorType
from VeraGridEngine.IO.raw.multi_terminal_dc_to_veragrid import map_multi_terminal_networks
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.lcc_bridge import lcc_bridge_residual
import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sav_reader_plugin.extract_sav import sav_to_raw_circuit
from sav_reader_plugin.main import SavReaderWindow
from sav_reader_plugin.sav_mapping import SavCircuit, SavMultiTerminalDc, SavThreeWindingTransformer, sav_to_veragrid


def test_saved_lcc_bridge_operating_points() -> None:
    """Compare all four lossless LCC bridges with saved PSS/E operating points.

    :return: None.
    """
    source: Path = Path.home() / "Descargas/sav_hack/PSSE35/35.5/EXAMPLE/sample.sav"
    if not source.is_file():
        pytest.skip("PSS/E reference example is not available")
    else:
        circuit: SavCircuit = sav_to_raw_circuit(source, Logger())
    buses = {bus.I: bus for bus in circuit.buses}
    dc_buses = {bus.IDC: bus for bus in circuit.multi_terminal_dc_buses}
    assert len(circuit.multi_terminal_dc_converters) == 4
    for converter in circuit.multi_terminal_dc_converters:
        assert converter.RC == 0.0
        assert converter.saved_dc_bus_index is not None
        assert converter.saved_p_mw is not None and converter.saved_q_mvar is not None
        dc_bus = dc_buses[converter.saved_dc_bus_index]
        assert dc_bus.saved_voltage_kv is not None
        voltage_ac: float = buses[converter.IB].VM * converter.EBAS * converter.TR / converter.TAP
        voltage_dc: float = np.sign(converter.saved_p_mw) * dc_bus.saved_voltage_kv
        current: float = abs(converter.saved_p_mw) / dc_bus.saved_voltage_kv
        cosine: float = ((voltage_dc / converter.N + 3.0 / np.pi * converter.XC * current)
                         / (3.0 * np.sqrt(2.0) / np.pi * voltage_ac))
        firing: float = np.arccos(cosine)
        overlap: float = np.arccos(cosine - np.sqrt(2.0) * converter.XC * current / voltage_ac) - firing
        residual: np.ndarray = lcc_bridge_residual(voltage_ac, voltage_dc, current, firing, overlap,
                                                   converter.saved_q_mvar, converter.XC, converter.N)
        np.testing.assert_allclose(residual, 0.0, atol=0.002)


class ImportHost(QtWidgets.QWidget):
    """Capture the grid assigned by the plugin."""

    def __init__(self) -> None:
        """Initialize the host.

        :return: None.
        """
        super().__init__()
        self.circuit: MultiCircuit | None = None

    def set_circuit(self, grid: MultiCircuit, create_diagram: bool = True) -> None:
        """Record the imported grid.

        :param grid: Converted VeraGrid circuit.
        :param create_diagram: Whether to create a diagram.
        :return: None.
        """
        assert create_diagram
        self.circuit = grid


class DialogResponder(QtCore.QObject):
    """Accept the replacement confirmation and close the conversion log."""

    def __init__(self) -> None:
        """Track whether the conversion log appeared.

        :return: None.
        """
        super().__init__()
        self.saw_logs: bool = False

    def respond(self) -> None:
        """Respond to modal import dialogues.

        :return: None.
        """
        for widget in QtWidgets.QApplication.topLevelWidgets():
            if isinstance(widget, QtWidgets.QMessageBox) and widget.isVisible():
                button: QtWidgets.QAbstractButton | None = widget.button(QtWidgets.QMessageBox.StandardButton.Yes)
                if button is not None:
                    button.click()
                else:
                    widget.accept()
            elif isinstance(widget, LogsDialogue) and widget.isVisible():
                self.saw_logs = True
                widget.accept()
            else:
                pass


def test_sav_raw_matches_reference_network() -> None:
    """Compare stable network attributes with the corresponding PSS/E RAW example.

    :return: None.
    """
    folder: Path = Path.home() / "Descargas/sav_hack/PSSE35/35.5/EXAMPLE"
    if not (folder / "ieee_25bus.sav").is_file() or not (folder / "ieee_25bus.raw").is_file():
        pytest.skip("PSS/E reference examples are not available")
    else:
        logger: Logger = Logger()
    raw = sav_to_raw_circuit(folder / "ieee_25bus.sav", logger)
    reference = read_raw(folder / "ieee_25bus.raw", logger=Logger())
    assert (len(raw.buses), len(raw.loads), len(raw.generators), len(raw.branches), len(raw.transformers)) == (25, 17, 42, 33, 6)
    assert len(raw.buses) == len(reference.buses)
    assert len(raw.branches) == len(reference.branches)
    assert [(bus.I, bus.NAME, bus.BASKV) for bus in raw.buses] == [(bus.I, bus.NAME.strip(), bus.BASKV) for bus in reference.buses]
    assert raw.branches[0].B == pytest.approx(reference.branches[0].B, abs=1e-5)
    assert raw.loads[0].PL == pytest.approx(reference.loads[0].PL, abs=1e-4)
    assert any("Experimental SAV import" in entry.msg for entry in logger.entries)


def test_sav_gui_read_browse_and_accept() -> None:
    """Read and inspect a SAV, then convert and show its logs on acceptance.

    :return: None.
    """
    source: Path = Path.home() / "Descargas/sav_hack/ieee_25bus.sav"
    if not source.is_file():
        pytest.skip("SAV example is not available")
    else:
        app: QtWidgets.QApplication = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    host: ImportHost = ImportHost()
    window: SavReaderWindow = SavReaderWindow(host)
    assert [window.ui.contentTabs.tabText(index) for index in range(window.ui.contentTabs.count())] == ["Objects", "Logs"]
    assert window.ui.acceptButton.parent() is window.ui.buttonsFrame
    window.ui.sourceEdit.setText(str(source))
    window.read_sav()
    assert window.circuit is not None and len(window.circuit.buses) == 25
    assert host.circuit is None and window.ui.acceptButton.isEnabled()
    assert window.ui.logsTree.model().rowCount() > 0
    assert window.ui.objectsTree.editTriggers() == QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
    assert window.ui.objectsTable.editTriggers() == QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
    tree: QtCore.QAbstractItemModel = window.ui.objectsTree.model()
    for row in range(tree.rowCount()):
        window.select_category(tree.index(row, 0))
        table: QtCore.QAbstractItemModel = window.ui.objectsTable.model()
        assert table.rowCount() > 0 and table.columnCount() > 0
        for column in range(table.columnCount()):
            assert table.data(table.index(0, column)) is not None
    responder: DialogResponder = DialogResponder()
    timer: QtCore.QTimer = QtCore.QTimer()
    timer.timeout.connect(responder.respond)
    timer.start(20)
    window.accept_import()
    timer.stop()
    assert responder.saw_logs
    assert host.circuit is not None and len(host.circuit.buses) == 25
    window.ui.sourceEdit.setText("other.sav")
    assert window.circuit is None and not window.ui.acceptButton.isEnabled()


def test_legacy_sav_shunt_blocks() -> None:
    """Keep legacy switched-shunt blocks when SAV does not encode their statuses.

    :return: None.
    """
    source: Path = Path.home() / "Descargas/sav_hack/Canarias_Completo_2026.sav"
    if not source.is_file():
        pytest.skip("Legacy SAV example is not available")
    else:
        logger: Logger = Logger()
    raw = sav_to_raw_circuit(source, logger)
    assert len(raw.buses) == 296
    assert raw.switched_shunts[0].N1 == 1
    assert raw.switched_shunts[0].S1 == 1
    assert any("block status unavailable" in entry.msg for entry in logger.entries)


def test_three_winding_and_extended_equipment(tmp_path: Path) -> None:
    """Check grouped transformers and equipment against the supplied PSS/E example.

    :param tmp_path: Directory for the native project round trip.
    :return: None.
    """
    folder: Path = Path.home() / "Descargas/sav_hack/PSSE35/35.5/EXAMPLE"
    if not (folder / "sample.sav").is_file() or not (folder / "sample.raw").is_file():
        pytest.skip("PSS/E reference examples are not available")
    else:
        logger: Logger = Logger()
    raw = sav_to_raw_circuit(folder / "sample.sav", logger)
    reference = read_raw(folder / "sample.raw", logger=Logger())
    three = [item for item in raw.transformers if isinstance(item, SavThreeWindingTransformer)]
    reference_three = [item for item in reference.transformers if item.K != 0]
    assert len(three) == len(reference_three) == 4
    assert [(item.I, item.J, item.K, item.CKT, item.STAT) for item in three] == [
        (item.I, item.J, item.K, str(item.CKT).strip('"\''), item.STAT) for item in reference_three]
    assert all(len(item.source_legs) == 3 and item.source_star_bus.I == item.source_group["star_bus"] for item in three)
    assert all(item.source_star_bus.I not in {bus.I for bus in raw.buses} for item in three)
    assert len(raw.two_terminal_dc_lines) == len(reference.two_terminal_dc_lines) == 2
    assert len(raw.vsc_dc_lines) == len(reference.vsc_dc_lines) == 2
    assert len(raw.facts) == len(reference.facts) == 2
    assert len(raw.induction_machines) == len(reference.induction_machines) == 4
    assert raw.two_terminal_dc_lines[0].SETVL == pytest.approx(reference.two_terminal_dc_lines[0].SETVL, abs=1e-3)
    assert raw.vsc_dc_lines[0].VSREG1 == reference.vsc_dc_lines[0].VSREG1
    assert raw.facts[0].SHMX == pytest.approx(reference.facts[0].SHMX)
    assert len(raw.multi_terminal_dc_networks) == 1
    assert len(raw.multi_terminal_dc_networks[0].source_record["converters"]) == 4
    assert len(raw.mutual_couplings) == 2
    assert raw.multi_line_sections[0].ID == "&1"
    grid: MultiCircuit = sav_to_veragrid(raw, logger)
    assert len(grid.transformers3w) == 4 and len(grid.hvdc_lines) == 4
    machines = [item for item in grid.generators if item.tpe == GeneratorType.Asynchronous]
    assert len(machines) == 4
    first = next(item for item in machines if item.code == "3010_1")
    assert first.control_mode == GeneratorControlMode.Q
    assert first.P == pytest.approx(-1.05788009)
    assert first.Q == pytest.approx(-0.55128457)
    assert first.Rs == pytest.approx(0.02494)
    assert first.Rr == pytest.approx(0.02078)
    assert any("unsaturated single-cage" in entry.msg for entry in logger.entries)
    project: Path = tmp_path / "sav_import.veragrid"
    gce.save_file(grid, str(project))
    reopened: MultiCircuit = gce.open_file(str(project))
    restored = next(item for item in reopened.generators if item.code == "3010_1")
    assert restored.tpe == GeneratorType.Asynchronous
    assert restored.P == pytest.approx(first.P)
    assert restored.Rs == pytest.approx(first.Rs)
    assert restored.Rr == pytest.approx(first.Rr)
    app: QtWidgets.QApplication = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window: SavReaderWindow = SavReaderWindow(ImportHost())
    window.circuit = raw
    window.populate_objects()
    assert len(window.groups["transformers_3w"]) == 4
    assert any(prop.property_name == "source_group" for prop in window.groups["transformers_3w"][0].get_properties())


def test_node_breaker_equipment() -> None:
    """Retain node-breaker objects and their terminal-to-node associations.

    :return: None.
    """
    source: Path = Path.home() / "Descargas/sav_hack/PSSE35/35.5/EXAMPLE/sample_nb.sav"
    if not source.is_file():
        pytest.skip("PSS/E node-breaker example is not available")
    else:
        logger: Logger = Logger()
    raw = sav_to_raw_circuit(source, logger)
    assert (len(raw.substations), len(raw.nodes), len(raw.substation_switching_devices), len(raw.equipment_terminals)) == (18, 292, 363, 171)
    assert any(item.TYPE == "N" and item.EQID == "MULTERM_DC_1" for item in raw.equipment_terminals)
    assert any(item.TYPE == "A" and item.EQID == "FACTS_DVCE_1" for item in raw.equipment_terminals)
    grid: MultiCircuit = sav_to_veragrid(raw, logger)
    assert len(grid.transformers3w) == 4 and len(grid.switch_devices) >= 363
    machine = next(item for item in grid.generators if item.code == "9154_1")
    assert machine.bus.code == "9154:18"
    converter = next(item for item in grid.lcc_devices if item.code == "SAV-MTDC:MULTERM_DC_1:converter:3")
    assert converter.bus_to.code == "212:3"
    assert converter.lcc_control == LccControlType.DcVoltage


def test_multi_terminal_dc_operating_point(tmp_path: Path) -> None:
    """Reproduce the saved DC voltages and persist the native network topology.

    :param tmp_path: Directory for the native project round trip.
    :return: None.
    """
    source: Path = Path.home() / "Descargas/sav_hack/PSSE35/35.5/EXAMPLE/sample.sav"
    if not source.is_file():
        pytest.skip("PSS/E multi-terminal DC example is not available")
    else:
        logger: Logger = Logger()
    raw = sav_to_raw_circuit(source, logger)
    grid: MultiCircuit = MultiCircuit(Sbase=raw.SBASE)
    ac_buses: dict[str, gce.Bus] = dict()
    raw_buses = {bus.I: bus for bus in raw.buses}
    for number in (212, 213, 401, 402):
        bus: gce.Bus = gce.Bus(name=str(number), code=str(number), Vnom=raw_buses[number].BASKV,
                               Vm0=raw_buses[number].VM, is_slack=True)
        grid.add_bus(bus)
        ac_buses[bus.code] = bus
    map_multi_terminal_networks(raw, grid, ac_buses, dict(), logger)
    assert len(grid.dc_lines) == 4 and len(grid.lcc_devices) == 4
    assert all(converter.bridges == 4 for converter in grid.lcc_devices)
    assert all(line.R == pytest.approx(29.0 / 2500.0) for line in grid.dc_lines)
    assert [converter.control_setpoint for converter in grid.lcc_devices] == pytest.approx([321.0, 321.0, 500.0, -303.8])
    results = gce.power_flow(grid, options=gce.PowerFlowOptions(use_stored_guess=True, max_iter=50))
    assert results.converged
    source_buses = raw.multi_terminal_dc_networks[0].source_record["dc_buses"]
    voltage_by_name = {bus.name.rsplit(" / ", 1)[-1]: abs(voltage) * bus.Vnom
                       for bus, voltage in zip(grid.buses, results.voltage) if bus.is_dc}
    for record in source_buses:
        assert voltage_by_name[record["name"]] == pytest.approx(record["candidate_voltage_kv"], abs=0.01)
    path: Path = tmp_path / "multi_terminal_dc.veragrid"
    gce.save_file(grid, str(path))
    reopened: MultiCircuit = gce.open_file(str(path))
    assert len(reopened.dc_lines) == 4 and len(reopened.lcc_devices) == 4
    assert reopened.lcc_devices[2].lcc_control == LccControlType.DcVoltage
    assert reopened.dc_lines[0].R == pytest.approx(29.0 / 2500.0)


def test_incomplete_multi_terminal_network_is_not_partially_imported() -> None:
    """Reject an incomplete network before adding any native DC components.

    :return: None.
    """
    source: Path = Path.home() / "Descargas/sav_hack/PSSE35/35.5/EXAMPLE/sample.sav"
    if not source.is_file():
        pytest.skip("PSS/E multi-terminal DC example is not available")
    else:
        original: SavCircuit = sav_to_raw_circuit(source, Logger())
    record: dict = deepcopy(original.multi_terminal_dc_networks[0].source_record)
    record["dc_lines"] = None
    raw: SavCircuit = SavCircuit()
    raw.multi_terminal_dc_networks.append(SavMultiTerminalDc(record))
    grid: MultiCircuit = MultiCircuit()
    logger: Logger = Logger()
    map_multi_terminal_networks(raw, grid, dict(), dict(), logger)
    assert not grid.buses and not grid.dc_lines and not grid.vsc_devices
    assert any("topology is incomplete" in entry.msg for entry in logger.entries)
