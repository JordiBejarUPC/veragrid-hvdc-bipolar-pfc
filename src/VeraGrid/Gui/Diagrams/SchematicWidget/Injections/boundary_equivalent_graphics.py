# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations
from typing import TYPE_CHECKING
from PySide6 import QtWidgets
from VeraGrid.Gui.Diagrams.generic_graphics import ExternalGridSymbol
from VeraGrid.Gui.gui_functions import translate_context_menu_text
from VeraGridEngine.Devices.Injections.boundary_equivalent import BoundaryEquivalent
from VeraGrid.Gui.Diagrams.SchematicWidget.Injections.injections_template_graphics import InjectionTemplateGraphicItem

if TYPE_CHECKING:
    from VeraGrid.Gui.Diagrams.SchematicWidget.schematic_widget import SchematicWidget


class BoundaryEquivalentGraphicItem(InjectionTemplateGraphicItem):
    """
    BoundaryEquivalent graphic item.
    """

    def __init__(self, parent, api_obj: BoundaryEquivalent, editor: SchematicWidget, draw_labels: bool = True):
        """
        Initialize a BoundaryEquivalentGraphicItem.

        :param parent: Parent bus graphic item.
        :param api_obj: BoundaryEquivalent API object.
        :param editor: SchematicWidget editor.
        :param draw_labels: Draw labels flag.
        """
        InjectionTemplateGraphicItem.__init__(
            self,
            parent=parent,
            api_obj=api_obj,
            editor=editor,
            device_type_name="boundary equivalent",
            w=40,
            h=40,
            draw_labels=draw_labels,
        )
        self.set_glyph(glyph=ExternalGridSymbol(self, h=40, w=40))

    @property
    def api_object(self) -> BoundaryEquivalent:
        return self._api_object

    def contextMenuEvent(self, event: QtWidgets.QGraphicsSceneContextMenuEvent) -> None:
        """
        Display context menu.

        :param event: Graphics scene context menu event.
        """
        if self.api_object is not None:
            menu = self.get_base_context_menu()
            menu.addSection(translate_context_menu_text("Boundary equivalent"))
            menu.exec(event.screenPos())
        else:
            self.editor.gui.show_error_toast("The graphic has no API object!")
