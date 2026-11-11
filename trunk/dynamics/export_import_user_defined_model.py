# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Export and import one reusable dynamic block through the public API."""

from __future__ import annotations

from pathlib import Path

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.enumerations import DynamicSimulationMode
from VeraGridEngine.IO.veragrid import export_user_defined_blocks, import_user_defined_blocks
from VeraGridEngine.Templates.Rms.load_characteristics.load1_rms_template import get_load1_rms_template


def main() -> None:
    """Create, export and import one RMS user-defined model.

    The archive is domain-neutral. ``DynamicSimulationMode.RMS`` is supplied
    only during import, exactly as an API caller would select its destination
    library.

    :return: None.
    """
    # Materialize one ordinary catalogue template in its source factory.
    source_var_factory: VarFactory = VarFactory()
    source_template: RmsModelTemplate = get_load1_rms_template(
        var_factory=source_var_factory,
        name="Reusable load model",
    )

    # Export only the symbolic block graph to the portable VeraGrid archive.
    archive_path: Path = Path.cwd() / "reusable_load_model.block.veragrid"
    export_user_defined_blocks(
        file_name=str(archive_path),
        blocks=list((source_template.block,)),
        source_var_factory=source_var_factory,
    )

    # Import into an unrelated circuit. The importer remaps every symbolic UID
    # into the destination circuit factory and registers one user template.
    destination_circuit: MultiCircuit = MultiCircuit()
    logger: Logger = Logger()
    imported_templates: list[RmsModelTemplate | EmtModelTemplate] = import_user_defined_blocks(
        file_name=str(archive_path),
        circuit=destination_circuit,
        mode=DynamicSimulationMode.RMS,
        logger=logger,
    )

    if logger.has_logs():
        print(logger)
    else:
        pass

    if len(imported_templates) > 0:
        imported_template: RmsModelTemplate | EmtModelTemplate = imported_templates[0]
        print(f"Imported '{imported_template.name}' from {archive_path}")
    else:
        print(f"No model was imported from {archive_path}")

    return None


if __name__ == "__main__":
    main()
else:
    pass
