# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6 import QtWidgets

from VeraGrid.Gui.FileDialogues.simple_file_dialogue import SimpleExportDialogue
from VeraGridEngine.Compilers.circuit_to_pgm import PGM_AVAILABLE, PGM_UNAVAILABLE_REASON
from VeraGridEngine.enumerations import FileType

if TYPE_CHECKING:
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI


class PgmExportDialogue(SimpleExportDialogue):
    """
    Export dialogue for Power Grid Model (``.pgm``) files.
    """

    def __init__(
        self,
        app: VeraGridMainGUI,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """
        Initialize the Power Grid Models export dialogue.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        SimpleExportDialogue.__init__(
            self,
            app=app,
            title=self.tr("Power Grid Models Export"),
            description=self.tr("Export the active circuit to a Power Grid Model file (.pgm)."),
            file_filter=self.tr("Power Grid Models (*.pgm)"),
            default_extension=".pgm",
            file_type=FileType.PGM,
            icon_path=":/Icons/icons/pgm.png",
            parent=parent,
        )

    def _on_export(self) -> None:
        """
        Verify PGM availability before running the file export.

        :return: None.
        """
        if PGM_AVAILABLE:
            SimpleExportDialogue._on_export(self)
        else:
            self._app.show_warning_toast(
                self.tr("Power Grid Model unavailable: {reason}").format(reason=PGM_UNAVAILABLE_REASON)
            )
