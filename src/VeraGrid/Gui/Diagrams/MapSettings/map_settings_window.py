# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from typing import TYPE_CHECKING

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QCheckBox, QDialog, QGroupBox, QVBoxLayout

import VeraGrid.Gui.gui_functions as gf
import VeraGridEngine.Devices.Diagrams.palettes as palettes
from VeraGrid.Gui.Diagrams.MapSettings.map_settings import Ui_MapSettingsWindow
from VeraGrid.Gui.Diagrams.MapWidget.Tiles.TileProviders.openfreemap import OpenFreeMapTiles
from VeraGrid.Gui.Diagrams.MapWidget.Tiles.tiles import Tiles
from VeraGrid.Gui.Diagrams.MapWidget.Tiles.vector_tile_renderer import MapLayer, MapStyle

if TYPE_CHECKING:
    from VeraGrid.Gui.Diagrams.MapWidget.grid_map_widget import GridMapWidget


class MapSettingsWindow(QDialog):
    """Settings window owned by one map diagram."""

    def __init__(self, editor: "GridMapWidget") -> None:
        """Create controls bound to one map editor.

        :param editor: Map editor that receives every setting change.
        :return: None.
        """
        QDialog.__init__(self, parent=editor)
        self.editor: GridMapWidget = editor
        self.ui: Ui_MapSettingsWindow = Ui_MapSettingsWindow()
        self.ui.setupUi(self)
        self.layers_group: QGroupBox = QGroupBox(self.tr('Map layers'), self)
        layers_layout: QVBoxLayout = QVBoxLayout(self.layers_group)
        self.layer_checkboxes: list[tuple[MapLayer, QCheckBox]] = list()
        for layer, title in ((MapLayer.Land, self.tr('Land cover')),
                             (MapLayer.Water, self.tr('Water')),
                             (MapLayer.Buildings, self.tr('Buildings')),
                             (MapLayer.Roads, self.tr('Roads')),
                             (MapLayer.Borders, self.tr('Borders')),
                             (MapLayer.Labels, self.tr('Labels')),
                             (MapLayer.Maritime, self.tr('Maritime routes and borders'))):
            checkbox: QCheckBox = QCheckBox(title, self.layers_group)
            layers_layout.addWidget(checkbox)
            self.layer_checkboxes.append((layer, checkbox))
            checkbox.toggled.connect(self.set_layers)
        self.ui.verticalLayout.addWidget(self.layers_group)
        self.update_layer_controls()
        self.ui.palette_comboBox.setModel(gf.ComboModel(enum_values=list(palettes.Colormaps)))
        self.ui.palette_comboBox.setCurrentIndex(self.ui.palette_comboBox.findData(editor.diagram.palette))
        self.ui.min_branch_size_spinBox.setDecimals(6)
        self.ui.max_branch_size_spinBox.setDecimals(6)
        self.ui.min_node_size_spinBox.setDecimals(6)
        self.ui.max_node_size_spinBox.setDecimals(6)
        self.ui.arrow_size_size_spinBox.setDecimals(6)
        self.ui.min_branch_size_spinBox.setValue(editor.diagram.min_branch_width)
        self.ui.max_branch_size_spinBox.setValue(editor.diagram.max_branch_width)
        self.ui.min_node_size_spinBox.setValue(editor.diagram.min_bus_width)
        self.ui.max_node_size_spinBox.setValue(editor.diagram.max_bus_width)
        self.ui.arrow_size_size_spinBox.setValue(editor.diagram.arrow_size)
        self.ui.branch_width_based_on_flow_checkBox.setChecked(editor.diagram.use_flow_based_width)
        self.ui.palette_comboBox.currentIndexChanged.connect(self.set_palette)
        self.ui.redraw_pushButton.clicked.connect(self.redraw)
        self.ui.min_branch_size_spinBox.valueChanged.connect(self.set_sizes)
        self.ui.max_branch_size_spinBox.valueChanged.connect(self.set_sizes)
        self.ui.min_node_size_spinBox.valueChanged.connect(self.set_sizes)
        self.ui.max_node_size_spinBox.valueChanged.connect(self.set_sizes)
        self.ui.arrow_size_size_spinBox.valueChanged.connect(self.set_sizes)
        self.ui.branch_width_based_on_flow_checkBox.clicked.connect(self.set_sizes)

    def update_layer_controls(self) -> None:
        """Reflect this map's layer settings and the selected provider.

        :return: None.
        """
        source: Tiles = self.editor.map.tile_src
        self.layers_group.setEnabled(isinstance(source, OpenFreeMapTiles))
        if isinstance(source, OpenFreeMapTiles):
            self.layers_group.setToolTip('')
        else:
            self.layers_group.setToolTip(self.tr('Layer selection is unavailable for raster maps.'))
        for layer, checkbox in self.layer_checkboxes:
            with QSignalBlocker(checkbox):
                checkbox.setChecked(bool(MapLayer(self.editor.diagram.map_layers) & layer))
            if isinstance(source, OpenFreeMapTiles):
                checkbox.setEnabled(source.style == MapStyle.Colour or layer not in (MapLayer.Land, MapLayer.Buildings))
                if source.style != MapStyle.Colour and layer in (MapLayer.Land, MapLayer.Buildings):
                    checkbox.setToolTip(self.tr('This layer is not drawn in the selected map style.'))
                else:
                    checkbox.setToolTip('')
            else:
                checkbox.setEnabled(False)

    def set_layers(self) -> None:
        """Apply the checked vector-layer groups to this map.

        :return: None.
        """
        layers: MapLayer = MapLayer(0)
        for layer, checkbox in self.layer_checkboxes:
            if checkbox.isChecked():
                layers |= layer
            else:
                pass
        self.editor.set_map_layers(layers)

    def set_palette(self) -> None:
        """Apply the selected palette to the owned map diagram.

        :return: None.
        """
        palette: palettes.Colormaps | None = self.ui.palette_comboBox.currentData()
        if palette is not None:
            self.editor.diagram.palette = palette
            self.editor.gui.colour_diagrams()
        else:
            pass

    def set_sizes(self) -> None:
        """Apply graphic-size controls to the owned map diagram.

        :return: None.
        """
        self.editor.set_size_constraints(use_flow_based_width=self.ui.branch_width_based_on_flow_checkBox.isChecked(),
                                         min_branch_width=self.ui.min_branch_size_spinBox.value(),
                                         max_branch_width=self.ui.max_branch_size_spinBox.value(),
                                         min_bus_width=self.ui.min_node_size_spinBox.value(),
                                         max_bus_width=self.ui.max_node_size_spinBox.value(),
                                         arrow_size=self.ui.arrow_size_size_spinBox.value())

    def set_country_preset(self) -> None:
        """Set country-scale drawing sizes.

        :return: None.
        """
        self.set_preset(min_node=2.0, max_node=8.0, min_branch=1.0, max_branch=3.0, arrow=1.5)

    def set_region_preset(self) -> None:
        """Set region-scale drawing sizes.

        :return: None.
        """
        self.set_preset(min_node=1.0, max_node=2.0, min_branch=0.1, max_branch=0.2, arrow=0.15)

    def set_municipality_preset(self) -> None:
        """Set municipality-scale drawing sizes.

        :return: None.
        """
        self.set_preset(min_node=0.1, max_node=0.2, min_branch=0.01, max_branch=0.02, arrow=0.015)

    def set_street_preset(self) -> None:
        """Set street-scale drawing sizes.

        :return: None.
        """
        self.set_preset(min_node=0.01, max_node=0.02, min_branch=0.001, max_branch=0.002, arrow=0.0015)

    def set_preset(self, min_node: float, max_node: float, min_branch: float, max_branch: float, arrow: float) -> None:
        """Set every size control for one map scale preset.

        :param min_node: Minimum node size.
        :param max_node: Maximum node size.
        :param min_branch: Minimum branch size.
        :param max_branch: Maximum branch size.
        :param arrow: Branch-arrow size.
        :return: None.
        """
        self.ui.min_node_size_spinBox.setValue(min_node)
        self.ui.max_node_size_spinBox.setValue(max_node)
        self.ui.min_branch_size_spinBox.setValue(min_branch)
        self.ui.max_branch_size_spinBox.setValue(max_branch)
        self.ui.arrow_size_size_spinBox.setValue(arrow)

    def redraw(self) -> None:
        """Redraw the owned map using its current graphics settings.

        :return: None.
        """
        self.editor.gui.redraw_current_diagram()
