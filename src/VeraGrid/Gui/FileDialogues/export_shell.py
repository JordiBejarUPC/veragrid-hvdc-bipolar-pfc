# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import Any, Dict, List, Tuple, TYPE_CHECKING

from PySide6 import QtCore, QtGui, QtWidgets

from VeraGrid.Gui.FileDialogues.CGMESDialogue.cgmes_export import CgmesExportDialogue
from VeraGrid.Gui.FileDialogues.CimDialogue.cim_export import CimExportDialogue
from VeraGrid.Gui.FileDialogues.ResultsExportDialogue.results_export import ResultsExportDialogue
from VeraGrid.Gui.FileDialogues.ProfilesExportDialogue.profiles_export import ProfilesExportDialogue
from VeraGrid.Gui.FileDialogues.ContingenciesExportDialogue.contingencies_export import ContingenciesExportDialogue
from VeraGrid.Gui.FileDialogues.CatalogueExportDialogue.catalogue_export import CatalogueExportDialogue
from VeraGrid.Gui.FileDialogues.DgsDialogue.dgs_export import DgsExportDialogue
from VeraGrid.Gui.FileDialogues.ExcelDialogue.excel_export import ExcelExportDialogue
from VeraGrid.Gui.FileDialogues.H5Dialogue.h5_export import H5ExportDialogue
from VeraGrid.Gui.FileDialogues.JsonDialogue.json_export import JsonExportDialogue
from VeraGrid.Gui.FileDialogues.MatpowerDialogue.matpower_export import MatpowerExportDialogue
from VeraGrid.Gui.FileDialogues.PgmDialogue.pgm_export import PgmExportDialogue
from VeraGrid.Gui.FileDialogues.PsseDialogue.psse_export import PsseExportDialogue
from VeraGrid.Gui.FileDialogues.ScenarioDialogue.scenario_export import ScenarioExportDialogue
from VeraGrid.Gui.FileDialogues.SqliteDialogue.sqlite_export import SqliteExportDialogue
from VeraGrid.Gui.FileDialogues.UcteDialogue.ucte_export import UcteExportDialogue
from VeraGrid.Gui.FileDialogues.export_shell_ui import Ui_ExportShell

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

