# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import Any, Dict, List, Tuple, TYPE_CHECKING

from PySide6 import QtCore, QtGui, QtWidgets

from VeraGrid.Gui.FileDialogues.CGMESDialogue.cgmes_import import CgmesImportDialogue
from VeraGrid.Gui.FileDialogues.CimDialogue.cim_import import CimImportDialogue
from VeraGrid.Gui.FileDialogues.CoordinatesInput.coordinates_dialogue import CoordinatesInputGUI
from VeraGrid.Gui.FileDialogues.ContingenciesImportDialogue.contingencies_import import ContingenciesImportDialogue
from VeraGrid.Gui.FileDialogues.SymbolicBlocksImportDialogue.symbolic_blocks_import import SymbolicBlocksImportDialogue
from VeraGrid.Gui.FileDialogues.FmuImportDialogue.fmu_import import FmuImportDialogue
from VeraGrid.Gui.FileDialogues.NativeDllImportDialogue.native_dll_import import NativeDllImportDialogue
from VeraGrid.Gui.FileDialogues.DgsDialogue.dgs_import import DgsImportDialogue
from VeraGrid.Gui.FileDialogues.ExcelDialogue.excel_import import ExcelImportDialogue
from VeraGrid.Gui.FileDialogues.H5Dialogue.h5_import import H5ImportDialogue
from VeraGrid.Gui.FileDialogues.IidmDialogue.iidm_import import IidmImportDialogue
from VeraGrid.Gui.FileDialogues.JsonDialogue.json_import import JsonImportDialogue
from VeraGrid.Gui.FileDialogues.DeltaDialogue.delta_import import DeltaImportDialogue
from VeraGrid.Gui.FileDialogues.VeraGridDialogue.veragrid_import import VeraGridImportDialogue
from VeraGrid.Gui.FileDialogues.ComponentCatalogueImportDialogue.component_catalogue_import import ComponentCatalogueImportDialogue
from VeraGrid.Gui.FileDialogues.MatpowerDialogue.matpower_import import MatpowerImportDialogue
from VeraGrid.Gui.FileDialogues.PandapowerDialogue.pandapower_import import PandapowerImportDialogue
from VeraGrid.Gui.FileDialogues.PgmDialogue.pgm_import import PgmImportDialogue
from VeraGrid.Gui.FileDialogues.PsseDialogue.psse_import import PsseImportDialogue
from VeraGrid.Gui.FileDialogues.SqliteDialogue.sqlite_import import SqliteImportDialogue
from VeraGrid.Gui.FileDialogues.UcteDialogue.ucte_import import UcteImportDialogue
from VeraGrid.Gui.FileDialogues.PypsaDialogue.pypsa_import import PypsaImportDialogue
from VeraGrid.Gui.FileDialogues.OpenDssDialogue.opendss_import import OpenDssImportDialogue
from VeraGrid.Gui.FileDialogues.EurostagDialogue.eurostag_import import EurostagImportDialogue
from VeraGrid.Gui.FileDialogues.DpxDialogue.dpx_import import DpxImportDialogue
from VeraGrid.Gui.FileDialogues.PwfDialogue.pwf_import import PwfImportDialogue
from VeraGrid.Gui.FileDialogues.PlexosDialogue.plexos_import import PlexosImportDialogue
from VeraGrid.Gui.FileDialogues.EpcDialogue.epc_import import EpcImportDialogue
from VeraGrid.Gui.FileDialogues.import_shell_ui import Ui_ImportShell
from VeraGridEngine.IO.file_open import FileOpenOptions

if TYPE_CHECKING:
    from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI



