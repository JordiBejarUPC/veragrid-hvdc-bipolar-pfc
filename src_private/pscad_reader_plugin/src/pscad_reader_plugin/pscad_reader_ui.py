# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""PySide6 UI layout for the PSCAD Reader plugin window."""

from PySide6 import QtCore, QtWidgets


class Ui_PscadReader:
    """
    Qt widget layout for selecting, inspecting, and importing PSCAD files.
    """

    __slots__ = (
        "mainLayout",
        "sourceLayout",
        "sourceLabel",
        "sourceEdit",
        "sourceButton",
        "libsLayout",
        "libsLabel",
        "libsEdit",
        "libsAddButton",
        "libsClearButton",
        "actionsLayout",
        "summaryLabel",
        "importButton",
        "acceptButton",
        "contentTabs",
        "objectsTab",
        "objectsLayout",
        "objectSplitter",
        "objectsTree",
        "objectsTable",
        "logsTab",
        "logsLayout",
        "logsTree",
    )

    def setupUi(self, parent: QtWidgets.QWidget) -> None:
        """
        Build and arrange all child widgets on ``parent``.

        :param parent: Host ``QWidget``.
        :return: None.
        """
        parent.setWindowTitle("PSCAD Reader")
        parent.resize(960, 620)

        self.mainLayout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(parent)

        # Primary PSCAD file row
        self.sourceLayout: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.sourceLabel: QtWidgets.QLabel = QtWidgets.QLabel("PSCAD file:", parent)
        self.sourceEdit: QtWidgets.QLineEdit = QtWidgets.QLineEdit(parent)
        self.sourceEdit.setPlaceholderText("Select a .pscx, .pswx, or .pslx file...")
        self.sourceButton: QtWidgets.QPushButton = QtWidgets.QPushButton("Browse...", parent)
        self.sourceLayout.addWidget(self.sourceLabel)
        self.sourceLayout.addWidget(self.sourceEdit, 1)
        self.sourceLayout.addWidget(self.sourceButton)
        self.mainLayout.addLayout(self.sourceLayout)

        # Optional extra .pslx libraries row
        self.libsLayout: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.libsLabel: QtWidgets.QLabel = QtWidgets.QLabel("Extra libraries (.pslx):", parent)
        self.libsEdit: QtWidgets.QLineEdit = QtWidgets.QLineEdit(parent)
        self.libsEdit.setPlaceholderText("Optional semicolon-separated .pslx library paths...")
        self.libsAddButton: QtWidgets.QPushButton = QtWidgets.QPushButton("Add .pslx...", parent)
        self.libsClearButton: QtWidgets.QPushButton = QtWidgets.QPushButton("Clear", parent)
        self.libsLayout.addWidget(self.libsLabel)
        self.libsLayout.addWidget(self.libsEdit, 1)
        self.libsLayout.addWidget(self.libsAddButton)
        self.libsLayout.addWidget(self.libsClearButton)
        self.mainLayout.addLayout(self.libsLayout)

        # Action bar
        self.actionsLayout: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.summaryLabel: QtWidgets.QLabel = QtWidgets.QLabel("No PSCAD project loaded.", parent)
        self.importButton: QtWidgets.QPushButton = QtWidgets.QPushButton("Read PSCAD", parent)
        self.acceptButton: QtWidgets.QPushButton = QtWidgets.QPushButton("Accept", parent)
        self.acceptButton.setEnabled(False)
        self.actionsLayout.addWidget(self.summaryLabel, 1)
        self.actionsLayout.addWidget(self.importButton)
        self.actionsLayout.addWidget(self.acceptButton)
        self.mainLayout.addLayout(self.actionsLayout)

        # Tabs (Objects / Logs)
        self.contentTabs: QtWidgets.QTabWidget = QtWidgets.QTabWidget(parent)

        self.objectsTab: QtWidgets.QWidget = QtWidgets.QWidget(self.contentTabs)
        self.objectsLayout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(self.objectsTab)
        self.objectSplitter: QtWidgets.QSplitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal, self.objectsTab)
        self.objectsTree: QtWidgets.QTreeView = QtWidgets.QTreeView(self.objectSplitter)
        self.objectsTree.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.objectsTable: QtWidgets.QTableView = QtWidgets.QTableView(self.objectSplitter)
        self.objectsTable.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.objectsLayout.addWidget(self.objectSplitter)
        self.contentTabs.addTab(self.objectsTab, "Objects")

        self.logsTab: QtWidgets.QWidget = QtWidgets.QWidget(self.contentTabs)
        self.logsLayout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(self.logsTab)
        self.logsTree: QtWidgets.QTreeView = QtWidgets.QTreeView(self.logsTab)
        self.logsLayout.addWidget(self.logsTree)
        self.contentTabs.addTab(self.logsTab, "Logs")

        self.mainLayout.addWidget(self.contentTabs, 1)
