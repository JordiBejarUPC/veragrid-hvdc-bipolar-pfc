# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

import zipfile

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.enumerations import DeviceType, DynamicSimulationMode
from VeraGridEngine.IO.veragrid.user_symbolic_block_io import (
    import_symbolic_templates_from_circuit,
    import_user_symbolic_blocks,
)
from VeraGridEngine.Simulations.driver_template import DriverTemplate


class UserSymbolicBlockImportDriver(DriverTemplate):
    """Run one user symbolic block import while owning its diagnostic logger."""

    __slots__ = (
        "file_name",
        "mode",
        "device_type",
        "template_name",
    )

    def __init__(
            self,
            file_name: str,
            circuit: MultiCircuit,
            mode: DynamicSimulationMode,
            device_type: DeviceType = DeviceType.NoDevice,
            template_name: str | None = None,
    ) -> None:
        """Store the archive and target circuit for one synchronous import.

        :param file_name: Source symbolic-only ``.vgblock`` archive path.
        :param circuit: Circuit receiving the imported reusable templates.
        :param mode: RMS or EMT domain selected by the caller.
        :param device_type: Compatible physical device type, or ``NoDevice``
            when importing a reusable component.
        :param template_name: Optional replacement name for a single-root archive.
        :return: None.
        """
        super().__init__(grid=circuit)
        self.file_name: str = file_name
        self.mode: DynamicSimulationMode = mode
        self.device_type: DeviceType = device_type
        self.template_name: str | None = template_name

    def run(self) -> list[RmsModelTemplate | EmtModelTemplate]:
        """Import the archive and retain all diagnostics in this driver.

        Expected file and persistence failures are recorded in :attr:`logger`
        so callers can report them without terminating the current operation.

        :return: User symbolic templates added to the target circuit.
        """
        imported_templates: list[RmsModelTemplate | EmtModelTemplate]
        try:
            imported_templates = import_user_symbolic_blocks(
                file_name=self.file_name,
                circuit=self.grid,
                mode=self.mode,
                logger=self.logger,
                device_type=self.device_type,
                template_name=self.template_name,
            )
        except (KeyError, OSError, RuntimeError, TypeError, ValueError, zipfile.BadZipFile) as error:
            self.logger.add_error(
                msg="The user symbolic block archive could not be imported",
                value=str(error),
            )
            imported_templates = list()
        return imported_templates


class SymbolicTemplateCircuitImportDriver(DriverTemplate):
    """Copy portable symbolic templates from a loaded source circuit."""

    __slots__ = (
        "source_circuit",
        "target_mode",
    )

    def __init__(
            self,
            source_circuit: MultiCircuit,
            target_circuit: MultiCircuit,
            target_mode: DynamicSimulationMode | None = None,
    ) -> None:
        """Store two independent circuits for one atomic template transfer.

        :param source_circuit: Temporarily loaded circuit providing templates.
        :param target_circuit: Open circuit receiving independent copies.
        :param target_mode: Optional RMS or EMT domain assigned to every source
            template. ``None`` preserves the source circuit collections.
        :return: None.
        """
        super().__init__(grid=target_circuit)
        self.source_circuit: MultiCircuit = source_circuit
        self.target_mode: DynamicSimulationMode | None = target_mode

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
            )
        except (KeyError, RuntimeError, TypeError, ValueError) as error:
            self.logger.add_error(
                msg="The source circuit symbolic templates could not be imported",
                value=str(error),
            )
            imported_templates = list()
        return imported_templates
