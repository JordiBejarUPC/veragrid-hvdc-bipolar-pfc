# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import os
import sys
from VeraGrid.Gui.Diagrams.MapWidget.grid_map_widget import GridMapWidget
import traceback
import xml.etree.ElementTree as ET
from pathlib import Path
from types import FrameType
import pandas as pd

from PySide6 import QtCore, QtDesigner, QtTest, QtWidgets

import VeraGridEngine.api as vge
from VeraGrid.Gui.Diagrams.SchematicWidget.schematic_widget import (
    SchematicWidget,
    generate_schematic_diagram,
)
from VeraGrid.Gui.Main.SubClasses.io import IoMain
from VeraGrid.Gui.Main.object_select_window import ListSelectWindow, ObjectSelectWindow
from VeraGrid.Gui.Main.SubClasses.Model.data_base import DataBaseTableMain
from VeraGrid.Gui.object_proxy_model import ObjectModelFilterProxy
from VeraGridEngine.enumerations import DeviceType, SimulationTypes
from VeraGridEngine.Simulations.LinearFactors.linear_analysis_driver import LinearAnalysisDriver
from VeraGridEngine.Devices.Diagrams.map_diagram import MapDiagram
from VeraGridEngine.Devices.Diagrams.map_location import MapLocation
from VeraGrid.Gui.Diagrams.MapWidget.Tiles.vector_tile_renderer import MapLayer
from VeraGrid.Gui.Diagrams.diagram_colouring import DiagramColouring


class ColourTrace:
    """Count actual diagram-colouring calls during a simulation callback."""

    def __init__(self) -> None:
        """Initialize the list of diagrams that were coloured.

        :return: None.
        """
        self.diagrams: list[object] = list()

    def __call__(self, frame: FrameType, event: str, argument: object) -> None:
        """Record calls to the diagram colouring entry point.

        :param frame: Python execution frame.
        :param event: Profiler event.
        :param argument: Event-specific value.
        :return: None.
        """
        if event == 'call' and frame.f_code is DiagramColouring.grid_colour_function.__code__:
            self.diagrams.append(frame.f_locals['self'])
        else:
            pass


def _build_grid_with_two_schematic_diagrams() -> tuple[vge.MultiCircuit, vge.Line]:
    """
    Build a small grid with two stored schematic diagrams referencing the same devices.
    """
    grid = vge.MultiCircuit(name="diagram-widget-regression-grid")
    bus_from = grid.add_bus(vge.Bus(name="B1", Vnom=10.0, is_slack=True))
    bus_to = grid.add_bus(vge.Bus(name="B2", Vnom=10.0))
    line = grid.add_line(
        vge.Line(name="L12", bus_from=bus_from, bus_to=bus_to, r=0.1, x=0.2, rate=100.0)
    )

    for name in ("Stored Diagram A", "Stored Diagram B"):
        diagram = generate_schematic_diagram(
            buses=grid.get_buses(),
            lines=grid.get_lines(),
            dc_lines=grid.get_dc_lines(),
            transformers2w=grid.get_transformers2w(),
            transformers3w=grid.get_transformers3w(),
            transformers_nw=grid.get_transformers_nw(),
            windings=grid.get_windings(),
            hvdc_lines=grid.get_hvdc(),
            vsc_devices=grid.get_vsc(),
            upfc_devices=grid.get_upfc(),
            series_reactances=grid.get_series_reactances(),
            switches=grid.get_switches(),
            fluid_nodes=grid.get_fluid_nodes(),
            fluid_paths=grid.get_fluid_paths(),
            name=name,
        )
        grid.add_diagram(diagram)

    return grid, line


def _save_and_reload_grid(grid: vge.MultiCircuit, tmp_path: Path) -> vge.MultiCircuit:
    """
    Persist a grid to `.veragrid` and reopen it through the engine API.
    """
    file_name = tmp_path / "diagram_widget_storage.veragrid"
    vge.save_file(grid=grid, filename=str(file_name))
    return vge.open_file(str(file_name))


