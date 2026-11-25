# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'diagram_settings.ui'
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
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog,
    QDoubleSpinBox, QLabel, QSizePolicy, QVBoxLayout,
    QWidget)

class Ui_DiagramSettingsWindow(object):
    def setupUi(self, DiagramSettingsWindow):
        if not DiagramSettingsWindow.objectName():
            DiagramSettingsWindow.setObjectName(u"DiagramSettingsWindow")
        self.verticalLayout = QVBoxLayout(DiagramSettingsWindow)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.paletteLabel = QLabel(DiagramSettingsWindow)
        self.paletteLabel.setObjectName(u"paletteLabel")

        self.verticalLayout.addWidget(self.paletteLabel)

        self.palette_comboBox = QComboBox(DiagramSettingsWindow)
        self.palette_comboBox.setObjectName(u"palette_comboBox")

        self.verticalLayout.addWidget(self.palette_comboBox)

        self.defaultBusVoltageLabel = QLabel(DiagramSettingsWindow)
        self.defaultBusVoltageLabel.setObjectName(u"defaultBusVoltageLabel")

        self.verticalLayout.addWidget(self.defaultBusVoltageLabel)

        self.defaultBusVoltageSpinBox = QDoubleSpinBox(DiagramSettingsWindow)
        self.defaultBusVoltageSpinBox.setObjectName(u"defaultBusVoltageSpinBox")
        self.defaultBusVoltageSpinBox.setMinimum(0.000000000000000)
        self.defaultBusVoltageSpinBox.setMaximum(1000000.000000000000000)
        self.defaultBusVoltageSpinBox.setValue(10.000000000000000)

        self.verticalLayout.addWidget(self.defaultBusVoltageSpinBox)

        self.explosionLabel = QLabel(DiagramSettingsWindow)
        self.explosionLabel.setObjectName(u"explosionLabel")

        self.verticalLayout.addWidget(self.explosionLabel)

        self.explosion_factor_doubleSpinBox = QDoubleSpinBox(DiagramSettingsWindow)
        self.explosion_factor_doubleSpinBox.setObjectName(u"explosion_factor_doubleSpinBox")
        self.explosion_factor_doubleSpinBox.setMinimum(0.010000000000000)
        self.explosion_factor_doubleSpinBox.setMaximum(100.000000000000000)
        self.explosion_factor_doubleSpinBox.setValue(1.100000000000000)

        self.verticalLayout.addWidget(self.explosion_factor_doubleSpinBox)

        self.use_schematic_objects_color_checkBox = QCheckBox(DiagramSettingsWindow)
        self.use_schematic_objects_color_checkBox.setObjectName(u"use_schematic_objects_color_checkBox")

        self.verticalLayout.addWidget(self.use_schematic_objects_color_checkBox)

        self.orthogonal_grid_checkBox = QCheckBox(DiagramSettingsWindow)
        self.orthogonal_grid_checkBox.setObjectName(u"orthogonal_grid_checkBox")

        self.verticalLayout.addWidget(self.orthogonal_grid_checkBox)

        self.gridSpacingLabel = QLabel(DiagramSettingsWindow)
        self.gridSpacingLabel.setObjectName(u"gridSpacingLabel")

        self.verticalLayout.addWidget(self.gridSpacingLabel)

        self.gridSpacingSpinBox = QDoubleSpinBox(DiagramSettingsWindow)
        self.gridSpacingSpinBox.setObjectName(u"gridSpacingSpinBox")
        self.gridSpacingSpinBox.setMinimum(1.000000000000000)
        self.gridSpacingSpinBox.setMaximum(1000.000000000000000)
        self.gridSpacingSpinBox.setValue(20.000000000000000)

        self.verticalLayout.addWidget(self.gridSpacingSpinBox)


        self.retranslateUi(DiagramSettingsWindow)

        QMetaObject.connectSlotsByName(DiagramSettingsWindow)
    # setupUi

    def retranslateUi(self, DiagramSettingsWindow):
        DiagramSettingsWindow.setWindowTitle(QCoreApplication.translate("DiagramSettingsWindow", u"Schematic settings", None))
        self.paletteLabel.setText(QCoreApplication.translate("DiagramSettingsWindow", u"Palette", None))
        self.defaultBusVoltageLabel.setText(QCoreApplication.translate("DiagramSettingsWindow", u"Default bus voltage (kV)", None))
        self.explosionLabel.setText(QCoreApplication.translate("DiagramSettingsWindow", u"Expansion factor", None))
        self.use_schematic_objects_color_checkBox.setText(QCoreApplication.translate("DiagramSettingsWindow", u"Use the objects' color", None))
        self.orthogonal_grid_checkBox.setText(QCoreApplication.translate("DiagramSettingsWindow", u"Orthogonal grid and snapping", None))
        self.gridSpacingLabel.setText(QCoreApplication.translate("DiagramSettingsWindow", u"Grid spacing", None))
    # retranslateUi

