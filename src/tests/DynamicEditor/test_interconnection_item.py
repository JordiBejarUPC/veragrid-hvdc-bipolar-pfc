# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Exercise interconnection configuration and persisted graphics reconstruction."""
from __future__ import annotations

import sys

from PySide6 import QtCore, QtWidgets

from VeraGrid.Gui.DynamicModelEditor.Editor import dynamic_editor_graphics as graph
from VeraGrid.Gui.DynamicModelEditor.Editor.dynamic_block_editor import DynamicBlockEditorGUI
from VeraGrid.Gui.DynamicModelEditor.Editor.interface_port_roles import get_node_block_type
from VeraGrid.Gui.DynamicModelEditor.Editor.ElementDialogues.interconnection_dialog import InterconnectionDialog
from VeraGridEngine.Devices.Dynamic.model_interconnections import (
    add_interconnection_block,
    build_interconnection_input_block,
    get_published_output_names,
)
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var
from VeraGridEngine.enumerations import BlockType, DynamicSimulationMode


def get_qt_application() -> QtWidgets.QApplication:
    """Retain one QApplication for graphical tests.

    :return: Existing or newly created application.
    """
    application: QtWidgets.QApplication | None = QtWidgets.QApplication.instance()
    if application is None:
        return QtWidgets.QApplication(sys.argv)
    else:
        return application


def test_interconnection_dialog_selects_published_variables_and_restores_selection() -> None:
    """Restore publisher selections by source device and effective output UID.

    :return: None.
    """
    application: QtWidgets.QApplication = get_qt_application()
    source: Generator = Generator(name="Source")
    source_factory: VarFactory = VarFactory()
    unpublished_state: Var = source_factory.add_var(name="unpublished_state")
    source_signal: Var = source_factory.add_var(name="vd")
    publisher: Block = build_interconnection_input_block(var_factory=source_factory, input_count=1)
    source_factory.add_connection(var_to_subs=publisher.in_vars[0], incoming_var=source_signal)
    source_root: Block = Block(
        name="Source model",
        state_vars=list((unpublished_state,)),
        state_eqs=list((Const(1.0),)),
    )
    source_root.add(publisher)
    source_root.diagram.add_node(
        name=publisher.name,
        x=0.0,
        y=0.0,
        tpe=BlockType.INTERCONNECTION_IN.name,
        device_uid=publisher.uid,
    )
    source.rms_model = source_root
    published_output: Var = publisher.out_vars[0]
    dialog: InterconnectionDialog = InterconnectionDialog(list((source,)))
    dialog.set_selected_device(source)
    assert dialog._device_button.text().startswith("Source")
    assert dialog._tree.topLevelItemCount() == 1
    # The dialog shows the published output name itself. This publisher was
    # wired by script, without an editor, so it keeps its builder name.
    assert dialog._tree.topLevelItem(0).text(0) == f"{publisher.name}/{published_output.name}"
    dialog._tree.topLevelItem(0).setCheckState(0, QtCore.Qt.CheckState.Checked)
    assert dialog.get_selected_device() is source
    assert dialog.get_variables() == list((published_output,))
    dialog.accept()
    assert dialog.result() == QtWidgets.QDialog.DialogCode.Accepted
    restored: InterconnectionDialog = InterconnectionDialog(
        list((source,)),
        source.idtag,
        list((published_output,)),
    )
    assert restored.get_variables() == list((published_output,))
    restored.close()
    dialog.close()
    application.processEvents()


