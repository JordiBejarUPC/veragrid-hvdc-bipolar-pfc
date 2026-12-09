# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import os
from typing import Callable, TYPE_CHECKING

from PySide6 import QtCore, QtGui, QtWidgets

from VeraGridEngine.IO.file_open import FileOpenOptions
from VeraGridEngine.IO.file_save import FileSavingOptions
from VeraGridEngine.enumerations import FileType

if TYPE_CHECKING:
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI


def add_dialogue_header(
    widget: QtWidgets.QWidget,
    title: str,
    icon_path: str,
) -> None:
    """
    Prepend a standardized 24x24 icon, bold title, and horizontal divider to a page widget.

    :param widget: Target dialogue or page widget.
    :param title: Header title text.
    :param icon_path: Qt resource icon path.
    :return: None.
    """
    header_container: QtWidgets.QWidget = QtWidgets.QWidget(widget)
    container_layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(header_container)
    container_layout.setContentsMargins(0, 0, 0, 4)
    container_layout.setSpacing(6)

    header_layout: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
    icon_label: QtWidgets.QLabel = QtWidgets.QLabel(header_container)
    icon_label.setPixmap(QtGui.QIcon(icon_path).pixmap(24, 24))
    icon_label.setFixedSize(24, 24)
    header_layout.addWidget(icon_label)

    title_label: QtWidgets.QLabel = QtWidgets.QLabel(title, header_container)
    title_font: QtGui.QFont = title_label.font()
    title_font.setPointSize(13)
    title_font.setBold(True)
    title_label.setFont(title_font)
    header_layout.addWidget(title_label)
    header_layout.addStretch()
    container_layout.addLayout(header_layout)

    divider: QtWidgets.QFrame = QtWidgets.QFrame(header_container)
    divider.setFrameShape(QtWidgets.QFrame.Shape.HLine)
    divider.setFrameShadow(QtWidgets.QFrame.Shadow.Sunken)
    container_layout.addWidget(divider)

    if isinstance(widget, QtWidgets.QMainWindow):
        central: QtWidgets.QWidget | None = widget.centralWidget()
        if central is not None:
            central_layout: QtWidgets.QLayout | None = central.layout()
            if isinstance(central_layout, QtWidgets.QBoxLayout):
                central_layout.insertWidget(0, header_container)
            else:
                pass
        else:
            pass
    else:
        layout: QtWidgets.QLayout | None = widget.layout()
        if isinstance(layout, QtWidgets.QBoxLayout):
            layout.insertWidget(0, header_container)
        else:
            pass


def create_bottom_button_frame(
    parent: QtWidgets.QWidget,
    button: QtWidgets.QPushButton,
    button_text: str,
    icon_path: str,
) -> QtWidgets.QFrame:
    """
    Wrap an action button in a borderless frame with a left spacer so it sits on the right.

    :param parent: Parent widget owning the frame.
    :param button: Action button to place inside the frame.
    :param button_text: Unified label text for the button.
    :param icon_path: Qt resource icon path for the button.
    :return: Configured borderless QFrame containing the right-aligned button.
    """
    button.setText(button_text)
    button.setIcon(QtGui.QIcon(icon_path))

    button_frame: QtWidgets.QFrame = QtWidgets.QFrame(parent)
    button_frame.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    button_frame.setFrameShadow(QtWidgets.QFrame.Shadow.Plain)

    frame_layout: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout(button_frame)
    frame_layout.setContentsMargins(0, 0, 0, 0)
    frame_layout.addStretch(1)
    frame_layout.addWidget(button)
    return button_frame


def place_button_at_bottom_right(
    page_widget: QtWidgets.QWidget,
    button: QtWidgets.QPushButton,
    button_text: str,
    icon_path: str,
) -> None:
    """
    Move an existing button into a borderless bottom-right frame below a vertical spacer.

    :param page_widget: Dialogue or page widget containing the button.
    :param button: Existing QPushButton to standardize and reposition.
    :param button_text: Unified label text for the button.
    :param icon_path: Qt resource icon path for the button.
    :return: None.
    """
    button_frame: QtWidgets.QFrame = create_bottom_button_frame(
        parent=page_widget,
        button=button,
        button_text=button_text,
        icon_path=icon_path,
    )
    layout: QtWidgets.QLayout | None = page_widget.layout()
    if isinstance(layout, QtWidgets.QBoxLayout):
        layout.addStretch(1)
        layout.addWidget(button_frame)
    else:
        pass


