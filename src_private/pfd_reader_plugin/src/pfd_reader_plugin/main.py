"""VeraGrid plugin entry point and PowerFactory object browser."""

import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from typing import Any
from PySide6 import QtCore, QtGui, QtWidgets
from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI
from VeraGrid.Gui.general_dialogues import LogsDialogue, fill_tree_from_logs
from VeraGridEngine.IO.dgs.devices.base.dgselement import DGSElement
from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit, DgsUnmappedObject
from VeraGridEngine.IO.dgs.devices.dgs_events import DgsEventDeclaration
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.basic_structures import Logger
from pfd_reader_plugin.extract_pfd_objects import pfd_to_dgs_circuit
from pfd_reader_plugin.pfd_reader import Ui_PfdReader


def find_library_pfds(installation_root: Path) -> list[Path]:
    """Find library-named PFD exports in PowerFactory version folders.

    :param installation_root: DIgSILENT installation directory.
    :return: Candidate library exports in deterministic order.
    """
    candidates: list[Path] = list()
    if installation_root.is_dir():
        for version in installation_root.iterdir():
            if version.is_dir() and version.name.casefold().startswith("powerfactory"):
                for path in version.rglob("*"):
                    if path.is_file() and path.suffix.casefold() == ".pfd":
                        relative_parts: tuple[str, ...] = path.relative_to(version).parts
                        if any("library" in part.casefold() or part.casefold() in ("lib", "lib.pfd")
                               for part in relative_parts):
                            candidates.append(path)
                        else:
                            pass
                    else:
                        pass
            else:
                pass
    else:
        pass
    return sorted(candidates, key=str)


class ObjectsTableModel(QtCore.QAbstractTableModel):
    """Display extracted objects without allocating a Qt item for every cell."""

    def __init__(self, objects: list[DGSElement] | list[DgsUnmappedObject] | list[DgsEventDeclaration],
                 parent: QtCore.QObject | None = None) -> None:
        """Prepare the columns for one PowerFactory object class.

        :param objects: Objects of the selected class.
        :param parent: Owner of this model.
        :return: None.
        """
        super().__init__(parent)
        self.objects: list[DGSElement] | list[DgsUnmappedObject] | list[DgsEventDeclaration] = objects
        self.columns: list[str] = list()
        self.cached_row: int = -1
        self.cached_values: list[str] = list()
        if objects and isinstance(objects[0], DGSElement):
            self.columns = [prop.name for prop in objects[0].properties_list]
        elif objects and isinstance(objects[0], DgsUnmappedObject):
            self.columns = ["ID", "fold_id", "source_offset"]
            for item in objects:
                if isinstance(item, DgsUnmappedObject):
                    for key in item.attributes:
                        if key not in self.columns:
                            self.columns.append(key)
                        else:
                            pass
                else:
                    pass
        elif objects and isinstance(objects[0], DgsEventDeclaration):
            for item in objects:
                if isinstance(item, DgsEventDeclaration):
                    for key in item.fields:
                        if key not in self.columns:
                            self.columns.append(key)
                        else:
                            pass
                else:
                    pass
        else:
            pass

    def rowCount(self, parent: QtCore.QModelIndex = QtCore.QModelIndex()) -> int:
        """Return the number of objects.

        :param parent: Parent index.
        :return: Number of table rows.
        """
        return 0 if parent.isValid() else len(self.objects)

    def columnCount(self, parent: QtCore.QModelIndex = QtCore.QModelIndex()) -> int:
        """Return the number of fields.

        :param parent: Parent index.
        :return: Number of table columns.
        """
        return 0 if parent.isValid() else len(self.columns)

    def headerData(self, section: int, orientation: QtCore.Qt.Orientation,
                   role: int = QtCore.Qt.ItemDataRole.DisplayRole) -> Any:
        """Return a field name or a row number.

        :param section: Row or column index.
        :param orientation: Requested header orientation.
        :param role: Requested display role.
        :return: Header text or None.
        """
        if role == QtCore.Qt.ItemDataRole.DisplayRole:
            if orientation == QtCore.Qt.Orientation.Horizontal and 0 <= section < len(self.columns):
                return self.columns[section]
            elif orientation == QtCore.Qt.Orientation.Vertical:
                return str(section + 1)
            else:
                return None
        else:
            return None

    def data(self, index: QtCore.QModelIndex, role: int = QtCore.Qt.ItemDataRole.DisplayRole) -> Any:
        """Render one field from the selected extracted object.

        :param index: Requested table cell.
        :param role: Requested display role.
        :return: Cell text or None.
        """
        if not index.isValid() or role not in (QtCore.Qt.ItemDataRole.DisplayRole, QtCore.Qt.ItemDataRole.ToolTipRole):
            return None
        else:
            item: DGSElement | DgsUnmappedObject | DgsEventDeclaration = self.objects[index.row()]
            if isinstance(item, DGSElement):
                # DGS serialization handles indexed fields and their native formatting.
                if self.cached_row != index.row():
                    self.cached_values = next(csv.reader([item.to_dgs_line()], delimiter=";"))
                    self.cached_row = index.row()
                else:
                    pass
                return self.cached_values[index.column()] if index.column() < len(self.cached_values) else ""
            elif isinstance(item, DgsUnmappedObject):
                column: str = self.columns[index.column()]
                if column == "ID":
                    return item.ID
                elif column == "fold_id":
                    return item.fold_id
                elif column == "source_offset":
                    return str(item.source_offset)
                else:
                    value: Any = item.attributes.get(column, None)
                    return "" if value is None else str(value)
            else:
                event_value: str | None = item.fields.get(self.columns[index.column()], None)
                return "" if event_value is None else str(event_value)


