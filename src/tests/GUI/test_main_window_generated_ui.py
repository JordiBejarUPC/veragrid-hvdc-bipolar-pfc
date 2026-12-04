# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from typing import Tuple

from PySide6 import QtCore, QtWidgets
from shiboken6 import isValid

from VeraGrid.Gui.Main.MainWindow import Ui_mainWindow
from VeraGrid.Gui.Main.VeraGridMain import VeraGridMainGUI
from VeraGrid.Gui.Scripting.scripting import ScriptingWindow
from VeraGrid.Gui.Server.server_window import ServerWindow
from VeraGrid.Gui.Settings.settings_window import SettingsWindow
from VeraGrid.Gui.Main.window_manager import WindowManager


def get_splitter_section_hint(splitter: QtWidgets.QSplitter, section_index: int) -> int:
    """
    Return the current size hint for one splitter section.

    :param splitter: Splitter to inspect.
    :param section_index: Section index inside the splitter.
    :returns: Preferred section size along the splitter orientation.
    """
    section_widget: QtWidgets.QWidget | None = splitter.widget(section_index)

    if section_widget is None:
        return 0
    else:
        section_widget.updateGeometry()

        if splitter.orientation() == QtCore.Qt.Orientation.Horizontal:
            return max(section_widget.minimumSizeHint().width(), section_widget.minimumWidth())
        else:
            return max(section_widget.minimumSizeHint().height(), section_widget.minimumHeight())


def refresh_translated_splitter_layouts(root_widget: QtWidgets.QWidget) -> None:
    """
    Refresh splitter sections after a language change.

    When translated labels become wider, Qt retranslates the text but can keep
    old splitter allocations until another layout pass happens. This helper
    nudges every splitter to re-evaluate its section sizes against the updated
    widget hints.

    :param root_widget: Top-level widget owning the splitters.
    :returns: None.
    """
    splitter: QtWidgets.QSplitter

    for splitter in root_widget.findChildren(QtWidgets.QSplitter):
        current_sizes: list[int] = splitter.sizes()
        desired_sizes: list[int] = list(current_sizes)
        section_index: int

        if len(current_sizes) == 0:
            pass
        else:
            for section_index in range(splitter.count()):
                section_hint: int = get_splitter_section_hint(splitter=splitter, section_index=section_index)

                if desired_sizes[section_index] < section_hint:
                    desired_sizes[section_index] = section_hint
                else:
                    pass

            splitter.setSizes(desired_sizes)


def build_main_window() -> Tuple[QtWidgets.QMainWindow, Ui_mainWindow]:
    """
    Build the generated main-window UI on a plain Qt main window.

    :return: Main window and configured generated UI object.
    """
    window: QtWidgets.QMainWindow = QtWidgets.QMainWindow()
    ui: Ui_mainWindow = Ui_mainWindow()
    ui.setupUi(window)
    return window, ui


def test_scripting_window_lifecycle(qt_app: QtWidgets.QApplication) -> None:
    """Open, reuse, close and reopen the managed scripting window.

    :param qt_app: Shared Qt application.
    :return: None.
    """
    main: QtWidgets.QMainWindow = QtWidgets.QMainWindow()
    main.ui = Ui_mainWindow()
    main.ui.setupUi(main)
    main.window_manager = WindowManager(main_window=main)
    main.settings_window = SettingsWindow(main_gui=main, parent=main)
    main.circuit = object()
    assert main.ui.actionScripting in main.ui.toolBar.actions()
    assert main.ui.actionScripting in main.ui.menuUtils.actions()

    VeraGridMainGUI.show_scripting_window(main)
    first: QtWidgets.QMainWindow | QtWidgets.QDialog | None = main.window_manager.get("scripting")
    assert isinstance(first, ScriptingWindow)
    assert first.font() == main.font()
    console: QtWidgets.QWidget = first.console
    editor: QtWidgets.QWidget = first.code_editor
    model: QtCore.QObject = first.python_fs_model
    first.code_editor.setPlainText("preserved script")
    VeraGridMainGUI.show_scripting_window(main)
    assert main.window_manager.get("scripting") is first
    assert first.close()
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    qt_app.processEvents()
    assert isValid(first)
    assert not first.isVisible()
    assert main.window_manager.get("scripting") is first

    VeraGridMainGUI.show_scripting_window(main)
    second: QtWidgets.QMainWindow | QtWidgets.QDialog | None = main.window_manager.get("scripting")
    assert isinstance(second, ScriptingWindow)
    assert second is first
    assert second.isVisible()
    assert first.code_editor.toPlainText() == "preserved script"
    assert main.window_manager.close_all()
    assert isValid(first)
    main.deleteLater()
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    qt_app.processEvents()
    assert not isValid(second)
    assert not isValid(console)
    assert not isValid(editor)
    assert not isValid(model)


