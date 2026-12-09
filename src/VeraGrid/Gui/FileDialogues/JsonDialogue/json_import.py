# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6 import QtWidgets

from VeraGrid.Gui.FileDialogues.simple_file_dialogue import SimpleImportDialogue
from VeraGridEngine.enumerations import FileType

if TYPE_CHECKING:
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI


class JsonImportDialogue(SimpleImportDialogue):
    """
    Import dialogue for Electrical Json V3 (``.ejson3`` / ``.json``) files.
    """

    def __init__(
        self,
        app: VeraGridMainGUI,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """
        Initialize the JSON import dialogue.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        SimpleImportDialogue.__init__(
            self,
            app=app,
            title=self.tr("JSON Import"),
            description=self.tr("Import an Electrical Json V3 file (.ejson3, .json) into VeraGrid."),
            file_filter=self.tr("Electrical Json (*.ejson3 *.json)"),
            file_type=FileType.VeraGrid_json,
            icon_path=":/Icons/icons/json.png",
            parent=parent,
        )
