# SPDX-License-Identifier: MPL-2.0
"""Check selection across folders for CIM and CGMES import pages."""

from pathlib import Path
from zipfile import ZipFile

import pytest
from PySide6 import QtCore, QtWidgets

from VeraGrid.Gui.FileDialogues.CGMESDialogue.cgmes_import import CgmesImportDialogue
from VeraGrid.Gui.FileDialogues.CimDialogue.cim_import import CimImportDialogue
from VeraGridEngine.IO.file_open import FileOpenOptions


class ImportController(QtWidgets.QWidget):
    """Provide the project directory used by file pickers."""

    def __init__(self) -> None:
        """Initialize the controller.

        :return: None.
        """
        QtWidgets.QWidget.__init__(self)
        self.project_directory: str = ""
        self.warning: str = ""

    def show_warning_toast(self, message: str) -> None:
        """Record an import warning.

        :param message: Warning shown to the user.
        :return: None.
        """
        self.warning = message


class PickerSelection(QtCore.QObject):
    """Select one file in the real Qt picker."""

    def __init__(self, app: QtWidgets.QApplication, filename: str) -> None:
        """Store the picker and filename to select.

        :param app: Qt application.
        :param filename: Filename in the picker's current directory.
        :return: None.
        """
        QtCore.QObject.__init__(self)
        self.app: QtWidgets.QApplication = app
        self.filename: str = filename

    @QtCore.Slot()
    def select(self) -> None:
        """Complete the active file picker.

        :return: None.
        """
        dialog: QtWidgets.QWidget | None = self.app.activeModalWidget()
        if isinstance(dialog, QtWidgets.QFileDialog):
            field: QtWidgets.QLineEdit | None = dialog.findChild(QtWidgets.QLineEdit, "fileNameEdit")
            if field is not None:
                field.setText(self.filename)
                dialog.accept()
            else:
                dialog.reject()
        else:
            pass

    @QtCore.Slot()
    def confirm_clear(self) -> None:
        """Confirm removal of all selected CGMES files.

        :return: None.
        """
        dialog: QtWidgets.QWidget | None = self.app.activeModalWidget()
        if isinstance(dialog, QtWidgets.QMessageBox):
            dialog.button(QtWidgets.QMessageBox.StandardButton.Yes).click()
        else:
            pass


@pytest.mark.parametrize("is_cgmes", [True, False])
def test_select_files_from_multiple_folders(
        qt_app: QtWidgets.QApplication, tmp_path: Path, is_cgmes: bool) -> None:
    """Accumulate selections, avoid duplicates and clear the list.

    :param qt_app: Qt application.
    :param tmp_path: Temporary directory for two selected files.
    :param is_cgmes: Select the CGMES page instead of CIM.
    :return: None.
    """
    controller: ImportController = ImportController()
    if is_cgmes:
        dialogue = CgmesImportDialogue(app=controller, options=FileOpenOptions(), select_files=True)
        browse: QtWidgets.QPushButton = dialogue.ui.selectFilesButton
        clear: QtWidgets.QPushButton = dialogue.ui.clearFilesButton
    else:
        dialogue = CimImportDialogue(app=controller)
        browse = dialogue.ui.browse_button
        clear = dialogue.ui.clear_button
    dialogue.show()
    first: Path = tmp_path / "first" / "one.xml"
    second: Path = tmp_path / "second" / "two.xml"
    for path in (first, second):
        path.parent.mkdir()
        path.touch()
    for path in (first, second, first):
        controller.project_directory = str(path.parent)
        selection: PickerSelection = PickerSelection(qt_app, path.name)
        QtCore.QTimer.singleShot(100, selection.select)
        browse.click()
    assert dialogue.selected_files == [str(first), str(second)]
    if is_cgmes:
        QtCore.QTimer.singleShot(0, selection.confirm_clear)
    else:
        pass
    clear.click()
    assert not dialogue.selected_files


def test_cim_rejects_duplicate_xml_names(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Prevent the CIM reader from silently overwriting one selected XML file.

    :param qt_app: Qt application.
    :param tmp_path: Temporary directory containing the selections.
    :return: None.
    """
    controller: ImportController = ImportController()
    dialogue: CimImportDialogue = CimImportDialogue(app=controller)
    dialogue.selected_files = [str(tmp_path / "first" / "model.xml"), str(tmp_path / "second" / "model.xml")]
    dialogue.show()
    dialogue.ui.import_button.click()
    assert controller.warning == dialogue.tr("CIM XML files must have different names, even when selected from different folders.")
    assert dialogue.isVisible()


def test_cim_rejects_duplicate_xml_in_archives(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Prevent XML files in different ZIPs from replacing each other.

    :param qt_app: Qt application.
    :param tmp_path: Temporary directory for the ZIP archives.
    :return: None.
    """
    controller: ImportController = ImportController()
    dialogue: CimImportDialogue = CimImportDialogue(app=controller)
    archives: list[Path] = [tmp_path / "first.zip", tmp_path / "second.zip"]
    for path in archives:
        with ZipFile(path, 'w') as archive:
            archive.writestr('folder/model.xml', '<model/>')
    dialogue.selected_files = [str(path) for path in archives]
    dialogue.show()
    dialogue.ui.import_button.click()
    assert controller.warning == dialogue.tr("Selected CIM files contain XML entries with the same path. Choose files with distinct XML paths.")
    assert dialogue.isVisible()


def test_cim_warns_about_uppercase_xml_in_archive(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Keep the dialog open when an archive contains XML the reader would ignore.

    :param qt_app: Qt application.
    :param tmp_path: Temporary directory for the ZIP archive.
    :return: None.
    """
    controller: ImportController = ImportController()
    dialogue: CimImportDialogue = CimImportDialogue(app=controller)
    path: Path = tmp_path / 'model.zip'
    with ZipFile(path, 'w') as archive:
        archive.writestr('equipment.xml', '<model/>')
        archive.writestr('topology.XML', '<model/>')
    dialogue.selected_files = [str(path)]
    dialogue.show()
    dialogue.ui.import_button.click()
    assert controller.warning == dialogue.tr("CIM ZIP archives must use the lowercase .xml extension for every XML file.")
    assert dialogue.isVisible()


def test_cim_rejects_archive_without_xml(qt_app: QtWidgets.QApplication, tmp_path: Path) -> None:
    """Avoid replacing the circuit with an empty import from an unrelated ZIP.

    :param qt_app: Qt application.
    :param tmp_path: Temporary directory for the ZIP archive.
    :return: None.
    """
    controller: ImportController = ImportController()
    dialogue: CimImportDialogue = CimImportDialogue(app=controller)
    path: Path = tmp_path / 'empty.zip'
    with ZipFile(path, 'w') as archive:
        archive.writestr('readme.txt', 'No model')
    dialogue.selected_files = [str(path)]
    dialogue.show()
    dialogue.ui.import_button.click()
    assert str(path) in controller.warning
    assert dialogue.isVisible()
