# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import TYPE_CHECKING
from PySide6 import QtGui, QtWidgets
from VeraGrid.Gui.FileDialogues.NativeDllImportDialogue.native_dll_import_gui import Ui_Form as Ui_NativeDllImportDialogue

if TYPE_CHECKING:
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI


class NativeDllImportDialogue(QtWidgets.QDialog):
    """Present the NativeDllImportDialogue action."""

    def __init__(self, app: VeraGridMainGUI, parent: QtWidgets.QWidget | None = None) -> None:
        """Initialize the page.

        :param app: Main GUI controller.
        :param parent: Parent widget.
        :return: None.
        """
        QtWidgets.QDialog.__init__(self, parent)
        self.ui: Ui_NativeDllImportDialogue = Ui_NativeDllImportDialogue()
        self.ui.setupUi(self)
        self.ui.icon_label.setPixmap(QtGui.QIcon(":/Icons/icons/ieee_cigre_file.png").pixmap(24, 24))
        self.setWindowIcon(QtGui.QIcon(":/Icons/icons/ieee_cigre_file.png"))
        self.ui.import_button.setIcon(QtGui.QIcon(":/Icons/icons/import.png"))
        self.ui.merge_checkbox.hide()
        self.setWindowTitle(self.tr("IEEE / CIGRE DLL Import"))
        self.setModal(True)
        self.ui.title_label.setText(self.tr("IEEE / CIGRE DLL Import"))
        self.ui.description_label.setText(self.tr("Import manufacturer dynamic models for Windows (.dll) or Linux (.so)."))
        self._app: VeraGridMainGUI = app
        self.selected_files: list[str] = list()
        self.ui.browse_button.clicked.connect(self._select_file)
        self.ui.clear_button.clicked.connect(self._clear_files)
        self.ui.import_button.clicked.connect(self._on_import)

    def _select_file(self) -> None:
        """Select a native model library.

        :return: None.
        """
        filenames: list[str]
        selected_filter: str
        filenames, selected_filter = QtWidgets.QFileDialog.getOpenFileNames(
            self, self.tr("Select manufacturer library"), self._app.project_directory or "",
            self.tr("Native libraries (*.dll *.DLL *.so *.SO)"),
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
        """Clear the selected native libraries.

        :return: None.
        """
        self.selected_files.clear()
        self.ui.path_edit.clear()
        self.ui.path_edit.setToolTip("")

    def _on_import(self) -> None:
        """Qualify and import the selected native library.

        :return: None.
        """
        if self.selected_files:
            remaining: list[str] = list()
            for filename in self.selected_files:
                if self._app.import_oem_manufacturer_native_model(file_name=filename):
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
            self._app.show_warning_toast(self.tr("Select a native library first."))
