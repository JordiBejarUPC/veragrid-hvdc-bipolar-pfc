# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""End-to-end workflow: the first automatic layout of imported nested models.

A user imports a PowerFactory DFIG and opens each nested controller in the
dynamic editor for the first time. The editor must draw it like a block
diagram: inputs in the first column and outputs in the last, every block
once, no block on top of another, few crossings and a good share of the wires
straight. The interface columns may leave port order to save crossings, so
every port shell must still show the number of the port its variable is.
"""
from __future__ import annotations

from pathlib import Path

from PySide6 import QtWidgets
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPainterPath

import VeraGrid.Gui.DynamicModelEditor.Editor.dynamic_editor_graphics as graph
from VeraGrid.Gui.DynamicModelEditor.Editor.dynamic_block_editor import DynamicBlockEditorGUI
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode, DynEditorGraphicsModes

# Share of straight wires over every nested diagram of the DFIG. The layout
# reaches about 36 %; the previous one drew almost none.
_MIN_STRAIGHT_SHARE: float = 0.30

# Wire crossings over every nested diagram of the DFIG. The layout draws 67
# of them; keeping the interface columns in port order drew about 100.
_MAX_TOTAL_CROSSINGS: int = 80


class _DiagramQuality:
    """Straight wires, wires and crossings counted on one drawn diagram."""

    __slots__ = ("_straight", "_wires", "_crossings")

    def __init__(self, straight: int, wires: int, crossings: int) -> None:
        """Store the counts.

        :param straight: Wires whose two ends are at the same height.
        :param wires: Drawn wires.
        :param crossings: Proper crossings between segments of different wires.
        :return: None.
        """
        self._straight: int = straight
        self._wires: int = wires
        self._crossings: int = crossings

    @property
    def straight(self) -> int:
        """Wires whose two ends are at the same height.

        :return: Count.
        """
        return self._straight

    @property
    def wires(self) -> int:
        """Drawn wires.

        :return: Count.
        """
        return self._wires

    @property
    def crossings(self) -> int:
        """Proper crossings between segments of different wires.

        :return: Count.
        """
        return self._crossings


class _NestedDiagram:
    """One nested model and the editor that drew it for the first time."""

    __slots__ = ("_block", "_body_uids", "_editor")

    def __init__(self, block: Block, body_uids: list[int], editor: DynamicBlockEditorGUI) -> None:
        """Store the opened diagram.

        :param block: Nested block being edited.
        :param body_uids: Children of the block before the editor added its interface.
        :param editor: Editor showing the block.
        :return: None.
        """
        self._block: Block = block
        self._body_uids: list[int] = body_uids
        self._editor: DynamicBlockEditorGUI = editor

    @property
    def block(self) -> Block:
        """Nested block being edited.

        :return: Block.
        """
        return self._block

    @property
    def body_uids(self) -> list[int]:
        """Children of the block before the editor added its interface.

        :return: Block uids.
        """
        return self._body_uids

    @property
    def editor(self) -> DynamicBlockEditorGUI:
        """Editor showing the block.

        :return: Editor.
        """
        return self._editor


def _load_dfig() -> MultiCircuit:
    """Import the DFIG PowerFactory export with its dynamic models.

    :return: Imported grid.
    """
    path: Path = Path(__file__).resolve().parents[1] / "data" / "grids" / "DGS" / "DFIG_RMS_v5_Export.dgs"
    return dgs_to_circuit(str(path), use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=Logger())


def _scene_rect(editor: DynamicBlockEditorGUI, uid: int) -> QRectF:
    """Return the scene box a block occupies, children included.

    :param editor: Editor drawing the block.
    :param uid: Block uid.
    :return: Occupied scene rectangle.
    """
    item: QtWidgets.QGraphicsItem | None = editor.scene.get_block_item(uid)
    assert item is not None, f"block {uid} has no item in the scene"
    return item.sceneBoundingRect()


def _connection_items(editor: DynamicBlockEditorGUI) -> list[graph.ConnectionItem]:
    """Return the wires drawn in the editor.

    :param editor: Editor to inspect.
    :return: Connection items.
    """
    connections: list[graph.ConnectionItem] = list()
    scene_item: QtWidgets.QGraphicsItem
    for scene_item in editor.scene.items():
        if isinstance(scene_item, graph.ConnectionItem):
            connections.append(scene_item)
        else:
            pass
    return connections


def _scene_segments(connection: graph.ConnectionItem) -> list[tuple[QPointF, QPointF]]:
    """Return the drawn segments of one wire in scene coordinates.

    :param connection: Wire to inspect.
    :return: Segments with distinct ends.
    """
    path: QPainterPath = connection.mapToScene(connection.path())
    segments: list[tuple[QPointF, QPointF]] = list()
    index: int
    for index in range(path.elementCount() - 1):
        start: QPointF = QPointF(path.elementAt(index).x, path.elementAt(index).y)
        end: QPointF = QPointF(path.elementAt(index + 1).x, path.elementAt(index + 1).y)
        if start != end:
            segments.append((start, end))
        else:
            pass
    return segments


def _orientation(first: QPointF, second: QPointF, third: QPointF) -> float:
    """Return the signed area of a triangle: its sign tells the turn direction.

    :param first: First vertex.
    :param second: Second vertex.
    :param third: Third vertex.
    :return: Twice the signed area.
    """
    return (third.y() - first.y()) * (second.x() - first.x()) - (second.y() - first.y()) * (third.x() - first.x())


def _segments_cross(first: tuple[QPointF, QPointF], second: tuple[QPointF, QPointF]) -> bool:
    """Return whether two segments cross at one interior point.

    Touching ends and collinear overlaps are not crossings.

    :param first: First segment.
    :param second: Second segment.
    :return: Whether they properly cross.
    """
    return (_orientation(second[0], second[1], first[0]) * _orientation(second[0], second[1], first[1]) < 0.0
            and _orientation(first[0], first[1], second[0]) * _orientation(first[0], first[1], second[1]) < 0.0)


def _count_crossings(connections: list[graph.ConnectionItem]) -> int:
    """Count the crossings between segments of different wires.

    :param connections: Drawn wires.
    :return: Number of proper crossings.
    """
    segments_by_wire: list[list[tuple[QPointF, QPointF]]] = list()
    connection: graph.ConnectionItem
    for connection in connections:
        segments_by_wire.append(_scene_segments(connection))
    crossings: int = 0
    first_wire: int
    second_wire: int
    first: tuple[QPointF, QPointF]
    second: tuple[QPointF, QPointF]
    for first_wire in range(len(segments_by_wire)):
        for second_wire in range(first_wire + 1, len(segments_by_wire)):
            for first in segments_by_wire[first_wire]:
                for second in segments_by_wire[second_wire]:
                    if _segments_cross(first, second):
                        crossings += 1
                    else:
                        pass
    return crossings


def _shown_port_number(editor: DynamicBlockEditorGUI, uid: int) -> int:
    """Return the port number a port shell shows.

    :param editor: Editor drawing the shell.
    :param uid: Shell block uid.
    :return: Shown one-based port number.
    """
    item: QtWidgets.QGraphicsItem | None = editor.scene.get_block_item(uid)
    assert isinstance(item, graph.InterfacePortItem), f"block {uid} is not drawn as a port shell"
    return item.port_number


def _check_diagram(diagram: _NestedDiagram) -> _DiagramQuality:
    """Check the drawing of one nested diagram and count its wire quality.

    :param diagram: Opened nested diagram.
    :return: Straight wires, wires and crossings.
    """
    editor: DynamicBlockEditorGUI = diagram.editor
    name: str = diagram.block.name

    # Every child is one block with one item: the interface is not added twice.
    child_uids: list[int] = list(child.uid for child in diagram.block.children)
    assert len(child_uids) == len(set(child_uids)), f"{name}: a block is listed twice"
    body: set[int] = set(diagram.body_uids)
    inputs: list[Block] = list()
    outputs: list[Block] = list()
    child: Block
    for child in diagram.block.children:
        if child.uid in body:
            pass
        elif len(child.in_vars) == 0:
            inputs.append(child)
        else:
            outputs.append(child)
    assert len(inputs) == len(diagram.block.in_vars), f"{name}: one input wrapper per input"
    assert len(outputs) == len(diagram.block.out_vars), f"{name}: one output wrapper per output"

    # Inputs form the first column and outputs the last one. Their vertical
    # order may differ from port order, but every shell shows the number of
    # the port its own variable is.
    body_left: float = min(_scene_rect(editor, uid).left() for uid in body)
    body_right: float = max(_scene_rect(editor, uid).right() for uid in body)
    for child in inputs:
        rect: QRectF = _scene_rect(editor, child.uid)
        assert rect.right() <= body_left, f"{name}: input {child.name} is not left of the body"
        assert _shown_port_number(editor, child.uid) == diagram.block.in_vars.index(child.out_vars[0]) + 1, \
            f"{name}: input {child.name} shows another port number"
    for child in outputs:
        rect = _scene_rect(editor, child.uid)
        assert rect.left() >= body_right, f"{name}: output {child.name} is not right of the body"
        assert _shown_port_number(editor, child.uid) == diagram.block.out_vars.index(child.in_vars[0]) + 1, \
            f"{name}: output {child.name} shows another port number"

    # No block is drawn on top of another one.
    rects: list[QRectF] = list(_scene_rect(editor, uid) for uid in child_uids)
    i: int
    j: int
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            assert not rects[i].intersects(rects[j]), f"{name}: two blocks overlap"

    # A wire is straight when both ends are at the same height, left to right.
    straight: int = 0
    connections: list[graph.ConnectionItem] = _connection_items(editor)
    connection: graph.ConnectionItem
    for connection in connections:
        source_y: float = connection.source_port.scenePos().y()
        target_y: float = connection.target_port.scenePos().y()
        if abs(source_y - target_y) < 1.0 and connection.target_port.scenePos().x() > connection.source_port.scenePos().x():
            straight += 1
        else:
            pass
    return _DiagramQuality(straight=straight, wires=len(connections), crossings=_count_crossings(connections))


def test_first_layout_of_nested_dfig_models_reads_like_a_block_diagram() -> None:
    """Open every nested DFIG controller and check its first automatic layout.

    :return: None.
    """
    qt_app: QtWidgets.QApplication = QtWidgets.QApplication.instance()
    grid: MultiCircuit = _load_dfig()
    straight_total: int = 0
    wire_total: int = 0
    crossing_total: int = 0
    opened: int = 0
    for device in grid.get_injection_devices():
        if device.rms_model is not None:
            nested: Block
            for nested in device.rms_model.children:
                if len(nested.children) > 0 and not nested.diagram.node_data:
                    body_uids: list[int] = list(child.uid for child in nested.children)
                    editor: DynamicBlockEditorGUI = DynamicBlockEditorGUI(
                        var_factory=grid.var_factory, api_object=device, circuit=grid,
                        current_theme=DynEditorGraphicsModes.LIGHT, mode=DynamicSimulationMode.RMS,
                        templates_list=list(), is_root_editor=False, modal=False, workspace_embedded=False,
                        root_block=device.rms_model, current_block=nested)
                    qt_app.processEvents()
                    quality: _DiagramQuality = _check_diagram(_NestedDiagram(block=nested, body_uids=body_uids,
                                                                             editor=editor))
                    straight_total += quality.straight
                    wire_total += quality.wires
                    crossing_total += quality.crossings
                    opened += 1
                    editor.prepare_to_delete()
                    editor.close()
                    editor.deleteLater()
                    qt_app.processEvents()
                else:
                    pass
        else:
            pass

    assert opened > 0, "the DFIG export has nested models to open"
    assert wire_total > 0
    assert straight_total >= _MIN_STRAIGHT_SHARE * wire_total, \
        f"only {straight_total} of {wire_total} wires are straight"
    assert crossing_total <= _MAX_TOTAL_CROSSINGS, f"{crossing_total} wire crossings"