def _build_main_gui() -> DataBaseTableMain:
    """
    Build one real GUI instance and reset it to an empty project.
    """
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    _unused_app = app
    gui = DataBaseTableMain()
    gui.hide()
    gui.circuit = vge.MultiCircuit()
    gui.remove_all_diagrams()
    gui.setup_objects_tree()
    QtWidgets.QApplication.processEvents()
    return gui


def _select_view_row(view: QtWidgets.QAbstractItemView, row: int) -> None:
    """
    Select one row in a Qt item view.
    """
    model = view.model()
    assert model is not None

    index = model.index(row, 0)
    assert index.isValid()

    selection_model = view.selectionModel()
    assert selection_model is not None

    selection_model.clearSelection()
    selection_model.select(
        index,
        QtCore.QItemSelectionModel.SelectionFlag.ClearAndSelect
        | QtCore.QItemSelectionModel.SelectionFlag.Rows,
    )
    view.setCurrentIndex(index)
    QtWidgets.QApplication.processEvents()


def _accept_next_yes_message_box() -> None:
    """
    Click the next modal `Yes/No` message box on its `Yes` button.
    """

    def _click_yes() -> None:
        for widget in QtWidgets.QApplication.topLevelWidgets():
            if isinstance(widget, QtWidgets.QMessageBox):
                button = widget.button(QtWidgets.QMessageBox.StandardButton.Yes)
                if button is not None:
                    button.click()
                    return
        QtCore.QTimer.singleShot(10, _click_yes)

    QtCore.QTimer.singleShot(0, _click_yes)


def _scenario_create_stored_diagrams(tmp_path: Path) -> None:
    """
    Run the stored-diagram materialization regression scenario.
    """
    grid, _line = _build_grid_with_two_schematic_diagrams()
    loaded_grid = _save_and_reload_grid(grid=grid, tmp_path=tmp_path)
    gui = _build_main_gui()

    gui.circuit = loaded_grid
    gui.create_circuit_stored_diagrams()

    assert len(gui.diagram_widgets_list) == len(loaded_grid.diagrams) == 2
    assert all(isinstance(widget, SchematicWidget) for widget in gui.diagram_widgets_list)
    assert all(widget.diagram is diagram for widget, diagram in zip(gui.diagram_widgets_list, loaded_grid.diagrams))


def _scenario_remove_non_active_diagram(tmp_path: Path) -> None:
    """
    Run the non-active diagram removal regression scenario.
    """
    grid, _line = _build_grid_with_two_schematic_diagrams()
    loaded_grid = _save_and_reload_grid(grid=grid, tmp_path=tmp_path)
    gui = _build_main_gui()

    gui.circuit = loaded_grid
    gui.create_circuit_stored_diagrams()

    shown_widget = gui.get_selected_diagram_widget()
    assert shown_widget is gui.diagram_widgets_list[0]
    assert shown_widget is not gui.diagram_widgets_list[1]

    _select_view_row(gui.ui.diagramsTreeView, 1)
    _accept_next_yes_message_box()
    gui.remove_diagram()
    QtWidgets.QApplication.processEvents()

    assert len(gui.diagram_widgets_list) == 1
    assert len(gui.circuit.diagrams) == 1
    assert gui.diagram_widgets_list[0].diagram is gui.circuit.diagrams[0]
    assert gui.get_selected_diagram_widget() is gui.diagram_widgets_list[0]


def _scenario_delete_db_object(tmp_path: Path) -> None:
    """
    Run the DB-object deletion regression scenario.
    """
    grid, line = _build_grid_with_two_schematic_diagrams()
    loaded_grid = _save_and_reload_grid(grid=grid, tmp_path=tmp_path)
    gui = _build_main_gui()

    gui.circuit = loaded_grid
    gui.create_circuit_stored_diagrams()

    objects_model = gui.create_objects_model(elements=gui.circuit.lines, elm_type=DeviceType.LineDevice)
    proxy_model = ObjectModelFilterProxy(mdl=objects_model)
    gui.ui.dataStructureTableView.setModel(proxy_model)
    _select_view_row(gui.ui.dataStructureTableView, 0)

    line_to_delete = gui.circuit.lines[0]
    assert line_to_delete.idtag == line.idtag
    assert all(widget.diagram.query_point(line_to_delete) is not None for widget in gui.diagram_widgets_list)

    _accept_next_yes_message_box()
    gui.delete_selected_db_table_objects()
    QtWidgets.QApplication.processEvents()

    assert len(gui.circuit.lines) == 0
    assert all(widget.diagram.query_point(line_to_delete) is None for widget in gui.diagram_widgets_list)


