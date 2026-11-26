# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'power_import_dialog.ui'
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
from PySide6.QtWidgets import (QAbstractButton, QApplication, QComboBox, QDialog,
    QDialogButtonBox, QFrame, QLabel, QPushButton,
    QSizePolicy, QSpinBox, QWidget)

class Ui_PowerImportDialog(object):
    def setupUi(self, PowerImportDialog):
        if not PowerImportDialog.objectName():
            PowerImportDialog.setObjectName(u"PowerImportDialog")
        PowerImportDialog.resize(430, 360)
        PowerImportDialog.setMinimumSize(QSize(430, 360))
        PowerImportDialog.setMaximumSize(QSize(430, 360))
        self.settings_frame = QFrame(PowerImportDialog)
        self.settings_frame.setObjectName(u"settings_frame")
        self.settings_frame.setGeometry(QRect(10, 10, 410, 340))
        self.settings_frame.setFrameShape(QFrame.Shape.NoFrame)
        self.description_label = QLabel(self.settings_frame)
        self.description_label.setObjectName(u"description_label")
        self.description_label.setGeometry(QRect(10, 0, 390, 45))
        self.description_label.setWordWrap(True)
        self.area_label = QLabel(self.settings_frame)
        self.area_label.setObjectName(u"area_label")
        self.area_label.setGeometry(QRect(10, 48, 275, 40))
        self.area_label.setWordWrap(True)
        self.edit_area_button = QPushButton(self.settings_frame)
        self.edit_area_button.setObjectName(u"edit_area_button")
        self.edit_area_button.setGeometry(QRect(295, 53, 105, 28))
        self.zoom_label = QLabel(self.settings_frame)
        self.zoom_label.setObjectName(u"zoom_label")
        self.zoom_label.setGeometry(QRect(10, 103, 250, 26))
        self.zoom_spinBox = QSpinBox(self.settings_frame)
        self.zoom_spinBox.setObjectName(u"zoom_spinBox")
        self.zoom_spinBox.setGeometry(QRect(285, 103, 115, 26))
        self.zoom_spinBox.setMaximum(17)
        self.waypoint_label = QLabel(self.settings_frame)
        self.waypoint_label.setObjectName(u"waypoint_label")
        self.waypoint_label.setGeometry(QRect(10, 143, 265, 26))
        self.waypoint_skip_spinBox = QSpinBox(self.settings_frame)
        self.waypoint_skip_spinBox.setObjectName(u"waypoint_skip_spinBox")
        self.waypoint_skip_spinBox.setGeometry(QRect(285, 143, 115, 26))
        self.waypoint_skip_spinBox.setMaximum(100)
        self.aggressiveness_label = QLabel(self.settings_frame)
        self.aggressiveness_label.setObjectName(u"aggressiveness_label")
        self.aggressiveness_label.setGeometry(QRect(10, 183, 160, 26))
        self.aggressiveness_comboBox = QComboBox(self.settings_frame)
        self.aggressiveness_comboBox.addItem("")
        self.aggressiveness_comboBox.addItem("")
        self.aggressiveness_comboBox.addItem("")
        self.aggressiveness_comboBox.setObjectName(u"aggressiveness_comboBox")
        self.aggressiveness_comboBox.setGeometry(QRect(175, 183, 225, 26))
        self.snap_label = QLabel(self.settings_frame)
        self.snap_label.setObjectName(u"snap_label")
        self.snap_label.setGeometry(QRect(10, 223, 265, 26))
        self.snap_distance_spinBox = QSpinBox(self.settings_frame)
        self.snap_distance_spinBox.setObjectName(u"snap_distance_spinBox")
        self.snap_distance_spinBox.setGeometry(QRect(285, 223, 115, 26))
        self.snap_distance_spinBox.setMaximum(10000)
        self.snap_distance_spinBox.setValue(50)
        self.button_box = QDialogButtonBox(self.settings_frame)
        self.button_box.setObjectName(u"button_box")
        self.button_box.setGeometry(QRect(10, 295, 390, 32))
        self.button_box.setOrientation(Qt.Orientation.Horizontal)
        self.button_box.setStandardButtons(QDialogButtonBox.StandardButton.Cancel|QDialogButtonBox.StandardButton.Ok)
