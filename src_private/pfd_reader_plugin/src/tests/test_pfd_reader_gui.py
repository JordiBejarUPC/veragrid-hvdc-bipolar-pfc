"""Exercise the PFD browser and conversion with a real project."""

from pathlib import Path
import sys
from PySide6 import QtCore, QtWidgets
from VeraGrid.Gui.general_dialogues import LogsDialogue
from VeraGridEngine.Devices.multi_circuit import MultiCircuit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pfd_reader_plugin.main import PfdReaderWindow, find_library_pfds


class ImportHost(QtWidgets.QWidget):
    """Capture the circuit assigned by the plugin."""

    def __init__(self) -> None:
        """Initialize an empty host.

        :return: None.
        """
        super().__init__()
        self.circuit: MultiCircuit | None = None

    def set_circuit(self, grid: MultiCircuit, create_diagram: bool = True) -> None:
        """Record the imported grid.

        :param grid: Converted grid.
        :param create_diagram: Whether the plugin requests a diagram.
        :return: None.
        """
        assert create_diagram
        self.circuit = grid


class DialogResponder(QtCore.QObject):
    """Accept the replacement confirmation and close the conversion log."""

    def __init__(self) -> None:
        """Track whether the logs dialogue was shown.

        :return: None.
        """
        super().__init__()
        self.saw_logs: bool = False

    def respond(self) -> None:
        """Handle modal dialogues opened by the import workflow.

        :return: None.
        """
        for widget in QtWidgets.QApplication.topLevelWidgets():
            if isinstance(widget, QtWidgets.QMessageBox) and widget.isVisible():
                widget.button(QtWidgets.QMessageBox.StandardButton.Yes).click()
            elif isinstance(widget, LogsDialogue) and widget.isVisible():
                self.saw_logs = True
                widget.accept()
            else:
                pass


def test_read_browse_and_accept_pfd() -> None:
    """Read a real project, inspect its objects and accept the conversion.

    :return: None.
    """
    app: QtWidgets.QApplication = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    host: ImportHost = ImportHost()
    window: PfdReaderWindow = PfdReaderWindow(host)
    assert [window.ui.contentTabs.tabText(index) for index in range(window.ui.contentTabs.count())] == ["Objects", "Logs"]
    assert window.ui.acceptButton.parent() is window.ui.buttonsFrame
    source: Path = Path(__file__).resolve().parents[3] / "trunk/power_factory_api/14 Bus System.pfd"
    window.ui.sourceEdit.setText(str(source))
    window.read_pfd()
    assert window.circuit is not None
    assert host.circuit is None
    assert window.ui.acceptButton.isEnabled()
    assert window.ui.logsTree.model().rowCount() > 0
    assert window.ui.objectsTree.editTriggers() == QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
    assert window.ui.objectsTable.editTriggers() == QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
    tree: QtCore.QAbstractItemModel = window.ui.objectsTree.model()
    prefixes: list[str] = [tree.index(row, 0).data() for row in range(tree.rowCount())]
    assert "Elm" in prefixes and "Typ" in prefixes
    category: QtCore.QModelIndex = tree.index(0, 0, tree.index(0, 0))
    window.select_category(category)
    table: QtCore.QAbstractItemModel = window.ui.objectsTable.model()
    assert table.rowCount() > 0 and table.columnCount() > 0
    assert table.data(table.index(0, 0)) is not None
    responder: DialogResponder = DialogResponder()
    timer: QtCore.QTimer = QtCore.QTimer()
    timer.timeout.connect(responder.respond)
    timer.start(20)
    window.accept_import()
    timer.stop()
    assert responder.saw_logs
    assert host.circuit is not None and len(host.circuit.buses) == 14
    window.ui.sourceEdit.setText("another.pfd")
    assert window.circuit is None and not window.ui.acceptButton.isEnabled()


def test_find_windows_library_exports(tmp_path: Path) -> None:
    """Find library exports across version folders without selecting project PFDs.

    :param tmp_path: Temporary DIgSILENT installation directory.
    :return: None.
    """
    first: Path = tmp_path / "PowerFactory 2024" / "Library" / "data.PFD"
    second: Path = tmp_path / "PowerFactory 2025" / "Global Library.pfd"
    project: Path = tmp_path / "PowerFactory 2025" / "examples" / "project.pfd"
    for path in (first, second, project):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    assert find_library_pfds(tmp_path) == [first, second]
