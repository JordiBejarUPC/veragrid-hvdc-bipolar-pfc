# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

import json
import zipfile

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.template_classification import classify_dynamic_template_block
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.types import VERAGRID_FILE_TYPE
from VeraGridEngine.enumerations import DeviceType, DynamicSimulationMode, DynamicTemplateCategory
from VeraGridEngine.IO.veragrid.generic_io_functions import CustomJSONizer
from VeraGridEngine.IO.veragrid.zip_interface import get_frames_from_zip
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic_io import (
    BlockParser,
    BlockSaver,
    PersistedRecord,
    PersistedValue,
    duplicate_block_across_factories,
)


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


def export_user_symbolic_blocks(
        file_name: str,
        blocks: list[Block],
        source_var_factory: VarFactory,
) -> None:
    """Export independent reusable blocks to a symbolic-only VeraGrid archive.

    The selected blocks are duplicated before serialization so normalization
    performed by :class:`BlockSaver` cannot modify the open editor model. The
    resulting archive contains only the standard ``symbolic_data`` members and
    can therefore be imported in either dynamic simulation mode.

    :param file_name: Destination ``.vgblock`` archive path.
    :param blocks: Root blocks selected for export.
    :param source_var_factory: Factory owning the selected symbolic graphs.
    :return: None.
    :raises ValueError: If no root block is selected.
    """
    if len(blocks) > 0:
        pass
    else:
        raise ValueError("At least one block is required for export")

    # Build a closed symbolic package detached from the editor and circuit.
    temporary_var_factory: VarFactory = VarFactory()
    block_saver: BlockSaver = BlockSaver(var_factory=temporary_var_factory)
    source_block: Block
    isolated_block: Block
    for source_block in blocks:
        isolated_block = duplicate_block_across_factories(
            block=source_block,
            source_var_factory=source_var_factory,
            target_var_factory=temporary_var_factory,
            copy_diagram=True,
        )
        block_saver.save_block(blk=isolated_block)

    # Use the same six symbolic sections written by a normal VeraGrid project.
    symbolic_members: tuple[
        tuple[
            str,
            list[PersistedRecord]
            | dict[int, list[dict[str, str | int]]]
            | dict[int, PersistedRecord],
        ],
        ...,
    ] = (
        ("vars", block_saver.get_vars_to_save()),
        ("consts", block_saver.get_const_to_save()),
        ("diff_vars", block_saver.get_diff_vars_to_save()),
        ("shared_references", block_saver.get_shared_references_to_save()),
        ("connections", block_saver.get_connections_to_save()),
        ("blocks", block_saver.get_blocks()),
    )

    # Store each JSON payload under the established VeraGrid ZIP member name.
    zip_file: zipfile.ZipFile
    with zipfile.ZipFile(file_name, "w", zipfile.ZIP_DEFLATED) as zip_file:
        member_name: str
        member_data: (
            list[PersistedRecord]
            | dict[int, list[dict[str, str | int]]]
            | dict[int, PersistedRecord]
        )
        for member_name, member_data in symbolic_members:
            zip_file.writestr(
                "symbolic_data/" + member_name + ".symbolic",
                json.dumps(member_data, indent=4, cls=CustomJSONizer),
            )
    return None


