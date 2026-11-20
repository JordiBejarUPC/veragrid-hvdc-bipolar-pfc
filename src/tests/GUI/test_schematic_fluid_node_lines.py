# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from pathlib import Path
from copy import deepcopy
import xml.etree.ElementTree as ET

from PySide6 import QtCore
from PySide6 import QtGui
from PySide6 import QtTest
from PySide6 import QtWidgets

from VeraGrid.Gui.Diagrams.SchematicWidget.Branches.line_graphics import LineGraphicItem
from VeraGrid.Gui.Diagrams.SchematicWidget.Fluid.fluid_node_graphics import FluidNodeGraphicItem
from VeraGrid.Gui.Diagrams.SchematicWidget.Substation.bus_graphics import BusGraphicItem
from VeraGrid.Gui.Diagrams.SchematicWidget.schematic_widget import SchematicWidget
from VeraGrid.Gui.Diagrams.SchematicWidget.grouping_dialog import GroupingDistanceDialog
from VeraGrid.Gui.Diagrams.graphics_manager import ALL_GRAPHICS
from VeraGrid.Gui.Icons import icons_rc
from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Branches.transformer3w import Transformer3W
from VeraGridEngine.Devices.Branches.transformerNw import TransformerNW
from VeraGridEngine.Devices.Branches.vsc import VSC
from VeraGrid.Gui.Diagrams.SchematicWidget.Branches.transformer3w_graphics import Transformer3WGraphicItem
from VeraGrid.Gui.Diagrams.SchematicWidget.Branches.transformerNw_graphics import TransformerNWGraphicItem
from VeraGrid.Gui.Diagrams.SchematicWidget.Branches.vsc_graphics_3term import VscGraphicItem3Term
from VeraGridEngine.Devices.Fluid.fluid_node import FluidNode
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.Devices.Diagrams.diagram_group import DiagramGroup
from VeraGridEngine.Devices.Diagrams.schematic_diagram import SchematicDiagram
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.enumerations import SchematicAutoRouteStyle


class _DiagramGuiStub:
    """
    Minimal GUI object required by ``SchematicWidget``.
    """

    __slots__ = ("circuit", "new_diagram", "new_widget", "__weakref__")

    def __init__(self, circuit: MultiCircuit) -> None:
        """
        Store the active circuit.

        :param circuit: Active circuit for the diagram widget.
        :return: None.
        """
        self.circuit: MultiCircuit = circuit
        self.new_diagram: SchematicDiagram | None = None
        self.new_widget: SchematicWidget | None = None

    def get_diagram_slider_index(self) -> int | None:
        """Return the current time index for a newly opened diagram."""
        return None

    def add_diagram_widget_and_diagram(self, diagram_widget: SchematicWidget, diagram: SchematicDiagram) -> None:
        """Record and register a diagram created by the schematic."""
        self.new_widget = diagram_widget
        self.new_diagram = diagram
        self.circuit.add_diagram(diagram)

    def set_diagrams_list_view(self) -> None:
        """Provide the diagram-list refresh action."""
        pass

    def show_warning_toast(self, message: str, duration: int = 2000) -> None:
        """
        Accept warning messages emitted by the diagram.

        :param message: Warning text.
        :param duration: Toast duration.
        :return: None.
        """
        del message
        del duration

    def show_error_toast(self, message: str, duration: int = 2000) -> None:
        """
        Accept error messages emitted by the diagram.

        :param message: Error text.
        :param duration: Toast duration.
        :return: None.
        """
        del message
        del duration

    def consolidate_diagram_coordinates(self) -> None:
        """Provide the canvas menu's coordinate action."""
        pass

    def color_buses_by(self) -> None:
        """Provide the canvas menu's bus-colour action."""
        pass

    def color_lines_by(self) -> None:
        """Provide the canvas menu's line-colour action."""
        pass

    def select_buses_by(self) -> None:
        """Provide the canvas menu's bus-selection action."""
        pass


class _GroupNameDialogDriver:
    """Complete the group-name dialog during a selection workflow test."""

    __slots__ = ()

    def accept(self) -> None:
        """Enter a group name and accept the currently open input dialog."""
        dialog = QtWidgets.QApplication.activeModalWidget()
        assert isinstance(dialog, QtWidgets.QInputDialog)
        dialog.setTextValue('selected area')
        dialog.accept()


class _GroupColorDialogDriver:
    """Choose a colour in the group colour dialog."""

    __slots__ = ()

    def accept(self) -> None:
        """Apply a distinctive colour and accept the dialog."""
        dialog = QtWidgets.QApplication.activeModalWidget()
        assert isinstance(dialog, QtWidgets.QColorDialog)
        dialog.setCurrentColor(QtGui.QColor('#2468ac'))
        dialog.accept()


class _GroupingDistanceDialogDriver:
    """Set or cancel the automatic grouping distance dialog."""

    __slots__ = ('distance',)

    def __init__(self, distance: int = 300) -> None:
        """
        Store the distance to apply.

        :param distance: Neighbour distance in schematic units.
        """
        self.distance: int = distance

    def accept(self) -> None:
        """Set the slider and accept the dialog."""
        dialog = QtWidgets.QApplication.activeModalWidget()
        assert isinstance(dialog, GroupingDistanceDialog)
        dialog.slider.setValue(self.distance)
        assert dialog.distance.value() == self.distance
        dialog.accept()

    def reject(self) -> None:
        """Cancel the dialog without changing the diagram."""
        dialog = QtWidgets.QApplication.activeModalWidget()
        assert isinstance(dialog, GroupingDistanceDialog)
        dialog.reject()


class _GroupMenuDriver:
    """Choose a group context-menu action during a Qt scene test."""

    __slots__ = ('found', 'timeout', 'action_name', 'action_names', 'action_icons')

    def __init__(self, action_name: str) -> None:
        """
        Create a timeout so a failed menu interaction cannot hang the test.

        :param action_name: Name of the menu item to select.
        """
        self.found: bool = False
        self.action_name: str = action_name
        self.action_names: list[str] = list()
        self.action_icons: dict[str, bool] = dict()
        self.timeout: QtCore.QTimer = QtCore.QTimer()
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.close_menu)

    def select_action(self) -> None:
        """Click the requested action if the group menu is open."""
        menu = QtWidgets.QApplication.activePopupWidget()
        if isinstance(menu, QtWidgets.QMenu):
            self.action_names = [action.text() for action in menu.actions()]
            self.action_icons = {action.text(): not action.icon().isNull() for action in menu.actions()}
            for action in menu.actions():
                if action.text() == self.action_name:
                    self.found = True
                    if self.action_name in ('Group selected buses', 'Rename'):
                        QtCore.QTimer.singleShot(0, _GroupNameDialogDriver().accept)
                    elif self.action_name == 'Change colour':
                        QtCore.QTimer.singleShot(0, _GroupColorDialogDriver().accept)
                    else:
                        pass
                    QtTest.QTest.mouseClick(menu, QtCore.Qt.MouseButton.LeftButton,
                                           pos=menu.actionGeometry(action).center())
                    return
                else:
                    pass
        else:
            pass

    def close_menu(self) -> None:
        """Dismiss a menu that did not respond to the simulated click."""
        menu = QtWidgets.QApplication.activePopupWidget()
        if isinstance(menu, QtWidgets.QMenu):
            menu.close()
        else:
            pass


