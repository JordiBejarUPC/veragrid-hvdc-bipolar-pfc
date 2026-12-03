# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'ntc_optimization_settings_ui.ui'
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
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QSizePolicy,
    QSpacerItem, QSpinBox, QWidget)
from VeraGrid.Gui.Icons.icons_rc import *

class Ui_NtcOptimizationSettingsWidget(object):
    def setupUi(self, NtcOptimizationSettingsWidget):
        if not NtcOptimizationSettingsWidget.objectName():
            NtcOptimizationSettingsWidget.setObjectName(u"NtcOptimizationSettingsWidget")
        self.outerGrid_NtcOptimizationSettingsWidget = QGridLayout(NtcOptimizationSettingsWidget)
        self.outerGrid_NtcOptimizationSettingsWidget.setObjectName(u"outerGrid_NtcOptimizationSettingsWidget")
        self.outerGrid_NtcOptimizationSettingsWidget.setContentsMargins(9, 9, 9, 9)
        self.headerFrame_NtcOptimizationSettingsWidget = QFrame(NtcOptimizationSettingsWidget)
        self.headerFrame_NtcOptimizationSettingsWidget.setObjectName(u"headerFrame_NtcOptimizationSettingsWidget")
        self.headerFrame_NtcOptimizationSettingsWidget.setFrameShape(QFrame.Shape.NoFrame)
        self.headerFrame_NtcOptimizationSettingsWidget.setFrameShadow(QFrame.Shadow.Raised)
        self.headerLayout_NtcOptimizationSettingsWidget = QHBoxLayout(self.headerFrame_NtcOptimizationSettingsWidget)
        self.headerLayout_NtcOptimizationSettingsWidget.setObjectName(u"headerLayout_NtcOptimizationSettingsWidget")
        self.headerLayout_NtcOptimizationSettingsWidget.setContentsMargins(0, 0, 0, 0)
        self.headerIcon_NtcOptimizationSettingsWidget = QLabel(self.headerFrame_NtcOptimizationSettingsWidget)
        self.headerIcon_NtcOptimizationSettingsWidget.setObjectName(u"headerIcon_NtcOptimizationSettingsWidget")
        self.headerIcon_NtcOptimizationSettingsWidget.setMinimumSize(QSize(24, 24))
        self.headerIcon_NtcOptimizationSettingsWidget.setMaximumSize(QSize(24, 24))
        self.headerIcon_NtcOptimizationSettingsWidget.setPixmap(QPixmap(u":/Icons/icons/ntc_opf.png"))
        self.headerIcon_NtcOptimizationSettingsWidget.setScaledContents(False)

        self.headerLayout_NtcOptimizationSettingsWidget.addWidget(self.headerIcon_NtcOptimizationSettingsWidget)

        self.headerTitle_NtcOptimizationSettingsWidget = QLabel(self.headerFrame_NtcOptimizationSettingsWidget)
        self.headerTitle_NtcOptimizationSettingsWidget.setObjectName(u"headerTitle_NtcOptimizationSettingsWidget")
        palette = QPalette()
        brush = QBrush(QColor(85, 87, 83, 255))
        brush.setStyle(Qt.BrushStyle.SolidPattern)
        palette.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText, brush)
        palette.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.WindowText, brush)
        brush1 = QBrush(QColor(190, 190, 190, 255))
        brush1.setStyle(Qt.BrushStyle.SolidPattern)
        palette.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, brush1)
        self.headerTitle_NtcOptimizationSettingsWidget.setPalette(palette)
        font = QFont()
        font.setPointSize(16)
        self.headerTitle_NtcOptimizationSettingsWidget.setFont(font)

        self.headerLayout_NtcOptimizationSettingsWidget.addWidget(self.headerTitle_NtcOptimizationSettingsWidget)


        self.outerGrid_NtcOptimizationSettingsWidget.addWidget(self.headerFrame_NtcOptimizationSettingsWidget, 0, 0, 1, 1)

        self.headerLine_NtcOptimizationSettingsWidget = QFrame(NtcOptimizationSettingsWidget)
        self.headerLine_NtcOptimizationSettingsWidget.setObjectName(u"headerLine_NtcOptimizationSettingsWidget")
        palette1 = QPalette()
        brush2 = QBrush(QColor(186, 189, 182, 255))
        brush2.setStyle(Qt.BrushStyle.SolidPattern)
        palette1.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText, brush2)
        palette1.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.WindowText, brush2)
        palette1.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, brush1)
        self.headerLine_NtcOptimizationSettingsWidget.setPalette(palette1)
        self.headerLine_NtcOptimizationSettingsWidget.setFrameShadow(QFrame.Shadow.Plain)
        self.headerLine_NtcOptimizationSettingsWidget.setLineWidth(4)
        self.headerLine_NtcOptimizationSettingsWidget.setFrameShape(QFrame.Shape.HLine)

        self.outerGrid_NtcOptimizationSettingsWidget.addWidget(self.headerLine_NtcOptimizationSettingsWidget, 1, 0, 1, 1)

        self.bodyFrame_NtcOptimizationSettingsWidget_0 = QFrame(NtcOptimizationSettingsWidget)
        self.bodyFrame_NtcOptimizationSettingsWidget_0.setObjectName(u"bodyFrame_NtcOptimizationSettingsWidget_0")
        self.bodyFrame_NtcOptimizationSettingsWidget_0.setFrameShape(QFrame.Shape.NoFrame)
        self.bodyFrame_NtcOptimizationSettingsWidget_0.setFrameShadow(QFrame.Shadow.Raised)
        self.vlayout_NtcGeneralSettingsWidget = QGridLayout(self.bodyFrame_NtcOptimizationSettingsWidget_0)
        self.vlayout_NtcGeneralSettingsWidget.setObjectName(u"vlayout_NtcGeneralSettingsWidget")
        self.vlayout_NtcGeneralSettingsWidget.setContentsMargins(0, 0, 0, 0)
        self.groupBox_4 = QFrame(self.bodyFrame_NtcOptimizationSettingsWidget_0)
        self.groupBox_4.setObjectName(u"groupBox_4")
        font1 = QFont()
        font1.setPointSize(12)
        self.groupBox_4.setFont(font1)
        self.groupBox_4.setFrameShape(QFrame.Shape.NoFrame)
        self.groupBox_4.setFrameShadow(QFrame.Shadow.Raised)
        self.gridLayout_20 = QGridLayout(self.groupBox_4)
        self.gridLayout_20.setObjectName(u"gridLayout_20")
        self.gridLayout_20.setContentsMargins(0, 0, 0, 0)
        self.verticalSpacer_22 = QSpacerItem(20, 325, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.gridLayout_20.addItem(self.verticalSpacer_22, 5, 0, 1, 1)

        self.label_30 = QLabel(self.groupBox_4)
        self.label_30.setObjectName(u"label_30")
        font2 = QFont()
        font2.setPointSize(10)
        self.label_30.setFont(font2)

        self.gridLayout_20.addWidget(self.label_30, 3, 0, 1, 1)

        self.label_77 = QLabel(self.groupBox_4)
        self.label_77.setObjectName(u"label_77")
        self.label_77.setFont(font2)

        self.gridLayout_20.addWidget(self.label_77, 1, 0, 1, 1)

        self.ntcReportLoadingThresholdSpinBox = QSpinBox(self.groupBox_4)
        self.ntcReportLoadingThresholdSpinBox.setObjectName(u"ntcReportLoadingThresholdSpinBox")
        self.ntcReportLoadingThresholdSpinBox.setFont(font2)
        self.ntcReportLoadingThresholdSpinBox.setMaximum(9999)
        self.ntcReportLoadingThresholdSpinBox.setValue(98)

        self.gridLayout_20.addWidget(self.ntcReportLoadingThresholdSpinBox, 3, 1, 1, 1)

        self.transferMethodComboBox = QComboBox(self.groupBox_4)
        self.transferMethodComboBox.setObjectName(u"transferMethodComboBox")
        self.transferMethodComboBox.setFont(font2)

        self.gridLayout_20.addWidget(self.transferMethodComboBox, 1, 1, 1, 1)


        self.vlayout_NtcGeneralSettingsWidget.addWidget(self.groupBox_4, 0, 0, 1, 1)


        self.outerGrid_NtcOptimizationSettingsWidget.addWidget(self.bodyFrame_NtcOptimizationSettingsWidget_0, 2, 0, 1, 1)

        self.bodyFrame_NtcOptimizationSettingsWidget_1 = QFrame(NtcOptimizationSettingsWidget)
        self.bodyFrame_NtcOptimizationSettingsWidget_1.setObjectName(u"bodyFrame_NtcOptimizationSettingsWidget_1")
        self.bodyFrame_NtcOptimizationSettingsWidget_1.setFrameShape(QFrame.Shape.NoFrame)
        self.bodyFrame_NtcOptimizationSettingsWidget_1.setFrameShadow(QFrame.Shadow.Raised)
        self.vlayout_NtcOptimizationSettingsWidget = QGridLayout(self.bodyFrame_NtcOptimizationSettingsWidget_1)
        self.vlayout_NtcOptimizationSettingsWidget.setObjectName(u"vlayout_NtcOptimizationSettingsWidget")
        self.vlayout_NtcOptimizationSettingsWidget.setContentsMargins(0, 0, 0, 0)
        self.groupBox_5 = QFrame(self.bodyFrame_NtcOptimizationSettingsWidget_1)
        self.groupBox_5.setObjectName(u"groupBox_5")
        self.groupBox_5.setFont(font1)
        self.groupBox_5.setFrameShape(QFrame.Shape.NoFrame)
        self.groupBox_5.setFrameShadow(QFrame.Shadow.Raised)
        self.gridLayout_15 = QGridLayout(self.groupBox_5)
        self.gridLayout_15.setObjectName(u"gridLayout_15")
        self.gridLayout_15.setContentsMargins(0, 0, 0, 0)
        self.ntcSelectBasedOnAcerCriteriaCheckBox = QCheckBox(self.groupBox_5)
        self.ntcSelectBasedOnAcerCriteriaCheckBox.setObjectName(u"ntcSelectBasedOnAcerCriteriaCheckBox")
        self.ntcSelectBasedOnAcerCriteriaCheckBox.setFont(font2)

        self.gridLayout_15.addWidget(self.ntcSelectBasedOnAcerCriteriaCheckBox, 8, 0, 1, 1)

        self.skipNtcGenerationLimitsCheckBox = QCheckBox(self.groupBox_5)
        self.skipNtcGenerationLimitsCheckBox.setObjectName(u"skipNtcGenerationLimitsCheckBox")
        self.skipNtcGenerationLimitsCheckBox.setFont(font2)
        self.skipNtcGenerationLimitsCheckBox.setChecked(True)

        self.gridLayout_15.addWidget(self.skipNtcGenerationLimitsCheckBox, 0, 0, 1, 2)

        self.trmSpinBox = QSpinBox(self.groupBox_5)
        self.trmSpinBox.setObjectName(u"trmSpinBox")
        self.trmSpinBox.setFont(font2)
        self.trmSpinBox.setMaximum(1500)
        self.trmSpinBox.setSingleStep(10)
        self.trmSpinBox.setValue(400)
        self.trmSpinBox.setDisplayIntegerBase(10)

        self.gridLayout_15.addWidget(self.trmSpinBox, 1, 1, 1, 1)

        self.consider_ntc_contingencies_checkBox = QCheckBox(self.groupBox_5)
        self.consider_ntc_contingencies_checkBox.setObjectName(u"consider_ntc_contingencies_checkBox")
        self.consider_ntc_contingencies_checkBox.setFont(font2)
        self.consider_ntc_contingencies_checkBox.setChecked(True)

        self.gridLayout_15.addWidget(self.consider_ntc_contingencies_checkBox, 12, 0, 1, 2)

        self.corrective_ntc_contingencies_checkBox = QCheckBox(self.groupBox_5)
        self.corrective_ntc_contingencies_checkBox.setObjectName(u"corrective_ntc_contingencies_checkBox")
        self.corrective_ntc_contingencies_checkBox.setFont(font2)
        self.corrective_ntc_contingencies_checkBox.setChecked(False)

        self.gridLayout_15.addWidget(self.corrective_ntc_contingencies_checkBox, 13, 0, 1, 2)

        self.ntcSelectBasedOnExchangeSensitivityCheckBox = QCheckBox(self.groupBox_5)
        self.ntcSelectBasedOnExchangeSensitivityCheckBox.setObjectName(u"ntcSelectBasedOnExchangeSensitivityCheckBox")
        self.ntcSelectBasedOnExchangeSensitivityCheckBox.setFont(font2)
        self.ntcSelectBasedOnExchangeSensitivityCheckBox.setChecked(True)

        self.gridLayout_15.addWidget(self.ntcSelectBasedOnExchangeSensitivityCheckBox, 5, 0, 1, 1)

        self.include_hvdc_exchange_sensitivity_checkBox = QCheckBox(self.groupBox_5)
        self.include_hvdc_exchange_sensitivity_checkBox.setObjectName(u"include_hvdc_exchange_sensitivity_checkBox")
        self.include_hvdc_exchange_sensitivity_checkBox.setFont(font2)
        self.include_hvdc_exchange_sensitivity_checkBox.setChecked(False)

        self.gridLayout_15.addWidget(self.include_hvdc_exchange_sensitivity_checkBox, 7, 0, 1, 2)

        self.ntcLoadRuleSpinBox = QSpinBox(self.groupBox_5)
        self.ntcLoadRuleSpinBox.setObjectName(u"ntcLoadRuleSpinBox")
        self.ntcLoadRuleSpinBox.setFont(font2)
        self.ntcLoadRuleSpinBox.setMaximum(100)
        self.ntcLoadRuleSpinBox.setValue(70)

        self.gridLayout_15.addWidget(self.ntcLoadRuleSpinBox, 9, 0, 1, 1)

        self.label_26 = QLabel(self.groupBox_5)
        self.label_26.setObjectName(u"label_26")

        self.gridLayout_15.addWidget(self.label_26, 10, 0, 1, 1)

        self.verticalSpacer_23 = QSpacerItem(20, 168, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.gridLayout_15.addItem(self.verticalSpacer_23, 15, 1, 1, 1)

        self.label_36 = QLabel(self.groupBox_5)
        self.label_36.setObjectName(u"label_36")

        self.gridLayout_15.addWidget(self.label_36, 3, 0, 1, 1)

        self.label_64 = QLabel(self.groupBox_5)
        self.label_64.setObjectName(u"label_64")
        palette2 = QPalette()
        brush3 = QBrush(QColor(36, 31, 49, 255))
        brush3.setStyle(Qt.BrushStyle.SolidPattern)
        palette2.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText, brush3)
        brush4 = QBrush(QColor(0, 0, 0, 255))
        brush4.setStyle(Qt.BrushStyle.SolidPattern)
        palette2.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.WindowText, brush4)
        palette2.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, brush1)
        self.label_64.setPalette(palette2)
        font3 = QFont()
        font3.setPointSize(10)
        font3.setBold(False)
        self.label_64.setFont(font3)

        self.gridLayout_15.addWidget(self.label_64, 4, 0, 1, 2)

        self.label_105 = QLabel(self.groupBox_5)
        self.label_105.setObjectName(u"label_105")
        palette3 = QPalette()
        palette3.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText, brush3)
        palette3.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.WindowText, brush4)
        palette3.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, brush1)
        self.label_105.setPalette(palette3)
        self.label_105.setFont(font2)

        self.gridLayout_15.addWidget(self.label_105, 11, 0, 1, 2)

        self.ntcAlphaSpinBox = QSpinBox(self.groupBox_5)
        self.ntcAlphaSpinBox.setObjectName(u"ntcAlphaSpinBox")
        self.ntcAlphaSpinBox.setFont(font2)
        self.ntcAlphaSpinBox.setMaximum(100)
        self.ntcAlphaSpinBox.setValue(5)

        self.gridLayout_15.addWidget(self.ntcAlphaSpinBox, 6, 0, 1, 1)

        self.label_231 = QLabel(self.groupBox_5)
        self.label_231.setObjectName(u"label_231")
        self.label_231.setFont(font2)

        self.gridLayout_15.addWidget(self.label_231, 1, 0, 1, 1)

        self.strict_ntc_formulation_checkBox = QCheckBox(self.groupBox_5)
        self.strict_ntc_formulation_checkBox.setObjectName(u"strict_ntc_formulation_checkBox")
        self.strict_ntc_formulation_checkBox.setFont(font2)
        self.strict_ntc_formulation_checkBox.setChecked(True)

        self.gridLayout_15.addWidget(self.strict_ntc_formulation_checkBox, 14, 0, 1, 2)


        self.vlayout_NtcOptimizationSettingsWidget.addWidget(self.groupBox_5, 0, 0, 1, 1)


        self.outerGrid_NtcOptimizationSettingsWidget.addWidget(self.bodyFrame_NtcOptimizationSettingsWidget_1, 3, 0, 1, 1)

        self.hspacer_NtcOptimizationSettingsWidget = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.outerGrid_NtcOptimizationSettingsWidget.addItem(self.hspacer_NtcOptimizationSettingsWidget, 2, 1, 1, 1)

        self.vspacer_NtcOptimizationSettingsWidget = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.outerGrid_NtcOptimizationSettingsWidget.addItem(self.vspacer_NtcOptimizationSettingsWidget, 4, 0, 1, 1)


        self.retranslateUi(NtcOptimizationSettingsWidget)

        QMetaObject.connectSlotsByName(NtcOptimizationSettingsWidget)
    # setupUi

    def retranslateUi(self, NtcOptimizationSettingsWidget):
        self.headerIcon_NtcOptimizationSettingsWidget.setText("")
        self.headerTitle_NtcOptimizationSettingsWidget.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"NTC Optimization", None))
        self.label_30.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Loading threshold to report", None))
        self.label_77.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Transfer method", None))
        self.ntcReportLoadingThresholdSpinBox.setSuffix(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"%", None))
