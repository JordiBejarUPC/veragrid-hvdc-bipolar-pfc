# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Export and import one reusable dynamic block through the public API."""

from __future__ import annotations

from pathlib import Path

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.enumerations import DynamicSimulationMode
from VeraGridEngine.IO.veragrid import (
    convert_symbolic_template_domain,
    export_user_symbolic_template,
)
from VeraGridEngine.IO.veragrid.symbolic_template_import_driver import (
    SymbolicTemplateCircuitImportDriver,
    UserSymbolicTemplateImportDriver,
)
from VeraGridEngine.Templates.Rms.load_characteristics.load1_rms_template import get_load1_rms_template


def main() -> None:
    """Create, export and import one RMS user symbolic model.

    The archive stores the RMS template metadata and its symbolic block inside
    an otherwise empty VeraGrid circuit.

    :return: None.
    """
    # Materialize one ordinary catalogue template in a source circuit factory.
    # This is the same ownership contract provided by a loaded .veragrid file.
    source_circuit: MultiCircuit = MultiCircuit(name="Symbolic template source")
    source_template: RmsModelTemplate = get_load1_rms_template(
        var_factory=source_circuit.var_factory,
        name="Reusable load model",
    )
    source_circuit.add_rms_model(obj=source_template)

    # Export the complete self-describing template to the portable archive.
    archive_path: Path = Path.cwd() / "reusable_load_model.vgblock"
    export_user_symbolic_template(
        file_name=str(archive_path),
        template=source_template,
        source_var_factory=source_circuit.var_factory,
    )

    # Import into an unrelated circuit without supplying metadata separately.
    destination_circuit: MultiCircuit = MultiCircuit()
    import_driver: UserSymbolicTemplateImportDriver = UserSymbolicTemplateImportDriver(
        file_name=str(archive_path),
        circuit=destination_circuit,
    )
    imported_templates: list[RmsModelTemplate | EmtModelTemplate] = import_driver.run()

    if import_driver.logger.has_logs():
        print(import_driver.logger)
    else:
        pass

    if len(imported_templates) > 0:
        imported_template: RmsModelTemplate | EmtModelTemplate = imported_templates[0]
        print(f"Imported '{imported_template.name}' from {archive_path}")
    else:
        print(f"No model was imported from {archive_path}")

    # Scripting may also configure templates from an already loaded project.
    # Domain conversion changes only the wrapper until the driver duplicates
    # the complete symbolic graph into the independent destination factory.
    configured_template: RmsModelTemplate | EmtModelTemplate = (
        convert_symbolic_template_domain(
            template=source_template,
            target_mode=DynamicSimulationMode.EMT,
        )
    )
    configured_template.name = "Reusable EMT load model"
    configured_destination: MultiCircuit = MultiCircuit()
    circuit_import_driver: SymbolicTemplateCircuitImportDriver = (
        SymbolicTemplateCircuitImportDriver(
            source_circuit=source_circuit,
            target_circuit=configured_destination,
            source_templates=list((configured_template,)),
        )
    )
    configured_imports: list[RmsModelTemplate | EmtModelTemplate] = (
        circuit_import_driver.run()
    )

    if circuit_import_driver.logger.has_logs():
        print(circuit_import_driver.logger)
    else:
        pass

    if len(configured_imports) > 0:
        configured_import: RmsModelTemplate | EmtModelTemplate = configured_imports[0]
        print(f"Imported configured template '{configured_import.name}'")
    else:
        print("No configured project template was imported")

    return None


if __name__ == "__main__":
    main()
else:
    pass
