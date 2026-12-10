# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'plexos_import_gui.ui'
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
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSizePolicy, QSpacerItem, QVBoxLayout, QWidget)
from VeraGrid.Gui.Icons.icons_rc import *

class Ui_Form(object):
    def setupUi(self, Form):
        if not Form.objectName():
            Form.setObjectName(u"Form")
        self.verticalLayout = QVBoxLayout(Form)
        self.verticalLayout.setSpacing(12)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.verticalLayout.setContentsMargins(16, 16, 16, 16)
        self.header_frame = QFrame(Form)
        self.header_frame.setObjectName(u"header_frame")
        self.header_frame.setFrameShape(QFrame.Shape.NoFrame)
        self.header_layout = QHBoxLayout(self.header_frame)
        self.header_layout.setObjectName(u"header_layout")
        self.icon_label = QLabel(self.header_frame)
        self.icon_label.setObjectName(u"icon_label")
        self.icon_label.setMaximumSize(QSize(24, 24))
        self.icon_label.setMinimumSize(QSize(24, 24))

        self.header_layout.addWidget(self.icon_label)

        self.title_label = QLabel(self.header_frame)
        self.title_label.setObjectName(u"title_label")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
        font = QFont()
        font.setPointSize(13)
        font.setBold(True)
        self.title_label.setFont(font)

        self.header_layout.addWidget(self.title_label)


        self.verticalLayout.addWidget(self.header_frame)

        self.header_line = QFrame(Form)
        self.header_line.setObjectName(u"header_line")
        self.header_line.setFrameShape(QFrame.Shape.HLine)
        self.header_line.setFrameShadow(QFrame.Shadow.Sunken)

        self.verticalLayout.addWidget(self.header_line)

        self.description_label = QLabel(Form)
        self.description_label.setObjectName(u"description_label")
        self.description_label.setWordWrap(True)

        self.verticalLayout.addWidget(self.description_label)

        self.ech_frame = QFrame(Form)
        self.ech_frame.setObjectName(u"ech_frame")
        self.ech_frame.setFrameShape(QFrame.Shape.NoFrame)
        self.ech_layout = QHBoxLayout(self.ech_frame)
        self.ech_layout.setObjectName(u"ech_layout")
        self.ech_edit = QLineEdit(self.ech_frame)
        self.ech_edit.setObjectName(u"ech_edit")

        self.ech_layout.addWidget(self.ech_edit)

        self.ech_browse_button = QPushButton(self.ech_frame)
        self.ech_browse_button.setObjectName(u"ech_browse_button")
        icon = QIcon()
        icon.addFile(u":/Icons/icons/magnifying_glass.png", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        self.ech_browse_button.setIcon(icon)

        self.ech_layout.addWidget(self.ech_browse_button)


        self.verticalLayout.addWidget(self.ech_frame)

        self.dta_frame = QFrame(Form)
        self.dta_frame.setObjectName(u"dta_frame")
        self.dta_frame.setFrameShape(QFrame.Shape.NoFrame)
        self.dta_layout = QHBoxLayout(self.dta_frame)
        self.dta_layout.setObjectName(u"dta_layout")
        self.dta_edit = QLineEdit(self.dta_frame)
        self.dta_edit.setObjectName(u"dta_edit")

        self.dta_layout.addWidget(self.dta_edit)

        self.dta_browse_button = QPushButton(self.dta_frame)
        self.dta_browse_button.setObjectName(u"dta_browse_button")
        self.dta_browse_button.setIcon(icon)

        self.dta_layout.addWidget(self.dta_browse_button)

        self.dta_clear_button = QPushButton(self.dta_frame)
        self.dta_clear_button.setObjectName(u"dta_clear_button")
        icon1 = QIcon()
        icon1.addFile(u":/Icons/icons/line_edit_clear_gray.png", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        self.dta_clear_button.setIcon(icon1)

        self.dta_layout.addWidget(self.dta_clear_button)


        self.verticalLayout.addWidget(self.dta_frame)

        self.merge_checkbox = QCheckBox(Form)
        self.merge_checkbox.setObjectName(u"merge_checkbox")

        self.verticalLayout.addWidget(self.merge_checkbox)

        self.verticalSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.verticalLayout.addItem(self.verticalSpacer)

        self.button_frame = QFrame(Form)
        self.button_frame.setObjectName(u"button_frame")
        self.button_frame.setFrameShape(QFrame.Shape.NoFrame)
        self.button_layout = QHBoxLayout(self.button_frame)
        self.button_layout.setObjectName(u"button_layout")
        self.horizontalSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.button_layout.addItem(self.horizontalSpacer)

        self.import_button = QPushButton(self.button_frame)
        self.import_button.setObjectName(u"import_button")

        self.button_layout.addWidget(self.import_button)


        self.verticalLayout.addWidget(self.button_frame)


        self.retranslateUi(Form)

        QMetaObject.connectSlotsByName(Form)
    # setupUi

    def retranslateUi(self, Form):
        self.ech_edit.setPlaceholderText(QCoreApplication.translate("Form", u"PLEXOS project (.xml, .zip, .xlsx)", None))
        self.ech_browse_button.setText(QCoreApplication.translate("Form", u"Browse...", None))
        self.dta_edit.setPlaceholderText(QCoreApplication.translate("Form", u"PLEXOS results folder (optional)", None))
        self.dta_browse_button.setText(QCoreApplication.translate("Form", u"Browse...", None))
#if QT_CONFIG(tooltip)
        self.dta_clear_button.setToolTip(QCoreApplication.translate("Form", u"Remove the optional results folder", None))
#endif // QT_CONFIG(tooltip)
        self.dta_clear_button.setText(QCoreApplication.translate("Form", u"Clear", None))
        self.merge_checkbox.setText(QCoreApplication.translate("Form", u"Merge into current circuit instead of replacing it", None))
        self.import_button.setText(QCoreApplication.translate("Form", u"Import", None))
        pass
    # retranslateUi