def test_group_selected_buses_and_ungroup(qt_app: QtWidgets.QApplication) -> None:
    """The selection actions create, collapse, expand and remove a group."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(2)]
    diagram: SchematicDiagram = SchematicDiagram(name='selection')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.resize(800, 600)
    widget.show()
    qt_app.processEvents()
    widget.set_selected_buses(buses)
    bounds: QtCore.QRectF = widget.graphics_manager.query(buses[0]).sceneBoundingRect()
    bounds = bounds.united(widget.graphics_manager.query(buses[1]).sceneBoundingRect())
    view = widget.editor_graphics_view
    position: QtCore.QPoint = QtCore.QPoint(5, 5)
    assert view.itemAt(position) is None
    QtTest.QTest.mouseClick(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=position)
    assert not widget.get_selected_buses()
    widget.set_selected_buses(buses)
    QtTest.QTest.mouseClick(view.viewport(), QtCore.Qt.MouseButton.RightButton, pos=position)
    assert len(widget.get_selected_buses()) == 2
    global_position: QtCore.QPoint = view.viewport().mapToGlobal(position)
    event: QtGui.QContextMenuEvent = QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse,
                                                             position, global_position)
    driver: _GroupMenuDriver = _GroupMenuDriver(action_name='Group selected buses')
    driver.timeout.start(2000)
    QtCore.QTimer.singleShot(0, driver.select_action)
    QtWidgets.QApplication.sendEvent(view.viewport(), event)
    driver.timeout.stop()
    assert driver.found
    assert 'Automatically group buses' in driver.action_names
    assert 'Ungroup all groups' in driver.action_names
    assert all(driver.action_icons[name] for name in ('Group selected buses', 'Automatically group buses',
                                                       'Ungroup all groups'))
    assert 'Collapse selected group' not in driver.action_names
    assert 'Ungroup selected buses' not in driver.action_names
    assert len(diagram.groups) == 1
    group: DiagramGroup = diagram.groups[0]
    assert group.name == 'selected area' and group.collapsed
    assert abs(group.diameter - max(80.0, (2.0 * bounds.width() * bounds.height() / 3.141592653589793) ** 0.5)) < 0.01
    widget.expand_diagram_group(group, remove=False)
    widget.set_selected_buses(buses)
    widget.collapse_selected_group()
    assert group.collapsed
    widget.expand_diagram_group(group, remove=False)
    widget.set_selected_buses(buses)
    widget.ungroup_selected_buses()
    assert not diagram.groups
    assert all(widget.graphics_manager.query(bus).isVisible() for bus in buses)
    widget.set_selected_buses(buses)
    QtTest.QTest.mouseClick(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=position)
    assert not widget.get_selected_buses()
    widget.close()


def test_small_selection_uses_minimum_group_size(qt_app: QtWidgets.QApplication) -> None:
    """A tightly packed selection still creates a usable circle."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(2)]
    diagram: SchematicDiagram = SchematicDiagram(name='small selection')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 5, y=100, w=180, h=40)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    widget.set_selected_buses(buses)
    driver: _GroupNameDialogDriver = _GroupNameDialogDriver()
    QtCore.QTimer.singleShot(0, driver.accept)
    widget.group_selected_buses()
    assert diagram.groups[0].diameter == 80.0
    widget.close()


def test_automatically_group_buses_by_position(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Spatial groups preserve existing groups, branch connections, and project persistence."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(9)]
    line: Line = grid.add_line(Line(bus_from=buses[1], bus_to=buses[2]))
    diagram: SchematicDiagram = SchematicDiagram(name='automatic groups')
    coordinates: tuple[int, ...] = (100, 180, 1000, 1080, 2000, 2080, 3000, 3080, 8000)
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=coordinates[index], y=100, w=180, h=40)
    diagram.update_graphic_location(api_object=line)
    existing: DiagramGroup = DiagramGroup(name='Group 1', bus_ids=[buses[6].idtag, buses[7].idtag], x=3100, y=100)
    diagram.add_group(existing)
    grid.add_diagram(diagram)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    driver: _GroupingDistanceDialogDriver = _GroupingDistanceDialogDriver()
    QtCore.QTimer.singleShot(0, driver.accept)
    widget.automatically_group_buses()
    assert len(diagram.groups) == 4
    assert diagram.groups[0] is existing
    assert len({group.name for group in diagram.groups}) == 4
    memberships: set[frozenset[str]] = {frozenset(group.bus_ids) for group in diagram.groups[1:]}
    assert memberships == {frozenset((buses[0].idtag, buses[1].idtag)),
                           frozenset((buses[2].idtag, buses[3].idtag)),
                           frozenset((buses[4].idtag, buses[5].idtag))}
    assert widget.graphics_manager.query(buses[8]).isVisible()
    assert all(buses[8].idtag not in group.bus_ids for group in diagram.groups)
    branch = widget.graphics_manager.query(line)
    assert isinstance(branch, LineGraphicItem)
    assert branch.isVisible() and branch.group_from is not branch.group_to
    assert line.bus_from is buses[1] and line.bus_to is buses[2]
    output: Path = tmp_path / 'automatic-groups.veragrid'
    assert not FileSave(circuit=grid, file_name=str(output)).save().has_errors()
    loaded: MultiCircuit = FileOpen(str(output)).open()
    assert [group.bus_ids for group in loaded.diagrams[0].groups] == [group.bus_ids for group in diagram.groups]
    widget.close()


def test_automatic_grouping_respects_large_spatial_gap(qt_app: QtWidgets.QApplication) -> None:
    """A small isolated cluster is not split merely to balance group sizes."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(10)]
    diagram: SchematicDiagram = SchematicDiagram(name='uneven clusters')
    for index, bus in enumerate(buses):
        x: float = index * 20 if index < 2 else 5000 + index * 20
        diagram.update_graphic_location(api_object=bus, x=x, y=100, w=180, h=40)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    driver: _GroupingDistanceDialogDriver = _GroupingDistanceDialogDriver()
    QtCore.QTimer.singleShot(0, driver.accept)
    widget.automatically_group_buses()
    assert len(diagram.groups) == 2
    assert {frozenset(group.bus_ids) for group in diagram.groups} == {
        frozenset(bus.idtag for bus in buses[:2]), frozenset(bus.idtag for bus in buses[2:])}
    widget.close()


def test_automatic_grouping_uses_density_connectivity(qt_app: QtWidgets.QApplication) -> None:
    """DBSCAN joins a chain even when its endpoints are farther apart than the radius."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(3)]
    diagram: SchematicDiagram = SchematicDiagram(name='density chain')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 250, y=100, w=180, h=40)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    driver: _GroupingDistanceDialogDriver = _GroupingDistanceDialogDriver()
    QtCore.QTimer.singleShot(0, driver.accept)
    widget.automatically_group_buses()
    assert len(diagram.groups) == 1
    assert set(diagram.groups[0].bus_ids) == {bus.idtag for bus in buses}
    widget.close()


def test_automatic_grouping_leaves_isolated_buses_visible(qt_app: QtWidgets.QApplication) -> None:
    """When every bus is noise, no groups are created and the buses remain visible."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(3)]
    diagram: SchematicDiagram = SchematicDiagram(name='isolated buses')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 1000, y=100, w=180, h=40)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    driver: _GroupingDistanceDialogDriver = _GroupingDistanceDialogDriver()
    QtCore.QTimer.singleShot(0, driver.accept)
    widget.automatically_group_buses()
    assert not diagram.groups
    assert all(widget.graphics_manager.query(bus).isVisible() for bus in buses)
    widget.close()


def test_grouping_distance_and_cancel(qt_app: QtWidgets.QApplication) -> None:
    """Cancelling changes nothing and the chosen slider distance controls clustering."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(3)]
    diagram: SchematicDiagram = SchematicDiagram(name='distance')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 200, y=100, w=180, h=40)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    distance_dialog: GroupingDistanceDialog = GroupingDistanceDialog(widget)
    assert distance_dialog.distance.value() == 300
    distance_dialog.distance.setValue(20000)
    assert distance_dialog.slider.value() == 20000
    distance_dialog.close()
    driver: _GroupingDistanceDialogDriver = _GroupingDistanceDialogDriver(distance=250)
    QtCore.QTimer.singleShot(0, driver.reject)
    widget.automatically_group_buses()
    assert not diagram.groups
    QtCore.QTimer.singleShot(0, driver.accept)
    widget.automatically_group_buses()
    assert len(diagram.groups) == 1
    assert set(diagram.groups[0].bus_ids) == {bus.idtag for bus in buses}
    widget.ungroup_all_groups()
    driver = _GroupingDistanceDialogDriver(distance=100)
    QtCore.QTimer.singleShot(0, driver.accept)
    widget.automatically_group_buses()
    assert not diagram.groups
    widget.close()


