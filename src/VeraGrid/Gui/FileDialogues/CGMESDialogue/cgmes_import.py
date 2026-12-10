# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import Any, TYPE_CHECKING

from PySide6 import QtCore, QtGui, QtWidgets

import VeraGrid.Gui.gui_functions as gf
from VeraGrid.Gui.FileDialogues.CGMESDialogue.cgmes_import_gui import Ui_CgmesImportDialog
from VeraGrid.Gui.FileDialogues.RosetaExplorer.RosetaExplorer import RosetaExplorerGUI
from VeraGridEngine.IO.file_open import FileOpenOptions
from VeraGridEngine.enumerations import CGMESVersions, CgmesTopologyMode, FileType
from VeraGridEngine.IO.cim.cgmes.cgmes_enums import CgmesRecoveryMode

if TYPE_CHECKING:
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI


class CgmesImportDialogue(QtWidgets.QDialog):
    """CGMES import options dialogue bound to :class:`FileOpenOptions`."""

    def __init__(self, app: VeraGridMainGUI, options: FileOpenOptions, select_files: bool = False):
        """Initialize the CGMES import options dialogue.

        :param app: Main I/O application controller.
        :param options: Mutable file-open options object.
        :return: None.
        """
        QtWidgets.QDialog.__init__(self)
        self.ui = Ui_CgmesImportDialog()
        self.ui.setupUi(self)
        self.ui.iconLabel.setPixmap(QtGui.QIcon(":/Icons/icons/cgmes.png").pixmap(24, 24))
        self.setWindowIcon(QtGui.QIcon(":/Icons/icons/cgmes.png"))
        self.ui.importButton.setIcon(QtGui.QIcon(":/Icons/icons/import.png"))
        self.setWindowTitle(self.tr('CGMES import'))
        self.setModal(True)

        self.app: VeraGridMainGUI = app
        self.options: FileOpenOptions = options
        self.select_files: bool = select_files
        self.selected_files: list[str] = list()
        self.ui.selectFilesButton.setVisible(select_files)
        self.ui.clearFilesButton.setVisible(select_files)
        self.ui.filesLineEdit.setVisible(select_files)
        self.ui.selectFilesButton.clicked.connect(self._select_files)
        self.ui.clearFilesButton.clicked.connect(self._clear_files)

        self._version_values = list(CGMESVersions)
        self._topology_values = list(CgmesTopologyMode)
        self._recovery_values = list(CgmesRecoveryMode)

        self.ui.cgmesVersionComboBox.setModel(gf.ComboModel(enum_values=self._version_values, translate=self.tr))
        self.ui.cgmesTopologyComboBox.setModel(gf.ComboModel(enum_values=self._topology_values, translate=self.tr))
        self.ui.cgmesRecoveryComboBox.setModel(gf.ComboModel(enum_values=self._recovery_values, translate=self.tr))

        self._set_initial_values()
        self.ui.importButton.clicked.connect(self.do_it)

        # Build a two-card workflow: Card 0 = Import Options, Card 1 = CGMES Explorer.
        self.cgmes_explorer: RosetaExplorerGUI = RosetaExplorerGUI(parent=self)
        self.cgmes_explorer.setWindowFlags(QtCore.Qt.WindowType.Widget)

        self._card_stack: QtWidgets.QStackedWidget = QtWidgets.QStackedWidget(self)
        options_card: QtWidgets.QWidget = QtWidgets.QWidget(self._card_stack)
        options_layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(options_card)
        options_layout.setContentsMargins(0, 0, 0, 0)
        options_layout.addWidget(self.ui.frame)

        explorer_card: QtWidgets.QWidget = QtWidgets.QWidget(self._card_stack)
        explorer_layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(explorer_card)
        explorer_layout.setContentsMargins(0, 0, 0, 0)
        explorer_layout.addWidget(self.cgmes_explorer)

        self._card_stack.addWidget(options_card)
        self._card_stack.addWidget(explorer_card)

        nav_layout: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.options_card_button: QtWidgets.QPushButton = QtWidgets.QPushButton(self.tr("1. Import Options"), self)
        self.options_card_button.setCheckable(True)
        self.options_card_button.setChecked(True)
        self.explorer_card_button: QtWidgets.QPushButton = QtWidgets.QPushButton(self.tr("2. CGMES Explorer"), self)
        self.explorer_card_button.setCheckable(True)
        self.explorer_card_button.setIcon(QtGui.QIcon(":/Icons/icons/cgmes.png"))
        nav_layout.addWidget(self.options_card_button)
        nav_layout.addWidget(self.explorer_card_button)
        nav_layout.addStretch()

        self.options_card_button.clicked.connect(self._show_options_card)
        self.explorer_card_button.clicked.connect(self._show_explorer_card)

        self.ui.verticalLayout.insertLayout(2, nav_layout)
        self.ui.verticalLayout.insertWidget(3, self._card_stack)

    def _show_options_card(self) -> None:
        """Switch the workflow card to CGMES import options.

        :return: None.
        """
        self._card_stack.setCurrentIndex(0)
        self.options_card_button.setChecked(True)
        self.explorer_card_button.setChecked(False)

    def _show_explorer_card(self) -> None:
        """Switch the workflow card to the CGMES Explorer.

        :return: None.
        """
        self._card_stack.setCurrentIndex(1)
        self.options_card_button.setChecked(False)
        self.explorer_card_button.setChecked(True)

    def set_cgmes_circuit(self, cgmes_circuit: Any) -> None:
        """Populate the embedded CGMES Explorer with an imported CGMES circuit and open its card.

        :param cgmes_circuit: Imported CGMES circuit model.
        :return: None.
        """
        if cgmes_circuit is not None:
            self.cgmes_explorer.set_grid_model(cgmes_circuit)
        else:
            pass
        self._show_explorer_card()

    def _set_initial_values(self) -> None:
        """Populate widgets from current :class:`FileOpenOptions` values.

        :return: None.
        """
        version = self.options.cgmes_version if self.options.cgmes_version is not None else CGMESVersions.v3_0_0
        self.ui.cgmesVersionComboBox.setCurrentIndex(self.ui.cgmesVersionComboBox.findData(version))
        self.ui.cgmesTopologyComboBox.setCurrentIndex(
            self.ui.cgmesTopologyComboBox.findData(self.options.cgmes_topology_mode)
        )
        self.ui.cgmesRecoveryComboBox.setCurrentIndex(
            self.ui.cgmesRecoveryComboBox.findData(self.options.cgmes_recovery_mode)
        )
        self.ui.cgmesMapAreasLikeRawCheckBox.setChecked(self.options.cgmes_map_areas_like_raw)
        self.ui.cgmesTryMapDcToHvdcCheckBox.setChecked(self.options.cgmes_try_to_map_dc_to_hvdc_line)
        self.ui.cgmesCreateBusbarPerCnCheckBox.setChecked(
            self.options.cgmes_create_busbar_section_for_every_connectivity_node
        )

    def _select_files(self) -> None:
        """Select CGMES archives or XML files.

        :return: None.
        """
        filenames: list[str]
        selected_filter: str
        filenames, selected_filter = QtWidgets.QFileDialog.getOpenFileNames(
            self, self.tr("Select CGMES files"), self.app.project_directory or "",
            self.tr("CGMES files (*.zip *.xml *.rdf);;All files (*)"),
        )
        if filenames:
            for filename in filenames:
                if filename not in self.selected_files:
                    self.selected_files.append(filename)
                else:
                    pass
            self.ui.filesLineEdit.setText("; ".join(self.selected_files))
            self.ui.filesLineEdit.setToolTip("\n".join(self.selected_files))
        else:
            pass

    def _clear_files(self) -> None:
        """Clear the selected CGMES files.

        :return: None.
        """
        self.selected_files.clear()
        self.ui.filesLineEdit.clear()
        self.ui.filesLineEdit.setToolTip("")

    def do_it(self) -> None:
        """Store GUI values into :class:`FileOpenOptions` and close.

        :return: None.
        """
        self.options.cgmes_version = self.ui.cgmesVersionComboBox.currentData()
        self.options.cgmes_topology_mode = self.ui.cgmesTopologyComboBox.currentData()
        self.options.cgmes_recovery_mode = self.ui.cgmesRecoveryComboBox.currentData()
        self.options.cgmes_map_areas_like_raw = self.ui.cgmesMapAreasLikeRawCheckBox.isChecked()
        self.options.cgmes_try_to_map_dc_to_hvdc_line = self.ui.cgmesTryMapDcToHvdcCheckBox.isChecked()
        self.options.cgmes_create_busbar_section_for_every_connectivity_node = (
            self.ui.cgmesCreateBusbarPerCnCheckBox.isChecked()
        )
        if self.select_files:
            if self.selected_files:
                self.options.file_type = FileType.CGMES
                started: bool = self.app.open_file_now(filenames=self.selected_files, options=self.options)
                if started:
                    self.accept()
                else:
                    pass
            else:
                self.app.show_warning_toast(self.tr("Select CGMES files first."))
        else:
            self.accept()