def import_user_symbolic_blocks(
        file_name: str,
        circuit: MultiCircuit,
        mode: DynamicSimulationMode,
        logger: Logger,
        device_type: DeviceType = DeviceType.NoDevice,
        template_name: str | None = None,
) -> list[RmsModelTemplate | EmtModelTemplate]:
    """Import reusable blocks into one circuit template collection.

    The archive is parsed in a temporary factory and every root block is then
    duplicated into ``circuit.var_factory``. Persisted UIDs therefore never
    collide with an existing project or with a second import of the same file.

    :param file_name: Source symbolic-only ``.vgblock`` archive path.
    :param circuit: Circuit receiving the materialized templates.
    :param mode: Dynamic domain assigned by the API caller or active editor.
    :param logger: Caller-owned logger receiving rejected-archive diagnostics.
    :param device_type: Compatible physical device type, or ``NoDevice`` for a
        reusable component that must not appear in static device selectors.
    :param template_name: Optional replacement name for a single-root archive.
    :return: User symbolic templates added to the circuit.
    """
    imported_templates: list[RmsModelTemplate | EmtModelTemplate] = list()

    # Reject an invalid domain before reading or modifying the destination.
    if mode in (DynamicSimulationMode.RMS, DynamicSimulationMode.EMT):
        pass
    else:
        logger.add_error(msg="User symbolic blocks require RMS or EMT mode")
        return imported_templates

    if isinstance(device_type, DeviceType):
        pass
    else:
        logger.add_error(msg="User symbolic blocks require a valid device type")
        return imported_templates

    if template_name is None or len(template_name.strip()) > 0:
        pass
    else:
        logger.add_error(msg="User symbolic block template name cannot be empty")
        return imported_templates

    archive_data: VERAGRID_FILE_TYPE
    archive_json_files: dict[str, PersistedValue]
    has_multiverse_data: bool
    archive_data, archive_json_files, has_multiverse_data = get_frames_from_zip(
        file_name_zip=file_name,
        logger=logger,
    )

    # A user-block archive must not contain project, GUI, or multiverse data.
    if has_multiverse_data:
        logger.add_error(msg="A user symbolic block archive cannot contain multiverse data")
        return imported_templates
    else:
        pass

    if len(archive_json_files) > 0:
        logger.add_error(msg="A user symbolic block archive cannot contain project JSON files")
        return imported_templates
    else:
        pass

    if (
            "model_data" not in archive_data
            or not isinstance(archive_data["model_data"], dict)
            or len(archive_data["model_data"]) > 0
    ):
        logger.add_error(msg="A user symbolic block archive cannot contain model data")
        return imported_templates
    else:
        pass

    if (
            "diagrams" not in archive_data
            or not isinstance(archive_data["diagrams"], list)
            or len(archive_data["diagrams"]) > 0
    ):
        logger.add_error(msg="A user symbolic block archive cannot contain project diagrams")
        return imported_templates
    else:
        pass

    if "symbolic_data" in archive_data and isinstance(archive_data["symbolic_data"], dict):
        required_members: tuple[str, ...] = (
            "vars",
            "consts",
            "diff_vars",
            "shared_references",
            "connections",
            "blocks",
        )
        symbolic_data_is_complete: bool = True
        required_member_name: str
        for required_member_name in required_members:
            if required_member_name in archive_data["symbolic_data"]:
                pass
            else:
                symbolic_data_is_complete = False
    else:
        symbolic_data_is_complete = False

    if symbolic_data_is_complete:
        pass
    else:
        logger.add_error(msg="The user symbolic block archive has incomplete symbolic data")
        return imported_templates

    # Parse persisted identities away from the circuit before allocating fresh ones.
    temporary_var_factory: VarFactory = VarFactory()
    block_parser: BlockParser = BlockParser(
        var_factory=temporary_var_factory,
        logger=logger,
    )
    parsed_root_blocks: list[Block] = block_parser.parse(
        data=archive_data["symbolic_data"],
    )

    if len(parsed_root_blocks) > 0:
        pass
    else:
        logger.add_error(msg="The user symbolic block archive contains no root blocks")
        return imported_templates

    if template_name is None or len(parsed_root_blocks) == 1:
        pass
    else:
        logger.add_error(
            msg="A replacement template name requires a single-root user symbolic block archive",
        )
        return imported_templates

    # Materialize each archive root as one generic reusable circuit template.
    parsed_root_block: Block
    circuit_block: Block
    template: RmsModelTemplate | EmtModelTemplate
    for parsed_root_block in parsed_root_blocks:
        template_category: DynamicTemplateCategory = classify_dynamic_template_block(
            block=parsed_root_block,
        )
        invalid_device_contract: bool = (
            device_type is not DeviceType.NoDevice
            and template_category is not DynamicTemplateCategory.DEVICE
        )
        if invalid_device_contract:
            logger.add_error(
                msg="A reusable component cannot be imported as a complete device model",
                device=parsed_root_block.name,
                device_class="Symbolic block archive",
            )
        else:
            circuit_block = duplicate_block_across_factories(
                block=parsed_root_block,
                source_var_factory=temporary_var_factory,
                target_var_factory=circuit.var_factory,
                copy_diagram=True,
            )
            imported_template_name: str = (
                parsed_root_block.name if template_name is None else template_name.strip()
            )

            if mode == DynamicSimulationMode.RMS:
                rms_template: RmsModelTemplate = RmsModelTemplate(name=imported_template_name)
                rms_template.tpe = device_type
                rms_template.block = circuit_block
                rms_template.is_user_defined = True
                circuit.add_rms_model(obj=rms_template)
                template = rms_template
            elif mode == DynamicSimulationMode.EMT:
                emt_template: EmtModelTemplate = EmtModelTemplate(name=imported_template_name)
                emt_template.tpe = device_type
                emt_template.block = circuit_block
                emt_template.is_user_defined = True
                circuit.add_emt_model(obj=emt_template)
                template = emt_template
            else:
                logger.add_error(msg="User symbolic blocks require RMS or EMT mode")
                return imported_templates

            imported_templates.append(template)

    return imported_templates