def _scenario_activate_scenario_without_diagrams() -> None:
    """
    Run the scenario-activation regression where no schematic should be auto-created.
    """
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    _unused_app = app

    gui = IoMain()
    gui.hide()
    gui.new_project_now(create_default_diagrams=False)

    base_grid = vge.MultiCircuit(name="base-scenario")
    bus_from = base_grid.add_bus(vge.Bus(name="B1", Vnom=10.0, is_slack=True))
    bus_to = base_grid.add_bus(vge.Bus(name="B2", Vnom=10.0))
    base_grid.add_line(vge.Line(name="L12", bus_from=bus_from, bus_to=bus_to, r=0.1, x=0.2, rate=100.0))

    gui.circuit = base_grid
    gui.reload_diagrams_for_active_scenario()

    assert len(gui.circuit.diagrams) == 0
    assert len(gui.diagram_widgets_list) == 0
    assert gui.ui.diagramsTreeView.model() is None

    root = gui.multiverse.root_nodes[0]
    child = gui.multiverse.create_node(
        data=vge.MultiCircuit(name="child"),
        parent_id=root.node_id,
        position=root.child_count(),
    )
    gui.scenario_tree_model.refresh_data()

    child_index = gui.scenario_tree_model.index_for_node(child)
    assert child_index.isValid()

    gui.ui.multiverseTreeView.setCurrentIndex(child_index)
    gui.ui.multiverseTreeView.selectionModel().select(
        child_index,
        QtCore.QItemSelectionModel.SelectionFlag.ClearAndSelect
        | QtCore.QItemSelectionModel.SelectionFlag.Rows,
    )
    QtWidgets.QApplication.processEvents()

    gui.set_as_current_scenario()
    QtWidgets.QApplication.processEvents()

    assert gui.multiverse.current_node is child
    assert gui.circuit.name == "child"
    assert gui.circuit.get_bus_number() == 2
    assert gui.circuit.get_branch_number(add_hvdc=False, add_vsc=False, add_switch=True) == 1
    assert len(gui.circuit.diagrams) == 0
    assert len(gui.diagram_widgets_list) == 0
    assert gui.ui.diagramsTreeView.model() is None


def _scenario_map_sources_survive_project_replacement() -> None:
    """Reuse live tile sources after removing maps and replacing the project.

    :return: None.
    """
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    gui = IoMain()
    gui.hide()
    gui.new_project_now()
    source = gui.tile_sources[0]
    assert not source._shutdown
    gui.new_project_now()
    assert not source._shutdown
    assert any(widget.map.tile_src.tile_set_name == source.tile_set_name and not widget.map.tile_src._shutdown
               for widget in gui.diagram_widgets_list
               if isinstance(widget, GridMapWidget))
    gui.stop_all_threads()
    app.processEvents()


class _SelectAreaDriver:
    """Choose an area while switching the active diagram between dialogs."""

    __slots__ = ('gui', 'other')

    def __init__(self, gui: IoMain, other: SchematicWidget) -> None:
        """Store the main window and the diagram to activate.

        :param gui: Main window owning the selection dialogs.
        :param other: Diagram to activate while the dialog is open.
        :return: None.
        """
        self.gui: IoMain = gui
        self.other: SchematicWidget = other

    def choose_category(self) -> None:
        """Switch diagrams and choose the area category.

        :return: None.
        """
        dialog = QtWidgets.QApplication.activeModalWidget()
        assert isinstance(dialog, ListSelectWindow)
        self.gui.set_diagram_widget(self.other)
        dialog.list_widget.setCurrentRow(0)
        QtCore.QTimer.singleShot(0, self.choose_area)
        dialog.dbl_clicked(dialog.list_widget.currentIndex())

    def choose_area(self) -> None:
        """Choose the first available area.

        :return: None.
        """
        dialog = QtWidgets.QApplication.activeModalWidget()
        assert isinstance(dialog, ObjectSelectWindow)
        dialog.list_widget.setCurrentRow(0)
        dialog.dbl_clicked(dialog.list_widget.currentIndex())