class PfdReaderWindow(QtWidgets.QWidget):
    """Read, inspect and convert a PowerFactory PFD project."""

    __slots__ = ("app", "ui", "circuit", "logger", "groups")

    def __init__(self, app: VeraGridMainGUI) -> None:
        """Connect the designer controls to the import workflow.

        :param app: Main VeraGrid window.
        :return: None.
        """
        super().__init__()
        self.app: VeraGridMainGUI = app
        self.ui: Ui_PfdReader = Ui_PfdReader()
        self.ui.setupUi(self)
        self.circuit: DgsCircuit | None = None
        self.logger: Logger = Logger()
        self.groups: dict[str, list] = dict()
        self.ui.sourceButton.clicked.connect(self.choose_source)
        self.ui.libraryButton.clicked.connect(self.choose_library)
        self.ui.sourceEdit.textChanged.connect(self.invalidate_selection)
        self.ui.sourceEdit.editingFinished.connect(self.find_windows_library)
        self.ui.libraryEdit.textChanged.connect(self.invalidate_selection)
        self.ui.importButton.clicked.connect(self.read_pfd)
        self.ui.acceptButton.clicked.connect(self.accept_import)
        self.ui.objectsTree.clicked.connect(self.select_category)
        self.ui.objectsTree.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.ui.objectSplitter.setSizes([220, 680])
        self.show_logs()

    def invalidate_selection(self) -> None:
        """Require a new read whenever either input path changes.

        :return: None.
        """
        self.circuit = None
        self.groups = dict()
        self.ui.acceptButton.setEnabled(False)
        self.ui.objectsTree.setModel(None)
        self.ui.objectsTable.setModel(None)
        self.logger = Logger()
        self.show_logs()

    def choose_source(self) -> None:
        """Select the project PFD.

        :return: None.
        """
        filename: str = QtWidgets.QFileDialog.getOpenFileName(self, "Select PFD", "", "PowerFactory files (*.pfd)")[0]
        if filename:
            self.ui.sourceEdit.setText(filename)
            self.find_windows_library()
        else:
            pass

    def find_windows_library(self) -> None:
        """Find an installed library export when a Windows project is selected.

        :return: None.
        """
        if sys.platform != "win32" or not self.ui.sourceEdit.text().strip() or self.ui.libraryEdit.text().strip():
            return
        else:
            drive: Path = Path(Path.home().anchor)
        candidates: list[Path] = list()
        try:
            for directory in (drive / "Program Files" / "DIgSILENT", drive / "Program Files (x86)" / "DIgSILENT"):
                candidates.extend(find_library_pfds(directory))
        except OSError as error:
            self.logger.add_warning("Could not search PowerFactory installation folders", value=str(error))
            self.show_logs()
            return
        if len(candidates) == 1:
            self.ui.libraryEdit.setText(str(candidates[0]))
        elif len(candidates) > 1:
            choice: str
            accepted: bool
            choice, accepted = QtWidgets.QInputDialog.getItem(
                self, "Select PowerFactory library", "Choose the library matching your PowerFactory version:",
                [str(candidate) for candidate in candidates], 0, False)
            if accepted and choice:
                self.ui.libraryEdit.setText(choice)
            else:
                pass
        else:
            pass

    def choose_library(self) -> None:
        """Select an optional external library PFD.

        :return: None.
        """
        filename: str = QtWidgets.QFileDialog.getOpenFileName(self, "Select library PFD", "", "PowerFactory files (*.pfd)")[0]
        if filename:
            self.ui.libraryEdit.setText(filename)
        else:
            pass

    def show_logs(self) -> None:
        """Display the same structured log tree used by LogsDialogue.

        :return: None.
        """
        self.ui.logsTree.setModel(fill_tree_from_logs(self.logger))
        self.ui.logsTree.setColumnWidth(0, 320)

    def read_pfd(self) -> None:
        """Read and browse the PFD without modifying the VeraGrid circuit.

        :return: None.
        """
        source: str = self.ui.sourceEdit.text().strip()
        library: str = self.ui.libraryEdit.text().strip()
        if not source or not Path(source).is_file() or (library and not Path(library).is_file()):
            QtWidgets.QMessageBox.warning(self, "PFD reader", "Select an existing PFD file and, if specified, an existing library file.")
        else:
            # Discard the old selection before attempting a new read.
            self.circuit = None
            self.logger = Logger()
            self.groups = dict()
            self.ui.objectsTree.setModel(None)
            self.ui.objectsTable.setModel(None)
            self.ui.acceptButton.setEnabled(False)
            self.ui.importButton.setEnabled(False)
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
            QtWidgets.QApplication.processEvents()
            try:
                self.circuit = pfd_to_dgs_circuit(source, library or None, self.logger)
                self.populate_objects()
                self.ui.acceptButton.setEnabled(True)
            except Exception as error:
                self.logger.add_error("PFD read failed", value=str(error))
                QtWidgets.QMessageBox.critical(self, "PFD read failed", str(error))
            finally:
                self.show_logs()
                self.ui.importButton.setEnabled(True)
                QtWidgets.QApplication.restoreOverrideCursor()

    def populate_objects(self) -> None:
        """Group recognized, unmapped and event objects for inspection.

        :return: None.
        """
        if self.circuit is None:
            return
        else:
            tree: QtGui.QStandardItemModel = QtGui.QStandardItemModel(self.ui.objectsTree)
        tree.setHorizontalHeaderLabels(["PowerFactory objects"])
        # Keep the object storage kind separate from its PowerFactory class name.
        for element in self.circuit.get_all_elements_iter():
            key: str = "mapped/" + element.element_type
            if key not in self.groups:
                self.groups[key] = list()
            else:
                pass
            self.groups[key].append(element)
        for element in self.circuit.unmapped_objects:
            key = "unmapped/" + element.class_name
            if key not in self.groups:
                self.groups[key] = list()
            else:
                pass
            self.groups[key].append(element)
        for event in self.circuit.events:
            key = "events/" + (event.kind.value if event.kind is not None else "Unknown")
            if key not in self.groups:
                self.groups[key] = list()
            else:
                pass
            self.groups[key].append(event)
        branches: dict[str, QtGui.QStandardItem] = dict()
        for key, objects in sorted(self.groups.items()):
            class_name: str = key.split('/', 1)[1]
            prefix: str = class_name[:3].title()
            branch: QtGui.QStandardItem | None = branches.get(prefix, None)
            if branch is None:
                branch = QtGui.QStandardItem(prefix)
                branches[prefix] = branch
            else:
                pass
            label: str = f"{class_name} ({len(objects)})"
            if key.startswith("unmapped/"):
                label = f"{class_name} (unmapped, {len(objects)})"
            else:
                pass
            category: QtGui.QStandardItem = QtGui.QStandardItem(label)
            category.setData(key, QtCore.Qt.ItemDataRole.UserRole)
            branch.appendRow(category)
        for prefix, branch in sorted(branches.items()):
            tree.appendRow(branch)
        self.ui.objectsTree.setModel(tree)
        self.ui.objectsTree.expandAll()

    def select_category(self, index: QtCore.QModelIndex) -> None:
        """Display the values for the chosen PowerFactory class.

        :param index: Selected tree index.
        :return: None.
        """
        key: str | None = index.data(QtCore.Qt.ItemDataRole.UserRole)
        objects: list | None = self.groups.get(key, None)
        if objects is None:
            self.ui.objectsTable.setModel(None)
        else:
            self.ui.objectsTable.setModel(ObjectsTableModel(objects, self.ui.objectsTable))

    def accept_import(self) -> None:
        """Convert the loaded DGS circuit and replace the active VeraGrid model.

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
                # The existing converter accepts a DGS file, so serialize the loaded circuit once.
                with TemporaryDirectory() as folder:
                    path: str = str(Path(folder) / "model.dgs")
                    self.circuit.write_dgs(path)
                    grid: MultiCircuit = dgs_to_circuit(path, logger_=self.logger)
                self.app.set_circuit(grid, create_diagram=True)
            except Exception as error:
                self.logger.add_error("PFD conversion failed", value=str(error))
                self.show_logs()
                self.ui.acceptButton.setEnabled(True)
                QtWidgets.QMessageBox.critical(self, "PFD conversion failed", str(error))
                return
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()
            self.close()
            dialogue: LogsDialogue = LogsDialogue("PFD import and conversion logs", self.logger, parent=self.app)
            dialogue.exec()
        else:
            pass


def main(gui_instance: VeraGridMainGUI) -> PfdReaderWindow:
    """Create the window for VeraGrid's plugin launcher.

    :param gui_instance: Main VeraGrid window.
    :return: Plugin window.
    """
    return PfdReaderWindow(gui_instance)
