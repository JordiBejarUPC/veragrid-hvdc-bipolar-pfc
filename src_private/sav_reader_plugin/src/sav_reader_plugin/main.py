"""PSS/E SAV reader plugin window."""

from pathlib import Path
from typing import Any
from PySide6 import QtCore, QtGui, QtWidgets
from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI
from VeraGrid.Gui.general_dialogues import LogsDialogue, fill_tree_from_logs
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.psse_object import RawObject
from VeraGridEngine.IO.raw.psse_property import PsseProperty
from VeraGridEngine.IO.raw.versioned.base.dyr import RawDyr
from VeraGridEngine.basic_structures import Logger
from sav_reader_plugin.dyr_models.dyr_parser import read_dyr_plugin
from sav_reader_plugin.dyr_models.dyr_to_veragrid import apply_plugin_dyr
from sav_reader_plugin.extract_sav import sav_to_raw_circuit
from sav_reader_plugin.sav_mapping import SavCircuit, SavThreeWindingTransformer, sav_to_veragrid
from sav_reader_plugin.sav_reader import Ui_SavReader


class ObjectsTableModel(QtCore.QAbstractTableModel):
    """Display RAW objects without allocating an item for each cell."""

    def __init__(self, objects: list[RawObject], parent: QtCore.QObject | None = None) -> None:
        """Select the schema shared by the objects in one category.

        :param objects: RAW objects in the selected category.
        :param parent: Model owner.
        :return: None.
        """
        super().__init__(parent)
        self.objects: list[RawObject] = objects
        self.properties: list[PsseProperty] = objects[0].get_properties() if objects else list()

    def rowCount(self, parent: QtCore.QModelIndex = QtCore.QModelIndex()) -> int:
        """Return the number of objects.

        :param parent: Parent index.
        :return: Number of rows.
        """
        return 0 if parent.isValid() else len(self.objects)

    def columnCount(self, parent: QtCore.QModelIndex = QtCore.QModelIndex()) -> int:
        """Return the number of RAW properties.

        :param parent: Parent index.
        :return: Number of columns.
        """
        return 0 if parent.isValid() else len(self.properties)

    def headerData(self, section: int, orientation: QtCore.Qt.Orientation,
                   role: int = QtCore.Qt.ItemDataRole.DisplayRole) -> Any:
        """Return a RAW property name or row number.

        :param section: Header position.
        :param orientation: Header orientation.
        :param role: Requested display role.
        :return: Header text or None.
        """
        if role == QtCore.Qt.ItemDataRole.DisplayRole:
            if orientation == QtCore.Qt.Orientation.Horizontal and 0 <= section < len(self.properties):
                return self.properties[section].property_name
            elif orientation == QtCore.Qt.Orientation.Vertical:
                return str(section + 1)
            else:
                return None
        else:
            return None

    def data(self, index: QtCore.QModelIndex, role: int = QtCore.Qt.ItemDataRole.DisplayRole) -> Any:
        """Display a RAW object's property value.

        :param index: Requested table cell.
        :param role: Requested display role.
        :return: Value text or None.
        """
        if index.isValid() and role in (QtCore.Qt.ItemDataRole.DisplayRole, QtCore.Qt.ItemDataRole.ToolTipRole):
            value: Any = self.objects[index.row()].get_prop_value(self.properties[index.column()])
            return "" if value is None else str(value)
        else:
            return None