class _ColorAreaDriver:
    """Choose area colors while activating a different diagram."""

    __slots__ = ('gui', 'other')

    def __init__(self, gui: IoMain, other: SchematicWidget | GridMapWidget) -> None:
        """Store the window and the diagram to activate.

        :param gui: Main window owning the color dialog.
        :param other: Diagram to activate while the dialog is open.
        :return: None.
        """
        self.gui: IoMain = gui
        self.other: SchematicWidget | GridMapWidget = other

    def choose_category(self) -> None:
        """Switch diagrams and choose colors by area.

        :return: None.
        """
        dialog = QtWidgets.QApplication.activeModalWidget()
        assert isinstance(dialog, ListSelectWindow)
        self.gui.set_diagram_widget(self.other)
        dialog.list_widget.setCurrentRow(0)
        dialog.dbl_clicked(dialog.list_widget.currentIndex())


def _scenario_toolbar_selects_original_diagram() -> None:
    """Keep a grouped toolbar command bound to its original schematic.

    :return: None.
    """
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    gui: IoMain = IoMain()
    grid: vge.MultiCircuit = vge.MultiCircuit()
    area: vge.Area = vge.Area(name='Area')
    grid.add_area(area)
    bus: vge.Bus = grid.add_bus(vge.Bus(name='Bus', area=area))
    other_bus: vge.Bus = grid.add_bus(vge.Bus(name='Other', area=area))
    line: vge.Line = grid.add_line(vge.Line(name='Line', bus_from=bus, bus_to=other_bus))
    for name in ('first', 'second'):
        diagram = vge.SchematicDiagram(name=name)
        diagram.update_graphic_location(api_object=bus, x=100, y=100, w=180, h=40)
        diagram.update_graphic_location(api_object=other_bus, x=400, y=100, w=180, h=40)
        diagram.update_graphic_location(api_object=line)
        grid.add_diagram(diagram)
    gui.circuit = grid
    gui.create_circuit_stored_diagrams()
    first: SchematicWidget = gui.diagram_widgets_list[0]
    second: SchematicWidget = gui.diagram_widgets_list[1]
    gui.set_diagram_widget(first)
    gui.show()
    app.processEvents()
    driver: _SelectAreaDriver = _SelectAreaDriver(gui, second)
    QtCore.QTimer.singleShot(0, driver.choose_category)
    first.colour_select_button.menu().actions()[2].trigger()
    assert first.graphics_manager.query(bus).isSelected()
    assert not second.graphics_manager.query(bus).isSelected()
    area.color = '#ef1357'
    gui.set_diagram_widget(first)
    color_driver: _ColorAreaDriver = _ColorAreaDriver(gui, second)
    QtCore.QTimer.singleShot(0, color_driver.choose_category)
    first.colour_select_button.menu().actions()[0].trigger()
    assert first.graphics_manager.query(bus).tile.brush().color().name() == '#ef1357'
    assert second.graphics_manager.query(bus).tile.brush().color().name() != '#ef1357'
    gui.set_diagram_widget(first)
    QtCore.QTimer.singleShot(0, color_driver.choose_category)
    first.colour_select_button.menu().actions()[1].trigger()
    assert first.graphics_manager.query(line)._route_item.pen().color().name() == '#ff0000'
    assert second.graphics_manager.query(line)._route_item.pen().color().name() != '#ff0000'
    gui.stop_all_threads()


