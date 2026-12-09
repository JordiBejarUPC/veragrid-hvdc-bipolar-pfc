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


class ScenarioExportDialogue(SimpleExportDialogue):
    """
    Export dialogue for single-scenario VeraGrid (``.veragrid``) files.
    """

    def __init__(
        self,
        app: VeraGridMainGUI,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """
        Initialize the VeraGrid scenario export dialogue.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        SimpleExportDialogue.__init__(
            self,
            app=app,
            title=self.tr("VeraGrid Scenario Export"),
            description=self.tr("Export the selected stochastic scenario to a standalone .veragrid file."),
            file_filter=self.tr("VeraGrid (*.veragrid)"),
            default_extension=".veragrid",
            file_type=FileType.VeraGridScenario,
            icon_path=":/Program icon/icons/VeraGrid_icon.png",
            parent=parent,
        )