class ExportShell(QtWidgets.QDialog):
    """
    Tree-navigated shell hosting all export-related file dialogues.
    """

    def __init__(
        self,
        app: VeraGridMainGUI,
        initial_page: str | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """
        Initialize the export shell, embed all export dialogue pages, and bind tree navigation.

        :param app: Main VeraGrid GUI controller.
        :param initial_page: Optional page title to select initially.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        QtWidgets.QDialog.__init__(self, parent)
        self.ui: Ui_ExportShell = Ui_ExportShell()
        self.ui.setupUi(self)
        self.setModal(True)

        self._app: VeraGridMainGUI = app

        # Grid format dialogues
        self.cgmes_dialogue: CgmesExportDialogue = CgmesExportDialogue(app=self._app)
        self.cim_dialogue: CimExportDialogue = CimExportDialogue(app=self._app, parent=self)
        self.psse_dialogue: PsseExportDialogue = PsseExportDialogue(app=self._app)
        self.dgs_dialogue: DgsExportDialogue = DgsExportDialogue(app=self._app)
        self.matpower_dialogue: MatpowerExportDialogue = MatpowerExportDialogue(app=self._app)
        self.ucte_dialogue: UcteExportDialogue = UcteExportDialogue(app=self._app)
        self.pgm_dialogue: PgmExportDialogue = PgmExportDialogue(app=self._app, parent=self)

        # VeraGrid native/exchange format dialogues
        self.json_dialogue: JsonExportDialogue = JsonExportDialogue(app=self._app, parent=self)
        self.h5_dialogue: H5ExportDialogue = H5ExportDialogue(app=self._app, parent=self)
        self.excel_dialogue: ExcelExportDialogue = ExcelExportDialogue(app=self._app, parent=self)
        self.sqlite_dialogue: SqliteExportDialogue = SqliteExportDialogue(app=self._app, parent=self)
        self.scenario_dialogue: ScenarioExportDialogue = ScenarioExportDialogue(app=self._app, parent=self)

        # Data & results export dialogues
        self.results_dialogue: ResultsExportDialogue = ResultsExportDialogue(app=self._app, parent=self)
        self.profiles_dialogue: ProfilesExportDialogue = ProfilesExportDialogue(app=self._app, parent=self)
        self.contingencies_dialogue: ContingenciesExportDialogue = ContingenciesExportDialogue(app=self._app, parent=self)
        self.catalogue_dialogue: CatalogueExportDialogue = CatalogueExportDialogue(app=self._app, parent=self)

        self._page_entries: List[Tuple[QtWidgets.QDialog, str, str]] = [
            (self.cgmes_dialogue, "CGMES", ":/Icons/icons/cgmes.png"),
            (self.cim_dialogue, "CIM", ":/Icons/icons/cim.png"),
            (self.psse_dialogue, "PSS/e (RAW / RAWX)", ":/Icons/icons/psse.png"),
            (self.dgs_dialogue, "PowerFactory (DGS)", ":/Icons/icons/pfdgs.png"),
            (self.matpower_dialogue, "MATPOWER", ":/Icons/icons/matpower.png"),
            (self.ucte_dialogue, "UCTE", ":/Icons/icons/cgmes.png"),
            (self.pgm_dialogue, "Power Grid Models", ":/Icons/icons/pgm.png"),
            (self.json_dialogue, "JSON (ejson3)", ":/Icons/icons/json.png"),
            (self.h5_dialogue, "HDF5 (gch5)", ":/Icons/icons/h5.png"),
            (self.excel_dialogue, "Microsoft Excel", ":/Icons/icons/excel.png"),
            (self.sqlite_dialogue, "SQLite", ":/Icons/icons/sqlite.png"),
            (self.scenario_dialogue, "VeraGrid Scenario", ":/Program icon/icons/VeraGrid_icon.png"),
            (self.results_dialogue, "Simulation Results (ZIP)", ":/Icons/icons/save.png"),
            (self.profiles_dialogue, "Device Profiles (Excel)", ":/Icons/icons/array.png"),
            (self.contingencies_dialogue, "Contingencies (JSON)", ":/Icons/icons/contingency.png"),
            (self.catalogue_dialogue, "Custom Catalogue", ":/Icons/icons/Catalogue.png"),
        ]

        self._widget_to_index: Dict[QtWidgets.QWidget, int] = dict()
        self._title_to_item: Dict[str, QtWidgets.QTreeWidgetItem] = dict()

        # Embed every dialogue inside the stacked widget and forward accept/reject signals.
        idx: int
        page_widget: QtWidgets.QDialog
        title: str
        icon_path: str
        for idx, (page_widget, title, icon_path) in enumerate(self._page_entries):
            page_widget.setWindowFlags(QtCore.Qt.WindowType.Widget)
            page_widget.setSizeGripEnabled(False)
            page_widget.accepted.connect(self.accept)
            page_widget.rejected.connect(self.reject)
            if page_widget is self.cgmes_dialogue:
                self.cgmes_dialogue.ui.label_134.hide()
                self.cgmes_dialogue.ui.label_137.hide()
                self.cgmes_dialogue.ui.line_31.hide()
                add_dialogue_header(widget=page_widget, title=f"{title} Export", icon_path=icon_path)
            elif page_widget in (
                self.psse_dialogue,
                self.dgs_dialogue,
                self.matpower_dialogue,
                self.ucte_dialogue,
            ):
                add_dialogue_header(widget=page_widget, title=f"{title} Export", icon_path=icon_path)
            else:
                pass
            export_btn: QtWidgets.QPushButton | None = page_widget.findChild(QtWidgets.QPushButton, "exportButton")
            if export_btn is not None:
                place_button_at_bottom_right(
                    page_widget=page_widget,
                    button=export_btn,
                    button_text=self.tr("Export"),
                    icon_path=":/Icons/icons/savec.png",
                )
            else:
                pass
            self.ui.exportStackedWidget.addWidget(page_widget)
            self._widget_to_index[page_widget] = idx

        # Build the hierarchical navigation tree with icons.
        formats_node: QtWidgets.QTreeWidgetItem = self._add_tree_item(
            parent=None,
            title="Grid Formats",
            icon_path=":/Icons/icons/export_pickle.png",
            target_widget=self.cgmes_dialogue,
        )
        self._add_tree_item(formats_node, "CGMES", ":/Icons/icons/cgmes.png", self.cgmes_dialogue)
        self._add_tree_item(formats_node, "UCTE", ":/Icons/icons/cgmes.png", self.ucte_dialogue)
        self._add_tree_item(formats_node, "CIM", ":/Icons/icons/cim.png", self.cim_dialogue)
        self._add_tree_item(formats_node, "PSS/e (RAW / RAWX)", ":/Icons/icons/psse.png", self.psse_dialogue)
        self._add_tree_item(formats_node, "PowerFactory (DGS)", ":/Icons/icons/pfdgs.png", self.dgs_dialogue)
        self._add_tree_item(formats_node, "MATPOWER", ":/Icons/icons/matpower.png", self.matpower_dialogue)
        self._add_tree_item(formats_node, "Power Grid Models", ":/Icons/icons/pgm.png", self.pgm_dialogue)

        veragrid_node: QtWidgets.QTreeWidgetItem = self._add_tree_item(
            parent=None,
            title="VeraGrid Formats",
            icon_path=":/Program icon/icons/VeraGrid_icon.png",
            target_widget=self.json_dialogue,
        )
        self._add_tree_item(veragrid_node, "JSON (ejson3)", ":/Icons/icons/json.png", self.json_dialogue)
        self._add_tree_item(veragrid_node, "HDF5 (gch5)", ":/Icons/icons/h5.png", self.h5_dialogue)
        self._add_tree_item(veragrid_node, "Microsoft Excel", ":/Icons/icons/excel.png", self.excel_dialogue)
        self._add_tree_item(veragrid_node, "SQLite", ":/Icons/icons/sqlite.png", self.sqlite_dialogue)
        self._add_tree_item(veragrid_node, "VeraGrid Scenario", ":/Program icon/icons/VeraGrid_icon.png", self.scenario_dialogue)

        data_node: QtWidgets.QTreeWidgetItem = self._add_tree_item(
            parent=None,
            title="Data & Results",
            icon_path=":/Icons/icons/save.png",
            target_widget=self.results_dialogue,
        )
        self._add_tree_item(data_node, "Simulation Results (ZIP)", ":/Icons/icons/save.png", self.results_dialogue)
        self._add_tree_item(data_node, "Device Profiles (Excel)", ":/Icons/icons/array.png", self.profiles_dialogue)
        self._add_tree_item(data_node, "Contingencies (JSON)", ":/Icons/icons/contingency.png", self.contingencies_dialogue)
        self._add_tree_item(data_node, "Custom Catalogue", ":/Icons/icons/Catalogue.png", self.catalogue_dialogue)

        self.ui.exportTreeWidget.expandAll()
        self.ui.exportTreeWidget.currentItemChanged.connect(self._on_tree_item_changed)
        self.ui.exportSplitter.setStretchFactor(0, 1)
        self.ui.exportSplitter.setStretchFactor(1, 3)
        self.ui.exportSplitter.setSizes([230, 690])

        if initial_page is not None and initial_page in self._title_to_item:
            self.ui.exportTreeWidget.setCurrentItem(self._title_to_item[initial_page])
        else:
            self.ui.exportTreeWidget.setCurrentItem(self._title_to_item["CGMES"])

    def _add_tree_item(
        self,
        parent: QtWidgets.QTreeWidgetItem | None,
        title: str,
        icon_path: str,
        target_widget: QtWidgets.QWidget,
    ) -> QtWidgets.QTreeWidgetItem:
        """
        Create one icon-decorated tree item mapped to a stacked export page.

        :param parent: Optional parent tree item for nested pages.
        :param title: Display label for the tree item.
        :param icon_path: Qt resource icon path.
        :param target_widget: Page widget displayed when this item is selected.
        :return: Created QTreeWidgetItem.
        """
        item: QtWidgets.QTreeWidgetItem = QtWidgets.QTreeWidgetItem([self.tr(title)])
        item.setIcon(0, QtGui.QIcon(icon_path))
        item.setData(0, QtCore.Qt.ItemDataRole.UserRole, self._widget_to_index[target_widget])
        if parent is None:
            self.ui.exportTreeWidget.addTopLevelItem(item)
        else:
            parent.addChild(item)
        self._title_to_item[title] = item
        return item

    def _on_tree_item_changed(
        self,
        current: QtWidgets.QTreeWidgetItem | None,
        previous: QtWidgets.QTreeWidgetItem | None,
    ) -> None:
        """
        Switch the stacked export page when the user selects a tree item.

        :param current: Newly selected tree item.
        :param previous: Previously selected tree item.
        :return: None.
        """
        del previous
        if current is not None:
            page_idx: Any = current.data(0, QtCore.Qt.ItemDataRole.UserRole)
            if isinstance(page_idx, int) and 0 <= page_idx < self.ui.exportStackedWidget.count():
                self.ui.exportStackedWidget.setCurrentIndex(page_idx)
            else:
                pass
        else:
            pass

    def select_page(self, title: str) -> bool:
        """
        Select an export page by its tree title.

        :param title: Page title registered in the navigation tree.
        :return: True if the page exists and was selected, False otherwise.
        """
        item: QtWidgets.QTreeWidgetItem | None = self._title_to_item.get(title, None)
        if item is not None:
            self.ui.exportTreeWidget.setCurrentItem(item)
            return True
        else:
            return False
