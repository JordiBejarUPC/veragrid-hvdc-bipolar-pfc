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


class IidmImportDialogue(SimpleImportDialogue):
    """
    Import dialogue for PowSyBl XIIDM (``.xiidm`` / ``.iidm`` / ``.xml``) files.
    """

    def __init__(
        self,
        app: VeraGridMainGUI,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """
        Initialize the IIDM import dialogue.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        SimpleImportDialogue.__init__(
            self,
            app=app,
            title=self.tr("IIDM Import"),
            description=self.tr("Import a PowSyBl XIIDM / IIDM grid file (.xiidm, .iidm, .xml) into VeraGrid."),
            file_filter=self.tr("IIDM (*.xiidm *.iidm *.xml)"),
            file_type=FileType.Iidm,
            icon_path=":/Icons/icons/import.png",
            parent=parent,
        )
