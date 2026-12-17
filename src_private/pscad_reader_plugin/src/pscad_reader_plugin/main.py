# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""PSCAD Reader plugin window."""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PySide6 import QtCore, QtGui, QtWidgets
from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI
from VeraGrid.Gui.general_dialogues import LogsDialogue, fill_tree_from_logs
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.basic_structures import Logger

from pscad_reader_plugin.pscad_parser import (
    PscadBusRecord,
    PscadComponentRecord,
    PscadProjectData,
    PscadTransmissionLineRecord,
    parse_pscad_file,
)
from pscad_reader_plugin.pscad_reader_ui import Ui_PscadReader
from pscad_reader_plugin.pscad_to_veragrid import pscad_project_to_veragrid


class PscadObjectsTableModel(QtCore.QAbstractTableModel):
    """
    Read-only table model displaying parsed PSCAD buses, components, or transmission lines.
    """

    __slots__ = ("headers", "rows")

    def __init__(self,
                 headers: List[str],
                 rows: List[Tuple[str, ...]],
                 parent: Optional[QtCore.QObject] = None) -> None:
        """
        Initialize the PSCAD preview table model.

        :param headers: Column header titles.
        :param rows: Row tuples matching ``headers``.
        :param parent: Optional Qt parent.
        """
        super().__init__(parent)
        self.headers: List[str] = headers
        self.rows: List[Tuple[str, ...]] = rows

    def rowCount(self, parent: QtCore.QModelIndex = QtCore.QModelIndex()) -> int:
        """
        Return the number of rows.

        :param parent: Parent index.
        :return: Row count.
        """
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent: QtCore.QModelIndex = QtCore.QModelIndex()) -> int:
        """
        Return the number of columns.

        :param parent: Parent index.
        :return: Column count.
        """
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self,
                   section: int,
                   orientation: QtCore.Qt.Orientation,
                   role: int = QtCore.Qt.ItemDataRole.DisplayRole) -> Any:
        """
        Return column header or 1-based row number.

        :param section: Column or row index.
        :param orientation: Header orientation.
        :param role: Display role.
        :return: Header label or ``None``.
        """
        if role == QtCore.Qt.ItemDataRole.DisplayRole:
            if orientation == QtCore.Qt.Orientation.Horizontal and 0 <= section < len(self.headers):
                return self.headers[section]
            elif orientation == QtCore.Qt.Orientation.Vertical:
                return str(section + 1)
            else:
                return None
        else:
            return None

    def data(self,
             index: QtCore.QModelIndex,
             role: int = QtCore.Qt.ItemDataRole.DisplayRole) -> Any:
        """
        Return cell text for display or tooltip.

        :param index: Cell model index.
        :param role: Display role.
        :return: Cell text or ``None``.
        """
        if index.isValid() and role in (QtCore.Qt.ItemDataRole.DisplayRole, QtCore.Qt.ItemDataRole.ToolTipRole):
            return self.rows[index.row()][index.column()]
        else:
            return None


