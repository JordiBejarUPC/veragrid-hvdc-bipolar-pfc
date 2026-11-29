# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from PySide6 import QtWidgets
from typing import TYPE_CHECKING, Optional
from VeraGrid.Gui.DeviceEditors.ControllableShuntEditor.controllable_shunt_device_editor import (
    ControllableShuntDeviceEditorDialog,
)
from VeraGrid.Gui.DeviceEditors.StatcomEditor.statcom_device_editor import StatcomDeviceEditor
from VeraGrid.Gui.DeviceEditors.SvcEditor.svc_device_editor import SvcDeviceEditor
from VeraGrid.Gui.DeviceEditors.SynchronousCompensatorEditor.synchronous_compensator_device_editor import (
    SynchronousCompensatorDeviceEditor,
)
from VeraGrid.Gui.DeviceEditors.TcscEditor.tcsc_device_editor import TcscDeviceEditor
from VeraGrid.Gui.DeviceEditors.SsscEditor.sssc_device_editor import SsscDeviceEditor
from VeraGrid.Gui.DeviceEditors.IpfcEditor.ipfc_device_editor import IpfcDeviceEditor
from VeraGrid.Gui.DeviceEditors.UpfcEditor.upfc_device_editor import UpfcDeviceEditor
from VeraGrid.Gui.DeviceEditors.DcLineEditor.dc_line_device_editor import DcLineDeviceEditorDialog
from VeraGrid.Gui.DeviceEditors.GeneratorEditor.generator_editor import GeneratorEditorDialog
from VeraGrid.Gui.DeviceEditors.LineEditor.line_device_editor import LineDeviceEditorDialog
from VeraGrid.Gui.DeviceEditors.RelayDeviceEditor.relay_device_editor import RelayDeviceEditor
from VeraGrid.Gui.DeviceEditors.FuseDeviceEditor.fuse_device_editor import FuseDeviceEditor
from VeraGrid.Gui.DeviceEditors.LoadDesigner.load_device_editor import LoadDeviceEditorDialog
from VeraGrid.Gui.DeviceEditors.TemplateDeviceEditor.template_device_editor import TemplateDeviceEditor
from VeraGrid.Gui.DeviceEditors.Transformer3wEditor.transformer3w_device_editor import Transformer3WDeviceEditorDialog
from VeraGrid.Gui.DeviceEditors.TransformerNWEditor.transformer_nw_device_editor import TransformerNWDeviceEditorDialog
from VeraGrid.Gui.DeviceEditors.TransformerEditor.transformer_device_editor import TransformerDeviceEditorDialog
from VeraGrid.Gui.DeviceEditors.VscEditor.vsc_device_editor import VscDeviceEditorDialog
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.enumerations import DeviceType

if TYPE_CHECKING:
    from VeraGridEngine.Devices.types import ALL_DEV_TYPES
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI


def build_device_editor_dialog(api_object: ALL_DEV_TYPES,
                               circuit: MultiCircuit,
                               main_gui: Optional[VeraGridMainGUI] = None) -> QtWidgets.QDialog:
    """
    Build the best editor dialog for one editable device.

    :param api_object: Device to edit.
    :param circuit: Optional circuit context used by the editor.
    :param main_gui: Optional main GUI context used by specialized editors.
    :return: Configured dialog instance.
    """
    # Route devices through their wrapper dialogs so specialized tabs stay available.
    if api_object.device_type == DeviceType.FuseDevice:
        return FuseDeviceEditor(api_object=api_object, circuit=circuit)
    elif api_object.device_type in (DeviceType.OvercurrentRelayDevice, DeviceType.RecloserDevice):
        return RelayDeviceEditor(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.ControllableShuntDevice:
        return ControllableShuntDeviceEditorDialog(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.DCLineDevice:
        return DcLineDeviceEditorDialog(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.GeneratorDevice:
        return GeneratorEditorDialog(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.BatteryDevice:
        return GeneratorEditorDialog(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.LineDevice:
        return LineDeviceEditorDialog(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.LoadDevice:
        return LoadDeviceEditorDialog(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.Transformer2WDevice:
        return TransformerDeviceEditorDialog(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.Transformer3WDevice:
        return Transformer3WDeviceEditorDialog(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.TransformerNwDevice:
        return TransformerNWDeviceEditorDialog(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.VscDevice:
        return VscDeviceEditorDialog(api_object=api_object, circuit=circuit, main_gui=main_gui)
    elif api_object.device_type == DeviceType.StatcomDevice:
        return StatcomDeviceEditor(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.SvcDevice:
        return SvcDeviceEditor(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.SynchronousCompensatorDevice:
        return SynchronousCompensatorDeviceEditor(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.TcscDevice:
        return TcscDeviceEditor(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.SsscDevice:
        return SsscDeviceEditor(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.IpfcDevice:
        return IpfcDeviceEditor(api_object=api_object, circuit=circuit)
    elif api_object.device_type == DeviceType.UpfcDevice:
        return UpfcDeviceEditor(api_object=api_object, circuit=circuit)
    else:
        return TemplateDeviceEditor(api_object=api_object, circuit=circuit)