class ImportShell(QtWidgets.QDialog):
    """
    Tree-navigated shell hosting all import-related file dialogues.
    """

    def __init__(
        self,
        app: VeraGridMainGUI,
        options: FileOpenOptions | None = None,
        initial_page: str | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """
        Initialize the import shell, embed all import dialogue pages, and bind tree navigation.

        :param app: Main VeraGrid GUI controller.
        :param options: Mutable file-open options shared across format import pages.
        :param initial_page: Optional page title to select initially.
        :param parent: Optional Qt parent widget.
        :return: None.
        """
        QtWidgets.QDialog.__init__(self, parent)
        self.ui: Ui_ImportShell = Ui_ImportShell()
        self.ui.setupUi(self)
        self.setModal(True)

        self._app: VeraGridMainGUI = app
        self._options: FileOpenOptions = options if options is not None else FileOpenOptions()

        # Grid format dialogues
        self.cgmes_dialogue: CgmesImportDialogue = CgmesImportDialogue(app=self._app, options=self._options, select_files=True)
        self.cim_dialogue: CimImportDialogue = CimImportDialogue(app=self._app, parent=self)
        self.psse_dialogue: PsseImportDialogue = PsseImportDialogue(app=self._app, options=self._options, select_files=True)
        self.dgs_dialogue: DgsImportDialogue = DgsImportDialogue(options=self._options, app=self._app)
        self.matpower_dialogue: MatpowerImportDialogue = MatpowerImportDialogue(app=self._app, parent=self)
        self.ucte_dialogue: UcteImportDialogue = UcteImportDialogue(app=self._app, parent=self)
        self.iidm_dialogue: IidmImportDialogue = IidmImportDialogue(app=self._app, parent=self)
        self.pandapower_dialogue: PandapowerImportDialogue = PandapowerImportDialogue(app=self._app, parent=self)
        self.pgm_dialogue: PgmImportDialogue = PgmImportDialogue(app=self._app, parent=self)

        self.pypsa_dialogue: PypsaImportDialogue = PypsaImportDialogue(app=self._app, parent=self)

        self.opendss_dialogue: OpenDssImportDialogue = OpenDssImportDialogue(app=self._app, parent=self)

        self.eurostag_dialogue: EurostagImportDialogue = EurostagImportDialogue(app=self._app, parent=self)

        self.dpx_dialogue: DpxImportDialogue = DpxImportDialogue(app=self._app, parent=self)

        self.pwf_dialogue: PwfImportDialogue = PwfImportDialogue(app=self._app, parent=self)

        self.epc_dialogue: EpcImportDialogue = EpcImportDialogue(app=self._app, parent=self)



        self.plexos_dialogue: PlexosImportDialogue = PlexosImportDialogue(app=self._app, parent=self)

        # VeraGrid native/exchange format dialogues
        self.json_dialogue: JsonImportDialogue = JsonImportDialogue(app=self._app, parent=self)
        self.delta_dialogue: DeltaImportDialogue = DeltaImportDialogue(app=self._app, parent=self)
        self.veragrid_dialogue: VeraGridImportDialogue = VeraGridImportDialogue(app=self._app, parent=self)
        self.h5_dialogue: H5ImportDialogue = H5ImportDialogue(app=self._app, parent=self)
        self.excel_dialogue: ExcelImportDialogue = ExcelImportDialogue(app=self._app, parent=self)
        self.sqlite_dialogue: SqliteImportDialogue = SqliteImportDialogue(app=self._app, parent=self)

        # Data & catalogue dialogues
        self.coordinates_dialogue: CoordinatesInputGUI = CoordinatesInputGUI(grid=self._app.circuit, parent=self)
        self.contingencies_dialogue: ContingenciesImportDialogue = ContingenciesImportDialogue(app=self._app, parent=self)
        self.catalogue_dialogue: ComponentCatalogueImportDialogue = ComponentCatalogueImportDialogue(app=self._app, parent=self)

        # Dynamic model dialogues
        self.symbolic_blocks_dialogue: SymbolicBlocksImportDialogue = SymbolicBlocksImportDialogue(app=self._app, parent=self)
        self.fmu_dialogue: FmuImportDialogue = FmuImportDialogue(app=self._app, parent=self)
        self.native_dll_dialogue: NativeDllImportDialogue = NativeDllImportDialogue(app=self._app, parent=self)

        self._page_entries: List[Tuple[QtWidgets.QWidget, str, str]] = [
            (self.cgmes_dialogue, "CGMES", ":/Icons/icons/cgmes.png"),
            (self.cim_dialogue, "CIM", ":/Icons/icons/cim.png"),
            (self.psse_dialogue, "PSS/e (RAW / RAWX)", ":/Icons/icons/psse.png"),
            (self.dgs_dialogue, "PowerFactory (DGS)", ":/Icons/icons/pfdgs.png"),
            (self.matpower_dialogue, "MATPOWER", ":/Icons/icons/matpower.png"),
            (self.ucte_dialogue, "UCTE", ":/Icons/icons/cgmes.png"),
            (self.iidm_dialogue, "IIDM (PowSyBl)", ":/Icons/icons/iidm.png"),
            (self.pandapower_dialogue, "Pandapower", ":/Icons/icons/pp.png"),
            (self.pgm_dialogue, "Power Grid Models", ":/Icons/icons/pgm.png"),
            (self.pypsa_dialogue, "PyPSA", ":/Icons/icons/pypsa.png"),
            (self.opendss_dialogue, "OpenDSS", ":/Icons/icons/opendss.png"),
            (self.eurostag_dialogue, "Eurostag", ":/Icons/icons/eurostag.png"),
            (self.dpx_dialogue, "DPX", ":/Icons/icons/dpx.png"),
            (self.pwf_dialogue, "ANAREDE PWF", ":/Icons/icons/pwf.png"),
            (self.epc_dialogue, "GE PSLF EPC", ":/Icons/icons/epc.png"),
            (self.plexos_dialogue, "PLEXOS", ":/Icons/icons/plexos.png"),
            (self.json_dialogue, "JSON (ejson3)", ":/Icons/icons/json.png"),
            (self.delta_dialogue, "VeraGrid Differential", ":/Icons/icons/veragrid_delta.png"),
            (self.veragrid_dialogue, "VeraGrid Project", ":/Icons/icons/veragrid_project.png"),
            (self.h5_dialogue, "HDF5 (gch5)", ":/Icons/icons/h5.png"),
            (self.excel_dialogue, "Microsoft Excel", ":/Icons/icons/excel.png"),
            (self.sqlite_dialogue, "SQLite", ":/Icons/icons/sqlite.png"),
            (self.coordinates_dialogue, "Bus Coordinates", ":/Icons/icons/import_osm_power.png"),
            (self.contingencies_dialogue, "Contingencies", ":/Icons/icons/contingency.png"),
            (self.catalogue_dialogue, "Component Catalogue", ":/Icons/icons/Catalogue.png"),
            (self.symbolic_blocks_dialogue, "Symbolic Blocks", ":/Icons/icons/export_symbolic_file.png"),
            (self.fmu_dialogue, "FMU Model", ":/Icons/icons/fmi_file.png"),
            (self.native_dll_dialogue, "IEEE / CIGRE DLL", ":/Icons/icons/ieee_cigre_file.png"),
        ]

        self._widget_to_index: Dict[QtWidgets.QWidget, int] = dict()
        self._title_to_item: Dict[str, QtWidgets.QTreeWidgetItem] = dict()

        # Embed every dialogue inside the stacked widget and forward accept/reject signals.
        idx: int
        page_widget: QtWidgets.QWidget
        title: str
        icon_path: str
        for idx, (page_widget, title, icon_path) in enumerate(self._page_entries):
            page_widget.setWindowFlags(QtCore.Qt.WindowType.Widget)
            if isinstance(page_widget, QtWidgets.QDialog):
                page_widget.setSizeGripEnabled(False)
                page_widget.accepted.connect(self.accept)
                page_widget.rejected.connect(self.reject)
            else:
                pass
            self.ui.importStackedWidget.addWidget(page_widget)
            self._widget_to_index[page_widget] = idx

        # Build the hierarchical navigation tree with icons.
        formats_node: QtWidgets.QTreeWidgetItem = self._add_tree_item(
            parent=None,
            title="Grid Formats",
            icon_path=":/Icons/icons/import.png",
            target_widget=self.cgmes_dialogue,
        )
        self._add_tree_item(formats_node, "CGMES", ":/Icons/icons/cgmes.png", self.cgmes_dialogue)
        self._add_tree_item(formats_node, "UCTE", ":/Icons/icons/cgmes.png", self.ucte_dialogue)
        self._add_tree_item(formats_node, "CIM", ":/Icons/icons/cim.png", self.cim_dialogue)
        self._add_tree_item(formats_node, "PSS/e (RAW / RAWX)", ":/Icons/icons/psse.png", self.psse_dialogue)
        self._add_tree_item(formats_node, "PowerFactory (DGS)", ":/Icons/icons/pfdgs.png", self.dgs_dialogue)
        self._add_tree_item(formats_node, "MATPOWER", ":/Icons/icons/matpower.png", self.matpower_dialogue)
        self._add_tree_item(formats_node, "IIDM (PowSyBl)", ":/Icons/icons/iidm.png", self.iidm_dialogue)
        self._add_tree_item(formats_node, "Pandapower", ":/Icons/icons/pp.png", self.pandapower_dialogue)
        self._add_tree_item(formats_node, "Power Grid Models", ":/Icons/icons/pgm.png", self.pgm_dialogue)

        self._add_tree_item(formats_node, "PyPSA", ":/Icons/icons/pypsa.png", self.pypsa_dialogue)

        self._add_tree_item(formats_node, "OpenDSS", ":/Icons/icons/opendss.png", self.opendss_dialogue)

        self._add_tree_item(formats_node, "Eurostag", ":/Icons/icons/eurostag.png", self.eurostag_dialogue)

        self._add_tree_item(formats_node, "DPX", ":/Icons/icons/dpx.png", self.dpx_dialogue)

        self._add_tree_item(formats_node, "ANAREDE PWF", ":/Icons/icons/pwf.png", self.pwf_dialogue)

        self._add_tree_item(formats_node, "GE PSLF EPC", ":/Icons/icons/epc.png", self.epc_dialogue)



        self._add_tree_item(formats_node, "PLEXOS", ":/Icons/icons/plexos.png", self.plexos_dialogue)

        veragrid_node: QtWidgets.QTreeWidgetItem = self._add_tree_item(
            parent=None,
            title="VeraGrid Formats",
            icon_path=":/Program icon/icons/VeraGrid_icon.png",
            target_widget=self.json_dialogue,
        )
        self._add_tree_item(veragrid_node, "JSON (ejson3)", ":/Icons/icons/json.png", self.json_dialogue)
        self._add_tree_item(veragrid_node, "VeraGrid Differential", ":/Icons/icons/veragrid_delta.png", self.delta_dialogue)
        self._add_tree_item(veragrid_node, "VeraGrid Project", ":/Icons/icons/veragrid_project.png", self.veragrid_dialogue)
        self._add_tree_item(veragrid_node, "HDF5 (gch5)", ":/Icons/icons/h5.png", self.h5_dialogue)
        self._add_tree_item(veragrid_node, "Microsoft Excel", ":/Icons/icons/excel.png", self.excel_dialogue)
        self._add_tree_item(veragrid_node, "SQLite", ":/Icons/icons/sqlite.png", self.sqlite_dialogue)

        data_node: QtWidgets.QTreeWidgetItem = self._add_tree_item(
            parent=None,
            title="Data & Catalogues",
            icon_path=":/Icons/icons/load.png",
            target_widget=self.coordinates_dialogue,
        )
        self._add_tree_item(data_node, "Bus Coordinates", ":/Icons/icons/import_osm_power.png", self.coordinates_dialogue)
        self._add_tree_item(data_node, "Contingencies", ":/Icons/icons/contingency.png", self.contingencies_dialogue)
        self._add_tree_item(data_node, "Component Catalogue", ":/Icons/icons/Catalogue.png", self.catalogue_dialogue)

        models_node: QtWidgets.QTreeWidgetItem = self._add_tree_item(
            parent=None,
            title="Dynamic Models",
            icon_path=":/Icons/icons/import_models.png",
            target_widget=self.symbolic_blocks_dialogue,
        )
        self._add_tree_item(models_node, "Symbolic Blocks", ":/Icons/icons/export_symbolic_file.png", self.symbolic_blocks_dialogue)
        self._add_tree_item(models_node, "FMU Model", ":/Icons/icons/fmi_file.png", self.fmu_dialogue)
        self._add_tree_item(models_node, "IEEE / CIGRE DLL", ":/Icons/icons/ieee_cigre_file.png", self.native_dll_dialogue)

        self.ui.importTreeWidget.expandAll()
        self.ui.importTreeWidget.currentItemChanged.connect(self._on_tree_item_changed)
        self.ui.importSplitter.setStretchFactor(0, 1)
        self.ui.importSplitter.setStretchFactor(1, 3)
        self.ui.importSplitter.setSizes([230, 690])

        if initial_page is not None and initial_page in self._title_to_item:
            self.ui.importTreeWidget.setCurrentItem(self._title_to_item[initial_page])
        else:
            self.ui.importTreeWidget.setCurrentItem(self._title_to_item["CGMES"])

    def _add_tree_item(
        self,
        parent: QtWidgets.QTreeWidgetItem | None,
        title: str,
        icon_path: str,
        target_widget: QtWidgets.QWidget,
    ) -> QtWidgets.QTreeWidgetItem:
        """
        Create one icon-decorated tree item mapped to a stacked import page.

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
            self.ui.importTreeWidget.addTopLevelItem(item)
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
        Switch the stacked import page when the user selects a tree item.

        :param current: Newly selected tree item.
        :param previous: Previously selected tree item.
        :return: None.
        """
        del previous
        if current is not None:
            page_idx: Any = current.data(0, QtCore.Qt.ItemDataRole.UserRole)
            if isinstance(page_idx, int) and 0 <= page_idx < self.ui.importStackedWidget.count():
                self.ui.importStackedWidget.setCurrentIndex(page_idx)
            else:
                pass
        else:
            pass

    def select_page(self, title: str) -> bool:
        """
        Select an import page by its tree title.

        :param title: Page title registered in the navigation tree.
        :return: True if the page exists and was selected, False otherwise.
        """
        item: QtWidgets.QTreeWidgetItem | None = self._title_to_item.get(title, None)
        if item is not None:
            self.ui.importTreeWidget.setCurrentItem(item)
            return True
        else:
            return False