class SavReaderWindow(QtWidgets.QWidget):
    """Read and inspect a SAV project before importing it into VeraGrid."""

    __slots__ = ("app", "ui", "circuit", "logger", "groups", "dyr_edit", "dyr_button")

    def __init__(self, app: VeraGridMainGUI) -> None:
        """Connect the SAV reader controls.

        :param app: Main VeraGrid window.
        :return: None.
        """
        super().__init__()
        self.app: VeraGridMainGUI = app
        self.ui: Ui_SavReader = Ui_SavReader()
        self.ui.setupUi(self)
        self.circuit: PsseCircuit | None = None
        self.logger: Logger = Logger()
        self.groups: dict[str, list[RawObject]] = dict()
        self.dyr_edit: QtWidgets.QLineEdit = QtWidgets.QLineEdit(self)
        self.dyr_edit.setPlaceholderText("Optional DYR file")
        self.dyr_button: QtWidgets.QPushButton = QtWidgets.QPushButton("Browse...", self)
        dyr_layout: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        dyr_layout.addWidget(self.dyr_edit)
        dyr_layout.addWidget(self.dyr_button)
        self.ui.formLayout.addRow("DYR file (optional)", dyr_layout)
        self.dyr_button.clicked.connect(self.choose_dyr)
        self.ui.sourceButton.clicked.connect(self.choose_source)
        self.ui.sourceEdit.textChanged.connect(self.invalidate_selection)
        self.ui.importButton.clicked.connect(self.read_sav)
        self.ui.acceptButton.clicked.connect(self.accept_import)
        self.ui.objectsTree.clicked.connect(self.select_category)
        self.ui.objectsTree.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.ui.objectSplitter.setSizes([220, 680])
        self.show_logs()

    def choose_source(self) -> None:
        """Select a PSS/E SAV file.

        :return: None.
        """
        filename: str = QtWidgets.QFileDialog.getOpenFileName(self, "Select SAV", "", "PSS/E saved cases (*.sav)")[0]
        if filename:
            self.ui.sourceEdit.setText(filename)
        else:
            pass

    def choose_dyr(self) -> None:
        """Select an optional PSS/E DYR file.

        :return: None.
        """
        filename: str = QtWidgets.QFileDialog.getOpenFileName(self, "Select DYR", "", "Dynamic data (*.dyr)")[0]
        if filename:
            self.dyr_edit.setText(filename)
        else:
            pass

    def invalidate_selection(self) -> None:
        """Require a fresh read when the source path changes.

        :return: None.
        """
        self.circuit = None
        self.groups = dict()
        self.logger = Logger()
        self.ui.acceptButton.setEnabled(False)
        self.ui.objectsTree.setModel(None)
        self.ui.objectsTable.setModel(None)
        self.show_logs()

    def show_logs(self) -> None:
        """Show the standard structured log model in the Logs tab.

        :return: None.
        """
        self.ui.logsTree.setModel(fill_tree_from_logs(self.logger))
        self.ui.logsTree.setColumnWidth(0, 320)

    def read_sav(self) -> None:
        """Extract the SAV into a RAW circuit for inspection.

        :return: None.
        """
        source: str = self.ui.sourceEdit.text().strip()
        if not source or not Path(source).is_file():
            QtWidgets.QMessageBox.warning(self, "SAV reader", "Select an existing SAV file.")
        else:
            self.invalidate_selection()
            self.ui.importButton.setEnabled(False)
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
            QtWidgets.QApplication.processEvents()
            try:
                self.circuit = sav_to_raw_circuit(Path(source), self.logger)
                self.populate_objects()
                self.ui.acceptButton.setEnabled(len({bus.I for bus in self.circuit.buses}) == len(self.circuit.buses))
                self.ui.contentTabs.setCurrentWidget(self.ui.objectsTab)
            except Exception as error:
                self.logger.add_error("SAV read failed", value=str(error))
                QtWidgets.QMessageBox.critical(self, "SAV read failed", str(error))
            finally:
                self.show_logs()
                self.ui.importButton.setEnabled(True)
                QtWidgets.QApplication.restoreOverrideCursor()

    def populate_objects(self) -> None:
        """List the nonempty RAW classes for the loaded SAV circuit.

        :return: None.
        """
        if self.circuit is None:
            return
        else:
            tree: QtGui.QStandardItemModel = QtGui.QStandardItemModel(self.ui.objectsTree)
        tree.setHorizontalHeaderLabels(["PSS/E objects"])
        for prop in self.circuit.get_rawx_properties():
            objects: Any = self.circuit.get_prop_value(prop)
            if isinstance(objects, list) and objects and isinstance(objects[0], RawObject):
                if prop.property_name == "transformers":
                    two_winding: list[RawObject] = [item for item in objects if not isinstance(item, SavThreeWindingTransformer)]
                    three_winding: list[RawObject] = [item for item in objects if isinstance(item, SavThreeWindingTransformer)]
                    for key, label, selected in (("transformers_2w", "Two-winding transformers", two_winding),
                                                 ("transformers_3w", "Three-winding transformers", three_winding)):
                        if selected:
                            self.groups[key] = selected
                            item: QtGui.QStandardItem = QtGui.QStandardItem(f"{label} ({len(selected)})")
                            item.setData(key, QtCore.Qt.ItemDataRole.UserRole)
                            tree.appendRow(item)
                        else:
                            pass
                else:
                    self.groups[prop.property_name] = objects
                    item = QtGui.QStandardItem(f"{prop.property_name.replace('_', ' ').title()} ({len(objects)})")
                    item.setData(prop.property_name, QtCore.Qt.ItemDataRole.UserRole)
                    tree.appendRow(item)
            else:
                pass
        if isinstance(self.circuit, SavCircuit) and self.circuit.mutual_couplings:
            self.groups["mutual_couplings"] = self.circuit.mutual_couplings
            item = QtGui.QStandardItem(f"Mutual couplings ({len(self.circuit.mutual_couplings)})")
            item.setData("mutual_couplings", QtCore.Qt.ItemDataRole.UserRole)
            tree.appendRow(item)
        else:
            pass
        self.ui.objectsTree.setModel(tree)

    def select_category(self, index: QtCore.QModelIndex) -> None:
        """Display the RAW values for a selected class.

        :param index: Selected class in the tree.
        :return: None.
        """
        key: str | None = index.data(QtCore.Qt.ItemDataRole.UserRole)
        objects: list[RawObject] | None = self.groups.get(key, None)
        if objects is None:
            self.ui.objectsTable.setModel(None)
        else:
            self.ui.objectsTable.setModel(ObjectsTableModel(objects, self.ui.objectsTable))

    def accept_import(self) -> None:
        """Convert the inspected RAW circuit and assign the VeraGrid circuit.

        :return: None.
        """
        if self.circuit is None:
            return
        else:
            answer: QtWidgets.QMessageBox.StandardButton = QtWidgets.QMessageBox.question(
                self, "Replace current grid?", "Importing will replace the current grid and its results. Continue?")
        if answer == QtWidgets.QMessageBox.StandardButton.Yes:
            self.ui.acceptButton.setEnabled(False)
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
            QtWidgets.QApplication.processEvents()
            try:
                grid: MultiCircuit = sav_to_veragrid(self.circuit, self.logger)
                dyr_source: str = self.dyr_edit.text().strip()
                if dyr_source:
                    dyr_path: Path = Path(dyr_source)
                    if not dyr_path.is_file():
                        self.logger.add_error("DYR file not found", value=dyr_source)
                    else:
                        dyr_doc: RawDyr = read_dyr_plugin(dyr_path)
                        self.logger += dyr_doc.logger
                        apply_plugin_dyr(self.circuit, grid, [dyr_doc], self.logger)
                else:
                    pass
                self.app.set_circuit(grid, create_diagram=True)
            except Exception as error:
                self.logger.add_error("SAV conversion failed", value=str(error))
                self.show_logs()
                self.ui.acceptButton.setEnabled(True)
                QtWidgets.QMessageBox.critical(self, "SAV conversion failed", str(error))
                return
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()
            self.close()
            dialogue: LogsDialogue = LogsDialogue("SAV import and conversion logs", self.logger, parent=self.app)
            dialogue.exec()
        else:
            pass


def main(gui_instance: VeraGridMainGUI) -> SavReaderWindow:
    """Create a reader window for VeraGrid's plugin launcher.

    :param gui_instance: Main VeraGrid window.
    :return: Plugin window.
    """
    return SavReaderWindow(gui_instance)