def _scenario_map_toolbar(tmp_path: Path) -> None:
    """Exercise map toolbar state and its diagram ownership.

    :param tmp_path: Temporary workspace for the saved project.
    :return: None.
    """
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    gui: IoMain = IoMain()
    grid: vge.MultiCircuit = vge.MultiCircuit()
    area: vge.Area = vge.Area(name='Area')
    area.color = '#ef1357'
    grid.add_area(area)
    substation: vge.Substation = vge.Substation(name='North', latitude=28.0, longitude=-15.0, area=area)
    grid.add_substation(substation)
    for name in ('first', 'second'):
        diagram: MapDiagram = MapDiagram(name=name, tile_source=gui.tile_sources[0].tile_set_name,
                                         start_level=6, latitude=28.0, longitude=-15.0)
        diagram.set_point(substation, MapLocation(latitude=28.0, longitude=-15.0, api_object=substation))
        grid.add_diagram(diagram)
    gui.circuit = grid
    gui.create_circuit_stored_diagrams()
    first: GridMapWidget = gui.diagram_widgets_list[0]
    second: GridMapWidget = gui.diagram_widgets_list[1]
    gui.set_diagram_widget(first)
    gui.show()
    app.processEvents()

    assert first.map_toolbar.iconSize() == QtCore.QSize(16, 16)
    assert first.coordinates_menu_button.popupMode() == QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup
    assert first.export_menu_button.popupMode() == QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup
    assert first.presets_menu_button.popupMode() == QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup
    assert len(first.presets_menu_button.menu().actions()) == 4
    assert first.automatic_scaling_action.isChecked()
    assert not first.automatic_scaling_action.icon().isNull()
    assert not first.presets_menu_button.isEnabled()
    graphic = first.graphics_manager.query(substation)
    assert first.map.apply_zoom_level(10)
    assert abs(graphic.size - 1.0) < 0.00001
    assert abs(first.get_branch_width() - 0.1) < 0.00001
    assert abs(first.get_arrow_scale() - 0.15) < 0.00001
    first.zoom_in()
    assert abs(graphic.size - 0.1 ** 0.25) < 0.00001
    assert first.map.apply_fractional_zoom_steps(0.5)
    assert abs(graphic.size - 0.1 ** 0.375) < 0.00001
    assert first.map.apply_zoom_level(14)
    assert abs(graphic.size - 0.1) < 0.00001
    assert abs(first.get_branch_width() - 0.01) < 0.00001
    assert abs(first.get_arrow_scale() - 0.015) < 0.00001
    first.automatic_scaling_action.setChecked(False)
    assert first.presets_menu_button.isEnabled()
    assert graphic.size == first.diagram.min_bus_width
    manual_size: float = graphic.size
    first.zoom_in()
    assert graphic.size == manual_size
    first.tile_provider_combo.setCurrentIndex(1)
    assert first.diagram.tile_source == first.tile_provider_combo.currentText()
    assert first.map.tile_src.tile_set_name == first.diagram.tile_source
    assert second.diagram.tile_source != first.diagram.tile_source
    first.presets_menu_button.menu().actions()[3].trigger()
    assert first.diagram.min_branch_width == 0.001
    assert first.diagram.arrow_size == 0.0015
    assert second.diagram.min_branch_width != first.diagram.min_branch_width
    settings = first.get_settings_window()
    assert settings.findChild(QtWidgets.QComboBox, 'tile_provider_comboBox') is None
    assert settings.findChild(QtWidgets.QPushButton, 'preset1_pushButton') is None
    assert not settings.automatic_scaling_checkbox.isChecked()
    assert settings.ui.min_node_size_spinBox.isEnabled()
    settings.automatic_scaling_checkbox.setChecked(True)
    assert first.automatic_scaling_action.isChecked()
    assert not settings.ui.min_node_size_spinBox.isEnabled()
    assert not first.presets_menu_button.isEnabled()
    settings.automatic_scaling_checkbox.setChecked(False)
    assert graphic.size == first.diagram.min_bus_width
    assert settings.layers_group.isEnabled()
    roads_checkbox: QtWidgets.QCheckBox = next(box for layer, box in settings.layer_checkboxes if layer == MapLayer.Roads)
    old_cache: str = first.map.tile_src.tiles_dir
    roads_checkbox.setChecked(False)
    assert not MapLayer(first.diagram.map_layers) & MapLayer.Roads
    assert first.map.tile_src.tiles_dir != old_cache
    assert MapLayer(second.diagram.map_layers) & MapLayer.Roads
    power_checkbox: QtWidgets.QCheckBox = next(box for layer, box in settings.layer_checkboxes if layer == MapLayer.PowerLines)
    power_checkbox.setChecked(True)
    assert MapLayer(first.diagram.map_layers) & MapLayer.PowerLines
    assert not MapLayer(second.diagram.map_layers) & MapLayer.PowerLines
    assert not first.substation_names_action.isChecked()
    first.substation_names_action.trigger()
    assert first.diagram.show_substation_names
    assert not second.diagram.show_substation_names
    first.set_substation_names_visible(False)
    assert not first.substation_names_action.isChecked()
    first.substation_names_action.trigger()

    color_driver: _ColorAreaDriver = _ColorAreaDriver(gui, second)
    QtCore.QTimer.singleShot(0, color_driver.choose_category)
    color_action = next(action for action in first.map_toolbar.actions() if action.text() == 'Color substations by...')
    color_action.trigger()
    assert first.graphics_manager.query(substation).color.name() == '#ef1357'
    assert second.graphics_manager.query(substation).color.name() != '#ef1357'
    reloaded: vge.MultiCircuit = _save_and_reload_grid(grid, tmp_path)
    assert reloaded.diagrams[0].show_substation_names
    assert not reloaded.diagrams[1].show_substation_names
    assert reloaded.diagrams[0].tile_source == first.diagram.tile_source
    assert not MapLayer(reloaded.diagrams[0].map_layers) & MapLayer.Roads
    assert MapLayer(reloaded.diagrams[0].map_layers) & MapLayer.PowerLines
    assert not reloaded.diagrams[0].automatic_device_scaling
    assert reloaded.diagrams[1].automatic_device_scaling
    gui.remove_all_diagrams()
    gui.circuit = reloaded
    gui.create_circuit_stored_diagrams()
    restored: GridMapWidget = gui.diagram_widgets_list[0]
    restored_settings = restored.get_settings_window()
    restored_roads: QtWidgets.QCheckBox = next(box for layer, box in restored_settings.layer_checkboxes
                                               if layer == MapLayer.Roads)
    assert not restored_roads.isChecked()
    assert not restored.map.tile_src.layers & MapLayer.Roads
    assert restored.map.tile_src.layers & MapLayer.PowerLines
    assert not restored.automatic_scaling_action.isChecked()
    assert restored.presets_menu_button.isEnabled()
    gui.stop_all_threads()


