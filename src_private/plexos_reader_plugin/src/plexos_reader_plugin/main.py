"""PLEXOS import window for VeraGrid."""

from pathlib import Path
import zipfile
from xml.etree import ElementTree
import pandas as pd
from PySide6 import QtCore, QtWidgets
from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI
from VeraGrid.Gui.general_dialogues import LogsDialogue
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.multiverse import MultiVerse
from VeraGridEngine.basic_structures import Logger
from plexos_reader_plugin.conversion import convert_model
from plexos_reader_plugin.plx_parser import PlxModel
from plexos_reader_plugin.profiles import import_raw_node_demand, import_scenario_node_demand
from plexos_reader_plugin.solution import PlexosSolution, SolutionPeriod
from plexos_reader_plugin.solution_mapping import generator_generation


class DataFrameModel(QtCore.QAbstractTableModel):
    """Display solution tables without a Qt object for each cell."""

    __slots__ = ('frame',)

    def __init__(self, frame: pd.DataFrame, parent: QtCore.QObject | None = None) -> None:
        """Keep the displayed data frame.

        :param frame: Data to display.
        :param parent: Qt owner.
        :return: None.
        """
        super().__init__(parent)
        self.frame: pd.DataFrame = frame

    def rowCount(self, parent: QtCore.QModelIndex = QtCore.QModelIndex()) -> int:
        """Return the number of rows.

        :param parent: Parent index.
        :return: Row count.
        """
        return 0 if parent.isValid() else len(self.frame)

    def columnCount(self, parent: QtCore.QModelIndex = QtCore.QModelIndex()) -> int:
        """Return the number of columns.

        :param parent: Parent index.
        :return: Column count.
        """
        return 0 if parent.isValid() else len(self.frame.columns)

    def data(self, index: QtCore.QModelIndex, role: int = QtCore.Qt.ItemDataRole.DisplayRole) -> str | None:
        """Return a cell for display.

        :param index: Cell index.
        :param role: Qt data role.
        :return: Display text or None.
        """
        if index.isValid() and role == QtCore.Qt.ItemDataRole.DisplayRole:
            return str(self.frame.iat[index.row(), index.column()])
        else:
            return None

    def headerData(self, section: int, orientation: QtCore.Qt.Orientation,
                   role: int = QtCore.Qt.ItemDataRole.DisplayRole) -> str | None:
        """Return a column name or row number.

        :param section: Header index.
        :param orientation: Header direction.
        :param role: Qt data role.
        :return: Header text or None.
        """
        if role == QtCore.Qt.ItemDataRole.DisplayRole and orientation == QtCore.Qt.Orientation.Horizontal:
            return str(self.frame.columns[section])
        elif role == QtCore.Qt.ItemDataRole.DisplayRole:
            return str(section + 1)
        else:
            return None


