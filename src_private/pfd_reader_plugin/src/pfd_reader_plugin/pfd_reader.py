# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'pfd_reader.ui'
##
## Created by: Qt User Interface Compiler version 6.11.0
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFormLayout, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QPushButton, QSizePolicy, QSpacerItem, QSplitter,
    QTabWidget, QTableView, QTreeView, QVBoxLayout,
    QWidget)

class Ui_PfdReader(object):
    def setupUi(self, PfdReader):
        if not PfdReader.objectName():
            PfdReader.setObjectName(u"PfdReader")
        PfdReader.setMinimumSize(QSize(900, 650))
        self.verticalLayout = QVBoxLayout(PfdReader)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.noticeLabel = QLabel(PfdReader)
        self.noticeLabel.setObjectName(u"noticeLabel")
        self.noticeLabel.setWordWrap(True)

        self.verticalLayout.addWidget(self.noticeLabel)

        self.formLayout = QFormLayout()
        self.formLayout.setObjectName(u"formLayout")
        self.sourceLabel = QLabel(PfdReader)
        self.sourceLabel.setObjectName(u"sourceLabel")

        self.formLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.sourceLabel)

        self.sourceLayout = QHBoxLayout()
        self.sourceLayout.setObjectName(u"sourceLayout")
        self.sourceEdit = QLineEdit(PfdReader)
        self.sourceEdit.setObjectName(u"sourceEdit")

        self.sourceLayout.addWidget(self.sourceEdit)

        self.sourceButton = QPushButton(PfdReader)
        self.sourceButton.setObjectName(u"sourceButton")

        self.sourceLayout.addWidget(self.sourceButton)


        self.formLayout.setLayout(0, QFormLayout.ItemRole.FieldRole, self.sourceLayout)

        self.libraryLabel = QLabel(PfdReader)
        self.libraryLabel.setObjectName(u"libraryLabel")

        self.formLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.libraryLabel)

        self.libraryLayout = QHBoxLayout()
        self.libraryLayout.setObjectName(u"libraryLayout")
        self.libraryEdit = QLineEdit(PfdReader)
        self.libraryEdit.setObjectName(u"libraryEdit")

        self.libraryLayout.addWidget(self.libraryEdit)

        self.libraryButton = QPushButton(PfdReader)
        self.libraryButton.setObjectName(u"libraryButton")

        self.libraryLayout.addWidget(self.libraryButton)


        self.formLayout.setLayout(1, QFormLayout.ItemRole.FieldRole, self.libraryLayout)


        self.verticalLayout.addLayout(self.formLayout)

        self.importButton = QPushButton(PfdReader)
        self.importButton.setObjectName(u"importButton")

        self.verticalLayout.addWidget(self.importButton)

        self.contentTabs = QTabWidget(PfdReader)
        self.contentTabs.setObjectName(u"contentTabs")
        self.objectsTab = QWidget()
        self.objectsTab.setObjectName(u"objectsTab")
        self.objectsLayout = QVBoxLayout(self.objectsTab)
        self.objectsLayout.setObjectName(u"objectsLayout")
        self.objectSplitter = QSplitter(self.objectsTab)
        self.objectSplitter.setObjectName(u"objectSplitter")
        self.objectSplitter.setOrientation(Qt.Horizontal)
        self.objectsTree = QTreeView(self.objectSplitter)
        self.objectsTree.setObjectName(u"objectsTree")
        self.objectsTree.setHeaderHidden(False)
        self.objectSplitter.addWidget(self.objectsTree)
        self.objectsTable = QTableView(self.objectSplitter)
        self.objectsTable.setObjectName(u"objectsTable")
        self.objectsTable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.objectsTable.setAlternatingRowColors(True)
        self.objectSplitter.addWidget(self.objectsTable)

        self.objectsLayout.addWidget(self.objectSplitter)

        self.contentTabs.addTab(self.objectsTab, "")
        self.logsTab = QWidget()
        self.logsTab.setObjectName(u"logsTab")
        self.logsLayout = QVBoxLayout(self.logsTab)
        self.logsLayout.setObjectName(u"logsLayout")
        self.logsTree = QTreeView(self.logsTab)
        self.logsTree.setObjectName(u"logsTree")
        self.logsTree.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.logsTree.setAlternatingRowColors(True)

        self.logsLayout.addWidget(self.logsTree)

        self.contentTabs.addTab(self.logsTab, "")

        self.verticalLayout.addWidget(self.contentTabs)

        self.buttonsSeparator = QFrame(PfdReader)
        self.buttonsSeparator.setObjectName(u"buttonsSeparator")
        self.buttonsSeparator.setFrameShape(QFrame.Shape.HLine)
        self.buttonsSeparator.setFrameShadow(QFrame.Shadow.Sunken)

        self.verticalLayout.addWidget(self.buttonsSeparator)

        self.buttonsFrame = QFrame(PfdReader)
        self.buttonsFrame.setObjectName(u"buttonsFrame")
        self.buttonsLayout = QHBoxLayout(self.buttonsFrame)
        self.buttonsLayout.setObjectName(u"buttonsLayout")
        self.buttonsLayout.setContentsMargins(0, 0, 0, 0)
        self.buttonSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.buttonsLayout.addItem(self.buttonSpacer)

        self.acceptButton = QPushButton(self.buttonsFrame)
        self.acceptButton.setObjectName(u"acceptButton")
        self.acceptButton.setEnabled(False)

        self.buttonsLayout.addWidget(self.acceptButton)


        self.verticalLayout.addWidget(self.buttonsFrame)


        self.retranslateUi(PfdReader)

        QMetaObject.connectSlotsByName(PfdReader)
    # setupUi

    def retranslateUi(self, PfdReader):
        PfdReader.setWindowTitle(QCoreApplication.translate("PfdReader", u"PowerFactory PFD reader", None))
        self.noticeLabel.setText(QCoreApplication.translate("PfdReader", u"Experimental import: some objects and references may not be decoded.", None))
        self.sourceLabel.setText(QCoreApplication.translate("PfdReader", u"PFD file", None))
        self.sourceButton.setText(QCoreApplication.translate("PfdReader", u"Browse\u2026", None))
        self.libraryLabel.setText(QCoreApplication.translate("PfdReader", u"Library PFD (optional)", None))