class SimpleExportDialogue(QtWidgets.QDialog):
    """
    Reusable export page/dialogue for formats that write directly to a target file.
    """

    def __init__(
        self,
        app: VeraGridMainGUI,
        title: str,
        description: str,
        file_filter: str,
        default_extension: str,
        file_type: FileType,
        icon_path: str,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """
        Initialize a file-export dialogue for a specific :class:`FileType`.

        :param app: Main VeraGrid GUI controller.
        :param title: Display title for the page header.
        :param description: Short explanation of the exported format.
        :param file_filter: Qt file filter string (e.g. ``"CIM (*.xml)"``).
        :param default_extension: Extension appended when omitted (e.g. ``".xml"``).
        :param file_type: Target :class:`FileType` passed to :class:`FileSavingOptions`.
        :param icon_path: Qt resource icon path shown in the header.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        QtWidgets.QDialog.__init__(self, parent)
        self.setWindowTitle(title)
        self.setModal(True)

        self._app: VeraGridMainGUI = app
        self._file_filter: str = file_filter
        self._default_extension: str = default_extension
        self._file_type: FileType = file_type

        layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        add_dialogue_header(widget=self, title=title, icon_path=icon_path)

        desc_label: QtWidgets.QLabel = QtWidgets.QLabel(description, self)
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)

        path_layout: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.path_edit: QtWidgets.QLineEdit = QtWidgets.QLineEdit(self)
        self.path_edit.setPlaceholderText(self.tr("Select output file..."))
        path_layout.addWidget(self.path_edit)

        self.browse_button: QtWidgets.QPushButton = QtWidgets.QPushButton(self.tr("Browse..."), self)
        self.browse_button.clicked.connect(self._on_browse)
        path_layout.addWidget(self.browse_button)
        layout.addLayout(path_layout)

        layout.addStretch(1)

        self.export_button: QtWidgets.QPushButton = QtWidgets.QPushButton(self.tr("Export"), self)
        self.export_button.clicked.connect(self._on_export)
        layout.addWidget(
            create_bottom_button_frame(
                parent=self,
                button=self.export_button,
                button_text=self.tr("Export"),
                icon_path=":/Icons/icons/savec.png",
            )
        )

    def _default_output_path(self) -> str:
        """
        Build a default output path from the active project directory and grid name.

        :return: Suggested file path without forcing an extension.
        """
        project_dir: str = self._app.project_directory if self._app.project_directory is not None else ""
        grid_name: str = self._app.settings_window.get_grid_name()
        return os.path.join(project_dir, grid_name)

    def _on_browse(self) -> None:
        """
        Open a save-file dialog and populate the output path line edit.

        :return: None.
        """
        suggested: str = self.path_edit.text().strip() or self._default_output_path()
        filename: str
        _selected: str
        filename, _selected = QtWidgets.QFileDialog.getSaveFileName(
            self,
            self.windowTitle(),
            suggested,
            self._file_filter,
        )
        if filename != "":
            self.path_edit.setText(filename)
        else:
            pass

    def _on_export(self) -> None:
        """
        Validate the destination path and trigger the circuit export on the main window.

        :return: None.
        """
        filename: str = self.path_edit.text().strip()
        if filename == "":
            self._on_browse()
            filename = self.path_edit.text().strip()
        else:
            pass

        if filename != "":
            name: str
            ext: str
            name, ext = os.path.splitext(filename)
            if ext == "":
                filename = name + self._default_extension
            else:
                pass
            self._app.file_name = filename
            self._app.save_file_now(
                filename=filename,
                type_selected=self._file_filter,
                options=FileSavingOptions(
                    file_type=self._file_type,
                    scn_idx=self._app.database_tab.get_time_series_scn_idx(),
                ),
            )
            self.accept()
        else:
            pass


class SimpleImportDialogue(QtWidgets.QDialog):
    """
    Reusable import page/dialogue for formats opened via :class:`FileOpenOptions`.
    """

    def __init__(
        self,
        app: VeraGridMainGUI,
        title: str,
        description: str,
        file_filter: str,
        file_type: FileType,
        icon_path: str,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """
        Initialize a file-import dialogue for a specific :class:`FileType`.

        :param app: Main VeraGrid GUI controller.
        :param title: Display title for the page header.
        :param description: Short explanation of the imported format.
        :param file_filter: Qt file filter string.
        :param file_type: Source :class:`FileType` assigned to :class:`FileOpenOptions`.
        :param icon_path: Qt resource icon path shown in the header.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        QtWidgets.QDialog.__init__(self, parent)
        self.setWindowTitle(title)
        self.setModal(True)

        self._app: VeraGridMainGUI = app
        self._file_filter: str = file_filter
        self._file_type: FileType = file_type

        layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        add_dialogue_header(widget=self, title=title, icon_path=icon_path)

        desc_label: QtWidgets.QLabel = QtWidgets.QLabel(description, self)
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)

        path_layout: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.path_edit: QtWidgets.QLineEdit = QtWidgets.QLineEdit(self)
        self.path_edit.setPlaceholderText(self.tr("Select input file..."))
        path_layout.addWidget(self.path_edit)

        self.browse_button: QtWidgets.QPushButton = QtWidgets.QPushButton(self.tr("Browse..."), self)
        self.browse_button.clicked.connect(self._on_browse)
        path_layout.addWidget(self.browse_button)
        layout.addLayout(path_layout)

        self.merge_checkbox: QtWidgets.QCheckBox = QtWidgets.QCheckBox(
            self.tr("Merge into current circuit instead of replacing it"),
            self,
        )
        layout.addWidget(self.merge_checkbox)

        layout.addStretch(1)

        self.import_button: QtWidgets.QPushButton = QtWidgets.QPushButton(self.tr("Import"), self)
        self.import_button.clicked.connect(self._on_import)
        layout.addWidget(
            create_bottom_button_frame(
                parent=self,
                button=self.import_button,
                button_text=self.tr("Import"),
                icon_path=":/Icons/icons/import.png",
            )
        )

    def _on_browse(self) -> None:
        """
        Open a file-picker dialog and populate the input path line edit.

        :return: None.
        """
        project_dir: str = self._app.project_directory if self._app.project_directory is not None else ""
        filename: str
        _selected: str
        filename, _selected = QtWidgets.QFileDialog.getOpenFileName(
            self,
            self.windowTitle(),
            project_dir,
            self._file_filter,
        )
        if filename != "":
            self.path_edit.setText(filename)
        else:
            pass

    def _on_import(self) -> None:
        """
        Validate the selected input file and start the threaded file-open workflow.

        :return: None.
        """
        filename: str = self.path_edit.text().strip()
        if filename == "":
            self._on_browse()
            filename = self.path_edit.text().strip()
        else:
            pass

        if filename != "":
            options: FileOpenOptions = FileOpenOptions(file_type=self._file_type)
            post_fn: Callable[[], None] | None = (
                self._app.post_import_circuit if self.merge_checkbox.isChecked() else None
            )
            self._app.open_file_threaded(
                file_name=filename,
                post_function=post_fn,
                options=options,
            )
            self.accept()
        else:
            pass


