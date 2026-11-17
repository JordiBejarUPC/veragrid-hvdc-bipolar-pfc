# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

from pathlib import Path
import zipfile

from PySide6 import QtWidgets

from VeraGrid.Gui.dialog_lifecycle import exec_dialog_safely
from VeraGrid.Gui.general_dialogues import LogsDialogue
from VeraGrid.Gui.messages import error_msg, warning_msg
from VeraGrid.Gui.SymbolicBlockTemplateEditor.symbolic_block_template_editor_ui import (
    Ui_SymbolicBlockTemplateEditor,
)
from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.template_classification import classify_dynamic_template_block
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.enumerations import DeviceType, DynamicSimulationMode, DynamicTemplateCategory
from VeraGridEngine.IO.file_open import FileOpen
from VeraGridEngine.IO.veragrid.user_symbolic_block_import_driver import (
    SymbolicTemplateCircuitImportDriver,
    UserSymbolicBlockImportDriver,
)


class SymbolicBlockTemplateEditorDialog(QtWidgets.QDialog):
    """Configure and import symbolic templates from VeraGrid archives.

    A ``.vgblock`` is loaded into an isolated preview circuit so its domain,
    imported names and device compatibility can be selected without modifying
    the open project. A ``.veragrid`` preserves the RMS and EMT metadata of its
    existing templates. Both sources are copied into the target factory only
    after the user accepts the dialog.
    """

    __slots__ = (
        "ui",
        "_target_circuit",
        "_project_directory",
        "_source_file_name",
        "_source_circuit",
        "_source_templates",
        "_is_user_block_archive",
        "_imported_templates",
    )

    _DOMAIN_COLUMN: int = 0
    _NAME_COLUMN: int = 1
    _DEVICE_TYPE_COLUMN: int = 2

    def __init__(
            self,
            circuit: MultiCircuit,
            project_directory: str | None = None,
            parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """Create an empty symbolic-template import editor.

        :param circuit: Open circuit that will receive accepted templates.
        :param project_directory: Optional directory initially shown by Browse.
        :param parent: Parent Qt widget.
        :return: None.
        """
        super().__init__(parent)
        self.ui: Ui_SymbolicBlockTemplateEditor = Ui_SymbolicBlockTemplateEditor()
        self.ui.setupUi(self)
        self._target_circuit: MultiCircuit = circuit
        self._project_directory: str | None = project_directory
        self._source_file_name: str | None = None
        self._source_circuit: MultiCircuit | None = None
        self._source_templates: list[RmsModelTemplate | EmtModelTemplate] = list()
        self._is_user_block_archive: bool = False
        self._imported_templates: list[RmsModelTemplate | EmtModelTemplate] = list()

        # The archive remains domain-neutral. The combo configures only the
        # target template objects created when the user accepts the import.
        self.ui.domainComboBox.addItem(self.tr("RMS"), DynamicSimulationMode.RMS)
        self.ui.domainComboBox.addItem(self.tr("EMT"), DynamicSimulationMode.EMT)
        self.ui.domainComboBox.setEnabled(False)
        self.ui.blockNameLineEdit.setEnabled(False)
        self.ui.deviceTypeComboBox.setEnabled(False)
        self.ui.templatesTableWidget.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Stretch,
        )
        self.ui.templatesTableWidget.setVisible(False)
        self.ui.emptyAreaWidget.setVisible(True)
        self.ui.instructionsLabel.setVisible(False)
        self.ui.statusLabel.setVisible(False)
        import_button: QtWidgets.QPushButton | None = self.ui.buttonBox.button(
            QtWidgets.QDialogButtonBox.StandardButton.Ok,
        )
        if import_button is not None:
            import_button.setText(self.tr("Import"))
            import_button.setEnabled(False)
        else:
            pass

        self.ui.browsePushButton.clicked.connect(self._browse_source_file)
        self.ui.buttonBox.accepted.connect(self._accept_import)
        self.ui.buttonBox.rejected.connect(self.reject)

    def get_imported_templates(self) -> list[RmsModelTemplate | EmtModelTemplate]:
        """Return the templates added by the accepted import.

        :return: Imported target-circuit templates in source order.
        """
        return self._imported_templates

    def _browse_source_file(self) -> None:
        """Select and stage one symbolic source without changing the target.

        :return: None.
        """
        initial_directory: str
        if self._project_directory is None:
            initial_directory = ""
        else:
            initial_directory = self._project_directory

        file_name: str
        selected_filter: str
        file_name, selected_filter = QtWidgets.QFileDialog.getOpenFileName(
            self,
            self.tr("Import symbolic block templates"),
            initial_directory,
            self.tr("VeraGrid symbolic sources (*.vgblock *.veragrid)"),
        )
        del selected_filter
        if len(file_name) > 0:
            file_suffix: str = Path(file_name).suffix.casefold()
            if file_suffix == ".vgblock":
                self._load_user_block_archive(file_name=file_name)
            elif file_suffix == ".veragrid":
                self._load_veragrid_project(file_name=file_name)
            else:
                error_msg(
                    text=self.tr("Select a .vgblock or .veragrid file."),
                    title=self.tr("Unsupported symbolic source"),
                )
        else:
            pass

    def _load_user_block_archive(self, file_name: str) -> None:
        """Parse a domain-neutral block archive into a temporary circuit.

        RMS is used only as the preview container. The selected target domain
        is applied later when the isolated graph is copied to the open circuit.

        :param file_name: Selected ``.vgblock`` path.
        :return: None.
        """
        preview_circuit: MultiCircuit = MultiCircuit(name="Symbolic block import preview")
        preview_driver: UserSymbolicBlockImportDriver = UserSymbolicBlockImportDriver(
            file_name=file_name,
            circuit=preview_circuit,
            mode=DynamicSimulationMode.RMS,
        )
        preview_templates: list[RmsModelTemplate | EmtModelTemplate] = preview_driver.run()

        if preview_driver.logger.error_count() > 0 or preview_driver.logger.warning_count() > 0:
            logs_dialogue: LogsDialogue = LogsDialogue(
                name=self.tr("Symbolic block archive"),
                logger=preview_driver.logger,
                parent=self,
            )
            exec_dialog_safely(dialog=logs_dialogue)
        else:
            pass

        if len(preview_templates) == 1 and preview_driver.logger.error_count() == 0:
            preview_template: RmsModelTemplate | EmtModelTemplate = preview_templates[0]
            self._source_circuit = preview_circuit
            self._source_file_name = file_name
            self._source_templates = preview_templates
            self._is_user_block_archive = True
            self.ui.sourcePathLineEdit.setText(file_name)
            self.ui.sourceTypeValueLabel.setText(self.tr("VeraGrid symbolic block archive"))
            self.ui.domainComboBox.setEnabled(True)
            self.ui.blockNameLineEdit.setText(preview_template.name)
            self.ui.blockNameLineEdit.setEnabled(True)

            # Every imported symbolic block remains reusable in the dynamic
            # library. A physical device type additionally exposes a structurally
            # complete model to compatible static-device template selectors.
            self.ui.deviceTypeComboBox.clear()
            self.ui.deviceTypeComboBox.addItem(self.tr("Non-device"), DeviceType.NoDevice)
            template_category: DynamicTemplateCategory = classify_dynamic_template_block(
                block=preview_template.block,
            )
            if template_category is DynamicTemplateCategory.DEVICE:
                supported_device_types: tuple[DeviceType, ...] = (
                    DeviceType.BusDevice,
                    DeviceType.LoadDevice,
                    DeviceType.StaticGeneratorDevice,
                    DeviceType.ControllableShuntDevice,
                    DeviceType.CurrentInjectionDevice,
                    DeviceType.GeneratorDevice,
                    DeviceType.BatteryDevice,
                    DeviceType.ShuntDevice,
                    DeviceType.ExternalGridDevice,
                    DeviceType.LineDevice,
                    DeviceType.SwitchDevice,
                    DeviceType.Transformer2WDevice,
                    DeviceType.WindingDevice,
                    DeviceType.Transformer3WDevice,
                    DeviceType.HVDCLineDevice,
                    DeviceType.VscDevice,
                    DeviceType.UpfcDevice,
                    DeviceType.SeriesReactanceDevice,
                    DeviceType.DCLineDevice,
                )
                supported_device_type: DeviceType
                for supported_device_type in supported_device_types:
                    self.ui.deviceTypeComboBox.addItem(
                        supported_device_type.value,
                        supported_device_type,
                    )
                self.ui.deviceTypeComboBox.setToolTip(
                    self.tr(
                        "Non-device keeps the model in the dynamic library only. "
                        "Selecting a device type also exposes it to compatible device "
                        "template selectors."
                    )
                )
            else:
                self.ui.deviceTypeComboBox.setToolTip(
                    self.tr(
                        "This block has no physical network interface, so it can only "
                        "be imported as a non-device reusable model."
                    )
                )
            self.ui.deviceTypeComboBox.setEnabled(True)
            self.ui.templatesTableWidget.clearContents()
            self.ui.templatesTableWidget.setRowCount(0)
            self.ui.templatesTableWidget.setVisible(False)
            self.ui.emptyAreaWidget.setVisible(True)
            self.ui.instructionsLabel.clear()
            self.ui.instructionsLabel.setVisible(False)
            self.ui.statusLabel.clear()
            self.ui.statusLabel.setVisible(False)
            self._set_import_enabled(enabled=True)
        else:
            if len(preview_templates) > 1 and preview_driver.logger.error_count() == 0:
                warning_msg(
                    text=self.tr(
                        "The graphical importer requires one packaged root block per "
                        ".vgblock file."
                    ),
                    title=self.tr("Symbolic template import"),
                )
            else:
                pass
            self._clear_staged_source()

    def _load_veragrid_project(self, file_name: str) -> None:
        """Load a VeraGrid project as an isolated template source.

        :param file_name: Selected ``.veragrid`` project path.
        :return: None.
        """
        try:
            file_open: FileOpen = FileOpen(file_name=file_name)
            source_circuit: MultiCircuit | None = file_open.open()
        except (KeyError, OSError, RuntimeError, TypeError, ValueError, zipfile.BadZipFile) as error:
            error_msg(
                text=self.tr("The VeraGrid project could not be loaded: {message}").format(
                    message=str(error),
                ),
                title=self.tr("Symbolic template import"),
            )
            self._clear_staged_source()
            return

        if file_open.logger.error_count() > 0 or file_open.logger.warning_count() > 0:
            logs_dialogue: LogsDialogue = LogsDialogue(
                name=self.tr("VeraGrid symbolic templates"),
                logger=file_open.logger,
                parent=self,
            )
            exec_dialog_safely(dialog=logs_dialogue)
        else:
            pass

        source_templates: list[RmsModelTemplate | EmtModelTemplate] = list()
        rms_template_count: int = 0
        emt_template_count: int = 0
        if source_circuit is not None and file_open.logger.error_count() == 0:
            rms_template_count = len(source_circuit.rms_models)
            emt_template_count = len(source_circuit.emt_models)
            source_rms_template: RmsModelTemplate
            for source_rms_template in source_circuit.rms_models:
                source_templates.append(source_rms_template)
            source_emt_template: EmtModelTemplate
            for source_emt_template in source_circuit.emt_models:
                source_templates.append(source_emt_template)
        else:
            pass

        if source_circuit is not None and len(source_templates) > 0:
            self._source_circuit = source_circuit
            self._source_file_name = file_name
            self._source_templates = source_templates
            self._is_user_block_archive = False
            self.ui.sourcePathLineEdit.setText(file_name)
            self.ui.sourceTypeValueLabel.setText(self.tr("VeraGrid project templates"))
            self.ui.domainComboBox.setEnabled(False)
            self.ui.blockNameLineEdit.clear()
            self.ui.blockNameLineEdit.setEnabled(False)
            self.ui.deviceTypeComboBox.clear()
            self.ui.deviceTypeComboBox.setEnabled(False)

            # Project metadata is informative here: names, domains and device
            # compatibility are copied exactly as stored in the source circuit.
            self.ui.templatesTableWidget.clearContents()
            self.ui.templatesTableWidget.setRowCount(len(source_templates))
            row: int
            template: RmsModelTemplate | EmtModelTemplate
            for row, template in enumerate(source_templates):
                domain_text: str
                if isinstance(template, RmsModelTemplate):
                    domain_text = DynamicSimulationMode.RMS.name
                else:
                    domain_text = DynamicSimulationMode.EMT.name
                self.ui.templatesTableWidget.setItem(
                    row,
                    self._DOMAIN_COLUMN,
                    QtWidgets.QTableWidgetItem(domain_text),
                )
                self.ui.templatesTableWidget.setItem(
                    row,
                    self._NAME_COLUMN,
                    QtWidgets.QTableWidgetItem(template.name),
                )
                self.ui.templatesTableWidget.setItem(
                    row,
                    self._DEVICE_TYPE_COLUMN,
                    QtWidgets.QTableWidgetItem(template.tpe.value),
                )
            self.ui.templatesTableWidget.setVisible(True)
            self.ui.emptyAreaWidget.setVisible(False)
            self.ui.instructionsLabel.clear()
            self.ui.instructionsLabel.setVisible(False)
            self.ui.statusLabel.setVisible(True)
            self.ui.statusLabel.setText(
                self.tr(
                    "{rms_count} RMS templates and {emt_count} EMT templates "
                    "will be imported."
                ).format(
                    rms_count=rms_template_count,
                    emt_count=emt_template_count,
                )
            )
            self._set_import_enabled(enabled=True)
        else:
            warning_msg(
                text=self.tr("The selected VeraGrid project contains no RMS or EMT templates."),
                title=self.tr("Symbolic template import"),
            )
            self._clear_staged_source()

    def _clear_staged_source(self) -> None:
        """Discard a failed or obsolete preview without touching the target.

        :return: None.
        """
        self._source_file_name = None
        self._source_circuit = None
        self._source_templates = list()
        self._is_user_block_archive = False
        self.ui.sourcePathLineEdit.clear()
        self.ui.sourceTypeValueLabel.setText(self.tr("No file selected"))
        self.ui.domainComboBox.setEnabled(False)
        self.ui.blockNameLineEdit.clear()
        self.ui.blockNameLineEdit.setEnabled(False)
        self.ui.deviceTypeComboBox.clear()
        self.ui.deviceTypeComboBox.setEnabled(False)
        self.ui.templatesTableWidget.clearContents()
        self.ui.templatesTableWidget.setRowCount(0)
        self.ui.templatesTableWidget.setVisible(False)
        self.ui.emptyAreaWidget.setVisible(True)
        self.ui.instructionsLabel.clear()
        self.ui.instructionsLabel.setVisible(False)
        self.ui.statusLabel.clear()
        self.ui.statusLabel.setVisible(False)
        self._set_import_enabled(enabled=False)

    def _set_import_enabled(self, enabled: bool) -> None:
        """Enable or disable the dialog import action.

        :param enabled: Whether the staged source may be committed.
        :return: None.
        """
        import_button: QtWidgets.QPushButton | None = self.ui.buttonBox.button(
            QtWidgets.QDialogButtonBox.StandardButton.Ok,
        )
        if import_button is not None:
            import_button.setEnabled(enabled)
        else:
            pass

    def _accept_import(self) -> None:
        """Commit the staged source to the target circuit after validation.

        :return: None.
        """
        if self._source_circuit is None or len(self._source_templates) == 0:
            warning_msg(
                text=self.tr("Select a symbolic source before importing."),
                title=self.tr("Symbolic template import"),
            )
            return
        else:
            pass

        import_driver: UserSymbolicBlockImportDriver | SymbolicTemplateCircuitImportDriver
        if self._is_user_block_archive:
            if self._source_file_name is not None:
                pass
            else:
                warning_msg(
                    text=self.tr("Select a symbolic block archive before importing."),
                    title=self.tr("Symbolic template import"),
                )
                return

            template_name: str = self.ui.blockNameLineEdit.text().strip()
            if len(template_name) > 0:
                pass
            else:
                warning_msg(
                    text=self.tr("The imported symbolic block requires a name."),
                    title=self.tr("Symbolic template import"),
                )
                return

            selected_mode: DynamicSimulationMode | None = self.ui.domainComboBox.currentData()
            if (
                    isinstance(selected_mode, DynamicSimulationMode)
                    and selected_mode in (DynamicSimulationMode.RMS, DynamicSimulationMode.EMT)
            ):
                pass
            else:
                warning_msg(
                    text=self.tr("Select an RMS or EMT target domain."),
                    title=self.tr("Symbolic template import"),
                )
                return

            selected_device_type: DeviceType | None = self.ui.deviceTypeComboBox.currentData()
            if isinstance(selected_device_type, DeviceType):
                pass
            else:
                warning_msg(
                    text=self.tr("Select a valid device type."),
                    title=self.tr("Symbolic template import"),
                )
                return

            # The canonical archive importer applies the selected metadata while
            # rebuilding the block directly in the open circuit factory.
            import_driver = UserSymbolicBlockImportDriver(
                file_name=self._source_file_name,
                circuit=self._target_circuit,
                mode=selected_mode,
                device_type=selected_device_type,
                template_name=template_name,
            )
        else:
            import_driver = SymbolicTemplateCircuitImportDriver(
                source_circuit=self._source_circuit,
                target_circuit=self._target_circuit,
                target_mode=None,
            )

        imported_templates: list[RmsModelTemplate | EmtModelTemplate] = import_driver.run()
        if import_driver.logger.error_count() > 0 or import_driver.logger.warning_count() > 0:
            logs_dialogue: LogsDialogue = LogsDialogue(
                name=self.tr("Symbolic template import"),
                logger=import_driver.logger,
                parent=self,
            )
            exec_dialog_safely(dialog=logs_dialogue)
        else:
            pass

        if len(imported_templates) > 0 and import_driver.logger.error_count() == 0:
            self._imported_templates = imported_templates
            self.accept()
        else:
            warning_msg(
                text=self.tr("No symbolic templates were imported."),
                title=self.tr("Symbolic template import"),
            )
