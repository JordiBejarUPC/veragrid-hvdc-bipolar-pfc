# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'export_shell_ui.ui'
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

class Ui_ExportShell(object):
    def setupUi(self, ExportShell):
        if not ExportShell.objectName():
            ExportShell.setObjectName(u"ExportShell")
        ExportShell.resize(920, 600)
        icon = QIcon()
        icon.addFile(u":/Icons/icons/export_pickle.png", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        ExportShell.setWindowIcon(icon)
        self.horizontalLayout = QHBoxLayout(ExportShell)
        self.horizontalLayout.setObjectName(u"horizontalLayout")
        self.exportSplitter = QSplitter(ExportShell)
        self.exportSplitter.setObjectName(u"exportSplitter")
        self.exportSplitter.setOrientation(Qt.Orientation.Horizontal)
        self.exportTreeWidget = QTreeWidget(self.exportSplitter)
        self.exportTreeWidget.setObjectName(u"exportTreeWidget")
        self.exportTreeWidget.setMinimumSize(QSize(180, 0))
        self.exportTreeWidget.setIconSize(QSize(20, 20))
        self.exportTreeWidget.setHeaderHidden(True)
        self.exportSplitter.addWidget(self.exportTreeWidget)
        self.exportScrollArea = QScrollArea(self.exportSplitter)
        self.exportScrollArea.setObjectName(u"exportScrollArea")
        self.exportScrollArea.setFrameShape(QFrame.Shape.NoFrame)
        self.exportScrollArea.setWidgetResizable(True)
        self.exportScrollAreaWidgetContents = QWidget()
        self.exportScrollAreaWidgetContents.setObjectName(u"exportScrollAreaWidgetContents")
        self.exportScrollAreaWidgetContents.setGeometry(QRect(0, 0, 700, 580))
        self.exportScrollLayout = QVBoxLayout(self.exportScrollAreaWidgetContents)
        self.exportScrollLayout.setObjectName(u"exportScrollLayout")
        self.exportScrollLayout.setContentsMargins(0, 0, 0, 0)
        self.exportStackedWidget = QStackedWidget(self.exportScrollAreaWidgetContents)
        self.exportStackedWidget.setObjectName(u"exportStackedWidget")

        self.exportScrollLayout.addWidget(self.exportStackedWidget)

        self.exportScrollArea.setWidget(self.exportScrollAreaWidgetContents)
        self.exportSplitter.addWidget(self.exportScrollArea)

        self.horizontalLayout.addWidget(self.exportSplitter)


        self.retranslateUi(ExportShell)

        QMetaObject.connectSlotsByName(ExportShell)
    # setupUi

    def retranslateUi(self, ExportShell):
        ExportShell.setWindowTitle(QCoreApplication.translate("ExportShell", u"Export", None))
    # retranslateUi