#if QT_CONFIG(tooltip)
        self.ntcSelectBasedOnAcerCriteriaCheckBox.setToolTip(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"<html><head/><body><p>This criteria springs from the ACER (Agency for the Cooperation for Energy Regulators).</p><p>It determines that a branch is only relevant to be considered in a NTC calculation if the flow due to the exchange is over a percentage (70%) </p><p><br/></p><p>A branch is monitored only if:</p><p>(branch_rate * 70%) / branch_alpha &lt;= total exchange rating</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.ntcSelectBasedOnAcerCriteriaCheckBox.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Branch rating contribution (ACER)", None))
#if QT_CONFIG(tooltip)
        self.skipNtcGenerationLimitsCheckBox.setToolTip(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"If activated, the generation limits are not considered", None))
#endif // QT_CONFIG(tooltip)
        self.skipNtcGenerationLimitsCheckBox.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Skip generation limits", None))
        self.trmSpinBox.setSuffix(QCoreApplication.translate("NtcOptimizationSettingsWidget", u" MW", None))
#if QT_CONFIG(tooltip)
        self.consider_ntc_contingencies_checkBox.setToolTip(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"If checked, the NTC optimization will use the system declared contingencies", None))
#endif // QT_CONFIG(tooltip)
        self.consider_ntc_contingencies_checkBox.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Consider contingencies", None))
