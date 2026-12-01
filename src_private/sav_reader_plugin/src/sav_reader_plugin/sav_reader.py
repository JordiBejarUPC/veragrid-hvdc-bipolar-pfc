# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'sav_reader.ui'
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

class Ui_SavReader(object):
    def setupUi(self, SavReader):
        if not SavReader.objectName():
            SavReader.setObjectName(u"SavReader")
        SavReader.setMinimumSize(QSize(900, 650))
        self.verticalLayout = QVBoxLayout(SavReader)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.noticeLabel = QLabel(SavReader)
        self.noticeLabel.setObjectName(u"noticeLabel")
        self.noticeLabel.setWordWrap(True)

        self.verticalLayout.addWidget(self.noticeLabel)

        self.formLayout = QFormLayout()
        self.formLayout.setObjectName(u"formLayout")
        self.sourceLabel = QLabel(SavReader)
        self.sourceLabel.setObjectName(u"sourceLabel")

        self.formLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.sourceLabel)

        self.sourceLayout = QHBoxLayout()
        self.sourceLayout.setObjectName(u"sourceLayout")
        self.sourceEdit = QLineEdit(SavReader)
        self.sourceEdit.setObjectName(u"sourceEdit")

        self.sourceLayout.addWidget(self.sourceEdit)

        self.sourceButton = QPushButton(SavReader)
        self.sourceButton.setObjectName(u"sourceButton")

        self.sourceLayout.addWidget(self.sourceButton)


        self.formLayout.setLayout(0, QFormLayout.ItemRole.FieldRole, self.sourceLayout)


        self.verticalLayout.addLayout(self.formLayout)

        self.importButton = QPushButton(SavReader)
        self.importButton.setObjectName(u"importButton")

        self.verticalLayout.addWidget(self.importButton)

        self.contentTabs = QTabWidget(SavReader)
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

        self.buttonsSeparator = QFrame(SavReader)
        self.buttonsSeparator.setObjectName(u"buttonsSeparator")
        self.buttonsSeparator.setFrameShape(QFrame.Shape.HLine)
        self.buttonsSeparator.setFrameShadow(QFrame.Shadow.Sunken)

        self.verticalLayout.addWidget(self.buttonsSeparator)

        self.buttonsFrame = QFrame(SavReader)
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


        self.retranslateUi(SavReader)

        QMetaObject.connectSlotsByName(SavReader)
    # setupUi

    def retranslateUi(self, SavReader):
        SavReader.setWindowTitle(QCoreApplication.translate("SavReader", u"PSS/E SAV reader", None))
        self.noticeLabel.setText(QCoreApplication.translate("SavReader", u"Experimental import: some SAV sections and fields may not be decoded.", None))
        self.sourceLabel.setText(QCoreApplication.translate("SavReader", u"SAV file", None))
        self.sourceButton.setText(QCoreApplication.translate("SavReader", u"Browse\u2026", None))
        self.importButton.setText(QCoreApplication.translate("SavReader", u"Read SAV", None))
        self.contentTabs.setTabText(self.contentTabs.indexOf(self.objectsTab), QCoreApplication.translate("SavReader", u"Objects", None))
        self.contentTabs.setTabText(self.contentTabs.indexOf(self.logsTab), QCoreApplication.translate("SavReader", u"Logs", None))
        self.acceptButton.setText(QCoreApplication.translate("SavReader", u"Accept", None))
#if QT_CONFIG(tooltip)
        self.acceptButton.setToolTip(QCoreApplication.translate("SavReader", u"Convert the loaded objects and replace the current VeraGrid circuit and results.", None))
#endif // QT_CONFIG(tooltip)
    # retranslateUi

