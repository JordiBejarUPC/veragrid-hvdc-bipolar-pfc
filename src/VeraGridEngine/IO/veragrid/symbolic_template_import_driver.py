# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

import zipfile

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.enumerations import DynamicSimulationMode, FileType
from VeraGridEngine.IO.file_open import FileOpen, FileOpenOptions
from VeraGridEngine.IO.veragrid.user_symbolic_block_io import import_symbolic_templates_from_circuit
from VeraGridEngine.Simulations.driver_template import DriverTemplate


class UserSymbolicTemplateImportDriver(DriverTemplate):
    """Import one self-describing symbolic template archive."""

    __slots__ = (
        "file_name",
    )

    def __init__(
            self,
            file_name: str,
            circuit: MultiCircuit,
    ) -> None:
        """Store one self-describing archive and its destination circuit.

        :param file_name: Source VeraGrid-backed ``.vgblock`` archive path.
        :param circuit: Circuit receiving the imported reusable templates.
        :return: None.
        """
        super().__init__(grid=circuit)
        self.file_name: str = file_name

    def run(self) -> list[RmsModelTemplate | EmtModelTemplate]:
        """Import the archive and retain all diagnostics in this driver.

        Expected file and persistence failures are recorded in :attr:`logger`
        so callers can report them without terminating the current operation.

        :return: User symbolic templates added to the target circuit.
        """
        imported_templates: list[RmsModelTemplate | EmtModelTemplate] = list()
        try:
            # The extension is intentionally not registered as a general project
            # format, so this dedicated importer must select the VeraGrid parser.
            file_open: FileOpen = FileOpen(
                file_name=self.file_name,
                options=FileOpenOptions(file_type=FileType.VeraGrid),
            )
            source_circuit: MultiCircuit | None = file_open.open()
            self.logger += file_open.logger
        except (KeyError, OSError, RuntimeError, TypeError, ValueError, zipfile.BadZipFile) as error:
            self.logger.add_error(
                msg="The user symbolic template archive could not be imported",
                value=str(error),
            )
            source_circuit = None

        if source_circuit is not None and self.logger.error_count() == 0:
            template_count: int = (
                len(source_circuit.rms_models)
                + len(source_circuit.emt_models)
            )
            circuit_device_count: int = (
                source_circuit.get_all_elements_number()
                - template_count
                - source_circuit.get_scenarios_number()
            )
            diagram_count: int = len(source_circuit.diagrams)
            if template_count != 1:
                self.logger.add_error(
                    msg="A user symbolic template archive must contain exactly one template",
                    value=template_count,
                    expected_value=1,
                )
            elif circuit_device_count != 0:
                self.logger.add_error(
                    msg="A user symbolic template archive cannot contain circuit devices",
                    value=circuit_device_count,
                    expected_value=0,
                )
            elif diagram_count != 0:
                self.logger.add_error(
                    msg="A user symbolic template archive cannot contain circuit diagrams",
                    value=diagram_count,
                    expected_value=0,
                )
            else:
                imported_templates = import_symbolic_templates_from_circuit(
                    source_circuit=source_circuit,
                    target_circuit=self.grid,
                    target_mode=None,
                )
        else:
            pass
        return imported_templates


class SymbolicTemplateCircuitImportDriver(DriverTemplate):
    """Copy portable symbolic templates from a loaded source circuit."""

    __slots__ = (
        "source_circuit",
        "source_templates",
        "target_mode",
    )

    def __init__(
            self,
            source_circuit: MultiCircuit,
            target_circuit: MultiCircuit,
            target_mode: DynamicSimulationMode | None = None,
            source_templates: list[RmsModelTemplate | EmtModelTemplate] | None = None,
    ) -> None:
        """Store two independent circuits for one atomic template transfer.

        :param source_circuit: Temporarily loaded circuit providing templates.
        :param target_circuit: Open circuit receiving independent copies.
        :param target_mode: Optional RMS or EMT domain assigned to every source
            template. ``None`` preserves the source circuit collections.
        :param source_templates: Optional ordered templates configured by an
            import editor. ``None`` imports both source-circuit collections.
        :return: None.
        """
        super().__init__(grid=target_circuit)
        self.source_circuit: MultiCircuit = source_circuit
        self.target_mode: DynamicSimulationMode | None = target_mode
        self.source_templates: list[RmsModelTemplate | EmtModelTemplate] | None = source_templates

    def run(self) -> list[RmsModelTemplate | EmtModelTemplate]:
        """Copy source templates and retain diagnostics in the driver logger.

        :return: Symbolic templates added to the target circuit.
        """
        imported_templates: list[RmsModelTemplate | EmtModelTemplate]
        try:
            imported_templates = import_symbolic_templates_from_circuit(
                source_circuit=self.source_circuit,
                target_circuit=self.grid,
                target_mode=self.target_mode,
                source_templates=self.source_templates,
            )
        except (KeyError, RuntimeError, TypeError, ValueError) as error:
            self.logger.add_error(
                msg="The source circuit symbolic templates could not be imported",
                value=str(error),
            )
            imported_templates = list()
        return imported_templates