def test_refresh_translated_splitter_layouts_respects_updated_widget_hints(qt_app: object) -> None:
    """
    Check that the splitter refresh helper keeps sections large enough for updated hints.

    :param qt_app: Shared Qt application fixture.
    :return: Nothing.
    """
    del qt_app

    window: QtWidgets.QWidget = QtWidgets.QWidget()
    layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(window)
    splitter: QtWidgets.QSplitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
    left_label: QtWidgets.QLabel = QtWidgets.QLabel("Short")
    right_label: QtWidgets.QLabel = QtWidgets.QLabel("Right")
    sizes: list[int]

    splitter.addWidget(left_label)
    splitter.addWidget(right_label)
    layout.addWidget(splitter)
    window.resize(400, 100)
    window.show()
    QtWidgets.QApplication.processEvents()

    left_label.setMinimumWidth(220)
    refresh_translated_splitter_layouts(window)
    QtWidgets.QApplication.processEvents()
    sizes = splitter.sizes()

    assert sizes[0] >= 220

    window.close()
    window.deleteLater()


def test_settings_and_server_windows_preload_and_toggle(qt_app: QtWidgets.QApplication) -> None:
    """Verify SettingsWindow and ServerWindow are pre-loaded hidden and toggle cleanly."""
    gui: VeraGridMainGUI = VeraGridMainGUI()
    try:
        # Both windows are pre-loaded on startup, but hidden.
        assert isinstance(gui.settings_window, SettingsWindow)
        assert isinstance(gui.server_window, ServerWindow)
        assert not gui.settings_window.isVisible()
        assert not gui.server_window.isVisible()

        # actionSettings is checkable and placed at the end of the main toolbar.
        toolbar_actions = gui.ui.toolBar.actions()
        assert toolbar_actions[-1] is gui.ui.actionSettings
        assert gui.ui.actionSettings.isCheckable()
        assert not gui.ui.actionSettings.isChecked()

        # Toggling the toolbar action shows and hides SettingsWindow.
        gui.ui.actionSettings.trigger()
        qt_app.processEvents()
        assert gui.settings_window.isVisible()
        assert gui.ui.actionSettings.isChecked()
        assert gui.settings_window.ui.settingsTreeWidget.width() <= gui.settings_window.width() / 3 + 1
        gui.settings_window.resize(520, 420)
        qt_app.processEvents()
        assert gui.settings_window.width() <= 540
        assert gui.settings_window.height() <= 440

        # Switching items in the left tree updates the stacked widget, and every item has an icon.
        tree = gui.settings_window.ui.settingsTreeWidget
        assert tree.topLevelItemCount() == 19
        assert gui.settings_window.ui.settingsStackedWidget.count() == 27

        def check_tree_icons(item: QtWidgets.QTreeWidgetItem) -> None:
            assert not item.icon(0).isNull(), item.text(0)
            for idx in range(item.childCount()):
                check_tree_icons(item.child(idx))

        for top_idx in range(tree.topLevelItemCount()):
            check_tree_icons(tree.topLevelItem(top_idx))

        opf_item = tree.topLevelItem(7)
        assert opf_item is not None and opf_item.childCount() == 3
        opf_nonlinear_item = opf_item.child(2)
        tree.setCurrentItem(opf_nonlinear_item)
        assert gui.settings_window.ui.settingsStackedWidget.currentWidget() is gui.settings_window.opf_nonlinear_widget

        # Closing SettingsWindow hides it and unchecks the toolbar action without destroying it.
        gui.settings_window.close()
        qt_app.processEvents()
        assert not gui.settings_window.isVisible()
        assert not gui.ui.actionSettings.isChecked()
        assert gui.get_selected_power_flow_options() is not None

        # Toggling actionServer shows and hides ServerWindow.
        gui.ui.actionServer.trigger()
        qt_app.processEvents()
        assert gui.server_window.isVisible()
        assert gui.ui.actionServer.isChecked()
        gui.server_window.close()
        qt_app.processEvents()
        assert not gui.server_window.isVisible()
        assert not gui.ui.actionServer.isChecked()

        # Re-open both and verify the main window still closes cleanly via WindowManager.close_all().
        gui.ui.actionSettings.trigger()
        gui.ui.actionServer.trigger()
        qt_app.processEvents()
        assert gui.close()
    finally:
        gui.close()
        gui.deleteLater()


def test_main_tabs_independent_and_detach_reattach(qt_app: QtWidgets.QApplication) -> None:
    """Verify Grid, Data, and Results are independent widgets that detach and reattach cleanly."""
    gui: VeraGridMainGUI = VeraGridMainGUI()
    try:
        assert gui.diagrams_tab.main_gui is gui
        assert gui.database_tab.main_gui is gui
        assert gui.results_tab.main_gui is gui
        assert gui.ui.mainTabWidget.count() == 3

        floating = gui.window_manager.detach_tab(gui.database_tab)
        qt_app.processEvents()
        assert floating is not None
        assert floating.isVisible()
        assert gui.window_manager.is_tab_detached(gui.database_tab)
        assert gui.ui.mainTabWidget.count() == 2

        # Closing the floating window reattaches DataBaseTabWidget back into mainTabWidget.
        floating.close()
        qt_app.processEvents()
        assert not gui.window_manager.is_tab_detached(gui.database_tab)
        assert gui.ui.mainTabWidget.count() == 3
        assert gui.ui.mainTabWidget.indexOf(gui.database_tab) == 1
    finally:
        gui.close()
        gui.deleteLater()



