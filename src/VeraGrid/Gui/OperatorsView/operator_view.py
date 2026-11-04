# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Interactive controller for the Operator View window."""

from __future__ import annotations

from typing import TYPE_CHECKING, List
from PySide6 import QtCore, QtGui
from PySide6.QtWidgets import QAbstractItemView, QMainWindow, QWidget

from VeraGrid.Gui.gui_functions import ComboModel
from VeraGrid.Gui.Diagrams.SchematicWidget.schematic_widget import SchematicWidget, make_vicinity_diagram
from VeraGrid.Gui.OperatorsView.operator_view_ui import Ui_OperatorView
from VeraGrid.Gui.object_model import ObjectsModel
from VeraGrid.Session.session import SimulationSession
import VeraGridEngine.Devices as dev
from VeraGridEngine.Devices.Parents.branch_parent import BranchParent
from VeraGridEngine.Devices.Parents.injection_parent import InjectionParent
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.types import ALL_DEV_TYPES
from VeraGridEngine.enumerations import DeviceType

if TYPE_CHECKING:
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI


class OperatorView(QMainWindow):
    """Show searchable grid devices and the properties of one selection."""

    __slots__ = (
        'ui', '_circuit', '_devices_model', '_devices_proxy_model',
        '_selection_model', '_device_types', '_main_gui', '_session', '_schematic_widget',
    )

    def __init__(self,
                 main_gui: VeraGridMainGUI,
                 device_types: List[DeviceType],
                 parent: QWidget | None = None) -> None:
        """
        Build an Operator View bound to one circuit.
        :param main_gui: Main GUI providing the circuit, session and simulation actions.
        :param device_types: Device categories available from the type combo box.
        :param parent: Optional Qt owner of this window.
        :return: None.
        """
        QMainWindow.__init__(self, parent)
        self.ui: Ui_OperatorView = Ui_OperatorView()
        self.ui.setupUi(self)
        self._circuit: MultiCircuit = main_gui.circuit
        self._devices_model: ObjectsModel | None = None
        self._devices_proxy_model: QtCore.QSortFilterProxyModel | None = None
        self._selection_model: ObjectsModel | None = None
        self._device_types: list[DeviceType] = list(device_types)
        self._main_gui: VeraGridMainGUI = main_gui
        self._session: SimulationSession = main_gui.session
        self._schematic_widget: SchematicWidget | None = None

        # The table is a read-only navigation surface; device editing remains in its editor windows.
        self.ui.devicesTableView.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.ui.devicesTableView.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.ui.selectionInformationTableView.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        # ComboModel preserves DeviceType runtime data while translating only the displayed labels.
        device_types_model: ComboModel = ComboModel(enum_values=self._device_types, translate=self.tr)
        self.ui.deviceTypeComboBox.setModel(device_types_model)
        self._connect_main_gui_actions()

        # Device types own the contents of the main table, while text only reduces its visible rows.
        self.ui.deviceTypeComboBox.currentIndexChanged.connect(self._set_device_type)
        self.ui.deviceSearchLineEdit.textChanged.connect(self._filter_devices)

        if self.ui.deviceTypeComboBox.count() > 0:
            self._set_device_type(combo_index=0)
        else:
            self._clear_device_models()

    def _connect_main_gui_actions(self) -> None:
        """Connect the Designer-owned toolbar actions to Main GUI simulations.

        :return: None.
        """
        self.ui.actionPower_flow.triggered.connect(self._main_gui.ui.actionPower_flow.trigger)
        self.ui.actionShort_Circuit.triggered.connect(self._main_gui.ui.actionShort_Circuit.trigger)
        self.ui.actionRun_Dynamic_RMS_Simulation.triggered.connect(
            self._main_gui.ui.actionRun_Dynamic_RMS_Simulation.trigger,
        )
        self.ui.actionOPF.triggered.connect(self._main_gui.ui.actionOPF.trigger)

    def get_session(self) -> SimulationSession:
        """Return the simulation session exposed by the Main GUI owner.

        :return: Main GUI session.
        """
        return self._session

    def showEvent(self, event: QtGui.QShowEvent) -> None:
        """Mark the Main GUI toggle action checked when the window becomes visible.

        :param event: Qt visibility event.
        :return: None.
        """
        self._main_gui.set_operator_view_action_checked(is_checked=True)
        QMainWindow.showEvent(self, event)

    def hideEvent(self, event: QtGui.QHideEvent) -> None:
        """Mark the Main GUI toggle action unchecked when the window is hidden.

        :param event: Qt visibility event.
        :return: None.
        """
        self._main_gui.set_operator_view_action_checked(is_checked=False)
        QMainWindow.hideEvent(self, event)

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        """Release the embedded schematic before Qt deletes the window hierarchy.

        :param event: Qt close event.
        :return: None.
        """
        self._clear_schematic_diagram()
        QMainWindow.closeEvent(self, event)

    @QtCore.Slot(int)
    def _set_device_type(self, combo_index: int) -> None:
        """
        Replace the device table with the collection selected by the type combo box.

        :param combo_index: Current combo-box row supplied by Qt.
        :return: None.
        """
        selected_type: object = self.ui.deviceTypeComboBox.itemData(combo_index)
        if isinstance(selected_type, DeviceType):
            devices: list[ALL_DEV_TYPES] = list(self._circuit.get_elements_by_type(device_type=selected_type))
            if len(devices) > 0:
                self._devices_model = ObjectsModel(
                    objects=devices,
                    property_list=list(devices[0].property_list),
                    time_index=None,
                    parent=self.ui.devicesTableView,
                    editable=False,
                )
                self._devices_proxy_model = QtCore.QSortFilterProxyModel(self.ui.devicesTableView)
                self._devices_proxy_model.setSourceModel(self._devices_model)
                self._devices_proxy_model.setFilterCaseSensitivity(QtCore.Qt.CaseSensitivity.CaseInsensitive)
                self._devices_proxy_model.setFilterKeyColumn(-1)
                self.ui.devicesTableView.setModel(self._devices_proxy_model)
                self.ui.devicesTableView.selectionModel().currentChanged.connect(self._show_selection_information)
                self._filter_devices(text=self.ui.deviceSearchLineEdit.text())
            else:
                self._clear_device_models()
        else:
            self._clear_device_models()

    @QtCore.Slot(str)
    def _filter_devices(self, text: str) -> None:
        """Filter the visible device rows by plain, case-insensitive text.

        :param text: Search text provided by the right-panel line edit.
        :return: None.
        """
        if self._devices_proxy_model is not None:
            self._devices_proxy_model.setFilterFixedString(text)
        else:
            pass

    @QtCore.Slot(QtCore.QModelIndex, QtCore.QModelIndex)
    def _show_selection_information(self,
                                    current_index: QtCore.QModelIndex,
                                    previous_index: QtCore.QModelIndex) -> None:
        """Display the selected device's properties in the lower-left table.

        :param current_index: Current row in the filtered device table.
        :param previous_index: Previously selected row, unused after the change.
        :return: None.
        """
        _ = previous_index
        if self._devices_model is not None and self._devices_proxy_model is not None and current_index.isValid():
            source_index: QtCore.QModelIndex = self._devices_proxy_model.mapToSource(current_index)
            source_row: int = source_index.row()
            if 0 <= source_row < len(self._devices_model.objects):
                selected_device: ALL_DEV_TYPES = self._devices_model.objects[source_row]
                self._selection_model = ObjectsModel(
                    objects=[selected_device],
                    property_list=list(selected_device.property_list),
                    time_index=None,
                    parent=self.ui.selectionInformationTableView,
                    editable=False,
                    transposed=True,
                )
                self.ui.selectionInformationTableView.setModel(self._selection_model)
                self._show_vicinity_diagram(device=selected_device)
            else:
                self._clear_selection_information()
                self._clear_schematic_diagram()
        else:
            self._clear_selection_information()
            self._clear_schematic_diagram()

    def _show_vicinity_diagram(self, device: ALL_DEV_TYPES) -> None:
        """Show the level-one reticular vicinity diagram for one selected device.

        :param device: Device selected from the right-side device table.
        :return: None.
        """
        root_bus: Bus | None = self._get_vicinity_root_bus(device=device)
        if root_bus is not None:
            diagram = make_vicinity_diagram(
                circuit=self._circuit,
                root_bus=root_bus,
                max_level=1,
            )
            self._clear_schematic_diagram()
            diagram_widget: SchematicWidget = SchematicWidget(
                gui=self._main_gui,
                diagram=diagram,
            )
            diagram_widget.center_nodes()
            self.ui.operatorDiagramContentLayout.addWidget(diagram_widget)
            self._schematic_widget = diagram_widget
        else:
            self._clear_schematic_diagram()

    def _get_vicinity_root_bus(self, device: ALL_DEV_TYPES) -> Bus | None:
        """Resolve one selected device to the bus anchoring its vicinity diagram.

        :param device: Device selected from the right-side device table.
        :return: Anchor bus, or None when the device has no electrical vicinity.
        """
        root_bus: Bus | None = None
        if isinstance(device, Bus):
            root_bus = device
        elif isinstance(device, InjectionParent):
            root_bus = device.bus
        elif isinstance(device, BranchParent):
            root_bus = device.bus_from
        elif isinstance(device, dev.Transformer3W):
            root_bus = device.bus0
        elif isinstance(device, dev.TransformerNW):
            root_bus = device.bus0
        elif isinstance(device, dev.Substation):
            substation_buses: list[Bus] = self._circuit.get_substation_buses(substation=device)
            if len(substation_buses) > 0:
                root_bus = substation_buses[0]
            else:
                root_bus = None
        else:
            root_bus = None
        return root_bus

    def _clear_schematic_diagram(self) -> None:
        """Dispose the current schematic before replacing it or closing the window.

        :return: None.
        """
        schematic_widget: SchematicWidget | None = self._schematic_widget
        self._schematic_widget = None
        if schematic_widget is not None:
            # Match the Main GUI disposal sequence to avoid retaining scene-owned graphics wrappers.
            schematic_widget.prepare_to_delete()
            self.ui.operatorDiagramContentLayout.removeWidget(schematic_widget)
            schematic_widget.setParent(None)
            schematic_widget.deleteLater()
        else:
            pass

    def _clear_device_models(self) -> None:
        """Clear dependent tables when the selected type has no usable devices.

        :return: None.
        """
        self._devices_model = None
        self._devices_proxy_model = None
        self.ui.devicesTableView.setModel(None)
        self._clear_selection_information()
        self._clear_schematic_diagram()

    def _clear_selection_information(self) -> None:
        """Clear stale properties when no device is selected.

        :return: None.
        """
        self._selection_model = None
        self.ui.selectionInformationTableView.setModel(None)
