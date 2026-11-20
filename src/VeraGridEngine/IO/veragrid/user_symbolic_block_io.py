# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.enumerations import DynamicSimulationMode
from VeraGridEngine.IO.veragrid.zip_interface import save_veragrid_data_to_zip
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic_io import duplicate_block_across_factories


def import_symbolic_templates_from_circuit(
        source_circuit: MultiCircuit,
        target_circuit: MultiCircuit,
        target_mode: DynamicSimulationMode | None = None,
) -> list[RmsModelTemplate | EmtModelTemplate]:
    """Copy portable symbolic templates between independent circuits.

    Every block graph is rebuilt in the target circuit factory. Template and
    symbolic identities are therefore independent from the source project,
    while names, compatible device types, comments, codes and editor diagrams
    are preserved.

    :param source_circuit: Loaded circuit providing RMS and EMT templates.
    :param target_circuit: Open circuit receiving independent template copies.
    :param target_mode: Optional domain applied to every source template. ``None``
        preserves the RMS and EMT collections of a loaded VeraGrid project.
    :return: Symbolic templates registered in the target circuit.
    """
    imported_templates: list[RmsModelTemplate | EmtModelTemplate] = list()

    if target_mode in (None, DynamicSimulationMode.RMS, DynamicSimulationMode.EMT):
        pass
    else:
        raise ValueError("Symbolic templates require RMS or EMT target mode")

    # RMS and EMT collections are traversed independently so their domain is
    # preserved without storing or inferring a mode in the symbolic archive.
    source_rms_template: RmsModelTemplate
    for source_rms_template in source_circuit.rms_models:
        target_rms_block: Block = duplicate_block_across_factories(
            block=source_rms_template.block,
            source_var_factory=source_circuit.var_factory,
            target_var_factory=target_circuit.var_factory,
            copy_diagram=True,
        )
        if target_mode is DynamicSimulationMode.EMT:
            target_emt_template: EmtModelTemplate = EmtModelTemplate(name=source_rms_template.name)
            target_emt_template.code = source_rms_template.code
            target_emt_template.comment = source_rms_template.comment
            target_emt_template.tpe = source_rms_template.tpe
            target_emt_template.block = target_rms_block
            target_emt_template.is_user_defined = True
            target_circuit.add_emt_model(obj=target_emt_template)
            imported_templates.append(target_emt_template)
        else:
            target_rms_template: RmsModelTemplate = RmsModelTemplate(name=source_rms_template.name)
            target_rms_template.code = source_rms_template.code
            target_rms_template.comment = source_rms_template.comment
            target_rms_template.tpe = source_rms_template.tpe
            target_rms_template.block = target_rms_block
            target_rms_template.is_user_defined = True
            target_circuit.add_rms_model(obj=target_rms_template)
            imported_templates.append(target_rms_template)

    source_emt_template: EmtModelTemplate
    for source_emt_template in source_circuit.emt_models:
        target_emt_block: Block = duplicate_block_across_factories(
            block=source_emt_template.block,
            source_var_factory=source_circuit.var_factory,
            target_var_factory=target_circuit.var_factory,
            copy_diagram=True,
        )
        if target_mode is DynamicSimulationMode.RMS:
            converted_rms_template: RmsModelTemplate = RmsModelTemplate(name=source_emt_template.name)
            converted_rms_template.code = source_emt_template.code
            converted_rms_template.comment = source_emt_template.comment
            converted_rms_template.tpe = source_emt_template.tpe
            converted_rms_template.block = target_emt_block
            converted_rms_template.is_user_defined = True
            target_circuit.add_rms_model(obj=converted_rms_template)
            imported_templates.append(converted_rms_template)
        else:
            preserved_emt_template: EmtModelTemplate = EmtModelTemplate(name=source_emt_template.name)
            preserved_emt_template.code = source_emt_template.code
            preserved_emt_template.comment = source_emt_template.comment
            preserved_emt_template.tpe = source_emt_template.tpe
            preserved_emt_template.block = target_emt_block
            preserved_emt_template.is_user_defined = True
            target_circuit.add_emt_model(obj=preserved_emt_template)
            imported_templates.append(preserved_emt_template)

    return imported_templates


def export_user_symbolic_template(
        file_name: str,
        template: RmsModelTemplate | EmtModelTemplate,
        source_var_factory: VarFactory,
) -> None:
    """Export one symbolic template through the normal VeraGrid file contract.

    The archive owns an otherwise empty :class:`MultiCircuit` containing one
    RMS or EMT template. Its block is duplicated into the archive circuit
    factory so saving cannot modify the open editor graph and reopening can use
    the same parser as every ``.veragrid`` project.

    :param file_name: Destination ``.vgblock`` path.
    :param template: Complete RMS or EMT template selected for export.
    :param source_var_factory: Factory owning ``template.block``.
    :return: None.
    :raises RuntimeError: If normal VeraGrid persistence reports an error.
    :raises TypeError: If ``template`` is not an RMS or EMT template.
    """
    # The archive circuit owns the persisted graph and contains no network data.
    archive_circuit: MultiCircuit = MultiCircuit(name=template.name)
    archive_block: Block = duplicate_block_across_factories(
        block=template.block,
        source_var_factory=source_var_factory,
        target_var_factory=archive_circuit.var_factory,
        copy_diagram=True,
    )

    # Preserve the template metadata while making the archive provenance explicit.
    if isinstance(template, RmsModelTemplate):
        archive_rms_template: RmsModelTemplate = RmsModelTemplate(name=template.name)
        archive_rms_template.code = template.code
        archive_rms_template.comment = template.comment
        archive_rms_template.tpe = template.tpe
        archive_rms_template.block = archive_block
        archive_rms_template.is_user_defined = True
        archive_circuit.add_rms_model(obj=archive_rms_template)
    elif isinstance(template, EmtModelTemplate):
        archive_emt_template: EmtModelTemplate = EmtModelTemplate(name=template.name)
        archive_emt_template.code = template.code
        archive_emt_template.comment = template.comment
        archive_emt_template.tpe = template.tpe
        archive_emt_template.block = archive_block
        archive_emt_template.is_user_defined = True
        archive_circuit.add_emt_model(obj=archive_emt_template)
    else:
        raise TypeError("A user symbolic archive requires an RMS or EMT template")

    # Reuse the normal VeraGrid persistence contract with no sessions or extra JSON.
    logger: Logger = Logger()
    save_veragrid_data_to_zip(
        filename_zip=file_name,
        circuit=archive_circuit,
        sessions_data=list(),
        json_files=dict(),
        logger=logger,
    )
    if logger.error_count() == 0:
        pass
    else:
        raise RuntimeError(str(logger))
    return None
