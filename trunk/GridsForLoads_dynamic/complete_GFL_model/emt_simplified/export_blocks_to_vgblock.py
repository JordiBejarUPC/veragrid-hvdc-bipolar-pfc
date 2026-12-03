# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Export every GridForLoads-specific simplified EMT block as ``.vgblock``."""

from __future__ import annotations

from pathlib import Path
import re

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.Parents.editable_device import EditableDevice
from VeraGridEngine.enumerations import DeviceType
from VeraGridEngine.IO.veragrid.user_symbolic_block_io import export_user_symbolic_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic_io import duplicate_block_across_factories
from trunk.GridsForLoads_dynamic.complete_GFL_model.emt_simplified.emt_simplified import (
    build_network,
)


class EmtBlockExportRoot:
    """Describe one complete EMT device hierarchy to export."""

    __slots__ = (
        "block",
        "device_name",
        "device_type",
        "model_name",
        "component_model_names",
    )

    def __init__(
            self,
            block: Block,
            device_name: str,
            device_type: DeviceType,
            model_name: str,
            component_model_names: list[str],
    ) -> None:
        """Initialize one EMT device export root.

        :param block: Complete EMT model assigned to the physical device.
        :param device_name: Physical-device name used in generated file names.
        :param device_type: Device family stored on the complete template.
        :param model_name: Explicit reusable-model name shown in the Dynamic Library.
        :param component_model_names: Explicit names aligned with the root's direct children.
        :return: None.
        """
        self.block: Block = block
        self.device_name: str = device_name
        self.device_type: DeviceType = device_type
        self.model_name: str = model_name
        self.component_model_names: list[str] = component_model_names


def make_file_token(value: str) -> str:
    """Convert a readable EMT block name into one stable file-name token.

    :param value: Device or block name.
    :return: Lower-case ASCII token.
    :raises ValueError: If the supplied display name is empty.
    """
    token: str = re.sub(pattern=r"[^A-Za-z0-9]+", repl="_", string=value).strip("_").lower()
    if len(token) > 0:
        return token
    else:
        raise ValueError("EMT export names must not be empty")


def collect_export_roots(
        devices: list[EditableDevice],
        models: list[Block],
) -> list[EmtBlockExportRoot]:
    """Collect the custom RES and GFM-load EMT complete-device models.

    The aligned builder order is RES, S3, GFM load, S4 and shunt resistor. S3,
    S4 and the resistor use official VeraGrid Dynamic Library templates and are
    deliberately excluded from the user archive set.

    :param devices: Physical devices aligned with ``models``.
    :param models: Assigned EMT roots in the documented builder order.
    :return: RES and GFM-load export roots.
    """
    roots: list[EmtBlockExportRoot] = list()
    res_device_index: int = 0
    gfm_load_device_index: int = 2
    roots.append(EmtBlockExportRoot(
        block=models[res_device_index],
        device_name=devices[res_device_index].name,
        device_type=devices[res_device_index].device_type,
        model_name="RES_complete_converter",
        component_model_names=list([
            "RES_electrical_plant",
            "RES_PLL",
            "RES_internal_oscillator",
            "RES_qd_measurement",
            "RES_GFL_power_reference",
            "RES_virtual_admittance",
            "RES_mode_transition",
            "RES_current_limiter",
            "RES_current_controller",
        ]),
    ))
    roots.append(EmtBlockExportRoot(
        block=models[gfm_load_device_index],
        device_name=devices[gfm_load_device_index].name,
        device_type=devices[gfm_load_device_index].device_type,
        model_name="GFM_complete_load",
        component_model_names=list([
            "GFM_load_electrical_plant",
            "GFM_dc_load_control",
            "GFM_grid_PLL",
            "GFM_synchronizer",
            "GFM_LAGFM_controller",
            "GFM_qd_measurement",
            "GFM_virtual_admittance",
            "GFM_current_limiter",
            "GFM_current_controller",
        ]),
    ))
    return roots