def test_ungroup_all_restores_moved_groups(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Ungrouping all restores each moved section and preserves electrical connections."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(4)]
    branch: Line = grid.add_line(Line(bus_from=buses[1], bus_to=buses[2]))
    diagram: SchematicDiagram = SchematicDiagram(name='ungroup all')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    diagram.update_graphic_location(api_object=branch)
    first: DiagramGroup = DiagramGroup(name='first', bus_ids=[buses[0].idtag, buses[1].idtag], x=250, y=100)
    second: DiagramGroup = DiagramGroup(name='second', bus_ids=[buses[2].idtag, buses[3].idtag], x=850, y=100)
    diagram.add_group(first)
    diagram.add_group(second)
    grid.add_diagram(diagram)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    widget._group_graphics[first.idtag].setPos(300, 120)
    widget._group_graphics[second.idtag].setPos(830, 140)
    widget.ungroup_all_groups()
    qt_app.processEvents()
    assert not diagram.groups
    assert (diagram.query_point(buses[0]).x, diagram.query_point(buses[0]).y) == (150, 120)
    assert (diagram.query_point(buses[2]).x, diagram.query_point(buses[2]).y) == (680, 140)
    assert all(widget.graphics_manager.query(bus).isVisible() for bus in buses)
    assert branch.bus_from is buses[1] and branch.bus_to is buses[2]
    assert widget.graphics_manager.query(branch).isVisible()
    output: Path = tmp_path / 'ungrouped.veragrid'
    assert not FileSave(circuit=grid, file_name=str(output)).save().has_errors()
    loaded: MultiCircuit = FileOpen(str(output)).open()
    assert not loaded.diagrams[0].groups
    widget.close()


def test_right_click_on_bus_keeps_selection(qt_app: QtWidgets.QApplication) -> None:
    """Right-clicking a selected bus keeps the existing selection."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(2)]
    diagram: SchematicDiagram = SchematicDiagram(name='bus context')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.resize(800, 600)
    widget.show()
    qt_app.processEvents()
    widget.set_selected_buses(buses)
    graphic = widget.graphics_manager.query(buses[0])
    assert isinstance(graphic, BusGraphicItem)
    view = widget.editor_graphics_view
    position: QtCore.QPoint = view.mapFromScene(graphic.mapToScene(QtCore.QPointF(60, 10)))
    QtTest.QTest.mouseClick(view.viewport(), QtCore.Qt.MouseButton.RightButton, pos=position)
    assert len(widget.get_selected_buses()) == 2
    event: QtGui.QContextMenuEvent = QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse,
                                                             position, view.viewport().mapToGlobal(position))
    driver: _GroupMenuDriver = _GroupMenuDriver(action_name='Group selected buses')
    driver.timeout.start(2000)
    QtCore.QTimer.singleShot(0, driver.select_action)
    QtWidgets.QApplication.sendEvent(view.viewport(), event)
    driver.timeout.stop()
    assert driver.found and len(diagram.groups) == 1
    qt_app.processEvents()
    widget.close()
    qt_app.processEvents()


def test_mouse_selection_on_group(qt_app: QtWidgets.QApplication) -> None:
    """Left-click changes the selection and right-click keeps it."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(3)]
    diagram: SchematicDiagram = SchematicDiagram(name='selection on group')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[buses[0].idtag, buses[1].idtag], x=300, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.resize(800, 600)
    widget.show()
    qt_app.processEvents()
    widget.center_nodes()
    widget.set_selected_buses([buses[2]])
    view = widget.editor_graphics_view
    position: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(group.x, group.y + 35))
    QtTest.QTest.mouseClick(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=position)
    assert not widget.get_selected_buses()
    assert widget._group_graphics[group.idtag].isSelected()
    QtTest.QTest.mouseClick(view.viewport(), QtCore.Qt.MouseButton.RightButton, pos=position)
    assert widget._group_graphics[group.idtag].isSelected()
    widget.close()


def test_ctrl_drag_still_selects_buses(qt_app: QtWidgets.QApplication) -> None:
    """Preserving a plain canvas click does not disable rubber-band selection."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(2)]
    diagram: SchematicDiagram = SchematicDiagram(name='rubber band')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.resize(800, 600)
    widget.show()
    qt_app.processEvents()
    widget.center_nodes()
    view = widget.editor_graphics_view
    viewport: QtWidgets.QWidget = view.viewport()
    start: QtCore.QPoint = QtCore.QPoint(2, 2)
    end: QtCore.QPoint = viewport.rect().bottomRight() - QtCore.QPoint(2, 2)
    QtTest.QTest.mousePress(viewport, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.ControlModifier,
                            pos=start)
    QtTest.QTest.mouseMove(viewport, end, delay=10)
    QtTest.QTest.mouseRelease(viewport, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.ControlModifier,
                              pos=end)
    assert len(widget.get_selected_buses()) == 2
    widget.close()


def test_group_follows_schematic_theme(qt_app: QtWidgets.QApplication) -> None:
    """A theme change recolours both the circle and its label."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(2)]
    diagram: SchematicDiagram = SchematicDiagram(name='theme')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[bus.idtag for bus in buses], x=250, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    old_palette: QtGui.QPalette = QtGui.QPalette(widget.palette())
    palette: QtGui.QPalette = QtGui.QPalette(old_palette)
    text_color: QtGui.QColor = QtGui.QColor(15, 35, 55)
    background_color: QtGui.QColor = QtGui.QColor(225, 235, 245)
    palette.setColor(QtGui.QPalette.ColorGroup.Active, QtGui.QPalette.ColorRole.Text, text_color)
    palette.setColor(QtGui.QPalette.ColorGroup.Active, QtGui.QPalette.ColorRole.Window, background_color)
    try:
        widget.setPalette(palette)
        widget.recolour_mode()
        graphic = widget._group_graphics[group.idtag]
        assert graphic.pen().color() == text_color
        assert graphic.label.defaultTextColor() == text_color
        assert graphic.brush().color() == background_color
    finally:
        widget.setPalette(old_palette)
        widget.recolour_mode()
        widget.close()


