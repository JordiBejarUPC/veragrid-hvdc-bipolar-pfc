# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""End-to-end workflows: sliding route segments by mouse and rolling back block drags."""
from __future__ import annotations

from PySide6 import QtWidgets
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest

import VeraGrid.Gui.DynamicModelEditor.Editor.dynamic_editor_graphics as graph
from VeraGrid.Gui.DynamicModelEditor.Editor.Routing.routing_graph import RoutingGraph
from VeraGrid.Gui.DynamicModelEditor.Editor.dynamic_block_editor import DynamicBlockEditorGUI
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.enumerations import BlockType, DynamicSimulationMode, DynEditorGraphicsModes


def _build_editor(qt_app: QtWidgets.QApplication) -> DynamicBlockEditorGUI:
    """
    Open an empty dynamic editor big enough for the mouse workflows.

    :param qt_app: Qt application that processes the events.
    :return: Visible editor.
    """
    circuit: MultiCircuit = MultiCircuit()
    root_block: Block = Block(name="segment_root")
    editor: DynamicBlockEditorGUI = DynamicBlockEditorGUI(
        var_factory=circuit.var_factory,
        root_block=root_block,
        current_block=root_block,
        api_object=Generator(name="Segment owner"),
        circuit=circuit,
        mode=DynamicSimulationMode.RMS,
        current_theme=DynEditorGraphicsModes.LIGHT,
        templates_list=list(),
        is_root_editor=False,
        modal=False,
        workspace_embedded=False,
        block2blocktype=dict(),
    )
    editor.resize(1600, 1000)
    editor.show()
    qt_app.processEvents()
    return editor


def _close_editor(editor: DynamicBlockEditorGUI, qt_app: QtWidgets.QApplication) -> None:
    """
    Close one editor opened by these tests.

    :param editor: Editor to close.
    :param qt_app: Qt application that processes the events.
    :return: None.
    """
    editor.prepare_to_delete()
    editor.close()
    editor.deleteLater()
    qt_app.processEvents()


def _press_and_move(editor: DynamicBlockEditorGUI, qt_app: QtWidgets.QApplication,
                    start_scene: QPointF, delta_x: float, delta_y: float) -> QPoint:
    """
    Press at one scene point and move in several steps without releasing.

    :param editor: Editor whose view receives the mouse events.
    :param qt_app: Qt application that processes the events.
    :param start_scene: Scene point where the button is pressed.
    :param delta_x: Horizontal scene displacement.
    :param delta_y: Vertical scene displacement.
    :return: Viewport point where the pointer ends.
    """
    viewport: QtWidgets.QWidget = editor.view.viewport()
    start: QPoint = editor.view.mapFromScene(start_scene)
    QTest.mouseMove(viewport, start)
    qt_app.processEvents()
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    qt_app.processEvents()
    step_count: int = 6
    end: QPoint = start
    step_index: int
    for step_index in range(1, step_count + 1):
        end = editor.view.mapFromScene(QPointF(start_scene.x() + delta_x * step_index / step_count,
                                               start_scene.y() + delta_y * step_index / step_count))
        QTest.mouseMove(viewport, end)
        qt_app.processEvents()
    return end