def _scenario_independent_diagram_controls() -> None:
    """Keep time and study controls independent across schematic and map.

    :return: None.
    """
    app: QtWidgets.QApplication = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    gui: IoMain = IoMain()
    grid, _line = _build_grid_with_two_schematic_diagrams()
    grid.time_profile = pd.date_range('2026-01-01', periods=3, freq='h')
    grid.ensure_profiles_exist()
    grid.add_diagram(MapDiagram(name='Map', tile_source=gui.tile_sources[0].tile_set_name))
    gui.circuit = grid
    gui.create_circuit_stored_diagrams()
    schematic: SchematicWidget = gui.diagram_widgets_list[0]
    other: SchematicWidget = gui.diagram_widgets_list[1]
    mapping: GridMapWidget = gui.diagram_widgets_list[2]
    assert schematic.widget(0) is schematic.ui.left_panel_toolbox
    assert schematic.widget(1) is schematic.ui.canvas
    assert schematic.editor_graphics_view.parentWidget() is schematic.ui.view_host
    assert mapping.widget(0) is mapping.ui.left_panel_toolbox
    assert mapping.widget(1) is mapping.ui.canvas
    assert mapping.map.parentWidget() is mapping.ui.view_host
    assert schematic.ui.time_frame is schematic.time_frame
    assert mapping.ui.time_frame is mapping.time_frame
    driver: vge.PowerFlowDriver = vge.PowerFlowDriver(grid)
    driver.run()
    gui.session.register(driver)
    linear_driver: LinearAnalysisDriver = LinearAnalysisDriver(grid)
    linear_driver.run()
    gui.session.register(linear_driver)
    gui.update_available_results()
    for diagram in (schematic, mapping):
        for study in (SimulationTypes.DesignView, SimulationTypes.PowerFlow_run, SimulationTypes.LinearAnalysis_run):
            index: int = diagram.results_combo.findData(study)
            assert index >= 0
            assert not diagram.results_combo.itemIcon(index).isNull()
        model_index: QtCore.QModelIndex = diagram.results_combo.model().index(0, 0)
        closed_option: QtWidgets.QStyleOptionViewItem = QtWidgets.QStyleOptionViewItem()
        closed_option.widget = diagram.results_combo
        diagram.results_combo.itemDelegate().initStyleOption(closed_option, model_index)
        assert closed_option.text == ''
        popup_option: QtWidgets.QStyleOptionViewItem = QtWidgets.QStyleOptionViewItem()
        popup_option.widget = diagram.results_combo.view()
        diagram.results_combo.itemDelegate().initStyleOption(popup_option, model_index)
        assert popup_option.text == diagram.results_combo.itemText(0)
        assert diagram.results_combo.view().minimumWidth() >= diagram.results_combo.view().sizeHintForColumn(0)
        combo_option: QtWidgets.QStyleOptionComboBox = QtWidgets.QStyleOptionComboBox()
        diagram.results_combo.initStyleOption(combo_option)
        icon_rect: QtCore.QRect = diagram.results_combo.style().subControlRect(
            QtWidgets.QStyle.ComplexControl.CC_ComboBox, combo_option,
            QtWidgets.QStyle.SubControl.SC_ComboBoxEditField, diagram.results_combo)
        assert icon_rect.width() >= diagram.results_combo.iconSize().width()
    schematic.results_combo.setCurrentIndex(schematic.results_combo.findData(SimulationTypes.DesignView))
    mapping.results_combo.setCurrentIndex(mapping.results_combo.findData(SimulationTypes.DesignView))
    other.results_combo.setCurrentIndex(other.results_combo.findData(SimulationTypes.LinearAnalysis_run))
    schematic_requests: QtTest.QSignalSpy = QtTest.QSignalSpy(schematic.colour_requested)
    map_requests: QtTest.QSignalSpy = QtTest.QSignalSpy(mapping.colour_requested)
    schematic.time_slider.setValue(0)
    assert schematic_requests.count() == 1
    assert map_requests.count() == 0
    mapping.time_slider.setValue(2)
    assert schematic_requests.count() == 1
    assert map_requests.count() == 1
    gui.set_diagram_widget(schematic)
    app.processEvents()
    assert schematic.time_frame.height() >= schematic.results_combo.sizeHint().height()
    assert schematic.results_combo.font().pointSizeF() == schematic.time_frame.font().pointSizeF() - 2
    assert schematic.time_frame.layout().indexOf(schematic.time_slider) < schematic.time_frame.layout().indexOf(schematic.time_label)
    assert schematic.get_time_index() == 0
    assert mapping.get_time_index() == 2
    assert other.get_time_index() is None
    assert schematic.results_combo.currentData() == SimulationTypes.DesignView
    assert other.results_combo.currentData() == SimulationTypes.LinearAnalysis_run
    gui.set_diagram_widget(mapping)
    app.processEvents()
    assert mapping.time_frame.height() >= mapping.results_combo.sizeHint().height()
    assert gui.get_diagram_slider_index() == 2
    assert schematic.get_time_index() == 0
    assert gui.get_current_diagram_study() == SimulationTypes.DesignView
    gui.set_diagram_widget(schematic)
    trace: ColourTrace = ColourTrace()
    sys.setprofile(trace)
    try:
        schematic.results_combo.setCurrentIndex(schematic.results_combo.findData(SimulationTypes.PowerFlow_run))
    finally:
        sys.setprofile(None)
    assert trace.diagrams == [schematic]
    schematic.results_combo.setCurrentIndex(schematic.results_combo.findData(SimulationTypes.DesignView))
    schematic.time_slider.setValue(0)
    trace = ColourTrace()
    sys.setprofile(trace)
    try:
        gui.post_power_flow()
    finally:
        sys.setprofile(None)
    assert trace.diagrams == [schematic]
    assert schematic.results_combo.currentData() == SimulationTypes.PowerFlow_run
    assert other.results_combo.currentData() == SimulationTypes.LinearAnalysis_run
    assert mapping.results_combo.currentData() == SimulationTypes.DesignView
    assert mapping.get_time_index() == 2
    gui.stop_all_threads()