#if QT_CONFIG(tooltip)
        self.corrective_ntc_contingencies_checkBox.setToolTip(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Allow corrective post-contingency re-dispatch of VSC/HVDC converters in N-1. Unchecked enforces preventive N-1 security (validated default).", None))
#endif // QT_CONFIG(tooltip)
        self.corrective_ntc_contingencies_checkBox.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Corrective contingencies (post-contingency HVDC/VSC redispatch)", None))
#if QT_CONFIG(tooltip)
        self.ntcSelectBasedOnExchangeSensitivityCheckBox.setToolTip(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"<html><head/><body><p>A branch is monitored solely based on its contribution to the inter-area excahge sensitivity. Therefore a branch is selected if it's alpha value is greater than the set alpha %</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.ntcSelectBasedOnExchangeSensitivityCheckBox.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Branch exchange sensitivity (\u03b1)", None))
#if QT_CONFIG(tooltip)
        self.include_hvdc_exchange_sensitivity_checkBox.setToolTip(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Include HVDC/VSC converter flows in the exchange sensitivity (\u03b1) calculation (union with AC-only \u03b1). Unchecked uses converters as fixed setpoints (validated default).", None))
#endif // QT_CONFIG(tooltip)
        self.include_hvdc_exchange_sensitivity_checkBox.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Include HVDC/VSC in exchange sensitivity (\u03b1)", None))
        self.ntcLoadRuleSpinBox.setSuffix(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"%", None))
        self.label_26.setText("")
        self.label_36.setText("")
#if QT_CONFIG(tooltip)
        self.label_64.setToolTip(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Determine the branches that enter the optimization", None))
#endif // QT_CONFIG(tooltip)
        self.label_64.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Branch monitoring selection criteria", None))
        self.label_105.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Contingencies", None))
#if QT_CONFIG(tooltip)
        self.ntcAlphaSpinBox.setToolTip(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Minimum exchange contribution (Alpha)", None))
#endif // QT_CONFIG(tooltip)
        self.ntcAlphaSpinBox.setSuffix(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"%", None))
#if QT_CONFIG(tooltip)
        self.label_231.setToolTip(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Transmission reliability margin (TRM)", None))
#endif // QT_CONFIG(tooltip)
        self.label_231.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Transmission reliability margin (TRM)", None))
#if QT_CONFIG(tooltip)
        self.strict_ntc_formulation_checkBox.setToolTip(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"More strict NTC Formulation: No slacks of any type and specific monitoring criteria", None))
#endif // QT_CONFIG(tooltip)
        self.strict_ntc_formulation_checkBox.setText(QCoreApplication.translate("NtcOptimizationSettingsWidget", u"Strict formulation", None))
        pass
    # retranslateUi

