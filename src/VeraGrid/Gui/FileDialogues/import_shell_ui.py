# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'import_shell_ui.ui'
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
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout,
    QHeaderView, QScrollArea, QSizePolicy, QSplitter,
    QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget)
from VeraGrid.Gui.Icons.icons_rc import *

class Ui_ImportShell(object):
    def setupUi(self, ImportShell):
        if not ImportShell.objectName():
            ImportShell.setObjectName(u"ImportShell")
        ImportShell.resize(920, 600)
        icon = QIcon()
        icon.addFile(u":/Icons/icons/import.png", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        ImportShell.setWindowIcon(icon)
        self.horizontalLayout = QHBoxLayout(ImportShell)
        self.horizontalLayout.setObjectName(u"horizontalLayout")
        self.importSplitter = QSplitter(ImportShell)
        self.importSplitter.setObjectName(u"importSplitter")
        self.importSplitter.setOrientation(Qt.Orientation.Horizontal)
        self.importTreeWidget = QTreeWidget(self.importSplitter)
        self.importTreeWidget.setObjectName(u"importTreeWidget")
        self.importTreeWidget.setMinimumSize(QSize(180, 0))
        self.importTreeWidget.setIconSize(QSize(20, 20))
        self.importTreeWidget.setHeaderHidden(True)
        self.importSplitter.addWidget(self.importTreeWidget)
        self.importScrollArea = QScrollArea(self.importSplitter)
        self.importScrollArea.setObjectName(u"importScrollArea")
        self.importScrollArea.setFrameShape(QFrame.Shape.NoFrame)
        self.importScrollArea.setWidgetResizable(True)
        self.importScrollAreaWidgetContents = QWidget()
        self.importScrollAreaWidgetContents.setObjectName(u"importScrollAreaWidgetContents")
        self.importScrollAreaWidgetContents.setGeometry(QRect(0, 0, 700, 580))
        self.importScrollLayout = QVBoxLayout(self.importScrollAreaWidgetContents)
        self.importScrollLayout.setObjectName(u"importScrollLayout")
        self.importScrollLayout.setContentsMargins(0, 0, 0, 0)
        self.importStackedWidget = QStackedWidget(self.importScrollAreaWidgetContents)
        self.importStackedWidget.setObjectName(u"importStackedWidget")

        self.importScrollLayout.addWidget(self.importStackedWidget)

        self.importScrollArea.setWidget(self.importScrollAreaWidgetContents)
        self.importSplitter.addWidget(self.importScrollArea)

        self.horizontalLayout.addWidget(self.importSplitter)


        self.retranslateUi(ImportShell)

        QMetaObject.connectSlotsByName(ImportShell)
    # setupUi

    def retranslateUi(self, ImportShell):
        ImportShell.setWindowTitle(QCoreApplication.translate("ImportShell", u"Import", None))
    # retranslateUi

