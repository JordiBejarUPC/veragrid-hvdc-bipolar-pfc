# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from typing import TYPE_CHECKING

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QDialog

import VeraGrid.Gui.gui_functions as gf
import VeraGridEngine.Devices.Diagrams.palettes as palettes
from VeraGrid.Gui.Diagrams.DiagramSettings.diagram_settings import Ui_DiagramSettingsWindow

if TYPE_CHECKING:
    from VeraGrid.Gui.Diagrams.SchematicWidget.schematic_widget import SchematicWidget


class DiagramSettingsWindow(QDialog):
    """Settings window owned by one schematic diagram."""

    def __init__(self, editor: "SchematicWidget") -> None:
        """Create controls bound to one schematic editor.

        :param editor: Schematic editor that receives every setting change.
        :return: None.
        """
        QDialog.__init__(self, parent=editor)
        self.editor: SchematicWidget = editor
        self.ui: Ui_DiagramSettingsWindow = Ui_DiagramSettingsWindow()
        self.ui.setupUi(self)
        self.ui.palette_comboBox.setModel(gf.ComboModel(enum_values=list(palettes.Colormaps)))
        self.ui.palette_comboBox.setCurrentIndex(self.ui.palette_comboBox.findData(editor.diagram.palette))
        self.ui.use_schematic_objects_color_checkBox.setChecked(editor.diagram.use_api_colors)
        self.ui.defaultBusVoltageSpinBox.setValue(editor.diagram.default_bus_voltage)
        self.ui.explosion_factor_doubleSpinBox.setValue(editor.expand_factor)
        self.ui.orthogonal_grid_checkBox.setChecked(editor.diagram.orthogonal_grid_enabled)
        self.ui.gridSpacingSpinBox.setValue(editor.diagram.orthogonal_grid_spacing)
        self.ui.palette_comboBox.currentIndexChanged.connect(self.set_palette)
        self.ui.use_schematic_objects_color_checkBox.clicked.connect(self.set_object_colours)
        self.ui.defaultBusVoltageSpinBox.valueChanged.connect(self.set_default_bus_voltage)
        self.ui.explosion_factor_doubleSpinBox.valueChanged.connect(self.set_expansion_factor)
        self.ui.orthogonal_grid_checkBox.toggled.connect(self.set_orthogonal_grid)
        self.ui.gridSpacingSpinBox.valueChanged.connect(self.set_grid_spacing)

    def set_orthogonal_grid(self, enabled: bool) -> None:
        """Toggle the visible grid and snapping for this schematic.

        :param enabled: Whether the grid is enabled.
        :return: None.
        """
        self.editor.set_orthogonal_grid_enabled(enabled)

    def set_grid_spacing(self, spacing: float) -> None:
        """Set the grid spacing in schematic coordinates.

        :param spacing: Distance between neighboring grid points.
        :return: None.
        """
        self.editor.diagram.orthogonal_grid_spacing = spacing
        self.editor.diagram_scene.update()

    def set_palette(self) -> None:
        """Apply the selected palette to the owned schematic diagram.

        :return: None.
        """
        palette: palettes.Colormaps | None = self.ui.palette_comboBox.currentData()
        if palette is not None:
            self.editor.diagram.palette = palette
            with QSignalBlocker(self.editor.palette_comboBox):
                bar_idx: int = self.editor.palette_comboBox.findData(palette)
                if bar_idx >= 0:
                    self.editor.palette_comboBox.setCurrentIndex(bar_idx)
                else:
                    pass
            self.editor.colour_diagram()
        else:
            pass

    def set_object_colours(self) -> None:
        """Update whether schematic graphics use their API-object colours.

        :return: None.
        """
        self.editor.set_use_object_colours(self.ui.use_schematic_objects_color_checkBox.isChecked())

    def set_expansion_factor(self) -> None:
        """Set the distance-expansion factor for the owned schematic.

        :return: None.
        """
        self.editor.expand_factor = self.ui.explosion_factor_doubleSpinBox.value()

    def set_default_bus_voltage(self) -> None:
        """Set the voltage used when creating buses in the owned schematic.

        :return: None.
        """
        self.editor.default_bus_voltage = self.ui.defaultBusVoltageSpinBox.value()
        self.editor.diagram.default_bus_voltage = self.editor.default_bus_voltage