def test_group_context_menu_ungroups(qt_app: QtWidgets.QApplication) -> None:
    """Dragging and ungrouping the circle restores the translated buses."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(2)]
    diagram: SchematicDiagram = SchematicDiagram(name='context menu')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[bus.idtag for bus in buses], x=250, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.resize(800, 600)
    widget.show()
    qt_app.processEvents()
    widget.center_nodes()
    view = widget.editor_graphics_view
    position: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(group.x, group.y + 40))
    QtTest.QTest.mousePress(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=position)
    QtTest.QTest.mouseMove(view.viewport(), position + QtCore.QPoint(40, 0), delay=10)
    QtTest.QTest.mouseRelease(view.viewport(), QtCore.Qt.MouseButton.LeftButton,
                              pos=position + QtCore.QPoint(40, 0))
    qt_app.processEvents()
    assert group.x > 250
    displacement: float = group.x - 250
    position = view.mapFromScene(QtCore.QPointF(group.x, group.y))
    global_position: QtCore.QPoint = view.viewport().mapToGlobal(position)
    event: QtGui.QContextMenuEvent = QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse,
                                                             position, global_position)
    driver: _GroupMenuDriver = _GroupMenuDriver(action_name='Ungroup')
    driver.timeout.start(2000)
    QtCore.QTimer.singleShot(0, driver.select_action)
    QtWidgets.QApplication.sendEvent(view.viewport(), event)
    driver.timeout.stop()
    assert driver.found
    assert 'Expand' not in driver.action_names
    assert all(driver.action_icons[name] for name in ('Rename', 'Change colour', 'Use theme colour',
                                                       'New diagram from group', 'Ungroup'))
    assert not diagram.groups
    assert all(widget.graphics_manager.query(bus).isVisible() for bus in buses)
    assert abs(diagram.query_point(buses[0]).x - (100 + displacement)) < 0.01
    widget.close()


def test_create_diagram_from_group_menu(qt_app: QtWidgets.QApplication) -> None:
    """A group's menu creates an independent diagram with its internal layout."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(3)]
    load: Load = grid.add_load(bus=buses[0])
    internal: Line = grid.add_line(Line(bus_from=buses[0], bus_to=buses[1]))
    boundary: Line = grid.add_line(Line(bus_from=buses[1], bus_to=buses[2]))
    diagram: SchematicDiagram = SchematicDiagram(name='original')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    diagram.update_graphic_location(api_object=load, x=120, y=250, w=40, h=40)
    diagram.set_dock(load, {'auto_layout': False, 'nexus_route_points': [(120, 250), (120, 120)]})
    diagram.update_graphic_location(api_object=internal)
    diagram.set_branch_route_points(internal, [(100, 120), (250, 220), (400, 120)],
                                    kind='manual-polyline', locked=True)
    diagram.update_graphic_location(api_object=boundary)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[buses[0].idtag, buses[1].idtag], x=300, y=100)
    diagram.add_group(group)
    gui: _DiagramGuiStub = _DiagramGuiStub(grid)
    widget: SchematicWidget = SchematicWidget(gui=gui, diagram=diagram)
    widget.resize(800, 600)
    widget.show()
    qt_app.processEvents()
    widget._group_graphics[group.idtag].setPos(350, 125)
    widget.center_nodes()
    view = widget.editor_graphics_view
    position: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(group.x, group.y))
    event: QtGui.QContextMenuEvent = QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse,
                                                             position, view.viewport().mapToGlobal(position))
    driver: _GroupMenuDriver = _GroupMenuDriver(action_name='New diagram from group')
    driver.timeout.start(2000)
    QtCore.QTimer.singleShot(0, driver.select_action)
    QtWidgets.QApplication.sendEvent(view.viewport(), event)
    driver.timeout.stop()
    assert driver.found
    copied: SchematicDiagram | None = gui.new_diagram
    assert copied is not None and copied.name == 'area'
    assert copied.query_point(buses[0]).x == 150
    assert copied.query_point(buses[1]).x == 450
    assert copied.query_point(buses[2]) is None
    assert copied.query_point(load).x == 170
    assert copied.query_point(boundary) is None
    assert copied.get_branch_route_points(internal) == [(150, 145), (300, 245), (450, 145)]
    assert copied.get_branch_route_record(internal).locked
    assert diagram.query_point(buses[0]).x == 100
    assert diagram.get_branch_route_points(internal) == [(100, 120), (250, 220), (400, 120)]
    assert group in diagram.groups and group.collapsed
    assert gui.new_widget is not None
    gui.new_widget.close()
    widget.close()


def test_resize_group_circle_survives_save(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Dragging the resize handle updates boundary geometry and persists the size."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(3)]
    line: Line = grid.add_line(Line(bus_from=buses[1], bus_to=buses[2]))
    diagram: SchematicDiagram = SchematicDiagram(name='resize')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    diagram.update_graphic_location(api_object=line)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[buses[0].idtag, buses[1].idtag], x=300, y=100)
    diagram.add_group(group)
    grid.add_diagram(diagram)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.resize(800, 600)
    widget.show()
    qt_app.processEvents()
    widget.center_nodes()
    circle = widget._group_graphics[group.idtag]
    original_font_size: float = circle.label.font().pointSizeF()
    circle.setSelected(True)
    assert circle.resize_handle.isVisible()
    view = widget.editor_graphics_view
    start: QtCore.QPoint = view.mapFromScene(circle.resize_handle.scenePos())
    end: QtCore.QPoint = start + QtCore.QPoint(40, 40)
    QtTest.QTest.mousePress(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=start)
    QtTest.QTest.mouseMove(view.viewport(), end, delay=10)
    QtTest.QTest.mouseRelease(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=end)
    assert group.diameter > 120
    assert circle.label.font().pointSizeF() > original_font_size
    assert (group.x, group.y) == (300, 100)
    assert circle.rect().width() == group.diameter
    branch = widget.graphics_manager.query(line)
    assert isinstance(branch, LineGraphicItem)
    anchor = branch.get_render_points()[0]
    distance: float = ((anchor[0] - group.x) ** 2 + (anchor[1] - group.y) ** 2) ** 0.5
    assert abs(distance - group.diameter * 0.5) < 0.01
    output: Path = tmp_path / 'resized.veragrid'
    assert not FileSave(circuit=grid, file_name=str(output)).save().has_errors()
    loaded: MultiCircuit = FileOpen(str(output)).open()
    assert loaded.diagrams[0].groups[0].diameter == group.diameter
    loaded_widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(loaded), diagram=loaded.diagrams[0])
    assert loaded_widget._group_graphics[group.idtag].rect().width() == group.diameter
    loaded_widget.close()
    widget.close()


def test_group_rename_and_colour_survive_save(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Group menu changes survive copying and a project save/load."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(2)]
    diagram: SchematicDiagram = SchematicDiagram(name='properties')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    group: DiagramGroup = DiagramGroup(name='original', bus_ids=[bus.idtag for bus in buses], x=300, y=100)
    diagram.add_group(group)
    grid.add_diagram(diagram)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.resize(800, 600)
    widget.show()
    qt_app.processEvents()
    widget.center_nodes()
    view = widget.editor_graphics_view
    for action_name in ('Rename', 'Change colour'):
        position: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(group.x, group.y))
        event: QtGui.QContextMenuEvent = QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse,
                                                                 position, view.viewport().mapToGlobal(position))
        driver: _GroupMenuDriver = _GroupMenuDriver(action_name=action_name)
        driver.timeout.start(3000)
        QtCore.QTimer.singleShot(0, driver.select_action)
        QtWidgets.QApplication.sendEvent(view.viewport(), event)
        driver.timeout.stop()
        assert driver.found
    circle = widget._group_graphics[group.idtag]
    assert group.name == 'selected area'
    assert group.color == '#2468ac'
    assert circle.brush().color() == QtGui.QColor('#2468ac')
    assert diagram.copy().groups[0].color == group.color
    widget.recolour_mode()
    assert circle.brush().color() == QtGui.QColor('#2468ac')
    output: Path = tmp_path / 'group-properties.veragrid'
    assert not FileSave(circuit=grid, file_name=str(output)).save().has_errors()
    loaded: MultiCircuit = FileOpen(str(output)).open()
    restored: DiagramGroup = loaded.diagrams[0].groups[0]
    assert restored.name == group.name and restored.color == group.color
    restored_widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(loaded), diagram=loaded.diagrams[0])
    assert restored_widget._group_graphics[group.idtag].brush().color() == QtGui.QColor('#2468ac')
    restored_widget.close()
    widget.close()


def test_group_collapse_move_and_expand(qt_app: QtWidgets.QApplication) -> None:
    """Group rendering keeps the circuit and stored branch route intact."""
    grid: MultiCircuit = MultiCircuit()
    first: Bus = grid.add_bus(Bus(name='first'))
    second: Bus = grid.add_bus(Bus(name='second'))
    third: Bus = grid.add_bus(Bus(name='third'))
    load: Load = grid.add_load(bus=first)
    internal: Line = grid.add_line(Line(bus_from=first, bus_to=second))
    boundary: Line = grid.add_line(Line(bus_from=second, bus_to=third))
    diagram: SchematicDiagram = SchematicDiagram(name='groups')
    for index, bus in enumerate((first, second, third)):
        diagram.update_graphic_location(api_object=bus, x=index * 300.0 + 20.0, y=100.0, w=180, h=40)
    diagram.update_graphic_location(api_object=internal)
    diagram.update_graphic_location(api_object=boundary)
    diagram.update_graphic_location(api_object=load, x=30, y=300, w=40, h=40)
    diagram.set_dock(load, {'auto_layout': False, 'nexus_route_kind': 'manual-polyline',
                            'nexus_route_points': [(30, 300), (60, 250), (90, 120)]})
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    first_graphic = widget.graphics_manager.query(first)
    internal_graphic = widget.graphics_manager.query(internal)
    boundary_graphic = widget.graphics_manager.query(boundary)
    assert isinstance(first_graphic, BusGraphicItem)
    assert isinstance(internal_graphic, LineGraphicItem)
    assert isinstance(boundary_graphic, LineGraphicItem)
    original_route = diagram.get_branch_route_points(boundary)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[first.idtag, second.idtag], x=250, y=100)
    diagram.add_group(group)
    widget.refresh_diagram_groups()
    assert not first_graphic.isVisible()
    assert not internal_graphic.isVisible()
    assert boundary_graphic.isVisible()
    assert boundary_graphic.group_from is group or boundary_graphic.group_to is group
    circle = widget._group_graphics[group.idtag]
    circle.setPos(300, 130)
    assert diagram.get_branch_route_points(boundary) == original_route
    widget.expand_diagram_group(group, remove=False)
    qt_app.processEvents()
    assert first_graphic.isVisible()
    assert internal_graphic.isVisible()
    assert diagram.query_point(load).x == 80
    assert diagram.query_point(load).y == 330
    assert diagram.get_dock(load)['nexus_route_points'] == [(80, 330), (110, 280), (140, 150)]
    assert diagram.query_point(first).x == 70
    assert diagram.query_point(first).y == 130
    assert boundary.bus_from is second and boundary.bus_to is third
    assert not group.collapsed
    widget.close()