def test_library_item_and_imported_diagram_rebuild_as_interconnection_items() -> None:
    """Rebuild the same graphical class from nodes created without Qt.

    :return: None.
    """
    application: QtWidgets.QApplication = get_qt_application()
    circuit: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name="Bus")
    circuit.add_bus(bus)
    source: Generator = Generator(name="Source")
    receiver: Generator = Generator(name="Receiver")
    circuit.add_generator(bus, source)
    circuit.add_generator(bus, receiver)
    source_signal: Var = circuit.var_factory.add_var(name="vd")
    publisher: Block = build_interconnection_input_block(var_factory=circuit.var_factory, input_count=1)
    circuit.var_factory.add_connection(var_to_subs=publisher.in_vars[0], incoming_var=source_signal)
    source_root: Block = Block(name="Source model")
    source_root.add(publisher)
    source_root.diagram.add_node(
        name=publisher.name,
        x=0.0,
        y=0.0,
        tpe=BlockType.INTERCONNECTION_IN.name,
        device_uid=publisher.uid,
    )
    source.rms_model = source_root
    published_output: Var = publisher.out_vars[0]
    working: VarFactory = VarFactory()
    root: Block = Block(name="Receiver")
    # This is the parser-facing path: no graphics object is needed to create it.
    link: Block = add_interconnection_block(root, working, source, list((published_output,)), 50.0, 60.0)
    editor: DynamicBlockEditorGUI = DynamicBlockEditorGUI(
        var_factory=working, current_block=root, api_object=receiver, current_theme="Light",
        mode=DynamicSimulationMode.RMS, templates_list=list(), circuit=circuit,
        is_root_editor=False, modal=False)
    editor.rebuild_scene_from_diagram()
    items: list[graph.InterconnectionItem] = list(item for item in editor.scene.items()
                                                 if isinstance(item, graph.InterconnectionItem))
    assert len(items) == 1
    assert items[0].subsys is link
    assert len(items[0].outputs) == 1
    assert items[0].outputs[0].base_var.uid == published_output.uid
    # The port shows the received variable name, which is the published name,
    # shortened like every port label.
    assert items[0].outputs[0].base_var.name == published_output.name
    assert items[0].output_labels[0].toPlainText() == graph.truncate_port_label(
        published_output.name, graph.EditorGraphicsCommonFeatures.PORT_LABEL_MAX_CHARS)
    assert items[0].scenePos().x() == 50.0
    # Copy/paste keeps the external UID while assigning a fresh block identity.
    items[0].setSelected(True)
    editor.copy_selected_blocks()
    editor.paste_copied_blocks()
    copied: list[graph.InterconnectionItem] = list(item for item in editor.scene.items()
                                                  if isinstance(item, graph.InterconnectionItem))
    assert len(copied) == 2
    assert all(item.outputs[0].base_var.uid == published_output.uid for item in copied)
    # The drag/drop dispatch also creates the specialized class and diagram type.
    provisional: (graph.BlockItem | graph.MeasurementsItem | graph.GenericBlockItem
                  | graph.RoundBaseArithmeticOpItem | graph.RectBaseArithmeticOpItem
                  | graph.PairedItem | None) = editor.create_library_payload_item(BlockType.INTERCONNECTION,
                                                                                  200.0, 300.0)
    assert isinstance(provisional, graph.InterconnectionItem)
    assert provisional.subsys is not None
    assert get_node_block_type(editor.diagram.node_data[provisional.subsys.uid].tpe) == BlockType.INTERCONNECTION
    editor.has_unapplied_changes = False
    editor.close()
    application.processEvents()


def build_publisher_model(var_factory: VarFactory, input_count: int, signal: Var) -> tuple[Block, Block]:
    """Build a model whose interconnection inputs are all wired to one signal.

    :param var_factory: Factory owning the model variables.
    :param input_count: Number of published signal pairs.
    :param signal: Local signal wired to every publisher input.
    :return: ``(model root, interconnection input block)``.
    """
    publisher: Block = build_interconnection_input_block(var_factory=var_factory, input_count=input_count)
    input_variable: Var
    for input_variable in publisher.in_vars:
        var_factory.add_connection(var_to_subs=input_variable, incoming_var=signal)
    root: Block = Block(name="Source model")
    root.add(publisher)
    root.diagram.add_node(
        name=publisher.name,
        x=0.0,
        y=0.0,
        tpe=BlockType.INTERCONNECTION_IN.name,
        device_uid=publisher.uid,
    )
    return root, publisher


def open_editor(var_factory: VarFactory, root: Block, device: Generator,
                circuit: MultiCircuit) -> DynamicBlockEditorGUI:
    """Open one model in a nested RMS editor.

    :param var_factory: Factory owning the model variables.
    :param root: Model to edit.
    :param device: Device owning the model.
    :param circuit: Circuit holding every device.
    :return: Editor instance.
    """
    # The workspace always passes the model root, as done here.
    return DynamicBlockEditorGUI(
        var_factory=var_factory, root_block=root, current_block=root, api_object=device, current_theme="Light",
        mode=DynamicSimulationMode.RMS, templates_list=list(), circuit=circuit,
        is_root_editor=False, modal=False)


def close_editor(editor: DynamicBlockEditorGUI, application: QtWidgets.QApplication) -> None:
    """Close an editor without the unsaved-changes prompt.

    :param editor: Editor to close.
    :param application: Running Qt application.
    :return: None.
    """
    editor.has_unapplied_changes = False
    editor.close()
    application.processEvents()


def build_single_device_circuit() -> tuple[MultiCircuit, Generator]:
    """Build a circuit with one generator.

    :return: ``(circuit, generator)``.
    """
    circuit: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name="Bus")
    circuit.add_bus(bus)
    device: Generator = Generator(name="Source")
    circuit.add_generator(bus, device)
    return circuit, device