class PlexosReaderWindow(QtWidgets.QWidget):
    """Read and import the source models and their alternatives."""

    __slots__ = ('app', 'source', 'summary', 'accept_button', 'circuits', 'scenario_deltas', 'logger', 'solution', 'catalog', 'series', 'filter_text', 'filter_model')

    def __init__(self, app: VeraGridMainGUI) -> None:
        """Create the PLEXOS import window.

        :param app: VeraGrid main window.
        :return: None.
        """
        super().__init__()
        self.app: VeraGridMainGUI = app
        self.circuits: list[MultiCircuit] = list()
        self.scenario_deltas: list[MultiCircuit] = list()
        self.logger: Logger = Logger()
        self.solution: PlexosSolution | None = None
        self.setWindowTitle('PLEXOS Reader')
        layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(self)
        source_row: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.source: QtWidgets.QLineEdit = QtWidgets.QLineEdit(self)
        browse: QtWidgets.QPushButton = QtWidgets.QPushButton('Browse', self)
        source_row.addWidget(self.source)
        source_row.addWidget(browse)
        layout.addLayout(source_row)
        read_button: QtWidgets.QPushButton = QtWidgets.QPushButton('Read PLEXOS data', self)
        layout.addWidget(read_button)
        self.summary: QtWidgets.QPlainTextEdit = QtWidgets.QPlainTextEdit(self)
        self.summary.setReadOnly(True)
        layout.addWidget(self.summary)
        self.filter_text: QtWidgets.QLineEdit = QtWidgets.QLineEdit(self)
        self.filter_text.setPlaceholderText('Filter result series')
        self.filter_text.hide()
        layout.addWidget(self.filter_text)
        self.filter_model: QtCore.QSortFilterProxyModel = QtCore.QSortFilterProxyModel(self)
        self.filter_model.setFilterKeyColumn(-1)
        self.filter_model.setFilterCaseSensitivity(QtCore.Qt.CaseSensitivity.CaseInsensitive)
        splitter: QtWidgets.QSplitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical, self)
        self.catalog: QtWidgets.QTableView = QtWidgets.QTableView(splitter)
        self.series: QtWidgets.QTableView = QtWidgets.QTableView(splitter)
        splitter.addWidget(self.catalog)
        splitter.addWidget(self.series)
        layout.addWidget(splitter)
        splitter.hide()
        self.accept_button: QtWidgets.QPushButton = QtWidgets.QPushButton('Import into VeraGrid', self)
        self.accept_button.setEnabled(False)
        layout.addWidget(self.accept_button)
        browse.clicked.connect(self.choose_source)
        self.source.textChanged.connect(self.invalidate)
        read_button.clicked.connect(self.read_model)
        self.accept_button.clicked.connect(self.accept_import)
        self.catalog.clicked.connect(self.show_solution_series)
        self.filter_text.textChanged.connect(self.filter_model.setFilterFixedString)
        self.resize(650, 400)

    def choose_source(self) -> None:
        """Select a PLEXOS export.

        :return: None.
        """
        filename: str = QtWidgets.QFileDialog.getOpenFileName(
            self, 'Select PLEXOS data', '', 'PLEXOS data (*.xml *.zip)')[0]
        if filename:
            self.source.setText(filename)
        else:
            pass

    def invalidate(self) -> None:
        """Discard prepared data after the source changes.

        :return: None.
        """
        self.circuits = list()
        self.scenario_deltas = list()
        self.solution = None
        self.catalog.setModel(None)
        self.filter_model.setSourceModel(None)
        self.filter_text.clear()
        self.filter_text.hide()
        self.series.setModel(None)
        self.catalog.parentWidget().hide()
        self.accept_button.setEnabled(False)
        self.summary.clear()

    def read_model(self) -> None:
        """Prepare the input network before replacing the current work.

        :return: None.
        """
        path: Path = Path(self.source.text().strip())
        self.invalidate()
        if not path.is_file():
            QtWidgets.QMessageBox.warning(self, 'PLEXOS Reader', 'Select an existing PLEXOS file.')
        else:
            self.logger = Logger()
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
            QtWidgets.QApplication.processEvents()
            try:
                is_solution: bool = False
                if path.suffix.casefold() == '.zip':
                    with zipfile.ZipFile(path) as archive:
                        xml_names: list[str] = [name for name in archive.namelist() if name.lower().endswith('.xml')]
                        if len(xml_names) == 1:
                            with archive.open(xml_names[0]) as source:
                                event, root = next(ElementTree.iterparse(source, events=('start',)))
                                is_solution = root.tag.rsplit('}', 1)[-1] == 'SolutionDataset'
                        else:
                            pass
                else:
                    pass
                if is_solution:
                    self.solution = PlexosSolution(path)
                    catalog: pd.DataFrame = self.solution.catalog()
                    display: pd.DataFrame = catalog[['key_id', 'period_type_id_index', 'phase_id', 'parent',
                                                     'object_class', 'object', 'property']].copy()
                    self.filter_model.setSourceModel(DataFrameModel(display, self.filter_model))
                    self.catalog.setModel(self.filter_model)
                    self.filter_text.show()
                    self.catalog.parentWidget().show()
                    matched_count: int = 0
                    if self.app is not None:
                        try:
                            mapped: pd.DataFrame = generator_generation(self.solution, self.app.circuit, self.logger)
                            matched_count = len(mapped.columns)
                            if matched_count:
                                self.series.setModel(DataFrameModel(mapped.reset_index(names='Time'), self.series))
                            else:
                                pass
                        except (ValueError, KeyError, OSError) as error:
                            self.logger.add_warning('Could not match generation results', value=str(error))
                    else:
                        pass
                    self.summary.setPlainText(f'Loaded {len(catalog)} solution series. Select a row to inspect values.\n'
                                              f'Matched generation results: {matched_count} generators.\n'
                                              'Results are not yet registered in VeraGrid.')
                    return
                else:
                    pass
                model: PlxModel = PlxModel(str(path), load_profiles=False)
                objects: pd.DataFrame = model.source_tables['t_object']
                classes: pd.Series = model.source_tables['t_class'].set_index('class_id')['name']
                object_classes: pd.Series = objects['class_id'].map(classes)
                model_count: int = int((object_classes == 'Model').sum())
                scenario_count: int = int((object_classes == 'Scenario').sum())
                self.circuits.append(convert_model(model, self.logger))
                profile_count: int = import_raw_node_demand(model, None, self.circuits[0], self.logger)
                self.scenario_deltas = import_scenario_node_demand(model, self.circuits[0], self.logger)
                self.logger.add_warning('PLEXOS model configurations and scenario overrides are not yet imported',
                                        value=f'{model_count} models, {scenario_count} scenarios')
                self.summary.setPlainText(f'Prepared network with {len(self.circuits[0].buses)} buses.\n'
                                          f'Generators: {len(self.circuits[0].generators)}; batteries: {len(self.circuits[0].batteries)}.\n'
                                          f'Node demand profiles: {profile_count}.\n'
                                          f'Partial demand scenario alternatives: {len(self.scenario_deltas)}.\n'
                                          f'Hydro reservoirs: {len(self.circuits[0].fluid_nodes)}; '
                                          f'not converted: {len(model.storages) - len(self.circuits[0].fluid_nodes)}.\n'
                                          f'PLEXOS configurations: {model_count}; scenario objects: {scenario_count}.\n'
                                          f'Import notices: {len(self.logger.entries)}.\n'
                                          'Review the import log for unsupported or incomplete data.')
                self.accept_button.setEnabled(len(self.circuits[0].buses) > 0)
            except Exception as error:
                self.circuits = list()
                QtWidgets.QMessageBox.critical(self, 'PLEXOS read failed', str(error))
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()

    def show_solution_series(self, index: QtCore.QModelIndex) -> None:
        """Display the selected stored series and its interval mapping.

        :param index: Selected catalog row.
        :return: None.
        """
        table: QtCore.QAbstractItemModel | None = self.filter_model.sourceModel()
        if self.solution is None or not isinstance(table, DataFrameModel) or not index.isValid():
            pass
        else:
            source_index: QtCore.QModelIndex = self.filter_model.mapToSource(index)
            row: pd.Series = table.frame.iloc[source_index.row()]
            key_id: str = str(row['key_id'])
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
            QtWidgets.QApplication.processEvents()
            try:
                period: SolutionPeriod = SolutionPeriod(int(row['period_type_id_index']))
                if period == SolutionPeriod.INTERVAL:
                    frame: pd.DataFrame = self.solution.interval_mapping(key_id)
                else:
                    frame = pd.DataFrame({'value': self.solution.read_series(key_id, period)})
                self.series.setModel(DataFrameModel(frame, self.series))
            except (ValueError, KeyError, OSError) as error:
                self.series.setModel(None)
                QtWidgets.QMessageBox.warning(self, 'Cannot read solution series', str(error))
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()

    def accept_import(self) -> None:
        """Replace the current work with the prepared PLEXOS alternatives.

        :return: None.
        """
        if not self.circuits:
            pass
        else:
            answer: QtWidgets.QMessageBox.StandardButton = QtWidgets.QMessageBox.question(
                self, 'Replace current grid?', 'Importing replaces the current grid and its results. Continue?')
            if answer == QtWidgets.QMessageBox.StandardButton.Yes:
                self.app.set_circuit(self.circuits[0], create_diagram=True)
                # The GUI circuit setter alone does not replace the stored multiverse root.
                multiverse: MultiVerse = MultiVerse(current_model=self.circuits[0])
                for delta in self.scenario_deltas:
                    multiverse.create_node(data=delta, parent_id=multiverse.current_node.node_id)
                self.app.multiverse = multiverse
                self.close()
                dialogue: LogsDialogue = LogsDialogue('PLEXOS import notices', self.logger, parent=self.app)
                dialogue.exec()
            else:
                pass


def main(gui_instance: VeraGridMainGUI) -> PlexosReaderWindow:
    """Create the plugin window.

    :param gui_instance: VeraGrid main window.
    :return: Reader window.
    """
    return PlexosReaderWindow(gui_instance)