def test_nested_group_move_save_and_ungroup(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Nested groups preserve inner circles, branch topology, and translated layouts."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(4)]
    lines: list[Line] = [grid.add_line(Line(bus_from=buses[index], bus_to=buses[index + 1])) for index in range(3)]
    diagram: SchematicDiagram = SchematicDiagram(name='nested')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    for line in lines:
        diagram.update_graphic_location(api_object=line)
    grid.add_diagram(diagram)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    widget.set_selected_buses(buses[:2])
    driver: _GroupNameDialogDriver = _GroupNameDialogDriver()
    QtCore.QTimer.singleShot(0, driver.accept)
    widget.group_selected_buses()
    child: DiagramGroup = diagram.groups[0]
    child_circle = widget._group_graphics[child.idtag]
    child_circle.setPos(child.x + 20, child.y + 10)
    child_circle.setSelected(True)
    widget.set_selected_buses([buses[2]])
    QtCore.QTimer.singleShot(0, driver.accept)
    widget.group_selected_buses()
    assert len(diagram.groups) == 2
    parent: DiagramGroup = diagram.groups[1]
    assert parent.child_group_ids == [child.idtag] and parent.bus_ids == [buses[2].idtag]
    assert not child_circle.isVisible()
    assert not widget.graphics_manager.query(lines[0]).isVisible()
    assert not widget.graphics_manager.query(lines[1]).isVisible()
    assert widget.graphics_manager.query(lines[2]).isVisible()
    parent_circle = widget._group_graphics[parent.idtag]
    parent_circle.setPos(parent.x + 50, parent.y + 25)
    copied: SchematicDiagram = widget.create_schematic_from_group(parent)
    assert len(copied.groups) == 1 and copied.groups[0].idtag == child.idtag
    assert copied.query_point(buses[2]).x == 750
    copied_widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=copied)
    copied_widget.show()
    qt_app.processEvents()
    copied_widget.ungroup_all_groups()
    assert [copied.query_point(bus).x for bus in buses[:3]] == [170, 470, 750]
    assert diagram.query_point(buses[0]).x == 100
    copied_widget.close()
    output: Path = tmp_path / 'nested.veragrid'
    assert not FileSave(circuit=grid, file_name=str(output)).save().has_errors()
    loaded: MultiCircuit = FileOpen(str(output)).open()
    restored: SchematicDiagram = loaded.diagrams[0]
    assert restored.groups[1].child_group_ids == [restored.groups[0].idtag]
    loaded_widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(loaded), diagram=restored)
    loaded_widget.show()
    qt_app.processEvents()
    restored_child: DiagramGroup = restored.groups[0]
    restored_parent: DiagramGroup = restored.groups[1]
    old_child_x: float = restored_child.x
    loaded_widget.expand_diagram_group(restored_parent, remove=True)
    qt_app.processEvents()
    assert restored_child in restored.groups and restored_child.collapsed
    assert loaded_widget._group_graphics[restored_child.idtag].isVisible()
    assert restored_child.x == old_child_x + 50
    assert restored.query_point(loaded.buses[2]).x == 750
    assert loaded_widget.graphics_manager.query(loaded.lines[1]).isVisible()
    loaded_widget.expand_diagram_group(restored_child, remove=True)
    qt_app.processEvents()
    assert not restored.groups
    assert [restored.query_point(bus).x for bus in loaded.buses] == [170, 470, 750, 1000]
    assert all(loaded_widget.graphics_manager.query(line).isVisible() for line in loaded.lines)
    loaded_widget.close()
    widget.close()


def test_ungroup_all_nested_groups_with_internal_converter(qt_app: QtWidgets.QApplication) -> None:
    """Nested displacements reach internal converter geometry and saved routes once."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}', is_dc=index < 2)) for index in range(5)]
    converter: VSC = VSC(bus_from=buses[0], bus_to=buses[2], bus_dc_n=buses[1])
    grid.add_vsc(converter)
    diagram: SchematicDiagram = SchematicDiagram(name='nested converter')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=index * 300, y=100, w=180, h=40)
    location: GraphicLocation = diagram.update_graphic_location(api_object=converter, x=300, y=300, w=80, h=80)
    location.layout_metadata['vsc_terminal_connections'] = {
        'ac': {'points': [(1, 2), (3, 4)], 'kind': 'manual-polyline', 'locked': True}}
    child: DiagramGroup = DiagramGroup(name='child', bus_ids=[bus.idtag for bus in buses[:3]], x=300, y=100)
    parent: DiagramGroup = DiagramGroup(name='parent', bus_ids=[buses[3].idtag], child_group_ids=[child.idtag], x=500, y=100)
    root: DiagramGroup = DiagramGroup(name='root', bus_ids=[buses[4].idtag], child_group_ids=[parent.idtag], x=700, y=100)
    assert diagram.add_group(child) and diagram.add_group(parent) and diagram.add_group(root)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    child.x += 10
    parent.x += 20
    widget._group_graphics[root.idtag].setPos(root.x + 30, root.y)
    widget.ungroup_all_groups()
    assert not diagram.groups
    assert [diagram.query_point(bus).x for bus in buses] == [60, 360, 660, 950, 1230]
    assert location.x == 360
    assert location.layout_metadata['vsc_terminal_connections']['ac']['points'] == [(61, 2), (63, 4)]
    widget.close()


def test_collapse_restores_manual_routes_and_attachments(qt_app: QtWidgets.QApplication) -> None:
    """Collapse and expansion without movement preserve saved manual routing."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(3)]
    internal: Line = grid.add_line(Line(bus_from=buses[0], bus_to=buses[1]))
    boundary: Line = grid.add_line(Line(bus_from=buses[1], bus_to=buses[2]))
    diagram: SchematicDiagram = SchematicDiagram(name='manual routes')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=index * 300 + 100, y=100, w=180, h=40)
    for line in (internal, boundary):
        diagram.update_graphic_location(api_object=line)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    for index, line in enumerate((internal, boundary)):
        points: list[tuple[float, float]] = [(100 + index * 300, 120), (250 + index * 300, 220),
                                            (400 + index * 300, 120)]
        diagram.set_branch_route_points(line, points, kind='manual-polyline', locked=True)
        graphic = widget.graphics_manager.query(line)
        graphic.load_route_points_from_diagram()
        graphic.redraw()
    original: list[dict] = [deepcopy(diagram.query_point(line).layout_metadata) for line in (internal, boundary)]
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[buses[0].idtag, buses[1].idtag], x=300, y=100)
    diagram.add_group(group)
    widget.refresh_diagram_groups()
    qt_app.processEvents()
    widget.expand_diagram_group(group, remove=True)
    qt_app.processEvents()
    for index, line in enumerate((internal, boundary)):
        assert diagram.query_point(line).layout_metadata == original[index]
    group = DiagramGroup(name='area', bus_ids=[buses[0].idtag, buses[1].idtag], x=300, y=100)
    diagram.add_group(group)
    widget.refresh_diagram_groups()
    widget._group_graphics[group.idtag].setPos(350, 125)
    widget.expand_diagram_group(group, remove=True)
    qt_app.processEvents()
    assert diagram.get_branch_route_points(internal) == [(150, 145), (300, 245), (450, 145)]
    assert diagram.get_branch_route_points(boundary) == [(400, 120), (550, 220), (700, 120)]
    assert diagram.get_branch_route_record(internal).locked
    assert diagram.get_branch_route_record(boundary).locked
    assert diagram.get_attachment(internal, 'from') == original[0]['attachments']['from']
    assert diagram.get_attachment(boundary, 'to') == original[1]['attachments']['to']
    widget.close()