class PscadReaderWindow(QtWidgets.QWidget):
    """
    Read and inspect PSCAD ``.pscx`` / ``.pswx`` / ``.pslx`` files before importing into VeraGrid.
    """

    __slots__ = ("app", "ui", "project_data", "logger", "groups")

    def __init__(self, app: VeraGridMainGUI) -> None:
        """
        Connect the PSCAD reader controls.

        :param app: Main VeraGrid window.
        """
        super().__init__()
        self.app: VeraGridMainGUI = app
        self.ui: Ui_PscadReader = Ui_PscadReader()
        self.ui.setupUi(self)
        self.project_data: Optional[PscadProjectData] = None
        self.logger: Logger = Logger()
        self.groups: Dict[str, Tuple[List[str], List[Tuple[str, ...]]]] = dict()

        self.ui.sourceButton.clicked.connect(self.choose_source)
        self.ui.libsAddButton.clicked.connect(self.add_libraries)
        self.ui.libsClearButton.clicked.connect(self.clear_libraries)
        self.ui.sourceEdit.textChanged.connect(self.invalidate_selection)
        self.ui.libsEdit.textChanged.connect(self.invalidate_selection)
        self.ui.importButton.clicked.connect(self.read_pscad)
        self.ui.acceptButton.clicked.connect(self.accept_import)
        self.ui.objectsTree.clicked.connect(self.select_category)
        self.ui.objectSplitter.setSizes([240, 700])
        self.show_logs()

    def choose_source(self) -> None:
        """
        Select a PSCAD ``.pscx``, ``.pswx``, or ``.pslx`` file.

        :return: None.
        """
        filename: str = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Select PSCAD File",
            "",
            "PSCAD Files (*.pscx *.pswx *.pslx);;All Files (*)",
        )[0]
        if len(filename) > 0:
            self.ui.sourceEdit.setText(filename)
        else:
            pass

    def add_libraries(self) -> None:
        """
        Select one or more external ``.pslx`` library files.

        :return: None.
        """
        filenames: List[str] = QtWidgets.QFileDialog.getOpenFileNames(
            self,
            "Select PSCAD Libraries",
            "",
            "PSCAD Libraries (*.pslx);;All Files (*)",
        )[0]
        if len(filenames) > 0:
            existing_text: str = self.ui.libsEdit.text().strip()
            existing: List[str] = [p.strip() for p in existing_text.split(";") if len(p.strip()) > 0]
            for fp in filenames:
                if fp not in existing:
                    existing.append(fp)
                else:
                    pass
            self.ui.libsEdit.setText("; ".join(existing))
        else:
            pass

    def clear_libraries(self) -> None:
        """
        Clear the extra ``.pslx`` library paths field.

        :return: None.
        """
        self.ui.libsEdit.clear()

    def invalidate_selection(self) -> None:
        """
        Reset parsed state whenever the input file selection changes.

        :return: None.
        """
        self.project_data = None
        self.groups = dict()
        self.logger = Logger()
        self.ui.acceptButton.setEnabled(False)
        self.ui.summaryLabel.setText("No PSCAD project loaded.")
        self.ui.objectsTree.setModel(None)
        self.ui.objectsTable.setModel(None)
        self.show_logs()

    def show_logs(self) -> None:
        """
        Display ``self.logger`` entries in the Logs tab.

        :return: None.
        """
        self.ui.logsTree.setModel(fill_tree_from_logs(self.logger))
        self.ui.logsTree.setColumnWidth(0, 320)

    def read_pscad(self) -> None:
        """
        Parse the selected PSCAD file and optional libraries for inspection.

        :return: None.
        """
        source: str = self.ui.sourceEdit.text().strip()
        if len(source) == 0 or not Path(source).is_file():
            QtWidgets.QMessageBox.warning(self, "PSCAD Reader", "Select an existing .pscx, .pswx, or .pslx file.")
            return
        else:
            libs_text: str = self.ui.libsEdit.text().strip()
            extra_libs: List[str] = [p.strip() for p in libs_text.split(";") if len(p.strip()) > 0]
            self.invalidate_selection()
            self.ui.importButton.setEnabled(False)
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
            QtWidgets.QApplication.processEvents()
            try:
                self.project_data = parse_pscad_file(source, logger=self.logger, extra_library_paths=extra_libs)
                self.populate_objects()
                self.ui.acceptButton.setEnabled(True)
                self.ui.summaryLabel.setText(
                    f"Project '{self.project_data.name}' (v{self.project_data.version}): "
                    f"{len(self.project_data.buses)} buses, "
                    f"{len(self.project_data.components)} components, "
                    f"{len(self.project_data.tlines)} lines/cables"
                )
                self.ui.contentTabs.setCurrentWidget(self.ui.objectsTab)
            except Exception as error:
                self.logger.add_error("PSCAD read failed", value=str(error))
                QtWidgets.QMessageBox.critical(self, "PSCAD read failed", str(error))
            finally:
                self.show_logs()
                self.ui.importButton.setEnabled(True)
                QtWidgets.QApplication.restoreOverrideCursor()

    def populate_objects(self) -> None:
        """
        Populate the category tree with parsed PSCAD buses, components, and transmission lines.

        :return: None.
        """
        if self.project_data is None:
            return
        else:
            tree: QtGui.QStandardItemModel = QtGui.QStandardItemModel(self.ui.objectsTree)
            tree.setHorizontalHeaderLabels(["PSCAD Objects"])

            bus_rows: List[Tuple[str, ...]] = list()
            b: PscadBusRecord
            for b in self.project_data.buses:
                bus_rows.append((b.name, str(b.base_kv), str(b.node_id), f"({b.x}, {b.y})"))
            self.groups["buses"] = (["Name", "Base kV", "Node ID", "Canvas XY"], bus_rows)
            bus_item: QtGui.QStandardItem = QtGui.QStandardItem(f"Buses ({len(bus_rows)})")
            bus_item.setData("buses", QtCore.Qt.ItemDataRole.UserRole)
            tree.appendRow(bus_item)

            comp_rows: List[Tuple[str, ...]] = list()
            c: PscadComponentRecord
            for c in self.project_data.components:
                comp_rows.append((c.name, c.defn, c.page_path, str(c.port_nodes)))
            self.groups["components"] = (["Name", "Definition", "Page", "Port Nodes"], comp_rows)
            comp_item: QtGui.QStandardItem = QtGui.QStandardItem(f"Components ({len(comp_rows)})")
            comp_item.setData("components", QtCore.Qt.ItemDataRole.UserRole)
            tree.appendRow(comp_item)

            line_rows: List[Tuple[str, ...]] = list()
            tl: PscadTransmissionLineRecord
            for tl in self.project_data.tlines:
                line_rows.append((tl.name, tl.kind, str(tl.node_from), str(tl.node_to), tl.params.get("Length", "")))
            self.groups["tlines"] = (["Name", "Kind", "From Node", "To Node", "Length"], line_rows)
            line_item: QtGui.QStandardItem = QtGui.QStandardItem(f"Lines & Cables ({len(line_rows)})")
            line_item.setData("tlines", QtCore.Qt.ItemDataRole.UserRole)
            tree.appendRow(line_item)

            self.ui.objectsTree.setModel(tree)

    def select_category(self, index: QtCore.QModelIndex) -> None:
        """
        Display the selected PSCAD category in the preview table.

        :param index: Selected tree item index.
        :return: None.
        """
        key: Optional[str] = index.data(QtCore.Qt.ItemDataRole.UserRole)
        entry: Optional[Tuple[List[str], List[Tuple[str, ...]]]] = self.groups.get(key, None) if key is not None else None
        if entry is None:
            self.ui.objectsTable.setModel(None)
        else:
            headers, rows = entry
            self.ui.objectsTable.setModel(PscadObjectsTableModel(headers, rows, self.ui.objectsTable))

    def accept_import(self) -> None:
        """
        Convert the loaded PSCAD project into a VeraGrid ``MultiCircuit`` and replace the current grid.

        :return: None.
        """
        if self.project_data is None:
            return
        else:
            answer: QtWidgets.QMessageBox.StandardButton = QtWidgets.QMessageBox.question(
                self,
                "Replace current grid?",
                "Importing will replace the current grid and its results. Continue?",
            )
            if answer == QtWidgets.QMessageBox.StandardButton.Yes:
                self.ui.acceptButton.setEnabled(False)
                QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
                QtWidgets.QApplication.processEvents()
                try:
                    grid: MultiCircuit = pscad_project_to_veragrid(self.project_data, self.logger)
                    self.app.set_circuit(grid, create_diagram=True)
                except Exception as error:
                    self.logger.add_error("PSCAD conversion failed", value=str(error))
                    self.show_logs()
                    self.ui.acceptButton.setEnabled(True)
                    QtWidgets.QApplication.restoreOverrideCursor()
                    QtWidgets.QMessageBox.critical(self, "PSCAD conversion failed", str(error))
                    return
                QtWidgets.QApplication.restoreOverrideCursor()
                self.close()
                dialogue: LogsDialogue = LogsDialogue("PSCAD import and conversion logs", self.logger, parent=self.app)
                dialogue.exec()
            else:
                pass


def main(gui_instance: VeraGridMainGUI) -> PscadReaderWindow:
    """
    Create the PSCAD Reader window for VeraGrid's plugin launcher.

    :param gui_instance: Main VeraGrid window.
    :return: ``PscadReaderWindow`` instance.
    """
    win: PscadReaderWindow = PscadReaderWindow(gui_instance)
    win.show()
    return win