def export_one_block(
        block: Block,
        model_name: str,
        model_comment: str,
        device_type: DeviceType,
        source_var_factory: VarFactory,
        archive_path: Path,
) -> None:
    """Export one EMT block with explicit reusable-template metadata.

    :param block: EMT block stored as the archive root.
    :param model_name: Human-readable model name.
    :param model_comment: Hierarchy description stored with the template.
    :param device_type: Physical root type or ``NoDevice`` for a component.
    :param source_var_factory: Factory owning the source block.
    :param archive_path: Destination ``.vgblock`` path.
    :return: None.
    :raises ValueError: If the reusable model name is empty.
    """
    if len(model_name.strip()) > 0:
        pass
    else:
        raise ValueError("EMT reusable model names must not be empty")

    # Rename only an isolated export copy. The assembled EMT benchmark and its
    # symbolic identities remain untouched by the packaging operation.
    export_var_factory: VarFactory = VarFactory()
    export_block: Block = duplicate_block_across_factories(
        block=block,
        source_var_factory=source_var_factory,
        target_var_factory=export_var_factory,
        copy_diagram=True,
    )
    export_block.name = model_name

    template: EmtModelTemplate = EmtModelTemplate(name=model_name)
    template.comment = model_comment
    template.tpe = device_type
    template.block = export_block
    template.is_user_defined = True
    export_user_symbolic_template(
        file_name=str(archive_path),
        template=template,
        source_var_factory=export_var_factory,
    )
    return None


def remove_existing_archives(output_directory: Path) -> None:
    """Remove stale generated archives before applying the current naming scheme.

    Only ``.vgblock`` files below the dedicated EMT export directory are
    removed. Documentation and any other files are preserved.

    :param output_directory: Dedicated generated EMT export directory.
    :return: None.
    """
    if output_directory.exists():
        archive_path: Path
        for archive_path in output_directory.rglob("*.vgblock"):
            if archive_path.is_file():
                archive_path.unlink()
            else:
                pass
    else:
        pass
    return None


def get_component_model_name(
        root: EmtBlockExportRoot,
        child_block: Block,
        child_index: int,
        direct_child: bool,
) -> str:
    """Return the explicit reusable name for one EMT component.

    Direct GridForLoads children use the authoritative hierarchy declared by
    the device builder. Deeper children must already carry their own name so
    the exporter never guesses a symbolic component identity.

    :param root: Complete device hierarchy owning the component.
    :param child_block: Component block being exported.
    :param child_index: One-based position below its immediate parent.
    :param direct_child: Whether the immediate parent is the device root.
    :return: Non-empty reusable component name.
    :raises ValueError: If the hierarchy and explicit name catalogue disagree.
    """
    if direct_child:
        if child_index <= len(root.component_model_names):
            model_name: str = root.component_model_names[child_index - 1]
        else:
            raise ValueError(
                f"EMT component {child_index} below '{root.model_name}' has no declared name"
            )
        if len(child_block.name.strip()) == 0 or child_block.name == model_name:
            pass
        else:
            raise ValueError(
                f"EMT component {child_index} below '{root.model_name}' is named "
                f"'{child_block.name}', not the declared '{model_name}'"
            )
    elif len(child_block.name.strip()) > 0:
        model_name = child_block.name
    else:
        raise ValueError(
            f"Nested EMT component {child_index} below '{root.model_name}' has no explicit name"
        )
    return model_name