def test_collapsed_groups_survive_project_save_and_load(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """A project reload restores circles and their actual boundary branches."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(4)]
    lines: list[Line] = [grid.add_line(Line(bus_from=buses[1], bus_to=buses[2])) for _ in range(2)]
    diagram: SchematicDiagram = SchematicDiagram(name='group persistence')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    for line in lines:
        diagram.update_graphic_location(api_object=line)
    diagram.set_branch_route_points(lines[0], [(450, 120), (600, 230), (750, 120)],
                                    kind='manual-polyline', locked=True)
    first: DiagramGroup = DiagramGroup(name='west', bus_ids=[buses[0].idtag, buses[1].idtag], x=250, y=100)
    second: DiagramGroup = DiagramGroup(name='east', bus_ids=[buses[2].idtag, buses[3].idtag], x=850, y=100)
    diagram.add_group(first)
    diagram.add_group(second)
    grid.add_diagram(diagram)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    widget._group_graphics[first.idtag].setPos(300, 140)
    saved_route = diagram.get_branch_route_points(lines[0])
    path: Path = tmp_path / 'groups.veragrid'
    assert not FileSave(circuit=grid, file_name=str(path)).save().has_errors()
    loaded: MultiCircuit = FileOpen(str(path)).open()
    loaded_diagram: SchematicDiagram = loaded.diagrams[0]
    assert loaded_diagram.groups[0].get_data_dict() == first.get_data_dict()
    loaded_widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(loaded), diagram=loaded_diagram)
    loaded_widget.show()
    qt_app.processEvents()
    assert len(loaded_widget._group_graphics) == 2
    for line in loaded.lines:
        graphic = loaded_widget.graphics_manager.query(line)
        assert isinstance(graphic, LineGraphicItem)
        assert graphic.isVisible()
        assert graphic.group_from is loaded_diagram.groups[0]
        assert graphic.group_to is loaded_diagram.groups[1]
    first_line_graphic = loaded_widget.graphics_manager.query(loaded.lines[0])
    second_line_graphic = loaded_widget.graphics_manager.query(loaded.lines[1])
    assert first_line_graphic.get_render_points() != second_line_graphic.get_render_points()
    assert loaded_diagram.get_branch_route_points(loaded.lines[0]) == saved_route
    assert loaded_diagram.get_branch_route_record(loaded.lines[0]).locked
    loaded_widget.expand_diagram_group(loaded_diagram.groups[0], remove=True)
    qt_app.processEvents()
    assert loaded_diagram.query_point(loaded.buses[0]).x == 150
    assert len(loaded_diagram.groups) == 1
    assert loaded.lines[0].bus_from is loaded.buses[1]
    assert loaded.lines[0].bus_to is loaded.buses[2]
    assert loaded_diagram.get_branch_route_points(loaded.lines[0]) == saved_route
    loaded_widget.close()
    widget.close()


def test_deleting_member_dissolves_moved_group(qt_app: QtWidgets.QApplication) -> None:
    """Deleting a member preserves the remaining bus at the moved group location."""
    grid: MultiCircuit = MultiCircuit()
    first: Bus = grid.add_bus(Bus(name='first'))
    second: Bus = grid.add_bus(Bus(name='second'))
    diagram: SchematicDiagram = SchematicDiagram(name='group deletion')
    diagram.update_graphic_location(api_object=first, x=100, y=100, w=180, h=40)
    diagram.update_graphic_location(api_object=second, x=400, y=100, w=180, h=40)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[first.idtag, second.idtag], x=300, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    widget._group_graphics[group.idtag].setPos(350, 120)
    graphic = widget.graphics_manager.query(first)
    assert isinstance(graphic, BusGraphicItem)
    widget.delete_element_utility_function(device=first, propagate=False, graphic_object=graphic)
    assert not diagram.groups
    assert diagram.query_point(second).x == 450
    assert diagram.query_point(second).y == 120
    assert widget.graphics_manager.query(second).isVisible()
    widget.close()


def test_deleting_nested_member_preserves_remaining_layout(qt_app: QtWidgets.QApplication) -> None:
    """Dissolving a nested group promotes its survivor without losing movement."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(3)]
    diagram: SchematicDiagram = SchematicDiagram(name='nested deletion')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    child: DiagramGroup = DiagramGroup(name='child', bus_ids=[bus.idtag for bus in buses[:2]], x=300, y=100)
    parent: DiagramGroup = DiagramGroup(name='parent', bus_ids=[buses[2].idtag], child_group_ids=[child.idtag], x=500, y=100)
    assert diagram.add_group(child) and diagram.add_group(parent)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    child.x += 20
    widget._group_graphics[parent.idtag].setPos(parent.x + 50, parent.y)
    graphic: BusGraphicItem = widget.graphics_manager.query(buses[0])
    widget.delete_element_utility_function(device=buses[0], propagate=False, graphic_object=graphic)
    assert diagram.groups == (parent,)
    assert buses[1].idtag in parent.bus_ids
    widget.ungroup_all_groups()
    assert diagram.query_point(buses[1]).x == 470
    assert diagram.query_point(buses[2]).x == 750
    widget.close()


def test_deleting_member_keeps_larger_group_collapsed(qt_app: QtWidgets.QApplication) -> None:
    """Removing one member from a larger group preserves its remaining view."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(4)]
    boundary: Line = grid.add_line(Line(bus_from=buses[1], bus_to=buses[3]))
    diagram: SchematicDiagram = SchematicDiagram(name='group deletion')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    diagram.update_graphic_location(api_object=boundary)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[bus.idtag for bus in buses[:3]], x=300, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    widget._group_graphics[group.idtag].setPos(350, 120)
    first_graphic = widget.graphics_manager.query(buses[0])
    assert isinstance(first_graphic, BusGraphicItem)
    assert widget.remove_element(device=buses[0], graphic_object=first_graphic, delete_from_db=False)
    assert group in diagram.groups and group.collapsed
    assert group.bus_ids == [buses[1].idtag, buses[2].idtag]
    assert diagram.query_point(buses[1]).x == 450
    assert not widget.graphics_manager.query(buses[1]).isVisible()
    branch_graphic = widget.graphics_manager.query(boundary)
    assert isinstance(branch_graphic, LineGraphicItem)
    assert branch_graphic.isVisible() and branch_graphic.group_from is group
    assert '2 buses' in widget._group_graphics[group.idtag].label.toPlainText()
    widget.expand_diagram_group(group, remove=True)
    assert diagram.query_point(buses[1]).x == 450
    widget.close()


def test_group_with_three_winding_transformer(qt_app: QtWidgets.QApplication) -> None:
    """A transformer is hidden only when all of its terminal buses are grouped."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(3)]
    transformer: Transformer3W = Transformer3W(bus1=buses[0], bus2=buses[1], bus3=buses[2])
    grid.add_transformer3w(transformer)
    diagram: SchematicDiagram = SchematicDiagram(name='three winding group')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=index * 300, y=100, w=180, h=40)
    diagram.update_graphic_location(api_object=transformer, x=300, y=300, w=80, h=80)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[buses[0].idtag, buses[1].idtag], x=200, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    graphic = widget.graphics_manager.query(transformer)
    assert isinstance(graphic, Transformer3WGraphicItem)
    assert graphic.isVisible()
    assert all(connection.isVisible() for connection in graphic.connection_lines)
    group.bus_ids.append(buses[2].idtag)
    widget.refresh_diagram_groups()
    assert not graphic.isVisible()
    assert all(not connection.isVisible() for connection in graphic.connection_lines)
    widget._group_graphics[group.idtag].setPos(250, 125)
    copied: SchematicDiagram = widget.create_schematic_from_group(group)
    assert copied.query_point(transformer).x == 350
    assert all(copied.query_point(winding) is not None
               for winding in (transformer.winding1, transformer.winding2, transformer.winding3))
    widget.expand_diagram_group(group, remove=False)
    qt_app.processEvents()
    assert graphic.isVisible()
    assert all(connection.isVisible() for connection in graphic.connection_lines)
    assert diagram.query_point(transformer).x == 350
    assert diagram.query_point(transformer).y == 325
    assert transformer.bus1 is buses[0] and transformer.bus3 is buses[2]
    widget.close()


