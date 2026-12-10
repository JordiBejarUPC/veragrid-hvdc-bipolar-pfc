# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import TYPE_CHECKING
from PySide6 import QtGui, QtWidgets
from VeraGrid.Gui.FileDialogues.SymbolicBlocksImportDialogue.symbolic_blocks_import_gui import Ui_Form as Ui_SymbolicBlocksImportDialogue

if TYPE_CHECKING:
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI


class SymbolicBlocksImportDialogue(QtWidgets.QDialog):
    """Present the SymbolicBlocksImportDialogue action."""

    def __init__(self, app: VeraGridMainGUI, parent: QtWidgets.QWidget | None = None) -> None:
        """Initialize the page.

        :param app: Main GUI controller.
        :param parent: Parent widget.
        :return: None.
        """
        QtWidgets.QDialog.__init__(self, parent)
        self.ui: Ui_SymbolicBlocksImportDialogue = Ui_SymbolicBlocksImportDialogue()
        self.ui.setupUi(self)
        self.ui.icon_label.setPixmap(QtGui.QIcon(":/Icons/icons/export_symbolic_file.png").pixmap(24, 24))
        self.setWindowIcon(QtGui.QIcon(":/Icons/icons/export_symbolic_file.png"))
        self.ui.import_button.setIcon(QtGui.QIcon(":/Icons/icons/import.png"))
        self.ui.merge_checkbox.hide()
        self.setWindowTitle(self.tr("Symbolic Blocks Import"))
        self.setModal(True)
        self.ui.title_label.setText(self.tr("Symbolic Blocks Import"))
        self.ui.description_label.setText(self.tr("Import symbolic templates from .vgblock or .veragrid files."))
        self._app: VeraGridMainGUI = app
        self.selected_files: list[str] = list()
        self.ui.browse_button.clicked.connect(self._select_file)
        self.ui.clear_button.clicked.connect(self._clear_files)
        self.ui.import_button.clicked.connect(self._on_import)

    def _select_file(self) -> None:
        """Select a symbolic source.

        :return: None.
        """
        filenames: list[str]
        selected_filter: str
        filenames, selected_filter = QtWidgets.QFileDialog.getOpenFileNames(
            self, self.tr("Select symbolic templates"), self._app.project_directory or "",
            self.tr("Symbolic sources (*.vgblock *.VGBLOCK *.veragrid *.VERAGRID)"),
        )
        if filenames:
            for filename in filenames:
                if filename not in self.selected_files:
                    self.selected_files.append(filename)
                else:
                    pass
            self.ui.path_edit.setText("; ".join(self.selected_files))
            self.ui.path_edit.setToolTip("\n".join(self.selected_files))
        else:
            pass

    def _clear_files(self) -> None:
        """Clear the selected symbolic sources.

        :return: None.
        """
        self.selected_files.clear()
        self.ui.path_edit.clear()
        self.ui.path_edit.setToolTip("")

    def _on_import(self) -> None:
        """Open the template configuration for the selected source.

        :return: None.
        """
        if self.selected_files:
            remaining: list[str] = list()
            for filename in self.selected_files:
                if self._app.import_symbolic_blocks(filename):
                    pass
                else:
                    remaining.append(filename)
            self.selected_files = remaining
            self.ui.path_edit.setText("; ".join(remaining))
            self.ui.path_edit.setToolTip("\n".join(remaining))
            if not remaining:
                self.accept()
            else:
                pass
        else:
            self._app.show_warning_toast(self.tr("Select a symbolic source first."))