def test_new_publisher_outputs_follow_the_input_naming_rule() -> None:
    """Builder outputs are already named after their inputs.

    :return: None.
    """
    var_factory: VarFactory = VarFactory()
    publisher: Block = build_interconnection_input_block(var_factory=var_factory, input_count=2)
    assert list(variable.name for variable in publisher.out_vars) == get_published_output_names(publisher.in_vars)
    assert list(variable.name for variable in publisher.out_vars) == list(("inter_in_1_out", "inter_in_2_out"))


def test_editor_names_published_outputs_after_their_inputs() -> None:
    """Opening the publisher names each output ``<input>_out``, without duplicates.

    Both inputs receive ``vd``; the second output gets a numeric suffix.

    :return: None.
    """
    application: QtWidgets.QApplication = get_qt_application()
    circuit: MultiCircuit
    device: Generator
    circuit, device = build_single_device_circuit()
    var_factory: VarFactory = VarFactory()
    signal: Var = var_factory.add_var(name="vd")
    root: Block
    publisher: Block
    root, publisher = build_publisher_model(var_factory, 2, signal)

    editor: DynamicBlockEditorGUI = open_editor(var_factory, root, device, circuit)

    assert list(variable.name for variable in publisher.in_vars) == list(("vd", "vd"))
    assert list(variable.name for variable in publisher.out_vars) == list(("vd_out", "vd_out_1"))
    close_editor(editor, application)


def test_legacy_published_output_names_are_updated_on_open() -> None:
    """Outputs saved as ``inter_out_N`` by older versions are renamed on open.

    :return: None.
    """
    application: QtWidgets.QApplication = get_qt_application()
    circuit: MultiCircuit
    device: Generator
    circuit, device = build_single_device_circuit()
    var_factory: VarFactory = VarFactory()
    signal: Var = var_factory.add_var(name="vd")
    root: Block
    publisher: Block
    root, publisher = build_publisher_model(var_factory, 1, signal)
    publisher.out_vars[0].set_name("inter_out_1")
    published_uid: int = publisher.out_vars[0].uid

    editor: DynamicBlockEditorGUI = open_editor(var_factory, root, device, circuit)

    assert publisher.out_vars[0].name == "vd_out"
    assert publisher.out_vars[0].uid == published_uid
    close_editor(editor, application)


def test_renaming_the_wired_signal_renames_the_published_output() -> None:
    """A rename that reaches the input also renames the paired output.

    :return: None.
    """
    application: QtWidgets.QApplication = get_qt_application()
    circuit: MultiCircuit
    device: Generator
    circuit, device = build_single_device_circuit()
    var_factory: VarFactory = VarFactory()
    signal: Var = var_factory.add_var(name="vd")
    root: Block
    publisher: Block
    root, publisher = build_publisher_model(var_factory, 1, signal)
    editor: DynamicBlockEditorGUI = open_editor(var_factory, root, device, circuit)

    assert editor._apply_variable_rename(var=publisher.in_vars[0], new_name="vq", renamed_item=None) is True

    assert publisher.in_vars[0].name == "vq"
    assert publisher.out_vars[0].name == "vq_out"
    close_editor(editor, application)


def test_received_variables_follow_the_current_publisher_name() -> None:
    """A receiver opened after the publisher changed shows the new name.

    :return: None.
    """
    application: QtWidgets.QApplication = get_qt_application()
    circuit: MultiCircuit = MultiCircuit()
    bus: Bus = Bus(name="Bus")
    circuit.add_bus(bus)
    source: Generator = Generator(name="Source")
    receiver: Generator = Generator(name="Receiver")
    circuit.add_generator(bus, source)
    circuit.add_generator(bus, receiver)
    signal: Var = circuit.var_factory.add_var(name="vd")
    source_root: Block
    publisher: Block
    source_root, publisher = build_publisher_model(circuit.var_factory, 1, signal)
    source.rms_model = source_root
    published_output: Var = publisher.out_vars[0]

    working: VarFactory = VarFactory()
    receiver_root: Block = Block(name="Receiver")
    link: Block = add_interconnection_block(receiver_root, working, source, list((published_output,)), 0.0, 0.0)
    old_received_name: str = link.out_vars[0].name

    # The publisher is renamed after the receiver was configured.
    published_output.set_name("vd_out")
    assert old_received_name != "vd_out"

    editor: DynamicBlockEditorGUI = open_editor(working, receiver_root, receiver, circuit)

    assert link.out_vars[0].name == "vd_out"
    assert link.out_vars[0].uid == published_output.uid
    items: list[graph.InterconnectionItem] = list(item for item in editor.scene.items()
                                                 if isinstance(item, graph.InterconnectionItem))
    assert items[0].output_labels[0].toPlainText() == "vd_out"
    close_editor(editor, application)