def test_geometry_change_expands_moved_group(qt_app: QtWidgets.QApplication) -> None:
    """A geometry operation applies after the group's displacement is materialized."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(2)]
    diagram: SchematicDiagram = SchematicDiagram(name='group layout')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[bus.idtag for bus in buses], x=200, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    widget._group_graphics[group.idtag].setPos(250, 120)
    widget.apply_expansion_factor(2.0)
    assert not group.collapsed
    assert diagram.query_point(buses[0]).x == 300
    assert diagram.query_point(buses[0]).y == 240
    widget.close()


def test_group_with_three_terminal_converter(qt_app: QtWidgets.QApplication) -> None:
    """Internal converter symbols and their saved routes follow the group."""
    grid: MultiCircuit = MultiCircuit()
    dc_positive: Bus = grid.add_bus(Bus(name='DC+', is_dc=True))
    dc_negative: Bus = grid.add_bus(Bus(name='DC-', is_dc=True))
    ac: Bus = grid.add_bus(Bus(name='AC'))
    converter: VSC = VSC(bus_from=dc_positive, bus_to=ac, bus_dc_n=dc_negative)
    grid.add_vsc(converter)
    diagram: SchematicDiagram = SchematicDiagram(name='converter group')
    for index, bus in enumerate((dc_positive, dc_negative, ac)):
        diagram.update_graphic_location(api_object=bus, x=index * 300, y=100, w=180, h=40)
    location = diagram.update_graphic_location(api_object=converter, x=300, y=300, w=80, h=80)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[dc_positive.idtag, dc_negative.idtag, ac.idtag],
                                       x=200, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    graphic = widget.graphics_manager.query(converter)
    assert isinstance(graphic, VscGraphicItem3Term)
    assert not graphic.isVisible()
    assert all(not connection.isVisible() for connection in graphic.get_associated_widgets())
    metadata = location.layout_metadata.setdefault('vsc_terminal_connections', dict())
    metadata['ac'] = {'points': [(1, 2), (3, 4)], 'kind': 'manual-polyline', 'locked': True}
    widget._group_graphics[group.idtag].setPos(250, 125)
    copied: SchematicDiagram = widget.create_schematic_from_group(group)
    assert copied.query_point(converter).layout_metadata['vsc_terminal_connections']['ac']['points'] == [(51, 27), (53, 29)]
    assert metadata['ac']['points'] == [(1, 2), (3, 4)]
    widget.expand_diagram_group(group, remove=False)
    qt_app.processEvents()
    assert graphic.isVisible()
    assert all(connection.isVisible() for connection in graphic.get_associated_widgets())
    assert location.x == 350 and location.y == 325
    assert metadata['ac']['points'] == [(51, 27), (53, 29)]
    assert converter.bus_dc_n is dc_negative
    widget.close()


def test_adding_converter_to_collapsed_group(qt_app: QtWidgets.QApplication) -> None:
    """A newly drawn converter is incorporated into an existing group."""
    grid: MultiCircuit = MultiCircuit()
    positive: Bus = grid.add_bus(Bus(name='DC+', is_dc=True))
    negative: Bus = grid.add_bus(Bus(name='DC-', is_dc=True))
    ac: Bus = grid.add_bus(Bus(name='AC'))
    diagram: SchematicDiagram = SchematicDiagram(name='new converter')
    for index, bus in enumerate((positive, negative, ac)):
        diagram.update_graphic_location(api_object=bus, x=index * 300, y=100, w=180, h=40)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[positive.idtag, negative.idtag, ac.idtag],
                                       x=200, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    converter: VSC = VSC(bus_from=positive, bus_to=ac, bus_dc_n=negative)
    grid.add_vsc(converter)
    graphic = widget.add_api_vsc(converter, x=300, y=300)
    assert isinstance(graphic, VscGraphicItem3Term)
    assert not graphic.isVisible()
    assert all(not connection.isVisible() for connection in graphic.get_associated_widgets())
    widget.expand_diagram_group(group, remove=True)
    assert graphic.isVisible()
    widget.close()


def test_adding_injection_to_collapsed_group(qt_app: QtWidgets.QApplication) -> None:
    """A new injection's separate nexus stays hidden until its bus is expanded."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(2)]
    diagram: SchematicDiagram = SchematicDiagram(name='new injection')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=index * 300 + 100, y=100, w=180, h=40)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[bus.idtag for bus in buses], x=300, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    bus_graphic = widget.graphics_manager.query(buses[0])
    assert isinstance(bus_graphic, BusGraphicItem)
    load_graphic = bus_graphic.add_load()
    assert not load_graphic.isVisible()
    assert not load_graphic.nexus.isVisible()
    widget.expand_diagram_group(group, remove=True)
    assert load_graphic.isVisible()
    assert load_graphic.nexus.isVisible()
    widget.close()


def test_branch_route_menu_icons_and_actions(qt_app: QtWidgets.QApplication) -> None:
    """The branch route submenu loads its icons and still changes routing style."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(2)]
    line: Line = grid.add_line(Line(bus_from=buses[0], bus_to=buses[1]))
    diagram: SchematicDiagram = SchematicDiagram(name='route menu')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=100 + index * 300, y=100, w=180, h=40)
    diagram.update_graphic_location(api_object=line)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    graphic = widget.graphics_manager.query(line)
    assert isinstance(graphic, LineGraphicItem)
    menu: QtWidgets.QMenu = QtWidgets.QMenu()
    graphic.add_auto_route_style_menu(menu)
    menu_action: QtGui.QAction = menu.actions()[0]
    submenu: QtWidgets.QMenu | None = menu_action.menu()
    assert submenu is not None and not submenu.icon().isNull()
    actions = submenu.actions()
    assert [action.text() for action in actions] == ['Reticular', 'Straight']
    assert all(not action.icon().isNull() for action in actions)
    actions[0].trigger()
    assert diagram.get_branch_auto_route_style(line) == SchematicAutoRouteStyle.RETICULAR
    actions[1].trigger()
    assert diagram.get_branch_auto_route_style(line) == SchematicAutoRouteStyle.STRAIGHT
    widget.close()


def test_group_with_multiwinding_transformer(qt_app: QtWidgets.QApplication) -> None:
    """A multiwinding symbol is restored at its translated position."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(4)]
    transformer: TransformerNW = TransformerNW(buses=buses)
    grid.add_transformer_nw(transformer)
    diagram: SchematicDiagram = SchematicDiagram(name='multiwinding group')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=index * 300, y=100, w=180, h=40)
    diagram.update_graphic_location(api_object=transformer, x=300, y=300, w=80, h=80)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[bus.idtag for bus in buses], x=200, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.show()
    qt_app.processEvents()
    graphic = widget.graphics_manager.query(transformer)
    assert isinstance(graphic, TransformerNWGraphicItem)
    assert not graphic.isVisible()
    assert all(not connection.isVisible() for connection in graphic.connection_lines)
    widget._group_graphics[group.idtag].setPos(250, 125)
    widget.expand_diagram_group(group, remove=False)
    qt_app.processEvents()
    assert graphic.isVisible()
    assert all(connection.isVisible() for connection in graphic.connection_lines)
    assert diagram.query_point(transformer).x == 350
    assert diagram.query_point(transformer).y == 325
    widget.close()