def _release(editor: DynamicBlockEditorGUI, qt_app: QtWidgets.QApplication, end: QPoint) -> None:
    """
    Release the left button at one viewport point.

    :param editor: Editor whose view receives the mouse event.
    :param qt_app: Qt application that processes the events.
    :param end: Viewport point of the release.
    :return: None.
    """
    QTest.mouseRelease(editor.view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
    qt_app.processEvents()


def _get_route_points(routing_graph: RoutingGraph) -> list[tuple[float, float]]:
    """
    Return the ordered node coordinates of one route.

    :param routing_graph: Route to inspect.
    :return: Ordered (x, y) coordinates from source to destination.
    """
    route_points: list[tuple[float, float]] = list()
    for route_node in routing_graph.get_ordered_nodes():
        route_points.append((route_node.get_position().get_x(), route_node.get_position().get_y()))
    return route_points


def _get_segment_middle(routing_graph: RoutingGraph, segment_index: int) -> QPointF:
    """
    Return the middle point of one route segment.

    :param routing_graph: Route to inspect.
    :param segment_index: Index of the segment in route order.
    :return: Scene point halfway along the segment.
    """
    route_points: list[tuple[float, float]] = _get_route_points(routing_graph)
    return QPointF((route_points[segment_index][0] + route_points[segment_index + 1][0]) / 2.0,
                   (route_points[segment_index][1] + route_points[segment_index + 1][1]) / 2.0)


def _drag_vertical_segment(editor: DynamicBlockEditorGUI, qt_app: QtWidgets.QApplication,
                           connection_item: graph.ConnectionItem, delta_x: float) -> None:
    """
    Slide the central vertical segment of a two-bend route sideways with the mouse.

    :param editor: Editor whose view receives the mouse events.
    :param qt_app: Qt application that processes the events.
    :param connection_item: Connection whose segment is dragged.
    :param delta_x: Horizontal scene displacement.
    :return: None.
    """
    routing_graph: RoutingGraph | None = editor._qt_routing_session.get_graph(connection_item.con_uid)
    assert routing_graph is not None
    end: QPoint = _press_and_move(editor=editor, qt_app=qt_app,
                                  start_scene=_get_segment_middle(routing_graph, 3),
                                  delta_x=delta_x, delta_y=0.0)
    _release(editor=editor, qt_app=qt_app, end=end)


def test_short_vertical_segment_is_draggable_and_port_legs_are_not_offered(
        dynamic_editor_qt_application: QtWidgets.QApplication,
) -> None:
    """
    A vertical segment only a grid step long still slides with the mouse.

    The pointer is closer to the short vertical segment than to its horizontal
    neighbours, so the press selects it. The horizontal legs continue the port
    stubs and cannot slide, so pressing on them selects nothing.

    :param dynamic_editor_qt_application: Session Qt application of the Dynamic Editor tests.
    :return: None.
    """
    qt_app: QtWidgets.QApplication = dynamic_editor_qt_application
    editor: DynamicBlockEditorGUI = _build_editor(qt_app=qt_app)
    try:
        editor.ui.action_grid.trigger()
        source_item: graph.GenericBlockItem | None = editor.create_generic_block_item(
            block_type=BlockType.GENERIC, x_pos=100.0, y_pos=120.0)
        target_item: graph.GenericBlockItem | None = editor.create_generic_block_item(
            block_type=BlockType.GENERIC, x_pos=500.0, y_pos=130.0)
        assert source_item is not None and target_item is not None
        editor.view.centerOn(QPointF(450.0, 250.0))
        qt_app.processEvents()
        editor.scene.connect_ports(source_item.outputs[0], target_item.inputs[0])
        qt_app.processEvents()
        connection_item: graph.ConnectionItem = source_item.outputs[0].connections[0]
        routing_graph: RoutingGraph | None = editor._qt_routing_session.get_graph(connection_item.con_uid)
        assert routing_graph is not None

        # The ports are one grid step apart, so the central segment is that short.
        route_points: list[tuple[float, float]] = _get_route_points(routing_graph)
        assert route_points[3][0] == route_points[4][0]
        assert abs(route_points[4][1] - route_points[3][1]) == graph.EditorGraphicsCommonFeatures.GRID_SPACING

        # The legs leaving the ports are not offered for dragging.
        assert connection_item._segment_hit_test(_get_segment_middle(routing_graph, 2))[0] == -1
        assert connection_item._segment_hit_test(_get_segment_middle(routing_graph, 4))[0] == -1

        initial_x: float = route_points[3][0]
        _drag_vertical_segment(editor=editor, qt_app=qt_app, connection_item=connection_item, delta_x=40.0)
        moved_points: list[tuple[float, float]] = _get_route_points(routing_graph)
        assert moved_points[3][0] == initial_x + 40.0
        assert moved_points[4][0] == initial_x + 40.0
    finally:
        _close_editor(editor=editor, qt_app=qt_app)


def test_fan_out_wires_slide_along_each_other(
        dynamic_editor_qt_application: QtWidgets.QApplication,
) -> None:
    """
    Wires from one output carry the same signal and do not block each other.

    Both wires share the stub of the output and may run along each other, so
    the central segment of each one slides freely.

    :param dynamic_editor_qt_application: Session Qt application of the Dynamic Editor tests.
    :return: None.
    """
    qt_app: QtWidgets.QApplication = dynamic_editor_qt_application
    editor: DynamicBlockEditorGUI = _build_editor(qt_app=qt_app)
    try:
        source_item: graph.GenericBlockItem | None = editor.create_generic_block_item(
            block_type=BlockType.GENERIC, x_pos=100.0, y_pos=200.0)
        upper_item: graph.GenericBlockItem | None = editor.create_generic_block_item(
            block_type=BlockType.GENERIC, x_pos=500.0, y_pos=100.0)
        lower_item: graph.GenericBlockItem | None = editor.create_generic_block_item(
            block_type=BlockType.GENERIC, x_pos=500.0, y_pos=400.0)
        assert source_item is not None and upper_item is not None and lower_item is not None
        editor.view.centerOn(QPointF(400.0, 300.0))
        qt_app.processEvents()
        editor.scene.connect_ports(source_item.outputs[0], upper_item.inputs[0])
        editor.scene.connect_ports(source_item.outputs[0], lower_item.inputs[0])
        qt_app.processEvents()

        connection_item: graph.ConnectionItem
        for connection_item in list(source_item.outputs[0].connections):
            routing_graph: RoutingGraph | None = editor._qt_routing_session.get_graph(connection_item.con_uid)
            assert routing_graph is not None
            initial_x: float = _get_route_points(routing_graph)[3][0]
            _drag_vertical_segment(editor=editor, qt_app=qt_app, connection_item=connection_item, delta_x=30.0)
            assert _get_route_points(routing_graph)[3][0] == initial_x + 30.0
    finally:
        _close_editor(editor=editor, qt_app=qt_app)


def test_rolled_back_block_drag_keeps_wires_on_the_ports(
        dynamic_editor_qt_application: QtWidgets.QApplication,
) -> None:
    """
    When a block drag is rolled back, the block and its wires return together.

    Returning the block to its origin moves its ports, which refreshes their
    wires; that refresh must not leave the wires at the abandoned position.

    :param dynamic_editor_qt_application: Session Qt application of the Dynamic Editor tests.
    :return: None.
    """
    qt_app: QtWidgets.QApplication = dynamic_editor_qt_application
    editor: DynamicBlockEditorGUI = _build_editor(qt_app=qt_app)
    try:
        source_item: graph.GenericBlockItem | None = editor.create_generic_block_item(
            block_type=BlockType.GENERIC, x_pos=100.0, y_pos=200.0)
        upper_item: graph.GenericBlockItem | None = editor.create_generic_block_item(
            block_type=BlockType.GENERIC, x_pos=500.0, y_pos=100.0)
        lower_item: graph.GenericBlockItem | None = editor.create_generic_block_item(
            block_type=BlockType.GENERIC, x_pos=500.0, y_pos=400.0)
        assert source_item is not None and upper_item is not None and lower_item is not None
        editor.view.centerOn(QPointF(400.0, 300.0))
        qt_app.processEvents()
        editor.scene.connect_ports(source_item.outputs[0], upper_item.inputs[0])
        editor.scene.connect_ports(source_item.outputs[0], lower_item.inputs[0])
        qt_app.processEvents()
        start_position: QPointF = QPointF(source_item.pos())

        # Drag the source block, then roll the drag back before the release,
        # as the editor does when a wire cannot be routed at the drop.
        end: QPoint = _press_and_move(editor=editor, qt_app=qt_app,
                                      start_scene=source_item.sceneBoundingRect().center(),
                                      delta_x=-60.0, delta_y=-150.0)
        assert source_item.pos() != start_position
        assert not editor.finish_block_routing_drag(item=source_item, commit_requested=False)
        _release(editor=editor, qt_app=qt_app, end=end)

        assert source_item.pos() == start_position
        output_position: QPointF = source_item.outputs[0].scenePos()
        connection_item: graph.ConnectionItem
        for connection_item in source_item.outputs[0].connections:
            routing_graph: RoutingGraph | None = editor._qt_routing_session.get_graph(connection_item.con_uid)
            assert routing_graph is not None
            assert _get_route_points(routing_graph)[0] == (output_position.x(), output_position.y())
            assert connection_item.path().elementAt(0).x == output_position.x()
            assert connection_item.path().elementAt(0).y == output_position.y()
    finally:
        _close_editor(editor=editor, qt_app=qt_app)