#if QT_CONFIG(tooltip)
        self.libraryLabel.setToolTip(QCoreApplication.translate("PfdReader", u"Optional separate PowerFactory library export (.pfd), not the project file. Some projects refer to model definitions stored outside the project. If you have the matching exported library, select it here and the reader will attempt to attach supported block definitions whose identities and references can be verified. Leave this blank if you do not have a library or your project does not need one; the project can still be imported. Resolution is experimental and does not cover every external object. Check the import diagnostics for unresolved references and rejected definitions.", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.libraryEdit.setToolTip(QCoreApplication.translate("PfdReader", u"Optional separate PowerFactory library export (.pfd), not the project file. Some projects refer to model definitions stored outside the project. If you have the matching exported library, select it here and the reader will attempt to attach supported block definitions whose identities and references can be verified. Leave this blank if you do not have a library or your project does not need one; the project can still be imported. Resolution is experimental and does not cover every external object. Check the import diagnostics for unresolved references and rejected definitions.", None))
#endif // QT_CONFIG(tooltip)
        self.libraryButton.setText(QCoreApplication.translate("PfdReader", u"Browse\u2026", None))
#if QT_CONFIG(tooltip)
        self.libraryButton.setToolTip(QCoreApplication.translate("PfdReader", u"Optional separate PowerFactory library export (.pfd), not the project file. Some projects refer to model definitions stored outside the project. If you have the matching exported library, select it here and the reader will attempt to attach supported block definitions whose identities and references can be verified. Leave this blank if you do not have a library or your project does not need one; the project can still be imported. Resolution is experimental and does not cover every external object. Check the import diagnostics for unresolved references and rejected definitions.", None))
#endif // QT_CONFIG(tooltip)
        self.importButton.setText(QCoreApplication.translate("PfdReader", u"Read PFD", None))
        self.contentTabs.setTabText(self.contentTabs.indexOf(self.objectsTab), QCoreApplication.translate("PfdReader", u"Objects", None))
        self.contentTabs.setTabText(self.contentTabs.indexOf(self.logsTab), QCoreApplication.translate("PfdReader", u"Logs", None))
        self.acceptButton.setText(QCoreApplication.translate("PfdReader", u"Accept", None))
#if QT_CONFIG(tooltip)
        self.acceptButton.setToolTip(QCoreApplication.translate("PfdReader", u"Convert the loaded objects and replace the current VeraGrid circuit and results.", None))
#endif // QT_CONFIG(tooltip)
    # retranslateUi