#if QT_CONFIG(shortcut)
        self.zoom_label.setBuddy(self.zoom_spinBox)
        self.waypoint_label.setBuddy(self.waypoint_skip_spinBox)
        self.aggressiveness_label.setBuddy(self.aggressiveness_comboBox)
        self.snap_label.setBuddy(self.snap_distance_spinBox)
#endif // QT_CONFIG(shortcut)
        QWidget.setTabOrder(self.edit_area_button, self.zoom_spinBox)
        QWidget.setTabOrder(self.zoom_spinBox, self.waypoint_skip_spinBox)
        QWidget.setTabOrder(self.waypoint_skip_spinBox, self.aggressiveness_comboBox)
        QWidget.setTabOrder(self.aggressiveness_comboBox, self.snap_distance_spinBox)
        QWidget.setTabOrder(self.snap_distance_spinBox, self.button_box)

        self.retranslateUi(PowerImportDialog)
        self.button_box.accepted.connect(PowerImportDialog.accept)
        self.button_box.rejected.connect(PowerImportDialog.reject)

        self.aggressiveness_comboBox.setCurrentIndex(1)


        QMetaObject.connectSlotsByName(PowerImportDialog)
    # setupUi

    def retranslateUi(self, PowerImportDialog):
        PowerImportDialog.setWindowTitle(QCoreApplication.translate("PowerImportDialog", u"Import OSM power infrastructure", None))
        self.description_label.setText(QCoreApplication.translate("PowerImportDialog", u"Import power infrastructure into the current circuit. The initial area is the visible map.", None))
        self.area_label.setText(QCoreApplication.translate("PowerImportDialog", u"Selected map area", None))
        self.edit_area_button.setText(QCoreApplication.translate("PowerImportDialog", u"Edit area", None))
#if QT_CONFIG(tooltip)
        self.edit_area_button.setToolTip(QCoreApplication.translate("PowerImportDialog", u"Select the import area on the map.", None))
#endif // QT_CONFIG(tooltip)
        self.zoom_label.setText(QCoreApplication.translate("PowerImportDialog", u"Vector tile zoom:", None))
#if QT_CONFIG(tooltip)
        self.zoom_spinBox.setToolTip(QCoreApplication.translate("PowerImportDialog", u"Higher zoom levels include more detail and may require more tiles.", None))
#endif // QT_CONFIG(tooltip)
        self.waypoint_label.setText(QCoreApplication.translate("PowerImportDialog", u"Skip intermediate waypoints:", None))
        self.waypoint_skip_spinBox.setSuffix(QCoreApplication.translate("PowerImportDialog", u" %", None))
        self.aggressiveness_label.setText(QCoreApplication.translate("PowerImportDialog", u"Connection aggressiveness:", None))
        self.aggressiveness_comboBox.setItemText(0, QCoreApplication.translate("PowerImportDialog", u"Matching OSM lines only", None))
        self.aggressiveness_comboBox.setItemText(1, QCoreApplication.translate("PowerImportDialog", u"Conservative", None))
        self.aggressiveness_comboBox.setItemText(2, QCoreApplication.translate("PowerImportDialog", u"Nearest compatible endpoints", None))

#if QT_CONFIG(tooltip)
        self.aggressiveness_comboBox.setToolTip(QCoreApplication.translate("PowerImportDialog", u"Matching OSM lines: connect fragments sharing an ID. Conservative: also connect to a unique compatible substation. Nearest: connect to the nearest compatible station or line endpoint. Exact mapped connections are always kept.", None))
#endif // QT_CONFIG(tooltip)
        self.snap_label.setText(QCoreApplication.translate("PowerImportDialog", u"Maximum endpoint connection distance:", None))
#if QT_CONFIG(tooltip)
        self.snap_distance_spinBox.setToolTip(QCoreApplication.translate("PowerImportDialog", u"Maximum distance for the selected connection policy. Set to zero to disable proximity matching.", None))
#endif // QT_CONFIG(tooltip)
        self.snap_distance_spinBox.setSuffix(QCoreApplication.translate("PowerImportDialog", u" m", None))
    # retranslateUi