class ActionLauncherPage(QtWidgets.QDialog):
    """
    Page wrapper that presents a header, description, and action button for an existing workflow.
    """

    def __init__(
        self,
        title: str,
        description: str,
        button_text: str,
        icon_path: str,
        button_icon_path: str,
        callback: Callable[[], None],
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """
        Initialize an action-launcher page for the import or export shell.

        :param title: Page header title.
        :param description: Explanatory text describing what the workflow imports or exports.
        :param button_text: Label of the primary action button.
        :param icon_path: Qt resource icon path shown in the header.
        :param button_icon_path: Qt resource icon path shown on the primary button.
        :param callback: Zero-argument callback executed when the user clicks the button.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        QtWidgets.QDialog.__init__(self, parent)
        self.setWindowTitle(title)
        self.setModal(True)

        self._callback: Callable[[], None] = callback

        layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        add_dialogue_header(widget=self, title=title, icon_path=icon_path)

        desc_label: QtWidgets.QLabel = QtWidgets.QLabel(description, self)
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)

        layout.addStretch(1)

        self.launch_button: QtWidgets.QPushButton = QtWidgets.QPushButton(button_text, self)
        self.launch_button.clicked.connect(self._on_launch)
        layout.addWidget(
            create_bottom_button_frame(
                parent=self,
                button=self.launch_button,
                button_text=button_text,
                icon_path=button_icon_path,
            )
        )

    def _on_launch(self) -> None:
        """
        Invoke the bound workflow callback and accept the shell dialog.

        :return: None.
        """
        self._callback()
        self.accept()
