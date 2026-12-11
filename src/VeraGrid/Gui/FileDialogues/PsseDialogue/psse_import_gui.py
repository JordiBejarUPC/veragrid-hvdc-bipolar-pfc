# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'psse_import_gui.ui'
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
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFormLayout,
    QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSizePolicy, QSpacerItem, QVBoxLayout,
    QWidget)
from VeraGrid.Gui.Icons.icons_rc import *
from VeraGrid.Gui.Icons.icons_rc import *
from VeraGrid.Gui.Icons.icons_rc import *
from VeraGrid.Gui.Icons.icons_rc import *

class Ui_PsseImportDialog(object):
    def setupUi(self, PsseImportDialog):
        if not PsseImportDialog.objectName():
            PsseImportDialog.setObjectName(u"PsseImportDialog")
        PsseImportDialog.resize(318, 202)
        icon = QIcon()
        icon.addFile(u":/Icons/icons/psse.png", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        PsseImportDialog.setWindowIcon(icon)
        self.verticalLayout_2 = QVBoxLayout(PsseImportDialog)
        self.verticalLayout_2.setObjectName(u"verticalLayout_2")
        self.verticalLayout_2.setContentsMargins(16, 16, 16, 16)
        self.headerFrame = QFrame(PsseImportDialog)
        self.headerFrame.setObjectName(u"headerFrame")
        self.headerFrame.setFrameShape(QFrame.Shape.NoFrame)
        self.headerFrame.setMinimumSize(QSize(0, 24))
        self.headerFrame.setMaximumSize(QSize(16777215, 24))
        self.headerLayout = QHBoxLayout(self.headerFrame)
        self.headerLayout.setSpacing(6)
        self.headerLayout.setObjectName(u"headerLayout")
        self.headerLayout.setContentsMargins(0, 0, 0, 0)
        self.iconLabel = QLabel(self.headerFrame)
        self.iconLabel.setObjectName(u"iconLabel")
        self.iconLabel.setMaximumSize(QSize(24, 24))
        self.iconLabel.setPixmap(QPixmap(u":/Icons/icons/psse.png"))
        self.iconLabel.setScaledContents(True)
        self.iconLabel.setMinimumSize(QSize(24, 24))

        self.headerLayout.addWidget(self.iconLabel)

        self.titleLabel = QLabel(self.headerFrame)
        self.titleLabel.setObjectName(u"titleLabel")
        self.titleLabel.setAlignment(Qt.AlignmentFlag.AlignLeading|Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
        font = QFont()
        font.setPointSize(13)
        font.setBold(True)
        self.titleLabel.setFont(font)

        self.headerLayout.addWidget(self.titleLabel)


        self.verticalLayout_2.addWidget(self.headerFrame)

        self.selectionFrame = QFrame(PsseImportDialog)
        self.selectionFrame.setObjectName(u"selectionFrame")
        self.selectionFrame.setFrameShape(QFrame.Shape.NoFrame)
        self.selectionLayout = QHBoxLayout(self.selectionFrame)
        self.selectionLayout.setObjectName(u"selectionLayout")
        self.fileLineEdit = QLineEdit(self.selectionFrame)
        self.fileLineEdit.setObjectName(u"fileLineEdit")
        self.fileLineEdit.setReadOnly(True)

        self.selectionLayout.addWidget(self.fileLineEdit)

        self.selectFileButton = QPushButton(self.selectionFrame)
        self.selectFileButton.setObjectName(u"selectFileButton")
        icon1 = QIcon()
        icon1.addFile(u":/Icons/icons/magnifying_glass.png", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        self.selectFileButton.setIcon(icon1)

        self.selectionLayout.addWidget(self.selectFileButton)


        self.verticalLayout_2.addWidget(self.selectionFrame)

        self.frame_77 = QFrame(PsseImportDialog)
        self.frame_77.setObjectName(u"frame_77")
        self.frame_77.setMinimumSize(QSize(300, 0))
        self.frame_77.setFrameShape(QFrame.Shape.NoFrame)
        self.frame_77.setFrameShadow(QFrame.Shadow.Raised)
        self.formLayout = QFormLayout(self.frame_77)
        self.formLayout.setObjectName(u"formLayout")
        self.use_short_names_checkBox = QCheckBox(self.frame_77)
        self.use_short_names_checkBox.setObjectName(u"use_short_names_checkBox")

        self.formLayout.setWidget(1, QFormLayout.ItemRole.SpanningRole, self.use_short_names_checkBox)

        self.adjust_taps_to_discrete_positions_checkBox = QCheckBox(self.frame_77)
        self.adjust_taps_to_discrete_positions_checkBox.setObjectName(u"adjust_taps_to_discrete_positions_checkBox")

        self.formLayout.setWidget(0, QFormLayout.ItemRole.SpanningRole, self.adjust_taps_to_discrete_positions_checkBox)

        self.flatten_virtual_taps_checkBox = QCheckBox(self.frame_77)
        self.flatten_virtual_taps_checkBox.setObjectName(u"flatten_virtual_taps_checkBox")

        self.formLayout.setWidget(2, QFormLayout.ItemRole.SpanningRole, self.flatten_virtual_taps_checkBox)


        self.verticalLayout_2.addWidget(self.frame_77)

        self.verticalSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.verticalLayout_2.addItem(self.verticalSpacer)

        self.buttonFrame = QFrame(PsseImportDialog)
        self.buttonFrame.setObjectName(u"buttonFrame")
        self.buttonFrame.setFrameShape(QFrame.Shape.NoFrame)
        self.buttonLayout = QHBoxLayout(self.buttonFrame)
        self.buttonLayout.setObjectName(u"buttonLayout")
        self.horizontalSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.buttonLayout.addItem(self.horizontalSpacer)

        self.importButton = QPushButton(self.buttonFrame)
        self.importButton.setObjectName(u"importButton")
        icon2 = QIcon()
        icon2.addFile(u":/Icons/icons/import.png", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        self.importButton.setIcon(icon2)

        self.buttonLayout.addWidget(self.importButton)


        self.verticalLayout_2.addWidget(self.buttonFrame)


        self.retranslateUi(PsseImportDialog)

        QMetaObject.connectSlotsByName(PsseImportDialog)
    # setupUi

    def retranslateUi(self, PsseImportDialog):
        PsseImportDialog.setWindowTitle(QCoreApplication.translate("PsseImportDialog", u"PSS/e import", None))
        self.titleLabel.setText(QCoreApplication.translate("PsseImportDialog", u"PSS/e Import", None))
        self.fileLineEdit.setPlaceholderText(QCoreApplication.translate("PsseImportDialog", u"Select a RAW or RAWX file...", None))
        self.selectFileButton.setText(QCoreApplication.translate("PsseImportDialog", u"Select file...", None))
#if QT_CONFIG(tooltip)
        self.use_short_names_checkBox.setToolTip(QCoreApplication.translate("PsseImportDialog", u"<html><head/><body><p>Use &quot;I_J_ckt&quot; insetad of </p><p>&quot;I_Iname_VI_J_Jname_VJ_ckt&quot;</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.use_short_names_checkBox.setText(QCoreApplication.translate("PsseImportDialog", u"Use short branch names", None))
#if QT_CONFIG(tooltip)
        self.adjust_taps_to_discrete_positions_checkBox.setToolTip(QCoreApplication.translate("PsseImportDialog", u"<html><head/><body><p>PSS/e taps might not come adjusted </p><p>to the specified tap positions, </p><p>Do you want to adjust them?</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.adjust_taps_to_discrete_positions_checkBox.setText(QCoreApplication.translate("PsseImportDialog", u"Adjust taps to integer positions", None))
#if QT_CONFIG(tooltip)
        self.flatten_virtual_taps_checkBox.setToolTip(QCoreApplication.translate("PsseImportDialog", u"<html><head/><body><p>PSS/e does not handle the difference of nominal </p><p>voltage between the bus and the transformer (the vitual tap) </p><p>If checked, this will make the transformer nominal voltages </p><p>equal to the buses nominal voltage to behave like PSS/e</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.flatten_virtual_taps_checkBox.setText(QCoreApplication.translate("PsseImportDialog", u"Flatten virtual taps", None))
        self.importButton.setText(QCoreApplication.translate("PsseImportDialog", u"Import", None))
    # retranslateUi
