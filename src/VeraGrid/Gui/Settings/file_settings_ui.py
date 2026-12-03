# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'file_settings_ui.ui'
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
from PySide6.QtWidgets import (QApplication, QCheckBox, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QSizePolicy, QSpacerItem,
    QWidget)
from VeraGrid.Gui.Icons.icons_rc import *

class Ui_FileSettingsWidget(object):
    def setupUi(self, FileSettingsWidget):
        if not FileSettingsWidget.objectName():
            FileSettingsWidget.setObjectName(u"FileSettingsWidget")
        self.horizontalLayout_40 = QHBoxLayout(FileSettingsWidget)
        self.horizontalLayout_40.setObjectName(u"horizontalLayout_40")
        self.horizontalLayout_40.setContentsMargins(9, 9, 9, 9)
        self.frame_77 = QFrame(FileSettingsWidget)
        self.frame_77.setObjectName(u"frame_77")
        self.frame_77.setMinimumSize(QSize(0, 0))
        self.frame_77.setFrameShape(QFrame.Shape.NoFrame)
        self.frame_77.setFrameShadow(QFrame.Shadow.Raised)
        self.gridLayout_11 = QGridLayout(self.frame_77)
        self.gridLayout_11.setObjectName(u"gridLayout_11")
        self.gridLayout_11.setContentsMargins(0, 0, 0, 0)
        self.saveResultsCheckBox = QCheckBox(self.frame_77)
        self.saveResultsCheckBox.setObjectName(u"saveResultsCheckBox")

        self.gridLayout_11.addWidget(self.saveResultsCheckBox, 7, 0, 1, 2)

        self.label_136 = QLabel(self.frame_77)
        self.label_136.setObjectName(u"label_136")
        self.label_136.setMinimumSize(QSize(24, 24))
        self.label_136.setMaximumSize(QSize(24, 24))
        self.label_136.setPixmap(QPixmap(u":/Icons/icons/new2c.png"))
        self.label_136.setScaledContents(False)

        self.gridLayout_11.addWidget(self.label_136, 0, 0, 1, 1)

        self.model_version_label = QLabel(self.frame_77)
        self.model_version_label.setObjectName(u"model_version_label")

        self.gridLayout_11.addWidget(self.model_version_label, 4, 0, 1, 2)

        self.label_39 = QLabel(self.frame_77)
        self.label_39.setObjectName(u"label_39")

        self.gridLayout_11.addWidget(self.label_39, 2, 0, 1, 2)

        self.grid_idtag_label = QLabel(self.frame_77)
        self.grid_idtag_label.setObjectName(u"grid_idtag_label")

        self.gridLayout_11.addWidget(self.grid_idtag_label, 6, 0, 1, 2)

        self.file_information_label = QLabel(self.frame_77)
        self.file_information_label.setObjectName(u"file_information_label")
        self.file_information_label.setWordWrap(True)
        self.file_information_label.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse|Qt.TextInteractionFlag.TextSelectableByKeyboard|Qt.TextInteractionFlag.TextSelectableByMouse)

        self.gridLayout_11.addWidget(self.file_information_label, 3, 0, 1, 2)

        self.line_28 = QFrame(self.frame_77)
        self.line_28.setObjectName(u"line_28")
        palette = QPalette()
        brush = QBrush(QColor(186, 189, 182, 255))
        brush.setStyle(Qt.BrushStyle.SolidPattern)
        palette.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText, brush)
        palette.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.WindowText, brush)
        brush1 = QBrush(QColor(190, 190, 190, 255))
        brush1.setStyle(Qt.BrushStyle.SolidPattern)
        palette.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, brush1)
        self.line_28.setPalette(palette)
        self.line_28.setFrameShadow(QFrame.Shadow.Plain)
        self.line_28.setLineWidth(4)
        self.line_28.setFrameShape(QFrame.Shape.HLine)

        self.gridLayout_11.addWidget(self.line_28, 1, 0, 1, 2)

        self.user_name_label = QLabel(self.frame_77)
        self.user_name_label.setObjectName(u"user_name_label")

        self.gridLayout_11.addWidget(self.user_name_label, 5, 0, 1, 2)

        self.label_115 = QLabel(self.frame_77)
        self.label_115.setObjectName(u"label_115")
        palette1 = QPalette()
        brush2 = QBrush(QColor(85, 87, 83, 255))
        brush2.setStyle(Qt.BrushStyle.SolidPattern)
        palette1.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText, brush2)
        brush3 = QBrush(QColor(0, 0, 0, 255))
        brush3.setStyle(Qt.BrushStyle.SolidPattern)
        palette1.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.WindowText, brush3)
        palette1.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, brush1)
        self.label_115.setPalette(palette1)
        font = QFont()
        font.setPointSize(16)
        self.label_115.setFont(font)

        self.gridLayout_11.addWidget(self.label_115, 0, 1, 1, 1)

        self.label_155 = QLabel(self.frame_77)
        self.label_155.setObjectName(u"label_155")

        self.gridLayout_11.addWidget(self.label_155, 8, 0, 1, 1)

        self.verticalSpacer_20 = QSpacerItem(20, 436, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.gridLayout_11.addItem(self.verticalSpacer_20, 9, 1, 1, 1)


        self.horizontalLayout_40.addWidget(self.frame_77)

        self.horizontalSpacer_27 = QSpacerItem(659, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_40.addItem(self.horizontalSpacer_27)


        self.retranslateUi(FileSettingsWidget)

        QMetaObject.connectSlotsByName(FileSettingsWidget)
    # setupUi

    def retranslateUi(self, FileSettingsWidget):
#if QT_CONFIG(tooltip)
        FileSettingsWidget.setToolTip(QCoreApplication.translate("FileSettingsWidget", u"File settings", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.saveResultsCheckBox.setToolTip(QCoreApplication.translate("FileSettingsWidget", u"If checked, the results are stored inside the VeraGrid file in a compressed format.", None))
#endif // QT_CONFIG(tooltip)
        self.saveResultsCheckBox.setText(QCoreApplication.translate("FileSettingsWidget", u"Save results in .veragrid files", None))
        self.label_136.setText("")
        self.model_version_label.setText(QCoreApplication.translate("FileSettingsWidget", u"...", None))
        self.label_39.setText(QCoreApplication.translate("FileSettingsWidget", u"File path", None))
        self.grid_idtag_label.setText(QCoreApplication.translate("FileSettingsWidget", u"...", None))
        self.file_information_label.setText(QCoreApplication.translate("FileSettingsWidget", u"...", None))
        self.user_name_label.setText(QCoreApplication.translate("FileSettingsWidget", u"...", None))
        self.label_115.setText(QCoreApplication.translate("FileSettingsWidget", u"File Information", None))
        self.label_155.setText("")
    # retranslateUi

