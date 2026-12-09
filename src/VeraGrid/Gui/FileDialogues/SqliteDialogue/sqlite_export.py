# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6 import QtWidgets

from VeraGrid.Gui.FileDialogues.simple_file_dialogue import SimpleExportDialogue
from VeraGridEngine.enumerations import FileType

if TYPE_CHECKING:
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI


class SqliteExportDialogue(SimpleExportDialogue):
    """
    Export dialogue for VeraGrid SQLite (``.sqlite``) databases.
    """

    def __init__(
        self,
        app: VeraGridMainGUI,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """
        Initialize the SQLite export dialogue.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        SimpleExportDialogue.__init__(
            self,
            app=app,
            title=self.tr("SQLite Export"),
            description=self.tr("Export the active circuit to a VeraGrid SQLite database (.sqlite)."),
            file_filter=self.tr("Sqlite (*.sqlite)"),
            default_extension=".sqlite",
            file_type=FileType.VeraGrid_sqlite,
            icon_path=":/Icons/icons/sqlite.png",
            parent=parent,
        )