def _scenario_designer_action_roundtrip(tmp_path: Path) -> None:
    """Keep toolbar actions when Qt loads and saves both editable forms.

    :param tmp_path: Directory for the saved forms.
    :return: None.
    """
    app: QtWidgets.QApplication = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    builder: QtDesigner.QFormBuilder = QtDesigner.QFormBuilder()
    diagrams: Path = Path(__file__).resolve().parents[2] / 'VeraGrid' / 'Gui' / 'Diagrams'
    for folder, name in (('MapWidget', 'grid_map_widget'), ('SchematicWidget', 'schematic_widget')):
        source: Path = diagrams / folder / (name + '.ui')
        source_tree: ET.ElementTree = ET.parse(source)
        expected: set[str] = set(element.get('name') for element in source_tree.findall('.//addaction')
                                 if element.get('name') != 'separator')
        declared: set[str] = set(element.get('name') for element in source_tree.findall('.//action'))
        assert expected and expected.issubset(declared)
        source_file: QtCore.QFile = QtCore.QFile(str(source))
        assert source_file.open(QtCore.QIODevice.OpenModeFlag.ReadOnly)
        form: QtWidgets.QWidget = builder.load(source_file)
        source_file.close()
        assert form is not None
        saved_path: Path = tmp_path / (name + '.ui')
        saved_file: QtCore.QFile = QtCore.QFile(str(saved_path))
        assert saved_file.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
        builder.save(saved_file, form)
        saved_file.close()
        actual: set[str] = set(element.get('name') for element in ET.parse(saved_path).findall('.//action'))
        assert expected.issubset(actual)
        form.deleteLater()
    assert app is not None


