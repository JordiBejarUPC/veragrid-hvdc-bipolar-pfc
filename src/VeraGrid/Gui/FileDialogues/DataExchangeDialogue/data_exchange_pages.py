# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6 import QtWidgets

from VeraGrid.Gui.FileDialogues.simple_file_dialogue import ActionLauncherPage

if TYPE_CHECKING:
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI


class ResultsExportDialogue(ActionLauncherPage):
    """
    Export page for bundling all available simulation results into a ZIP archive.
    """

    def __init__(self, app: VeraGridMainGUI, parent: QtWidgets.QWidget | None = None) -> None:
        """
        Initialize the simulation results export page.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        ActionLauncherPage.__init__(
            self,
            title=self.tr("Simulation Results Export"),
            description=self.tr("Export all available simulation results into a single ZIP archive (.zip)."),
            button_text=self.tr("Export"),
            icon_path=":/Icons/icons/save.png",
            button_icon_path=":/Icons/icons/savec.png",
            callback=app.export_all,
            parent=parent,
        )


class ProfilesExportDialogue(ActionLauncherPage):
    """
    Export page for device time-series profiles in Excel format.
    """

    def __init__(self, app: VeraGridMainGUI, parent: QtWidgets.QWidget | None = None) -> None:
        """
        Initialize the device profiles export page.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        ActionLauncherPage.__init__(
            self,
            title=self.tr("Device Profiles Export"),
            description=self.tr("Export all device time-series profiles to an Excel workbook (.xlsx)."),
            button_text=self.tr("Export"),
            icon_path=":/Icons/icons/array.png",
            button_icon_path=":/Icons/icons/savec.png",
            callback=app.export_object_profiles,
            parent=parent,
        )


class ContingenciesExportDialogue(ActionLauncherPage):
    """
    Export page for contingencies and contingency groups in JSON format.
    """

    def __init__(self, app: VeraGridMainGUI, parent: QtWidgets.QWidget | None = None) -> None:
        """
        Initialize the contingencies export page.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        ActionLauncherPage.__init__(
            self,
            title=self.tr("Contingencies Export"),
            description=self.tr("Export the circuit contingencies and contingency groups to a JSON file (.json)."),
            button_text=self.tr("Export"),
            icon_path=":/Icons/icons/contingency.png",
            button_icon_path=":/Icons/icons/savec.png",
            callback=app.export_contingencies,
            parent=parent,
        )


class CatalogueExportDialogue(ActionLauncherPage):
    """
    Export page for saving a custom component catalogue.
    """

    def __init__(self, app: VeraGridMainGUI, parent: QtWidgets.QWidget | None = None) -> None:
        """
        Initialize the custom catalogue export page.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        ActionLauncherPage.__init__(
            self,
            title=self.tr("Custom Catalogue Export"),
            description=self.tr("Save the circuit equipment catalogue to a reusable custom catalogue file."),
            button_text=self.tr("Export"),
            icon_path=":/Icons/icons/Catalogue.png",
            button_icon_path=":/Icons/icons/savec.png",
            callback=app.save_custom_catalogue,
            parent=parent,
        )


class ContingenciesImportDialogue(ActionLauncherPage):
    """
    Import page for contingencies and contingency groups from JSON.
    """

    def __init__(self, app: VeraGridMainGUI, parent: QtWidgets.QWidget | None = None) -> None:
        """
        Initialize the contingencies import page.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        ActionLauncherPage.__init__(
            self,
            title=self.tr("Contingencies Import"),
            description=self.tr("Import contingencies and contingency groups from a JSON file (.json)."),
            button_text=self.tr("Import"),
            icon_path=":/Icons/icons/contingency.png",
            button_icon_path=":/Icons/icons/import.png",
            callback=app.import_contingencies,
            parent=parent,
        )


class SymbolicBlocksImportDialogue(ActionLauncherPage):
    """
    Import page for symbolic dynamic block templates.
    """

    def __init__(self, app: VeraGridMainGUI, parent: QtWidgets.QWidget | None = None) -> None:
        """
        Initialize the symbolic blocks import page.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        ActionLauncherPage.__init__(
            self,
            title=self.tr("Symbolic Blocks Import"),
            description=self.tr("Import and register symbolic dynamic block templates into the active circuit."),
            button_text=self.tr("Import"),
            icon_path=":/Icons/icons/import_symbolic.png",
            button_icon_path=":/Icons/icons/import.png",
            callback=app.import_symbolic_blocks,
            parent=parent,
        )


class FmuImportDialogue(ActionLauncherPage):
    """
    Import page for manufacturer FMU dynamic model templates.
    """

    def __init__(self, app: VeraGridMainGUI, parent: QtWidgets.QWidget | None = None) -> None:
        """
        Initialize the FMU import page.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        ActionLauncherPage.__init__(
            self,
            title=self.tr("FMU Model Import"),
            description=self.tr("Import a manufacturer Functional Mock-up Unit (FMU) as a dynamic model template."),
            button_text=self.tr("Import"),
            icon_path=":/Icons/icons/import_models.png",
            button_icon_path=":/Icons/icons/import.png",
            callback=app.import_oem_fmu_model,
            parent=parent,
        )


class NativeDllImportDialogue(ActionLauncherPage):
    """
    Import page for manufacturer IEEE/CIGRE DLL or shared-library models.
    """

    def __init__(self, app: VeraGridMainGUI, parent: QtWidgets.QWidget | None = None) -> None:
        """
        Initialize the IEEE/CIGRE DLL import page.

        :param app: Main VeraGrid GUI controller.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        ActionLauncherPage.__init__(
            self,
            title=self.tr("IEEE / CIGRE DLL Import"),
            description=self.tr("Import a manufacturer-supplied IEEE/CIGRE DLL or shared library dynamic model."),
            button_text=self.tr("Import"),
            icon_path=":/Icons/icons/import_models.png",
            button_icon_path=":/Icons/icons/import.png",
            callback=app.import_oem_manufacturer_native_model,
            parent=parent,
        )