def export_component_descendants(
        parent_block: Block,
        root: EmtBlockExportRoot,
        hierarchy_tokens: list[str],
        source_var_factory: VarFactory,
        component_directory: Path,
        visited_block_uids: set[int],
) -> int:
    """Recursively export every custom EMT child as a non-device model.

    :param parent_block: Parent whose children are visited next.
    :param root: Complete device hierarchy being traversed.
    :param hierarchy_tokens: Indexed structural path to ``parent_block``.
    :param source_var_factory: Factory owning the EMT hierarchy.
    :param component_directory: Destination for non-device archives.
    :param visited_block_uids: Per-root recursion guard.
    :return: Number of component archives generated.
    """
    exported_count: int = 0
    child_index: int
    child_block: Block
    for child_index, child_block in enumerate(parent_block.children, start=1):
        if child_block.uid in visited_block_uids:
            pass
        else:
            visited_block_uids.add(child_block.uid)
            direct_child: bool = len(hierarchy_tokens) == 0
            child_model_name: str = get_component_model_name(
                root=root,
                child_block=child_block,
                child_index=child_index,
                direct_child=direct_child,
            )
            child_token: str = f"{child_index:02d}_{make_file_token(child_model_name)}"
            child_hierarchy_tokens: list[str] = list(hierarchy_tokens)
            child_hierarchy_tokens.append(child_token)
            hierarchy_file_token: str = "__".join(child_hierarchy_tokens)
            root_context_token: str = (
                make_file_token(root.model_name)
                + "__"
                + make_file_token(root.device_name)
            )
            archive_path: Path = component_directory / (
                hierarchy_file_token + "__" + root_context_token + ".vgblock"
            )
            export_one_block(
                block=child_block,
                model_name=child_model_name,
                model_comment=(
                    f"EMT non-device component from '{root.device_name}'. "
                    f"Hierarchy: {' / '.join(child_hierarchy_tokens)}."
                ),
                device_type=DeviceType.NoDevice,
                source_var_factory=source_var_factory,
                archive_path=archive_path,
            )
            exported_count += 1
            exported_count += export_component_descendants(
                parent_block=child_block,
                root=root,
                hierarchy_tokens=child_hierarchy_tokens,
                source_var_factory=source_var_factory,
                component_directory=component_directory,
                visited_block_uids=visited_block_uids,
            )
    return exported_count


def export_emt_hierarchies(
        roots: list[EmtBlockExportRoot],
        source_var_factory: VarFactory,
        output_directory: Path,
) -> tuple[int, int]:
    """Export every complete EMT device and its custom component hierarchy.

    :param roots: GridForLoads-specific EMT device roots.
    :param source_var_factory: Factory owning all source blocks.
    :param output_directory: EMT export directory.
    :return: Complete-device count and component count.
    """
    device_directory: Path = output_directory / "device_models"
    component_directory: Path = output_directory / "component_models"
    device_directory.mkdir(parents=True, exist_ok=True)
    component_directory.mkdir(parents=True, exist_ok=True)

    device_count: int = 0
    component_count: int = 0
    root_index: int
    root: EmtBlockExportRoot
    for root_index, root in enumerate(roots, start=1):
        if len(root.block.children) == len(root.component_model_names):
            pass
        else:
            raise ValueError(
                f"EMT hierarchy '{root.model_name}' has {len(root.block.children)} direct children "
                f"but {len(root.component_model_names)} declared export names"
            )
        root_file_token: str = (
            f"{root_index:02d}_{make_file_token(root.model_name)}"
            f"__{make_file_token(root.device_name)}"
        )
        export_one_block(
            block=root.block,
            model_name=root.model_name,
            model_comment=(
                f"Complete EMT model for '{root.device_name}' "
                f"({root.device_type.value})."
            ),
            device_type=root.device_type,
            source_var_factory=source_var_factory,
            archive_path=device_directory / (root_file_token + ".vgblock"),
        )
        device_count += 1
        visited_block_uids: set[int] = set((root.block.uid,))
        component_count += export_component_descendants(
            parent_block=root.block,
            root=root,
            hierarchy_tokens=list(),
            source_var_factory=source_var_factory,
            component_directory=component_directory,
            visited_block_uids=visited_block_uids,
        )
    return device_count, component_count


def main() -> int:
    """Build the unsimulated simplified EMT case and export custom blocks.

    :return: Zero after the EMT archives are generated.
    """
    network_data: tuple[gce.MultiCircuit, list[EditableDevice], list[Block]] = build_network()
    grid: gce.MultiCircuit = network_data[0]
    devices: list[EditableDevice] = network_data[1]
    models: list[Block] = network_data[2]
    roots: list[EmtBlockExportRoot] = collect_export_roots(
        devices=devices,
        models=models,
    )
    output_directory: Path = Path(__file__).resolve().parent / "vgblock_exports_emt"
    remove_existing_archives(output_directory=output_directory)
    device_count: int
    component_count: int
    device_count, component_count = export_emt_hierarchies(
        roots=roots,
        source_var_factory=grid.var_factory,
        output_directory=output_directory,
    )
    print(
        f"EMT: exported {device_count} complete device models and "
        f"{component_count} component models to {output_directory}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
else:
    pass