def main() -> None:
    """
    Dispatch one regression scenario in an isolated child process.
    """
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    if len(sys.argv) != 3:
        raise ValueError("Usage: diagram_widget_storage_runner.py <scenario> <tmp_path>")

    scenario = sys.argv[1]
    tmp_path = Path(sys.argv[2])

    if scenario == "create_stored_diagrams":
        _scenario_create_stored_diagrams(tmp_path=tmp_path)
    elif scenario == "remove_non_active_diagram":
        _scenario_remove_non_active_diagram(tmp_path=tmp_path)
    elif scenario == "delete_db_object":
        _scenario_delete_db_object(tmp_path=tmp_path)
    elif scenario == "activate_scenario_without_diagrams":
        _scenario_activate_scenario_without_diagrams()
    elif scenario == "map_sources_survive_project_replacement":
        _scenario_map_sources_survive_project_replacement()
    elif scenario == "toolbar_selects_original_diagram":
        _scenario_toolbar_selects_original_diagram()
    elif scenario == "map_toolbar":
        _scenario_map_toolbar(tmp_path)
    elif scenario == "independent_diagram_controls":
        _scenario_independent_diagram_controls()
    elif scenario == "designer_action_roundtrip":
        _scenario_designer_action_roundtrip(tmp_path)
    else:
        raise ValueError(f"Unknown scenario: {scenario}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        os._exit(1)
    else:
        os._exit(0)
