# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'symbolic_block_template_editor.ui'
##
## Created by: Qt User Interface Compiler version 6.11.0
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import QCoreApplication, QMetaObject, QRect, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class Ui_SymbolicBlockTemplateEditor(object):
    def setupUi(self, SymbolicBlockTemplateEditor):
        if not SymbolicBlockTemplateEditor.objectName():
            SymbolicBlockTemplateEditor.setObjectName(u"SymbolicBlockTemplateEditor")
        SymbolicBlockTemplateEditor.resize(880, 520)
        self.verticalLayout = QVBoxLayout(SymbolicBlockTemplateEditor)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.sourceGroupBox = QGroupBox(SymbolicBlockTemplateEditor)
        self.sourceGroupBox.setObjectName(u"sourceGroupBox")
        source_group_size_policy = QSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Maximum,
        )
        source_group_size_policy.setHorizontalStretch(0)
        source_group_size_policy.setVerticalStretch(0)
        source_group_size_policy.setHeightForWidth(
            self.sourceGroupBox.sizePolicy().hasHeightForWidth()
        )
        self.sourceGroupBox.setSizePolicy(source_group_size_policy)
        self.sourceGridLayout = QGridLayout(self.sourceGroupBox)
        self.sourceGridLayout.setObjectName(u"sourceGridLayout")
        self.fileLabel = QLabel(self.sourceGroupBox)
        self.fileLabel.setObjectName(u"fileLabel")
        self.sourceGridLayout.addWidget(self.fileLabel, 0, 0, 1, 1)
        self.sourcePathLineEdit = QLineEdit(self.sourceGroupBox)
        self.sourcePathLineEdit.setObjectName(u"sourcePathLineEdit")
        self.sourcePathLineEdit.setReadOnly(True)
        self.sourceGridLayout.addWidget(self.sourcePathLineEdit, 0, 1, 1, 1)
        self.browsePushButton = QPushButton(self.sourceGroupBox)
        self.browsePushButton.setObjectName(u"browsePushButton")
        self.sourceGridLayout.addWidget(self.browsePushButton, 0, 2, 1, 1)
        self.sourceTypeLabel = QLabel(self.sourceGroupBox)
        self.sourceTypeLabel.setObjectName(u"sourceTypeLabel")
        self.sourceGridLayout.addWidget(self.sourceTypeLabel, 1, 0, 1, 1)
        self.sourceTypeValueLabel = QLabel(self.sourceGroupBox)
        self.sourceTypeValueLabel.setObjectName(u"sourceTypeValueLabel")
        self.sourceGridLayout.addWidget(self.sourceTypeValueLabel, 1, 1, 1, 1)
        self.domainLabel = QLabel(self.sourceGroupBox)
        self.domainLabel.setObjectName(u"domainLabel")
        self.sourceGridLayout.addWidget(self.domainLabel, 2, 0, 1, 1)
        self.domainComboBox = QComboBox(self.sourceGroupBox)
        self.domainComboBox.setObjectName(u"domainComboBox")
        self.sourceGridLayout.addWidget(self.domainComboBox, 2, 1, 1, 1)
        self.blockNameLabel = QLabel(self.sourceGroupBox)
        self.blockNameLabel.setObjectName(u"blockNameLabel")
        self.sourceGridLayout.addWidget(self.blockNameLabel, 3, 0, 1, 1)
        self.blockNameLineEdit = QLineEdit(self.sourceGroupBox)
        self.blockNameLineEdit.setObjectName(u"blockNameLineEdit")
        self.sourceGridLayout.addWidget(self.blockNameLineEdit, 3, 1, 1, 1)
        self.deviceTypeLabel = QLabel(self.sourceGroupBox)
        self.deviceTypeLabel.setObjectName(u"deviceTypeLabel")
        self.sourceGridLayout.addWidget(self.deviceTypeLabel, 4, 0, 1, 1)
        self.deviceTypeComboBox = QComboBox(self.sourceGroupBox)
        self.deviceTypeComboBox.setObjectName(u"deviceTypeComboBox")
        self.sourceGridLayout.addWidget(self.deviceTypeComboBox, 4, 1, 1, 1)
        self.verticalLayout.addWidget(self.sourceGroupBox)
        self.instructionsLabel = QLabel(SymbolicBlockTemplateEditor)
        self.instructionsLabel.setObjectName(u"instructionsLabel")
        self.instructionsLabel.setWordWrap(True)
        self.verticalLayout.addWidget(self.instructionsLabel)
        self.templatesTableWidget = QTableWidget(SymbolicBlockTemplateEditor)
        if self.templatesTableWidget.columnCount() < 3:
            self.templatesTableWidget.setColumnCount(3)
        self.templatesTableWidget.setHorizontalHeaderItem(0, QTableWidgetItem())
        self.templatesTableWidget.setHorizontalHeaderItem(1, QTableWidgetItem())
        self.templatesTableWidget.setHorizontalHeaderItem(2, QTableWidgetItem())
        self.templatesTableWidget.setObjectName(u"templatesTableWidget")
        self.templatesTableWidget.setAlternatingRowColors(True)
        self.templatesTableWidget.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.templatesTableWidget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.verticalLayout.addWidget(self.templatesTableWidget)
        self.emptyAreaWidget = QWidget(SymbolicBlockTemplateEditor)
        self.emptyAreaWidget.setObjectName(u"emptyAreaWidget")
        empty_area_size_policy = QSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        empty_area_size_policy.setHorizontalStretch(0)
        empty_area_size_policy.setVerticalStretch(0)
        empty_area_size_policy.setHeightForWidth(
            self.emptyAreaWidget.sizePolicy().hasHeightForWidth()
        )
        self.emptyAreaWidget.setSizePolicy(empty_area_size_policy)
        self.verticalLayout.addWidget(self.emptyAreaWidget)
        self.statusLabel = QLabel(SymbolicBlockTemplateEditor)
        self.statusLabel.setObjectName(u"statusLabel")
        self.statusLabel.setWordWrap(True)
        self.verticalLayout.addWidget(self.statusLabel)
        self.buttonBox = QDialogButtonBox(SymbolicBlockTemplateEditor)
        self.buttonBox.setObjectName(u"buttonBox")
        self.buttonBox.setOrientation(Qt.Orientation.Horizontal)
        self.buttonBox.setStandardButtons(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        self.verticalLayout.addWidget(self.buttonBox)
        self.retranslateUi(SymbolicBlockTemplateEditor)
        QMetaObject.connectSlotsByName(SymbolicBlockTemplateEditor)

    def retranslateUi(self, SymbolicBlockTemplateEditor):
        SymbolicBlockTemplateEditor.setWindowTitle(
            QCoreApplication.translate(
                "SymbolicBlockTemplateEditor",
                u"Symbolic Block Template Editor",
                None,
            )
        )
        self.sourceGroupBox.setTitle(
            QCoreApplication.translate("SymbolicBlockTemplateEditor", u"Import source", None)
        )
        self.fileLabel.setText(
            QCoreApplication.translate("SymbolicBlockTemplateEditor", u"File", None)
        )
        self.browsePushButton.setText(
            QCoreApplication.translate("SymbolicBlockTemplateEditor", u"Browse...", None)
        )
        self.sourceTypeLabel.setText(
            QCoreApplication.translate("SymbolicBlockTemplateEditor", u"Source type", None)
        )
        self.sourceTypeValueLabel.setText(
            QCoreApplication.translate("SymbolicBlockTemplateEditor", u"No file selected", None)
        )
        self.domainLabel.setText(
            QCoreApplication.translate("SymbolicBlockTemplateEditor", u"Target domain", None)
        )
        self.blockNameLabel.setText(
            QCoreApplication.translate("SymbolicBlockTemplateEditor", u"Block name", None)
        )
        self.deviceTypeLabel.setText(
            QCoreApplication.translate("SymbolicBlockTemplateEditor", u"Device type", None)
        )
        self.deviceTypeComboBox.setToolTip(
            QCoreApplication.translate(
                "SymbolicBlockTemplateEditor",
                u"Non-device templates are available from the dynamic library. Selecting a device type also makes the template available to compatible device template selectors.",
                None,
            )
        )
        self.instructionsLabel.setText(
            QCoreApplication.translate(
                "SymbolicBlockTemplateEditor",
                u"",
                None,
            )
        )
        column_labels = (
            u"Domain",
            u"Name",
            u"Device type",
        )
        column_index = 0
        for column_label in column_labels:
            item = self.templatesTableWidget.horizontalHeaderItem(column_index)
            item.setText(
                QCoreApplication.translate("SymbolicBlockTemplateEditor", column_label, None)
            )
            column_index += 1
        self.statusLabel.setText(
            QCoreApplication.translate(
                "SymbolicBlockTemplateEditor",
                u"",
                None,
            )
        )
