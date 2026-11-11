# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

import zipfile

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.enumerations import DynamicSimulationMode
from VeraGridEngine.IO.veragrid.user_defined_block_io import import_user_defined_blocks
from VeraGridEngine.Simulations.driver_template import DriverTemplate


class UserDefinedBlockImportDriver(DriverTemplate):
    """Run one user-defined block import while owning its diagnostic logger."""

    __slots__ = (
        "file_name",
        "mode",
    )

    def __init__(
            self,
            file_name: str,
            circuit: MultiCircuit,
            mode: DynamicSimulationMode,
    ) -> None:
        """Store the archive and target circuit for one synchronous import.

        :param file_name: Source symbolic-only ``.block.veragrid`` archive path.
        :param circuit: Circuit receiving the imported reusable templates.
        :param mode: RMS or EMT domain selected by the caller.
        :return: None.
        """
        super().__init__(grid=circuit)
        self.file_name: str = file_name
        self.mode: DynamicSimulationMode = mode

    def run(self) -> list[RmsModelTemplate | EmtModelTemplate]:
        """Import the archive and retain all diagnostics in this driver.

        Expected file and persistence failures are recorded in :attr:`logger`
        so callers can report them without terminating the current operation.

        :return: User-defined templates added to the target circuit.
        """
        imported_templates: list[RmsModelTemplate | EmtModelTemplate]
        try:
            imported_templates = import_user_defined_blocks(
                file_name=self.file_name,
                circuit=self.grid,
                mode=self.mode,
                logger=self.logger,
            )
        except (KeyError, OSError, RuntimeError, TypeError, ValueError, zipfile.BadZipFile) as error:
            self.logger.add_error(
                msg="The user-defined block archive could not be imported",
                value=str(error),
            )
            imported_templates = list()
        return imported_templates
