import numpy as np
from pathlib import Path
from PySide6 import QtCore, QtWidgets

from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI
from VeraGrid.Gui.object_model import DeviceSelectorDelegate
from VeraGridEngine.api import open_file, save_file
from VeraGridEngine.Devices import Bus, Generator, HarmonicSpectrum, Line, Load, MultiCircuit
from VeraGridEngine.enumerations import DeviceType, ResultTypes, SimulationTypes
from tests.GUI.test_opf_to_power_flow_copy_gui import wait_for_simulation


def test_spectrum_database_edit_and_project_roundtrip(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Create a spectrum through the database, assign it to a load, and reopen it.

    :param qt_app: Shared Qt application.
    :param tmp_path: Temporary project directory.
    :return: None.
    """
    grid: MultiCircuit = MultiCircuit()
    source: Bus = grid.add_bus(Bus(name='source', Vnom=20.0, is_slack=True))
    bus: Bus = grid.add_bus(Bus(name='load bus', Vnom=20.0))
    grid.add_line(Line(bus_from=source, bus_to=bus, r=0.01, x=0.05))
    grid.add_generator(bus=source, api_obj=Generator(vset=1.0))
    load: Load = grid.add_load(bus=bus, api_obj=Load(P=3.0, Q=0.3))
    gui: VeraGridMainGUI = VeraGridMainGUI()
    gui.circuit = grid
    gui.setup_objects_tree()
    tree = gui.ui.dataStructuresTreeView
    model = tree.model()
    spectrum_index: QtCore.QModelIndex = QtCore.QModelIndex()
    for group in range(model.rowCount()):
        parent: QtCore.QModelIndex = model.index(group, 0)
        for row in range(model.rowCount(parent)):
            index: QtCore.QModelIndex = model.index(row, 0, parent)
            if index.data(QtCore.Qt.ItemDataRole.UserRole) == DeviceType.HarmonicSpectrumDevice:
                spectrum_index = index
            else:
                pass
    assert spectrum_index.isValid()
    tree.setCurrentIndex(spectrum_index)
    gui.view_objects_data()
    gui.add_objects()
    assert len(grid.harmonic_spectra) == 1
    spectrum_model = gui.create_objects_model(grid.harmonic_spectra, DeviceType.HarmonicSpectrumDevice)
    entries_column: int = spectrum_model.attributes.index('entries')
    assert spectrum_model.setData(spectrum_model.index(0, entries_column), '5,0.2,30;7,0.1,-90')
    load_model = gui.create_objects_model([load], DeviceType.LoadDevice)
    spectrum_column: int = load_model.attributes.index('harmonic_spectrum')
    assert isinstance(gui.ui.dataStructureTableView.itemDelegateForColumn(spectrum_column), DeviceSelectorDelegate)
    assert load_model.setData(load_model.index(0, spectrum_column), grid.harmonic_spectra[0])
    filename: str = str(tmp_path / 'spectrum.veragrid')
    save_file(grid, filename)
    restored: MultiCircuit = open_file(filename)
    assert restored.loads[0].harmonic_spectrum is restored.harmonic_spectra[0]
    assert restored.harmonic_spectra[0].entries == '5,0.2,30;7,0.1,-90'
    gui.circuit = restored
    gui.harmonics_3ph_action.trigger()
    wait_for_simulation(gui, qt_app, SimulationTypes.Harmonics3phase_run, 60.0)
    _, results = gui.session.get_driver_results(SimulationTypes.Harmonics3phase_run)
    assert results is not None
    np.testing.assert_array_equal(results.orders, [5.0, 7.0])
    gui.circuit = MultiCircuit()
    gui.close()


def test_harmonics_action_runs_and_exposes_results(qt_app: QtWidgets.QApplication) -> None:
    """Run the actual GUI action and check that the result tree exposes the study.

    :param qt_app: Shared Qt application.
    :return: None.
    """
    grid: MultiCircuit = MultiCircuit(Sbase=100.0)
    source: Bus = grid.add_bus(Bus(name='source', Vnom=20.0, is_slack=True))
    target: Bus = grid.add_bus(Bus(name='target', Vnom=20.0))
    grid.add_line(Line(bus_from=source, bus_to=target, r=0.01, x=0.05))
    grid.add_generator(bus=source, api_obj=Generator(vset=1.0))
    spectrum: HarmonicSpectrum = HarmonicSpectrum(entries='5,0.2,30')
    grid.add_element(spectrum)
    load: Load = Load(P=3.0, Q=0.3, P1=1.0, P2=1.0, P3=1.0, Q1=0.1, Q2=0.1, Q3=0.1)
    load.harmonic_spectrum = spectrum
    grid.add_load(bus=target, api_obj=load)
    gui: VeraGridMainGUI = VeraGridMainGUI()
    gui.circuit = grid
    assert gui.harmonics_3ph_action in gui.pf_menu_button.menu().actions()
    assert not gui.harmonics_3ph_action.icon().isNull()
    assert not gui.harmonics_3ph_action.icon().pixmap(48, 48).isNull()
    gui.harmonics_3ph_action.trigger()
    wait_for_simulation(gui, qt_app, SimulationTypes.Harmonics3phase_run, 60.0)
    driver, results = gui.session.get_driver_results(SimulationTypes.Harmonics3phase_run)
    assert driver is not None and results is not None
    np.testing.assert_array_equal(results.orders, [5.0])
    assert ResultTypes.HarmonicVoltageTHD in gui.available_results_dict[SimulationTypes.Harmonics3phase_run]
    gui.circuit = MultiCircuit()
    gui.close()