def test_group_centering_export_and_new_branch(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Navigation and newly drawn branches use the visible group position."""
    grid: MultiCircuit = MultiCircuit()
    buses: list[Bus] = [grid.add_bus(Bus(name=f'bus {index}')) for index in range(3)]
    load: Load = grid.add_load(bus=buses[0])
    diagram: SchematicDiagram = SchematicDiagram(name='group view')
    for index, bus in enumerate(buses):
        diagram.update_graphic_location(api_object=bus, x=-10000 + index * 100 if index < 2 else 200,
                                        y=100, w=80, h=40)
    diagram.update_graphic_location(api_object=load, x=-10000, y=300)
    group: DiagramGroup = DiagramGroup(name='area', bus_ids=[buses[0].idtag, buses[1].idtag], x=5000, y=100)
    diagram.add_group(group)
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(grid), diagram=diagram)
    widget.resize(800, 600)
    widget.show()
    qt_app.processEvents()
    widget.center_nodes(elements=[buses[0]])
    assert widget.diagram_scene.sceneRect().contains(QtCore.QPointF(5000, 100))
    assert not widget.diagram_scene.sceneRect().contains(QtCore.QPointF(0, 100))
    widget.graphical_search('bus 0')
    center = widget.editor_graphics_view.mapToScene(widget.editor_graphics_view.viewport().rect().center())
    assert abs(center.x() - 5000) < 100
    widget.graphical_search('area')
    center = widget.editor_graphics_view.mapToScene(widget.editor_graphics_view.viewport().rect().center())
    assert abs(center.x() - 5000) < 100
    widget.graphical_search('load@bus 0')
    center = widget.editor_graphics_view.mapToScene(widget.editor_graphics_view.viewport().rect().center())
    assert abs(center.x() - 5000) < 100
    widget.center_nodes()
    assert widget.diagram_scene.sceneRect().left() > -1000
    output: Path = tmp_path / 'group.svg'
    widget.take_picture(str(output))
    assert output.exists() and output.stat().st_size > 0
    svg = ET.parse(output).getroot()
    assert any(element.text == 'area' for element in svg.iter('{http://www.w3.org/2000/svg}text'))
    assert any(element.get('r') == '60' for element in svg.iter('{http://www.w3.org/2000/svg}circle'))
    line: Line = grid.add_line(Line(bus_from=buses[0], bus_to=buses[2]))
    graphic = widget.add_api_line(line)
    assert isinstance(graphic, LineGraphicItem)
    assert graphic.group_from is group
    assert graphic.isVisible()
    assert graphic.get_render_points()[0][0] > 4000
    widget.close()


class _ScenePositionEvent:
    """
    Minimal event wrapper for the schematic branch release handler.
    """

    __slots__ = ("_scene_pos",)

    def __init__(self, scene_pos: QtCore.QPointF) -> None:
        """
        Store the release scene position.

        :param scene_pos: Release point in scene coordinates.
        :return: None.
        """
        self._scene_pos: QtCore.QPointF = scene_pos

    def scenePos(self) -> QtCore.QPointF:
        """
        Return the stored scene position.

        :return: Release point in scene coordinates.
        """
        return self._scene_pos


def get_grid_file(name: str) -> Path:
    """
    Return a test grid path.

    :param name: Test grid file name.
    :return: Absolute test grid path.
    """
    return Path(__file__).resolve().parents[1] / "data" / "grids" / name


def load_grid(name: str) -> MultiCircuit:
    """
    Load one test grid.

    :param name: Test grid file name.
    :return: Loaded grid.
    """
    return FileOpen(str(get_grid_file(name=name))).open()


def find_bus_by_name_prefix(grid: MultiCircuit, name_prefix: str) -> Bus:
    """
    Find a bus by name prefix.

    :param grid: Circuit to search.
    :param name_prefix: Prefix to match.
    :return: Matching bus.
    """
    selected_bus: Bus | None = None
    bus: Bus

    for bus in grid.buses:
        if bus.name.startswith(name_prefix):
            selected_bus = bus
        else:
            pass

    assert selected_bus is not None
    return selected_bus


def find_fluid_node_by_name(grid: MultiCircuit, name: str) -> FluidNode:
    """
    Find one fluid node by exact name.

    :param grid: Circuit to search.
    :param name: Fluid node name.
    :return: Matching fluid node.
    """
    selected_node: FluidNode | None = None
    node: FluidNode

    for node in grid.fluid_nodes:
        if node.name == name:
            selected_node = node
        else:
            pass

    assert selected_node is not None
    return selected_node


def get_fluid_node_electrical_lines(grid: MultiCircuit) -> list[Line]:
    """
    Collect electrical lines connected to a fluid node's associated bus.

    :param grid: Circuit to inspect.
    :return: Matching electrical lines.
    """
    fluid_buses: set[Bus] = set()
    fluid_lines: list[Line] = list()
    node: FluidNode
    line: Line

    for node in grid.fluid_nodes:
        if node.bus is not None:
            fluid_buses.add(node.bus)
        else:
            pass

    for line in grid.lines:
        if line.bus_from in fluid_buses or line.bus_to in fluid_buses:
            fluid_lines.append(line)
        else:
            pass

    return fluid_lines


def test_schematic_fluid_node_bus_line_survives_non_terminal_scene_item(
        qt_app: QtWidgets.QApplication) -> None:
    """
    Creating a schematic line from ``CJN230 FN`` to ``CJN230`` must survive non-terminal scene hits.

    :param qt_app: Shared Qt application fixture.
    :return: None.
    """
    app: QtWidgets.QApplication = qt_app
    grid: MultiCircuit = load_grid(name="cnd_enee_15_bus_hydro.veragrid")
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(circuit=grid),
                                              diagram=grid.diagrams[0],
                                              default_bus_voltage=10.0)
    fluid_node: FluidNode = find_fluid_node_by_name(grid=grid, name="CJN230 FN")
    target_bus: Bus = find_bus_by_name_prefix(grid=grid, name_prefix="CJN230")
    fluid_node_graphic: ALL_GRAPHICS | None = widget.graphics_manager.query(elm=fluid_node)
    target_bus_graphic: ALL_GRAPHICS | None = widget.graphics_manager.query(elm=target_bus)

    assert isinstance(fluid_node_graphic, FluidNodeGraphicItem)
    assert isinstance(target_bus_graphic, BusGraphicItem)
    assert fluid_node.bus is not None

    before_lines: int = len(grid.lines)
    release_pos: QtCore.QPointF = target_bus_graphic.get_terminal().sceneBoundingRect().center()
    overlay_rect: QtWidgets.QGraphicsRectItem = QtWidgets.QGraphicsRectItem(-5.0, -5.0, 10.0, 10.0)
    overlay_rect.setPos(release_pos)
    overlay_rect.setZValue(1000000.0)
    widget.add_to_scene(graphic_object=overlay_rect)

    widget.start_connection(port=fluid_node_graphic.get_terminal())
    widget.create_branch_on_mouse_release_event(_ScenePositionEvent(scene_pos=release_pos))
    app.processEvents()

    created_line: Line = grid.lines[-1]
    assert len(grid.lines) == before_lines + 1
    assert created_line.bus_from is fluid_node.bus
    assert created_line.bus_to is target_bus


def test_schematic_draws_existing_fluid_node_to_bus_lines(qt_app: QtWidgets.QApplication) -> None:
    """
    Existing electrical lines from fluid-node buses must draw against the fluid node graphics.

    :param qt_app: Shared Qt application fixture.
    :return: None.
    """
    app: QtWidgets.QApplication = qt_app
    grid: MultiCircuit = load_grid(name="cnd_enee_15_bus_hydro_b.veragrid")
    widget: SchematicWidget = SchematicWidget(gui=_DiagramGuiStub(circuit=grid),
                                              diagram=grid.diagrams[0],
                                              default_bus_voltage=10.0)
    fluid_lines: list[Line] = get_fluid_node_electrical_lines(grid=grid)
    line: Line

    app.processEvents()

    assert len(fluid_lines) == 2
    for line in fluid_lines:
        line_graphic: ALL_GRAPHICS | None = widget.graphics_manager.query(elm=line)
        assert isinstance(line_graphic, LineGraphicItem)
