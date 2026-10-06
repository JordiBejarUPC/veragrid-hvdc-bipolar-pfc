# -*- coding: utf-8 -*-

# Form generated from reading UI file 'dynamic_editor_validation_dialog.ui'.
# Changes belong in the .ui file and must be regenerated with update_gui_file.py.

from PySide6.QtCore import QCoreApplication, QMetaObject, QSize, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog,
                               QDialogButtonBox, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QSpacerItem,
                               QTableView, QVBoxLayout)


class Ui_ValidationSectionDialog:
    """Generated Qt widget tree for the model-consistency validation dialog."""

    def setupUi(self, validation_section_dialog: QDialog) -> None:
        """Create the widgets declared in ``dynamic_editor_validation_dialog.ui``.

        :param validation_section_dialog: Dialog receiving the generated controls.
        :return: None.
        """
        if not validation_section_dialog.objectName():
            validation_section_dialog.setObjectName("ValidationSectionDialog")
        else:
            pass

        validation_section_dialog.resize(920, 600)
        validation_section_dialog.setMinimumSize(QSize(700, 420))

        self.mainLayout: QVBoxLayout = QVBoxLayout(validation_section_dialog)
        self.mainLayout.setSpacing(6)
        self.mainLayout.setObjectName("mainLayout")
        self.mainLayout.setContentsMargins(6, 6, 6, 6)

        self.introLabel: QLabel = QLabel(validation_section_dialog)
        self.introLabel.setObjectName("introLabel")
        self.introLabel.setWordWrap(True)
        self.mainLayout.addWidget(self.introLabel)

        self.summaryFilterLayout: QHBoxLayout = QHBoxLayout()
        self.summaryFilterLayout.setSpacing(6)
        self.summaryFilterLayout.setObjectName("summaryFilterLayout")

        self.summaryLabel: QLabel = QLabel(validation_section_dialog)
        self.summaryLabel.setObjectName("summaryLabel")
        summary_font: QFont = QFont()
        summary_font.setBold(True)
        self.summaryLabel.setFont(summary_font)
        self.summaryFilterLayout.addWidget(self.summaryLabel)

        self.summaryHorizontalSpacer: QSpacerItem = QSpacerItem(
            40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum
        )
        self.summaryFilterLayout.addItem(self.summaryHorizontalSpacer)

        self.filterLabel: QLabel = QLabel(validation_section_dialog)
        self.filterLabel.setObjectName("filterLabel")
        self.summaryFilterLayout.addWidget(self.filterLabel)

        self.resultsFilterComboBox: QComboBox = QComboBox(validation_section_dialog)
        self.resultsFilterComboBox.setObjectName("resultsFilterComboBox")
        self.resultsFilterComboBox.setMinimumSize(QSize(220, 0))
        self.summaryFilterLayout.addWidget(self.resultsFilterComboBox)
        self.filterLabel.setBuddy(self.resultsFilterComboBox)
        self.mainLayout.addLayout(self.summaryFilterLayout)

        self.resultsTableView: QTableView = QTableView(validation_section_dialog)
        self.resultsTableView.setObjectName("resultsTableView")
        self.resultsTableView.setMinimumSize(QSize(0, 220))
        self.resultsTableView.setAlternatingRowColors(True)
        self.resultsTableView.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.resultsTableView.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.resultsTableView.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.resultsTableView.setWordWrap(True)
        self.resultsTableView.horizontalHeader().setStretchLastSection(True)
        self.resultsTableView.verticalHeader().setVisible(False)
        self.mainLayout.addWidget(self.resultsTableView)

        self.emptyStateLabel: QLabel = QLabel(validation_section_dialog)
        self.emptyStateLabel.setObjectName("emptyStateLabel")
        empty_state_size_policy: QSizePolicy = QSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding
        )
        self.emptyStateLabel.setSizePolicy(empty_state_size_policy)
        self.emptyStateLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.emptyStateLabel.setWordWrap(True)
        self.mainLayout.addWidget(self.emptyStateLabel)

        self.buttonLayout: QHBoxLayout = QHBoxLayout()
        self.buttonLayout.setSpacing(6)
        self.buttonLayout.setObjectName("buttonLayout")

        self.showIssuesButton: QPushButton = QPushButton(validation_section_dialog)
        self.showIssuesButton.setObjectName("showIssuesButton")
        self.buttonLayout.addWidget(self.showIssuesButton)

        self.buttonHorizontalSpacer: QSpacerItem = QSpacerItem(
            40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum
        )
        self.buttonLayout.addItem(self.buttonHorizontalSpacer)

        self.buttonBox: QDialogButtonBox = QDialogButtonBox(validation_section_dialog)
        self.buttonBox.setObjectName("buttonBox")
        self.buttonBox.setOrientation(Qt.Orientation.Horizontal)
        self.buttonBox.setStandardButtons(QDialogButtonBox.StandardButton.Ok)
        self.buttonLayout.addWidget(self.buttonBox)
        self.mainLayout.addLayout(self.buttonLayout)

        self.retranslateUi(validation_section_dialog=validation_section_dialog)
        self.emptyStateLabel.setVisible(False)
        self.buttonBox.accepted.connect(validation_section_dialog.accept)
        QMetaObject.connectSlotsByName(validation_section_dialog)

    def retranslateUi(self, validation_section_dialog: QDialog) -> None:
        """Translate the user-visible strings declared by the form.

        :param validation_section_dialog: Dialog receiving translated strings.
        :return: None.
        """
        validation_section_dialog.setWindowTitle(
            QCoreApplication.translate("ValidationSectionDialog", "Model Consistency Validation", None)
        )
        self.introLabel.setText(
            QCoreApplication.translate(
                "ValidationSectionDialog",
                "Check the edited model's equation counts, variable names, parameter mappings, and variable "
                "initialization. This report is informational and does not block saving the model.",
                None,
            )
        )
        self.summaryLabel.setText("")
        self.filterLabel.setText(
            QCoreApplication.translate("ValidationSectionDialog", "Show:", None)
        )
        self.resultsFilterComboBox.setToolTip(
            QCoreApplication.translate(
                "ValidationSectionDialog", "Filter validation results by check", None
            )
        )
        self.emptyStateLabel.setText(
            QCoreApplication.translate(
                "ValidationSectionDialog", "No validation results match this filter.", None
            )
        )
        self.showIssuesButton.setToolTip(
            QCoreApplication.translate(
                "ValidationSectionDialog", "Show issues in the model", None
            )
        )
        self.showIssuesButton.setText(
            QCoreApplication.translate("ValidationSectionDialog", "Show Issues", None)
        )
